"""Leakage-auditing Spark ingestion for locally authorized sentiment JSONL data.

This module intentionally performs no network access and does not acquire TweetEval.
Input rows must use the explicit schema below; downloaded/source text must remain in
ignored data/raw and be processed only after the applicable rights are cleared.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StringType, StructField, StructType

from big_data.spark_runtime import configure_spark_runtime, create_local_spark

INPUT_SCHEMA = StructType(
    [
        StructField("source_ordinal", LongType(), nullable=True),
        StructField("split", StringType(), nullable=True),
        StructField("text", StringType(), nullable=True),
        StructField("source_label", StringType(), nullable=True),
        StructField("source_domain", StringType(), nullable=True),
    ]
)
OUTPUT_SCHEMA = StructType(
    [
        StructField("record_id", StringType(), nullable=False),
        StructField("source_ordinal", LongType(), nullable=True),
        StructField("split", StringType(), nullable=True),
        StructField("original_text", StringType(), nullable=True),
        StructField("normalized_text", StringType(), nullable=True),
        StructField("source_label", StringType(), nullable=True),
        StructField("sentiment_label", StringType(), nullable=True),
        StructField("source_name", StringType(), nullable=False),
        StructField("source_revision", StringType(), nullable=True),
        StructField("source_domain", StringType(), nullable=True),
    ]
)
LABEL_MAP = {"0": "negative", "1": "neutral", "2": "positive"}
OFFICIAL_SPLITS = ("train", "validation", "test")
INPUT_KEYS = {"source_ordinal", "split", "text", "source_label"}
DOMAIN_INPUT_KEYS = INPUT_KEYS | {"source_domain"}


def validate_jsonl_without_echoing_records(input_path: str | Path) -> int:
    """Stream-validate JSONL shape without printing or retaining source text."""
    count = 0
    with Path(input_path).open("r", encoding="utf-8") as stream:
        line_number = 0
        while True:
            try:
                line = stream.readline()
            except UnicodeDecodeError:
                raise ValueError(
                    f"Invalid UTF-8 JSONL record after line {line_number}; source text omitted from logs."
                ) from None
            if not line:
                break
            line_number += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(
                    f"Invalid UTF-8 JSONL record at line {line_number}; source text omitted from logs."
                ) from None
            if not isinstance(record, dict) or set(record) not in (INPUT_KEYS, DOMAIN_INPUT_KEYS):
                raise ValueError(
                    f"Unexpected JSONL schema at line {line_number}; source text omitted from logs."
                )
            ordinal = record["source_ordinal"]
            if ordinal is not None and (not isinstance(ordinal, int) or isinstance(ordinal, bool)):
                raise ValueError(
                    f"Invalid source_ordinal type at line {line_number}; source text omitted from logs."
                )
            for field in ("split", "text", "source_label"):
                value = record[field]
                if value is not None and not isinstance(value, str):
                    raise ValueError(
                        f"Invalid {field} type at line {line_number}; source text omitted from logs."
                    )
            if "source_domain" in record and record["source_domain"] is not None and not isinstance(record["source_domain"], str):
                raise ValueError(
                    f"Invalid source_domain type at line {line_number}; source text omitted from logs."
                )
            count += 1
    return count


def _validate_schema(source: DataFrame) -> None:
    actual = [(field.name, field.dataType.simpleString()) for field in source.schema.fields]
    expected = [(field.name, field.dataType.simpleString()) for field in INPUT_SCHEMA.fields]
    if actual != expected:
        raise ValueError(
            "Input schema must contain source_ordinal:long, split:string, "
            "text:string, source_label:string in that order"
        )


def _quality_flags(source: DataFrame, label_map: dict[str, str] | None = None) -> DataFrame:
    label_map = label_map or LABEL_MAP
    normalized = F.trim(F.regexp_replace(F.col("text"), r"(?U)\s+", " "))
    mapped = F.create_map(
        *[item for pair in label_map.items() for item in (F.lit(str(pair[0])), F.lit(pair[1]))]
    )[F.col("source_label")]
    return (
        source.withColumn("_normalized_text", normalized)
        .withColumn("_sentiment_label", mapped)
        .withColumn(
            "_missing_ordinal",
            F.col("source_ordinal").isNull() | (F.col("source_ordinal") < 0),
        )
        .withColumn(
            "_invalid_split",
            F.col("split").isNull() | ~F.col("split").isin(*OFFICIAL_SPLITS),
        )
        .withColumn("_missing_text", F.col("text").isNull())
        .withColumn(
            "_empty_text",
            F.col("text").isNotNull() & (F.length(F.col("_normalized_text")) == 0),
        )
        .withColumn("_invalid_label", F.col("_sentiment_label").isNull())
    )


def transform_dataset(
    source: DataFrame, *, source_name: str, source_revision: str | None,
    label_map: dict[str, str] | None = None,
) -> DataFrame:
    """Map labels and normalize whitespace without removing, reordering or fitting on rows."""
    _validate_schema(source)
    flagged = _quality_flags(source, label_map)
    return flagged.select(
        F.concat_ws(
            "-",
            F.coalesce(F.col("split"), F.lit("missing-split")),
            F.lpad(F.coalesce(F.col("source_ordinal").cast("string"), F.lit("missing")), 10, "0"),
        ).alias("record_id"),
        "source_ordinal",
        "split",
        F.col("text").alias("original_text"),
        F.col("_normalized_text").alias("normalized_text"),
        "source_label",
        F.col("_sentiment_label").alias("sentiment_label"),
        F.lit(source_name).alias("source_name"),
        F.lit(source_revision).cast("string").alias("source_revision"),
        F.col("source_domain"),
    )


def _group_surplus(frame: DataFrame, keys: list[str]) -> int:
    duplicates = frame.groupBy(*keys).count().where(F.col("count") > 1)
    return int(duplicates.agg(F.sum(F.col("count") - 1).alias("surplus")).first()["surplus"] or 0)


def build_quality_report(
    source: DataFrame,
    transformed: DataFrame,
    *,
    source_metadata: dict[str, Any],
    processing_seconds: float,
    runtime: dict[str, str],
    label_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Calculate aggregate-only quality metrics; no text is collected to the driver."""
    flagged = _quality_flags(source, label_map)
    total = source.count()
    split_rows = {
        row["split"] if row["split"] is not None else "<missing>": int(row["count"])
        for row in source.groupBy("split").count().collect()
    }
    label_rows = {
        row["_sentiment_label"] if row["_sentiment_label"] is not None else "<invalid>": int(row["count"])
        for row in flagged.groupBy("_sentiment_label").count().collect()
    }
    quality = flagged.agg(
        F.sum(F.col("_missing_ordinal").cast("long")).alias("missing_or_invalid_ordinal"),
        F.sum(F.col("_invalid_split").cast("long")).alias("invalid_split_records"),
        F.sum(F.col("_missing_text").cast("long")).alias("missing_text_records"),
        F.sum(F.col("_empty_text").cast("long")).alias("empty_text_records"),
        F.sum(F.col("_invalid_label").cast("long")).alias("invalid_label_records"),
    ).first().asDict()

    normalized = flagged.where(
        F.col("_normalized_text").isNotNull() & (F.length(F.col("_normalized_text")) > 0)
    )
    exact_duplicate_surplus = _group_surplus(flagged, ["split", "text", "source_label"])
    duplicate_id_surplus = _group_surplus(flagged, ["split", "source_ordinal"])
    same_split_text_surplus = _group_surplus(normalized, ["split", "_normalized_text"])
    overlapping = (
        normalized.groupBy("_normalized_text")
        .agg(F.countDistinct("split").alias("split_count"), F.count(F.lit(1)).alias("row_count"))
        .where(F.col("split_count") > 1)
    )
    overlap_summary = overlapping.agg(
        F.count(F.lit(1)).alias("groups"), F.sum("row_count").alias("rows")
    ).first()
    lengths = normalized.select(F.length("_normalized_text").alias("length")).agg(
        F.count("length").alias("count"),
        F.min("length").alias("min"),
        F.max("length").alias("max"),
        F.avg("length").alias("mean"),
    ).first().asDict()
    actual_counts = {
        row["split"]: int(row["count"])
        for row in transformed.groupBy("split").count().collect()
    }
    source_counts = {
        row["source_domain"] if row["source_domain"] is not None else "<missing>": int(row["count"])
        for row in source.groupBy("source_domain").count().collect()
    }
    domain_label_counts = {
        f"{row['source_domain'] or '<missing>'}|{row['_sentiment_label'] or '<invalid>'}": int(row["count"])
        for row in flagged.groupBy("source_domain", "_sentiment_label").count().collect()
    }
    length_histogram = {
        str(row["bucket_start"]): int(row["count"])
        for row in normalized.select(
            (F.floor(F.length("_normalized_text") / F.lit(20)) * 20).cast("int").alias("bucket_start")
        ).groupBy("bucket_start").count().orderBy("bucket_start").collect()
    }
    expected_counts = source_metadata.get("expected_split_counts")
    official_counts = {split: actual_counts.get(split, 0) for split in OFFICIAL_SPLITS}

    return {
        "report_generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": source_metadata,
        "runtime": runtime,
        "observed": {
            "total_records": total,
            "records_by_split": split_rows,
            "records_by_source_domain": source_counts,
            "labels_by_source_domain": domain_label_counts,
            "sentiment_labels_by_split": {
                row["split"] if row["split"] is not None else "<missing>": {
                    item["_sentiment_label"] if item["_sentiment_label"] is not None else "<invalid>": int(item["count"])
                    for item in flagged.where(F.col("split").eqNullSafe(row["split"]))
                    .groupBy("_sentiment_label").count().collect()
                }
                for row in source.select("split").distinct().collect()
            },
            "label_distribution": label_rows,
            "quality": {
                key: int(value or 0) for key, value in quality.items()
            },
            "duplicates": {
                "exact_duplicate_record_surplus": exact_duplicate_surplus,
                "duplicate_split_ordinal_surplus": duplicate_id_surplus,
                "within_split_normalized_text_surplus": same_split_text_surplus,
            },
            "cross_split_overlap": {
                "normalized_text_groups_in_multiple_splits": int(overlap_summary["groups"] or 0),
                "records_in_overlapping_groups": int(overlap_summary["rows"] or 0),
            },
            "normalized_text_length_characters": {
                key: (round(float(value), 3) if key == "mean" and value is not None else value)
                for key, value in lengths.items()
            },
            "normalized_text_length_histogram_20_char_bins": length_histogram,
            "processed_records_by_split": actual_counts,
            "official_processed_records_by_split": official_counts,
            "expected_split_counts": expected_counts,
            "expected_counts_match": (
                official_counts == expected_counts if expected_counts is not None else None
            ),
        },
        "processing_duration_seconds": round(processing_seconds, 3),
        "record_policy": "All input records and official split assignments are retained. Quality flags and leakage counts do not filter or move rows.",
        "normalization_policy": "Unicode text is preserved; only runs of Unicode whitespace are collapsed and trimmed. No lowercasing, punctuation, emoji, negation, stopword, or vocabulary transformation is applied.",
        "limitations": [
            "Exact normalized-text overlap detection does not detect paraphrase or semantic near-duplicates.",
            "This pipeline reports quality issues but does not remove, move, or repair records.",
            "No corpus was acquired or processed unless a separate source metadata manifest identifies a rights-cleared local input.",
        ],
    }


