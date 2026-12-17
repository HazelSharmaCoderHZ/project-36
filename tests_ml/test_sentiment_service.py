from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ml.sentiment_service import (
    MAX_BATCH_ITEMS,
    MAX_TEXT_CHARACTERS,
    SentimentInputError,
    SentimentService,
    _label_from_compound,
)
from ml.vader_evaluation import evaluate_frozen_fixture, write_evaluation_reports
from big_data.synthetic_sentiment_workload import (
    SUPPORTED_RECORD_COUNTS,
    iter_synthetic_records,
    write_synthetic_workload,
)


class SentimentServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.service = SentimentService()

    def test_three_class_labels_and_threshold_boundaries(self) -> None:
        self.assertEqual(self.service.analyze("I absolutely love this, it's wonderful! 😍")["label"], "positive")
        self.assertEqual(self.service.analyze("I hate this; it is terrible.")["label"], "negative")
        self.assertEqual(self.service.analyze("The package contains two cables.")["label"], "neutral")
        self.assertEqual(_label_from_compound(0.05), "positive")
        self.assertEqual(_label_from_compound(-0.05), "negative")
        self.assertEqual(_label_from_compound(0.0), "neutral")

    def test_scores_provenance_and_signal_preservation(self) -> None:
        result = self.service.analyze("I do NOT love it!!! 😕")
        self.assertGreaterEqual(result["compound"], -1.0)
        self.assertLessEqual(result["compound"], 1.0)
        self.assertTrue(all(0.0 <= score <= 1.0 for score in result["scores"].values()))
        self.assertAlmostEqual(sum(result["scores"].values()), 1.0, places=5)
        self.assertEqual(result["engine"], "VADER")
        self.assertEqual(result["engine_version"], "3.3.2")
        self.assertEqual(result["engine_type"], "lexicon_and_rule_based_not_trained_classifier")
        self.assertEqual(result["attribution"].split(";")[0], "Hutto & Gilbert (2014), VADER")

    def test_invalid_text_and_batch_limits_are_safe(self) -> None:
        for value in (None, 42, "", " \t\n"):
            with self.subTest(value=repr(value)), self.assertRaises(SentimentInputError):
                self.service.analyze(value)  # type: ignore[arg-type]
        with self.assertRaises(SentimentInputError):
            self.service.analyze("x" * (MAX_TEXT_CHARACTERS + 1))
        with self.assertRaises(SentimentInputError):
            self.service.analyze_batch("not a batch")  # type: ignore[arg-type]
        with self.assertRaises(SentimentInputError):
            self.service.analyze_batch(["ok", "   "])
        with self.assertRaises(SentimentInputError):
            self.service.analyze_batch(["ok"] * (MAX_BATCH_ITEMS + 1))

    def test_batch_order_and_empty_batch(self) -> None:
        texts = ["Wonderful!", "The box is square.", "Awful!"]
        batched = self.service.analyze_batch(texts)
        singles = [self.service.analyze(text) for text in texts]
        self.assertEqual(batched, singles)
        self.assertEqual(self.service.analyze_batch([]), [])

    def test_module_import_does_not_import_vader_or_start_spark(self) -> None:
        code = (
            "import sys; import ml.sentiment_service; "
            "assert not any(name == 'pyspark' or name.startswith('pyspark.') for name in sys.modules); "
            "assert 'vaderSentiment' not in sys.modules"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, msg="Service import must not import VADER or Spark packages.")

    def test_lazy_analyzer_initialization_is_thread_safe(self) -> None:
        service = SentimentService()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(service.analyze, ["Excellent!"] * 32))
        self.assertTrue(all(result["label"] == "positive" for result in results))
        self.assertIsNotNone(service._analyzer)
        self.assertIsNotNone(service._analyzer_lock)

    def test_frozen_fixture_evaluation_and_binary_neutral_policy(self) -> None:
        root = Path(__file__).resolve().parents[1]
        report = evaluate_frozen_fixture(
            root / "data/samples/day12_vader_evaluation.jsonl",
            root / "docs/day12_vader_evaluation_manifest.json",
            root / "data/samples/day11_synthetic_reviews.jsonl",
        )
        self.assertTrue(report["fixture_sha256_verified"])
        self.assertEqual(report["observed_label_distribution"], {"negative": 12, "neutral": 12, "positive": 12})
        self.assertEqual(report["vader_three_class"]["records"], 36)
        self.assertEqual(len(report["vader_three_class"]["confusion_matrix"]), 3)
        self.assertEqual(report["binary_comparison"]["records"], 24)
        self.assertIn("abstention", report["binary_comparison"]["vader"]["neutral_prediction_policy"])
        self.assertEqual(report["binary_comparison"]["experimental_ml"]["records"], 24)
        self.assertTrue(report["binary_comparison"]["experimental_ml"]["training_split_only"])
        with tempfile.TemporaryDirectory(prefix="vibly-day12-eval-") as temp:
            write_evaluation_reports(report, temp)
            self.assertTrue((Path(temp) / "day12_vader_evaluation.json").is_file())
            self.assertTrue((Path(temp) / "day12_vader_evaluation.md").is_file())


class SyntheticWorkloadTests(unittest.TestCase):
    def test_supported_sizes_determinism_and_unique_synthetic_ids(self) -> None:
        first = list(iter_synthetic_records(1_000, seed=36))
        second = list(iter_synthetic_records(1_000, seed=36))
        self.assertEqual(first, second)
        self.assertEqual(len(first), 1_000)
        self.assertEqual(len({record["record_id"] for record in first}), 1_000)
        self.assertTrue(all(record["is_synthetic"] is True for record in first))
        self.assertEqual(SUPPORTED_RECORD_COUNTS, (1_000, 10_000, 100_000, 1_000_000))

    def test_incremental_jsonl_writer_and_summary(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vibly-day12-workload-") as temp:
            target = Path(temp) / "workload.jsonl"
            summary = write_synthetic_workload(target, 1_000, seed=9)
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(summary["records"], 1_000)
            self.assertTrue(summary["all_synthetic"])
            self.assertEqual(len(rows), 1_000)
            self.assertEqual(sum(summary["label_counts"].values()), 1_000)
            self.assertTrue(all("Sample item" in row["text"] for row in rows))

    def test_rejects_unsupported_record_count(self) -> None:
        with self.assertRaises(ValueError):
            next(iter_synthetic_records(999))


if __name__ == "__main__":
    unittest.main(verbosity=2)
