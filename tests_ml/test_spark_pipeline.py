"""Deterministic Spark smoke and synthetic pipeline tests (run with unittest)."""

from __future__ import annotations

import tempfile
import unittest
import json
import os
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
    from big_data.dataset_ingestion import run_ingestion
    from big_data.dataset_ingestion import validate_jsonl_without_echoing_records
    from big_data.dataset_ingestion import transform_dataset

    HAS_PYSPARK = True
except ImportError:
    HAS_PYSPARK = False


@unittest.skipUnless(HAS_PYSPARK, "Install requirements-ml.txt in .venv-ml to run Spark tests")
class SparkPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_root = tempfile.TemporaryDirectory(prefix="vibly-spark-tests-")
        project_root = Path(__file__).resolve().parents[1]
        cls.spark_local_dir = (
            project_root / "data" / "processed" / ".spark-tmp" / f"tests-{os.getpid()}"
        )
        cls.spark_local_dir.mkdir(parents=True, exist_ok=True)
        cls.spark = create_local_spark(
            "Vibly-Spark-Tests", local_dir=cls.spark_local_dir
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

    def test_dataset_ingestion_preserves_splits_and_reports_quality_without_dropping(self) -> None:
        temp_root = Path(self.temp_root.name)
        project_root = Path(__file__).resolve().parents[1]
        input_path = project_root / "data" / "samples" / "synthetic_sentiment_ingestion.jsonl"
        output = temp_root / "ingestion-output"
        manifest = json.loads(
            (project_root / "docs" / "synthetic_ingestion_manifest.json").read_text(encoding="utf-8")
        )

        report = run_ingestion(self.spark, input_path, output, manifest)
        observed = report["observed"]
        self.assertEqual(observed["total_records"], 9)
        self.assertEqual(observed["records_by_split"], {"train": 4, "validation": 2, "test": 2, "unrecognized": 1})
        self.assertTrue(observed["expected_counts_match"])
        self.assertEqual(observed["quality"]["missing_text_records"], 1)
        self.assertEqual(observed["quality"]["empty_text_records"], 1)
        self.assertEqual(observed["quality"]["invalid_label_records"], 1)
        self.assertEqual(observed["quality"]["invalid_split_records"], 1)
        self.assertEqual(observed["duplicates"]["exact_duplicate_record_surplus"], 1)
        self.assertEqual(observed["cross_split_overlap"]["normalized_text_groups_in_multiple_splits"], 2)
        self.assertEqual(observed["cross_split_overlap"]["records_in_overlapping_groups"], 5)
        self.assertEqual(observed["sentiment_labels_by_split"]["train"], {
            "negative": 2, "positive": 1, "neutral": 1
        })
        self.assertGreater(report["processing_duration_seconds"], 0)
        self.assertEqual(report["output"]["records_written_by_split"], {
            "train": 4, "validation": 2, "test": 2, "invalid_split": 1
        })
        self.assertTrue(report["source"]["local_input"]["sha256"])
        self.assertIn("not model predictions", report["source"]["label_semantics"])
        self.assertFalse(report["output"]["source_artifact_checksums_verified_by_this_pipeline"])
        self.assertTrue((output / "quality_report.json").is_file())
        self.assertTrue((output / "quality_report.md").is_file())
        markdown_report = (output / "quality_report.md").read_text(encoding="utf-8")
        self.assertIn("Synthetic demonstration labels", markdown_report)
        self.assertIn("not model predictions", markdown_report)

        stored_rows = []
        for split_dir in ("train", "validation", "test", "invalid_split"):
            for part in (output / split_dir).glob("part-*.jsonl"):
                stored_rows.extend(json.loads(line) for line in part.read_text(encoding="utf-8").splitlines())
        self.assertEqual(len(stored_rows), 9)
        expected_output_fields = {
            "record_id", "source_ordinal", "split", "original_text", "normalized_text",
            "source_label", "sentiment_label", "source_name", "source_revision", "source_domain",
        }
        self.assertTrue(all(set(row) == expected_output_fields for row in stored_rows))
        by_id = {row["record_id"]: row for row in stored_rows}
        self.assertEqual(by_id["train-0000000000"]["sentiment_label"], "negative")
        self.assertEqual(by_id["train-0000000002"]["normalized_text"], "Great!!! ✨")
        self.assertEqual(by_id["train-0000000002"]["original_text"], "  Great!!! ✨  ")
        self.assertEqual(by_id["test-0000000000"]["normalized_text"], "I do NOT like it 🙃!!!")
        self.assertIsNone(by_id["test-0000000001"]["sentiment_label"])
        self.assertEqual(by_id["validation-0000000000"]["normalized_text"], "No, I can't 😕 wait!")
        self.assertIsNone(by_id["train-0000000000"]["source_domain"])
        self.assertNotIn("can't 😕", markdown_report)

    def test_dataset_ingestion_rejects_schema_mismatch(self) -> None:
        wrong = self.spark.createDataFrame([("train", "hello", "0")], ["split", "text", "source_label"])
        with self.assertRaisesRegex(ValueError, "Input schema must contain"):
            transform_dataset(wrong, source_name="fixture", source_revision="v1")

    def test_dataset_ingestion_accepts_binary_labels_and_source_domains(self) -> None:
        from big_data.dataset_ingestion import INPUT_SCHEMA

        source = self.spark.createDataFrame(
            [(0, "train", "  Works very well 😊  ", "1", "amazon"),
             (1, "validation", "Did not work", "0", "yelp")],
            schema=INPUT_SCHEMA,
        )
        result = transform_dataset(
            source,
            source_name="authored-binary-fixture",
            source_revision="fixture-v1",
            label_map={"0": "negative", "1": "positive"},
        )
        actual = {
            (row["source_domain"], row["sentiment_label"])
            for row in result.select("source_domain", "sentiment_label").collect()
        }
        self.assertEqual(actual, {("amazon", "positive"), ("yelp", "negative")})
        preserved = result.where("source_domain = 'amazon'").first()
        self.assertEqual(preserved["original_text"], "  Works very well 😊  ")
        self.assertEqual(preserved["normalized_text"], "Works very well 😊")

    def test_malformed_json_error_does_not_echo_source_text(self) -> None:
        raw_marker = "synthetic-sensitive-marker-not-for-logs"
        path = Path(self.temp_root.name) / "malformed.jsonl"
        path.write_text(raw_marker + " {not-json}\n", encoding="utf-8")
        with self.assertRaises(ValueError) as error:
            validate_jsonl_without_echoing_records(path)
        self.assertNotIn(raw_marker, str(error.exception))
        self.assertIn("source text omitted from logs", str(error.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
