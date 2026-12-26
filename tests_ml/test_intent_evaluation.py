import unittest

from ml.intent_evaluation import CATEGORIES, evaluate


class IntentEvaluationTests(unittest.TestCase):
    def test_frozen_balanced_synthetic_fixture_and_metric_integrity(self):
        report = evaluate()
        self.assertEqual(report["records"], 60)
        self.assertTrue(report["labels_frozen_before_evaluation"])
        self.assertEqual(set(report["primary_label_distribution"].values()), {12})
        self.assertEqual(report["primary_metrics"]["confusion_matrix_labels"], CATEGORIES)
        self.assertEqual(sum(map(sum, report["primary_metrics"]["confusion_matrix"])), 60)
        self.assertGreaterEqual(report["primary_metrics"]["accuracy"], 0)
        self.assertLessEqual(report["primary_metrics"]["accuracy"], 1)
        self.assertGreaterEqual(report["multilabel_metrics"]["micro_f1"], 0)
        self.assertLessEqual(report["multilabel_metrics"]["micro_f1"], 1)
        self.assertIn("synthetic", report["important_limit"].casefold())


if __name__ == "__main__":
    unittest.main()
