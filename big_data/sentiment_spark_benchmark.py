"""Spark local-scale cleaning, aggregation, and batched VADER benchmark."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from pyspark import StorageLevel
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, DoubleType, StringType, StructField, StructType

from big_data.spark_runtime import configure_spark_runtime, create_local_spark
from big_data.synthetic_sentiment_workload import SUPPORTED_RECORD_COUNTS, write_synthetic_workload

WORKLOAD_SCHEMA = StructType(
    [
        StructField("record_id", StringType(), nullable=False),
        StructField("text", StringType(), nullable=True),
        StructField("label", StringType(), nullable=False),
        StructField("is_synthetic", BooleanType(), nullable=False),
    ]
)
SCORED_SCHEMA = StructType(
    [
        StructField("record_id", StringType(), nullable=False),
        StructField("label", StringType(), nullable=False),
        StructField("predicted_label", StringType(), nullable=False),
        StructField("compound", DoubleType(), nullable=False),
    ]
)


def _score_batches(rows: Iterable[Any], batch_size: int) -> Iterable[tuple[str, str, str, float]]:
    """Per-worker VADER instance and bounded batches; source text is never emitted."""
    from ml.sentiment_service import SentimentService

    analyzer = SentimentService()
    batch: list[Any] = []
    for row in rows:
        batch.append(row)
        if len(batch) >= batch_size:
            yield from _score_one_batch(analyzer, batch)
            batch.clear()
    if batch:
        yield from _score_one_batch(analyzer, batch)


def _score_one_batch(analyzer: Any, rows: list[Any]) -> Iterable[tuple[str, str, str, float]]:
    results = analyzer.analyze_batch([row.normalized_text for row in rows])
    for row, result in zip(rows, results):
        yield (row.record_id, row.label, result["label"], result["compound"])


def benchmark_file(
    spark: SparkSession,
    input_path: str | Path,
    *,
    expected_records: int,
    requested_partitions: int = 2,
    batch_size: int = 128,
) -> dict[str, Any]:
    if requested_partitions < 1 or batch_size < 1:
        raise ValueError("Partition and batch sizes must be positive integers.")
    started = time.perf_counter()
    source = spark.read.schema(WORKLOAD_SCHEMA).option("mode", "FAILFAST").json(str(input_path))
    cleaned = (
        source
        .withColumn("normalized_text", F.trim(F.regexp_replace(F.col("text"), r"(?U)\s+", " ")))
        .where(F.col("is_synthetic") == F.lit(True))
        .where(F.col("normalized_text").isNotNull() & (F.length("normalized_text") > 0))
    )
    partitioned = cleaned.repartition(requested_partitions)
    actual_partitions = partitioned.rdd.getNumPartitions()
    scored_rdd = partitioned.rdd.mapPartitions(lambda rows: _score_batches(rows, batch_size))
    scored = spark.createDataFrame(scored_rdd, schema=SCORED_SCHEMA).persist(StorageLevel.MEMORY_AND_DISK)
    try:
        groups = scored.groupBy("predicted_label").agg(
            F.count(F.lit(1)).alias("records"),
            F.avg("compound").alias("mean_compound"),
            F.sum(F.when(F.col("label") == F.col("predicted_label"), 1).otherwise(0)).alias("synthetic_label_matches"),
        ).collect()
        output_count = sum(int(row["records"]) for row in groups)
        unique_ids = scored.agg(F.countDistinct("record_id").alias("unique_ids")).first()["unique_ids"]
    finally:
        scored.unpersist()
    if output_count != expected_records or unique_ids != output_count:
        raise AssertionError("Synthetic benchmark output count/identifier uniqueness did not match expected records.")
    duration = time.perf_counter() - started
    predicted_counts = {row["predicted_label"]: int(row["records"]) for row in groups}
    mean_compound = {row["predicted_label"]: round(float(row["mean_compound"]), 6) for row in groups}
    matched = sum(int(row["synthetic_label_matches"] or 0) for row in groups)
    return {
        "record_count": output_count,
        "input_path": str(input_path),
        "all_records_synthetic": True,
        "cleaning": "collapse whitespace and trim only; preserve case, negation, punctuation, and emoji before VADER analysis",
        "output_counts_by_vader_label": predicted_counts,
        "mean_compound_by_vader_label": mean_compound,
        "synthetic_label_match_rate": round(matched / output_count, 6),
        "processing_duration_seconds": round(duration, 6),
        "throughput_records_per_second": round(output_count / duration, 3) if duration else None,
        "partition_configuration": {
            "master": str(spark.sparkContext.master),
            "requested_data_partitions": requested_partitions,
            "actual_data_partitions": actual_partitions,
            "shuffle_partitions": spark.conf.get("spark.sql.shuffle.partitions"),
            "batch_size_per_worker": batch_size,
        },
        "output_record_count_verified": True,
        "unique_record_id_count_verified": True,
        "limitations": [
            "Synthetic-only workload; throughput is a local engineering measurement, not a production capacity claim.",
            "Only this record count and machine/runtime configuration were executed.",
            "Mean compound scores and label-match rates are descriptive for synthetic records, not accuracy estimates.",
        ],
    }


def run_default_benchmarks(
    *,
    data_dir: str | Path,
    report_path: str | Path,
    counts: tuple[int, ...] = (1_000, 10_000),
    seed: int = 36,
    partitions: int = 2,
    batch_size: int = 128,
) -> dict[str, Any]:
    if any(count not in SUPPORTED_RECORD_COUNTS for count in counts):
        raise ValueError(f"counts must be chosen from {SUPPORTED_RECORD_COUNTS}.")
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    runtime = configure_spark_runtime()
    spark = create_local_spark("Vibly-Day12-Synthetic-VADER-Benchmark")
    spark.sparkContext.setLogLevel("ERROR")
    results = []
    try:
        for count in counts:
            input_path = data_dir / f"synthetic_sentiment_{count}.jsonl"
            generation = write_synthetic_workload(input_path, count, seed=seed)
            result = benchmark_file(
                spark,
                input_path,
                expected_records=count,
                requested_partitions=partitions,
                batch_size=batch_size,
            )
            result["generation"] = {key: value for key, value in generation.items() if key != "path"}
            results.append(result)
    finally:
        spark.stop()
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "vibly-incremental-synthetic-sentiment-workload",
        "seed": seed,
        "runtime": {
            "python": runtime.python_version,
            "pyspark": runtime.pyspark_version,
            "java": runtime.java_version,
        },
        "benchmarks": results,
        "not_executed": [count for count in SUPPORTED_RECORD_COUNTS if count not in counts],
    }
    report_path = Path(report_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "executed_counts": [entry["record_count"] for entry in results],
        "benchmarks": [
            {"records": entry["record_count"], "seconds": entry["processing_duration_seconds"], "records_per_second": entry["throughput_records_per_second"], "output_counts": entry["output_counts_by_vader_label"]}
            for entry in results
        ],
        "report": str(report_path),
        "not_executed": report["not_executed"],
    }))
    return report


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    run_default_benchmarks(
        data_dir=root / "data/raw/day12",
        report_path=root / "data/reports/day12_spark_benchmark.json",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