def _write_jsonl_partitions(frame: DataFrame, destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    destination_text = str(destination)

    def write_rows(partition_index: int, rows: Any) -> Any:
        path = os.path.join(destination_text, f"part-{partition_index:05d}.jsonl")
        count = 0
        with open(path, "w", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                stream.write(
                    json.dumps(row.asDict(recursive=True), ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                count += 1
        return iter((count,))

    return sum(frame.rdd.mapPartitionsWithIndex(write_rows).collect())


def _render_markdown(report: dict[str, Any]) -> str:
    observed = report["observed"]
    lines = [
        "# Dataset ingestion quality report",
        "",
        "> Aggregate metadata only. This report intentionally contains no source text.",
        "",
        "## Provenance",
        "",
        f"- Dataset: `{report['source'].get('dataset', 'unspecified')}`",
        f"- Revision: `{report['source'].get('revision') or 'not pinned / not supplied'}`",
        f"- Source URL: {report['source'].get('source_url') or 'not supplied'}",
        f"- Label semantics: {report['source'].get('label_semantics') or 'source labels; semantics not specified'}",
        f"- Processing duration: {report['processing_duration_seconds']} seconds",
        f"- Runtime: Python {report['runtime'].get('python_version')}; PySpark {report['runtime'].get('pyspark_version')}; Java {report['runtime'].get('java_version')}",
        "",
        "## Observed record counts",
        "",
        f"- Total: {observed['total_records']}",
        "- By split:",
    ]
    lines.extend(f"  - {split}: {count}" for split, count in sorted(observed["records_by_split"].items()))
    lines.extend(["", "## Observed label distributions", ""])
    for split, labels in sorted(observed["sentiment_labels_by_split"].items()):
        lines.append(f"- {split}: " + ", ".join(f"{label}={count}" for label, count in sorted(labels.items())))
    lines.append("- By source domain: " + ", ".join(
        f"{domain}={count}" for domain, count in sorted(observed["records_by_source_domain"].items())
    ))
    lines.extend(
        [
            "",
            "## Quality and leakage observations",
            "",
            f"- Missing/invalid ordinals: {observed['quality']['missing_or_invalid_ordinal']}",
            f"- Invalid split rows: {observed['quality']['invalid_split_records']}",
            f"- Missing text rows: {observed['quality']['missing_text_records']}",
            f"- Empty/whitespace-only text rows: {observed['quality']['empty_text_records']}",
            f"- Invalid labels: {observed['quality']['invalid_label_records']}",
            f"- Exact duplicate record surplus: {observed['duplicates']['exact_duplicate_record_surplus']}",
            f"- Duplicate split/ordinal identifier surplus: {observed['duplicates']['duplicate_split_ordinal_surplus']}",
            f"- Within-split normalized-text duplicate surplus: {observed['duplicates']['within_split_normalized_text_surplus']}",
            f"- Cross-split normalized-text overlap groups: {observed['cross_split_overlap']['normalized_text_groups_in_multiple_splits']}",
            f"- Records in those overlap groups: {observed['cross_split_overlap']['records_in_overlapping_groups']}",
            "- Normalized text length (characters): "
            + ", ".join(f"{key}={value}" for key, value in observed["normalized_text_length_characters"].items()),
            "",
            "## Expected properties and limitations",
            "",
            f"- Expected split counts supplied in metadata: `{json.dumps(observed['expected_split_counts'], sort_keys=True)}`",
            f"- Observed counts match supplied expected counts: `{observed['expected_counts_match']}`",
            "- Counts above are measured from these local inputs; they are not presumed dataset properties.",
            "- Every input row remains in its original split, including rows flagged as invalid. Nothing is silently moved or dropped.",
        ]
    )
    lines.extend(f"- Limitation: {item}" for item in report["limitations"])
    lines.append("")
    return "\n".join(lines)


def run_ingestion(
    spark: SparkSession,
    input_path: str | Path,
    output_dir: str | Path,
    source_metadata: dict[str, Any],
) -> dict[str, Any]:
    """Process a local JSONL envelope; caller is responsible for source clearance."""
    output_dir = Path(output_dir).resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory must be empty: {output_dir}")
    started = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)
    validated_input_rows = validate_jsonl_without_echoing_records(input_path)
    source = (
        spark.read.schema(INPUT_SCHEMA)
        .option("mode", "FAILFAST")
        .json(str(Path(input_path).resolve()))
    )
    _validate_schema(source)
    input_digest = hashlib.sha256()
    with Path(input_path).open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            input_digest.update(chunk)
    report_metadata = dict(source_metadata)
    report_metadata["local_input"] = {
        "filename": Path(input_path).name,
        "sha256": input_digest.hexdigest(),
    }
    label_map = {str(key): str(value) for key, value in source_metadata.get("label_map", LABEL_MAP).items()}
    transformed = transform_dataset(
        source,
        source_name=str(source_metadata.get("dataset", "unspecified")),
        source_revision=source_metadata.get("revision"),
        label_map=label_map,
    )
    runtime_info = configure_spark_runtime()
    report = build_quality_report(
        source,
        transformed,
        source_metadata=report_metadata,
        processing_seconds=time.perf_counter() - started,
        runtime={
            "python_version": runtime_info.python_version,
            "pyspark_version": runtime_info.pyspark_version,
            "java_version": runtime_info.java_version,
            "spark_version": spark.version,
            "master": str(spark.sparkContext.master),
        },
        label_map=label_map,
    )
    report["input_preflight_rows"] = validated_input_rows
    if report["observed"]["total_records"] != validated_input_rows:
        raise AssertionError("Spark record count differs from the streaming JSONL preflight count")
    output_counts: dict[str, int] = {}
    for split in OFFICIAL_SPLITS:
        rows = transformed.where(F.col("split") == split)
        output_counts[split] = _write_jsonl_partitions(rows, output_dir / split)
    invalid_split_rows = transformed.where(~F.col("split").isin(*OFFICIAL_SPLITS) | F.col("split").isNull())
    if invalid_split_rows.limit(1).count():
        output_counts["invalid_split"] = _write_jsonl_partitions(
            invalid_split_rows, output_dir / "invalid_split"
        )
    if sum(output_counts.values()) != report["observed"]["total_records"]:
        raise AssertionError("Output split record counts do not match input record count")
    report["output"] = {
        "format": "UTF-8 JSONL, one local Spark partition file per split partition",
        "records_written_by_split": output_counts,
        "output_file_bytes_by_split": {
            split: sum(path.stat().st_size for path in (output_dir / split).glob("*.jsonl"))
            for split in output_counts
        },
        "source_artifact_checksums": source_metadata.get("artifact_checksums", []),
        "source_artifact_checksums_verified_by_this_pipeline": False,
    }
    report["processing_duration_seconds"] = round(time.perf_counter() - started, 3)
    (output_dir / "quality_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output_dir / "quality_report.md").write_text(_render_markdown(report), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local JSONL with the declared input schema")
    parser.add_argument("--metadata", type=Path, required=True, help="Local JSON manifest with dataset provenance/revision/checksums")
    parser.add_argument("--output", type=Path, required=True, help="New/empty ignored output folder")
    args = parser.parse_args()
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    spark = create_local_spark("Vibly-Authorized-Dataset-Ingestion")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        report = run_ingestion(spark, args.input, args.output, metadata)
        observed = report["observed"]
        print(
            json.dumps(
                {
                    "dataset": metadata.get("dataset"),
                    "records_by_split": observed["records_by_split"],
                    "quality_report": str((args.output / "quality_report.json").as_posix()),
                    "text_written_to_local_ignored_data_directory": True,
                },
                sort_keys=True,
            )
        )
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
