"""Deterministic Spark smoke and synthetic pipeline tests (run with unittest)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

try:
    from pyspark.sql.types import StringType, StructField, StructType

    from big_data.spark_runtime import create_local_spark
    from big_data.synthetic_comment_pipeline import (
        INPUT_SCHEMA,
        OUTPUT_SCHEMA,
        run_pipeline,
        transform_comments,
    )

    HAS_PYSPARK = True
except ImportError:
    HAS_PYSPARK = False


@unittest.skipUnless(HAS_PYSPARK, "Install requirements-ml.txt in .venv-ml to run Spark tests")
class SparkPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_root = tempfile.TemporaryDirectory(prefix="vibly-spark-tests-")
        cls.spark = create_local_spark(
            "Vibly-Day9-Tests", local_dir=Path(cls.temp_root.name) / "spark-local"
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.spark.stop()
        cls.temp_root.cleanup()

    def test_real_spark_smoke_filter_group_count(self) -> None:
        rows = [("a", "positive", True), ("b", "negative", False), ("c", "positive", True)]
        frame = self.spark.createDataFrame(rows, ["id", "label", "keep"])
        actual = {
            row["label"]: row["count"]
            for row in frame.where("keep = true").groupBy("label").count().collect()
        }
        self.assertEqual(actual, {"positive": 2})

    def test_synthetic_pipeline_counts_schema_and_jsonl_round_trip(self) -> None:
        input_path = Path(__file__).resolve().parents[1] / "data" / "samples" / "synthetic_comments.jsonl"
        output = Path(self.temp_root.name) / "processed"
        summary = run_pipeline(self.spark, input_path, output)

        self.assertEqual(summary["source_records"], 14)
        self.assertEqual(summary["after_exact_deduplication"], 13)
        self.assertEqual(summary["processed_records"], 10)
        self.assertEqual(summary["removed_exact_duplicates"], 1)
        self.assertEqual(summary["removed_null_or_empty_text"], 3)
        self.assertEqual(summary["label_distribution"], {"negative": 3, "neutral": 3, "positive": 4})
        self.assertEqual(summary["label_source"], "synthetic_ground_truth_not_model_predictions")

        part_files = sorted((output / "comments").glob("part-*.jsonl"))
        self.assertTrue(part_files)
        stored = None
        for part_file in part_files:
            partition = self.spark.read.schema(OUTPUT_SCHEMA).json(str(part_file))
            stored = partition if stored is None else stored.unionByName(partition)
        self.assertIsNotNone(stored)
        self.assertEqual(stored.count(), 10)
        self.assertEqual(
            [(field.name, field.dataType.simpleString()) for field in stored.schema.fields],
            [(field.name, field.dataType.simpleString()) for field in OUTPUT_SCHEMA.fields],
        )
        normalized = stored.where("comment_id = 'c014'").first()["normalized_text"]
        original = stored.where("comment_id = 'c014'").first()["original_text"]
        self.assertEqual(normalized, "The comments look tidy on mobile.")
        self.assertEqual(original, "   The comments look tidy\n on mobile.  ")

    def test_rejects_unexpected_schema_and_unknown_label(self) -> None:
        wrong_schema = StructType([StructField("text", StringType(), True)])
        with self.assertRaises(ValueError):
            transform_comments(self.spark.createDataFrame([("text",)], wrong_schema))

        invalid = self.spark.createDataFrame(
            [("x", "some text", "mixed")], schema=INPUT_SCHEMA
        )
        with self.assertRaisesRegex(ValueError, "unsupported sentiment_label"):
            transform_comments(invalid)


if __name__ == "__main__":
    unittest.main(verbosity=2)
