from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ml.sentiment_baseline import (
    assign_stratified_splits,
    clean_and_audit,
    read_jsonl,
    train_evaluate_and_save,
)


class SentimentBaselineTests(unittest.TestCase):
    def test_authored_fixture_split_is_reproducible_and_stratified(self) -> None:
        root = Path(__file__).resolve().parents[1]
        records = read_jsonl(root / "data/samples/day11_synthetic_reviews.jsonl")
        cleaned, audit = clean_and_audit(records)
        first = assign_stratified_splits(cleaned, seed=36)
        second = assign_stratified_splits(cleaned, seed=36)
        self.assertEqual(first, second)
        self.assertEqual(audit["input_records"], 36)
        self.assertEqual(audit["records_after_cleaning"], 36)
        self.assertEqual(next(row["text"] for row in cleaned if row["id"] == "imdb-pos-06"), "  A charming film that was worth watching twice.  ")
        self.assertEqual(next(row["text"] for row in cleaned if row["id"] == "imdb-pos-06"), "  A charming film that was worth watching twice.  ")
        counts = {split: sum(row["split"] == split for row in first) for split in ("train", "validation", "test")}
        self.assertEqual(counts, {"train": 24, "validation": 6, "test": 6})
        for split in ("train", "validation", "test"):
            for domain in ("amazon", "imdb", "yelp"):
                for label in ("negative", "positive"):
                    self.assertEqual(sum(row["split"] == split and row["source_domain"] == domain and row["label"] == label for row in first), 1 if split != "train" else 4)
        self.assertEqual(len({row["id"] for row in first}), len(first))

    def test_normalized_duplicates_and_conflicting_labels_are_removed_before_split(self) -> None:
        rows = [
            {"id": "a", "source_domain": "domain-a", "text": "Bright  screen 😊", "label": "positive"},
            {"id": "b", "source_domain": "domain-b", "text": " bright screen 😊 ", "label": "positive"},
            {"id": "c", "source_domain": "domain-a", "text": "Mixed case", "label": "positive"},
            {"id": "d", "source_domain": "domain-b", "text": "mixed CASE", "label": "negative"},
        ]
        cleaned, audit = clean_and_audit(rows)
        self.assertEqual([row["id"] for row in cleaned], ["a"])
        self.assertEqual(audit["normalized_duplicate_surplus_removed"], 1)
        self.assertEqual(audit["conflicting_label_groups_removed"], 1)
        self.assertEqual(audit["records_removed_for_conflicting_labels"], 2)

    def test_audit_counts_missing_empty_and_invalid_label_rows(self) -> None:
        rows = [
            {"id": "missing", "source_domain": "domain", "text": None, "label": "positive"},
            {"id": "empty", "source_domain": "domain", "text": "   ", "label": "negative"},
            {"id": "label", "source_domain": "domain", "text": "some text", "label": "neutral"},
            {"id": "valid", "source_domain": "domain", "text": "Good item", "label": "positive"},
        ]
        cleaned, audit = clean_and_audit(rows)
        self.assertEqual([row["id"] for row in cleaned], ["valid"])
        self.assertEqual(audit["missing_text_records"], 1)
        self.assertEqual(audit["empty_text_records"], 1)
        self.assertEqual(audit["invalid_label_records"], 1)

    def test_baseline_selects_on_validation_and_writes_local_provenance(self) -> None:
        rows = []
        for domain in ("amazon", "imdb", "yelp"):
            for label, tokens in (("positive", "pleasant excellent delightful"), ("negative", "poor awful disappointing")):
                for index in range(3):
                    split = ("train", "validation", "test")[index]
                    rows.append({"id": f"{domain}-{label}-{index}", "source_domain": domain, "text": f"{tokens} sample {domain} {index}", "label": label, "split": split})
        social = [{"id": "social-1", "source_domain": "synthetic-social", "text": "excellent and delightful", "label": "positive"},
                  {"id": "social-2", "source_domain": "synthetic-social", "text": "awful and disappointing", "label": "negative"}]
        with tempfile.TemporaryDirectory(prefix="vibly-day11-artifacts-") as temporary:
            report = train_evaluate_and_save(
                rows,
                social,
                output_dir=Path(temporary) / "artifacts",
                seed=36,
                provenance={"dataset": "authored-test-fixture", "labels_are_synthetic": True},
            )
            self.assertEqual(report["split_counts"], {"train": 6, "validation": 6, "test": 6})
            self.assertEqual(report["selection"]["metric"], "validation macro-F1")
            self.assertEqual(report["selection"]["fit_scope"], "vectorizer and logistic regression fit on training split only; not refit on validation")
            self.assertTrue(report["test"]["evaluated_once_after_validation_selection"])
            self.assertEqual(report["test"]["tfidf_logistic_regression_metrics"]["records"], 6)
            self.assertEqual(report["synthetic_social_domain_transfer"]["records"], 2)
            self.assertIn("not estimate", report["evaluation_scope"])
            self.assertEqual(set(report["artifacts"]["files"]), {"logistic_regression.joblib", "tfidf_vectorizer.joblib"})
            metadata_path = Path(temporary) / "artifacts" / "artifact_metadata.json"
            self.assertTrue(metadata_path.is_file())
            self.assertIn("scikit_learn", report["runtime_versions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
