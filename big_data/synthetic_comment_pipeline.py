"""Transform the committed, original synthetic comments fixture with PySpark."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from big_data.spark_runtime import create_local_spark

INPUT_SCHEMA = StructType(
    [
        StructField("comment_id", StringType(), nullable=False),
        StructField("text", StringType(), nullable=True),
        StructField("sentiment_label", StringType(), nullable=False),
    ]
)
OUTPUT_SCHEMA = StructType(
    [
        StructField("comment_id", StringType(), nullable=False),
        StructField("original_text", StringType(), nullable=False),
        StructField("normalized_text", StringType(), nullable=False),
        StructField("sentiment_label", StringType(), nullable=False),
        StructField("label_source", StringType(), nullable=False),
    ]
)
ALLOWED_LABELS = ("negative", "neutral", "positive")


def transform_comments(source: DataFrame) -> tuple[DataFrame, dict[str, Any]]:
    """Validate and clean input while retaining original text and synthetic labels."""
    fields = source.schema.fields
    if [(field.name, field.dataType.simpleString()) for field in fields] != [
        ("comment_id", "string"),
        ("text", "string"),
        ("sentiment_label", "string"),
    ]:
        raise ValueError("Input must have string columns comment_id, text, sentiment_label in that order")

    invalid_required = source.where(
        F.col("comment_id").isNull()
        | (F.length(F.trim(F.col("comment_id"))) == 0)
        | F.col("sentiment_label").isNull()
        | (~F.col("sentiment_label").isin(*ALLOWED_LABELS))
    )
    if invalid_required.limit(1).count():
        raise ValueError("Input contains a missing comment_id or an unsupported sentiment_label")

    source_count = source.count()
    unique = source.dropDuplicates(["comment_id", "text", "sentiment_label"])
    deduplicated_count = unique.count()
    normalized = F.trim(F.regexp_replace(F.col("text"), r"\s+", " "))
    usable = unique.withColumn("_normalized_text", normalized).where(
        F.col("text").isNotNull() & (F.length(F.col("_normalized_text")) > 0)
    )
    clean_count = usable.count()
    processed = usable.select(
        F.col("comment_id"),
        F.col("text").alias("original_text"),
        F.col("_normalized_text").alias("normalized_text"),
        F.col("sentiment_label"),
        F.lit("synthetic_ground_truth").alias("label_source"),
    )
    # Keep a stable, explicit contract for Parquet consumers.
    if [(f.name, f.dataType.simpleString()) for f in processed.schema.fields] != [
        (f.name, f.dataType.simpleString()) for f in OUTPUT_SCHEMA.fields
    ]:
        raise AssertionError("Unexpected transformed output schema")

    distribution = {
        row["sentiment_label"]: int(row["count"])
        for row in processed.groupBy("sentiment_label").count().collect()
    }
    return processed, {
        "source_records": source_count,
        "after_exact_deduplication": deduplicated_count,
        "processed_records": clean_count,
        "removed_exact_duplicates": source_count - deduplicated_count,
        "removed_null_or_empty_text": deduplicated_count - clean_count,
        "label_distribution": {label: distribution.get(label, 0) for label in ALLOWED_LABELS},
        "label_source": "synthetic_ground_truth_not_model_predictions",
    }


def run_pipeline(
    spark: SparkSession,
    input_path: str | Path,
    output_dir: str | Path,
) -> dict[str, Any]:
    output_dir = Path(output_dir).resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory must be empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    source = (
        spark.read.schema(INPUT_SCHEMA)
        .option("mode", "FAILFAST")
        .json(str(Path(input_path).resolve()))
    )
    transformed, summary = transform_comments(source)
    # Hadoop's Windows RawLocalFileSystem requires winutils.exe when using the
    # normal Spark file writers. Keep this standalone local pipeline Hadoop-free
    # by having each local[2] Python worker write one JSONL file per partition.
    # This is intentionally for a single local machine, not a remote cluster.
    comments_dir = output_dir / "comments"
    comments_dir.mkdir()
    destination = str(comments_dir)

    def write_partition(partition_index: int, rows: Any) -> Any:
        target = os.path.join(destination, f"part-{partition_index:05d}.jsonl")
        count = 0
        with open(target, "w", encoding="utf-8", newline="\n") as output_file:
            for row in rows:
                output_file.write(
                    json.dumps(row.asDict(recursive=True), ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                count += 1
        return iter((count,))

    written_count = sum(transformed.rdd.mapPartitionsWithIndex(write_partition).collect())
    if written_count != summary["processed_records"]:
        raise AssertionError(
            f"Wrote {written_count} records, expected {summary['processed_records']}"
        )
    (output_dir / "label_distribution.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "samples" / "synthetic_comments.jsonl",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "processed" / "synthetic_comments",
    )
    args = parser.parse_args()
    spark = create_local_spark("Vibly-Synthetic-Comments-Pipeline")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        summary = run_pipeline(spark, args.input, args.output)
        print(json.dumps(summary, indent=2, sort_keys=True))
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
