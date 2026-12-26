"""Evaluate the frozen synthetic CommentPilot intent fixture without training."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.preprocessing import MultiLabelBinarizer

from ml.intent_service import ENGINE_NAME, ENGINE_VERSION, INTENT_ORDER, IntentService

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "samples" / "day15_comment_intents.jsonl"
MANIFEST = ROOT / "docs" / "day15_intent_evaluation_manifest.json"
CATEGORIES = list(INTENT_ORDER)


def evaluate(fixture_path: Path = FIXTURE, manifest_path: Path = MANIFEST) -> dict:
    raw = fixture_path.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if checksum != manifest.get("sha256"):
        raise ValueError("Intent evaluation fixture checksum does not match its frozen manifest.")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(rows) != manifest.get("record_count") or not rows:
        raise ValueError("Intent evaluation fixture record count does not match its manifest.")
    if any(not set(row["expected_categories"]).issubset(CATEGORIES) for row in rows):
        raise ValueError("Intent evaluation fixture contains an unknown category.")
    if any(row["expected_primary"] not in row["expected_categories"] for row in rows):
        raise ValueError("Every primary label must appear in its expected category set.")

    service = IntentService()
    start = time.perf_counter()
    predictions = service.analyze_batch([row["text"] for row in rows])
    duration_seconds = time.perf_counter() - start
    true_primary = [row["expected_primary"] for row in rows]
    predicted_primary = [item["primary_intent"] for item in predictions]
    matrix = confusion_matrix(true_primary, predicted_primary, labels=CATEGORIES)
    precision, recall, f1, support = precision_recall_fscore_support(
        true_primary, predicted_primary, labels=CATEGORIES, zero_division=0
    )
    class_metrics = {
        category: {
            "precision": round(float(precision[index]), 4),
            "recall": round(float(recall[index]), 4),
            "f1": round(float(f1[index]), 4),
            "support": int(support[index]),
        }
        for index, category in enumerate(CATEGORIES)
    }

    multilabel = MultiLabelBinarizer(classes=CATEGORIES)
    true_sets = [row["expected_categories"] for row in rows]
    predicted_sets = [item["detected_intents"] for item in predictions]
    y_true_multi = multilabel.fit_transform(true_sets)
    y_pred_multi = multilabel.transform(predicted_sets)
    multi_p, multi_r, multi_f, _ = precision_recall_fscore_support(
        y_true_multi, y_pred_multi, average="micro", zero_division=0
    )

    errors = []
    error_categories: Counter[str] = Counter()
    for row, prediction in zip(rows, predictions, strict=True):
        if prediction["primary_intent"] == row["expected_primary"]:
            continue
        if row["expected_primary"] in prediction["detected_intents"]:
            category = "primary_precedence_disagreement"
        elif prediction["primary_intent"] == "General":
            category = "expected_cue_not_detected_fell_back_to_general"
        else:
            category = "expected_category_not_detected"
        error_categories[category] += 1
        errors.append({
            "id": row["id"],
            "expected": row["expected_primary"],
            "predicted": prediction["primary_intent"],
            "error_category": category,
            "detected_categories": prediction["detected_intents"],
        })

    return {
        "dataset_id": manifest["dataset_id"],
        "source": manifest["source"],
        "labels_frozen_before_evaluation": manifest["labels_frozen_before_evaluation"],
        "fixture_sha256": checksum,
        "records": len(rows),
        "primary_label_distribution": dict(Counter(true_primary)),
        "engine": ENGINE_NAME,
        "engine_version": ENGINE_VERSION,
        "engine_type": "deterministic_rule_based_baseline_not_trained_classifier",
        "primary_metrics": {
            "accuracy": round(float(accuracy_score(true_primary, predicted_primary)), 4),
            "macro_f1": round(float(precision_recall_fscore_support(true_primary, predicted_primary, average="macro", zero_division=0)[2]), 4),
            "per_class": class_metrics,
            "confusion_matrix_labels": CATEGORIES,
            "confusion_matrix": matrix.tolist(),
        },
        "multilabel_metrics": {
            "micro_precision": round(float(multi_p), 4),
            "micro_recall": round(float(multi_r), 4),
            "micro_f1": round(float(multi_f), 4),
            "exact_set_accuracy": round(float(accuracy_score(y_true_multi, y_pred_multi)), 4),
            "labels": CATEGORIES,
            "expected_label_counts": {category: int(value) for category, value in zip(CATEGORIES, y_true_multi.sum(axis=0), strict=True)},
            "predicted_label_counts": {category: int(value) for category, value in zip(CATEGORIES, y_pred_multi.sum(axis=0), strict=True)},
        },
        "misclassification_category_counts": dict(error_categories),
        "misclassifications": errors,
        "evaluation_duration_seconds": round(duration_seconds, 6),
        "limitations": manifest["limitations"],
        "important_limit": "Synthetic fixture metrics are a reproducibility check, not a real-world accuracy estimate.",
    }


def markdown_report(report: dict) -> str:
    primary = report["primary_metrics"]
    lines = [
        "# Day 15 synthetic CommentPilot intent evaluation",
        "",
        f"- Fixture: `{report['dataset_id']}` ({report['records']} authored synthetic comments)",
        f"- SHA-256: `{report['fixture_sha256']}` (labels frozen before evaluation)",
        f"- Engine: {report['engine']} {report['engine_version']} ({report['engine_type']})",
        f"- Evaluation runtime: {report['evaluation_duration_seconds']} seconds; no model training",
        f"- **Primary accuracy:** {primary['accuracy']:.4f}",
        f"- **Primary macro-F1:** {primary['macro_f1']:.4f}",
        "",
        "## Primary-category metrics",
        "",
        "| Category | Precision | Recall | F1 | Support |",
        "|---|---:|---:|---:|---:|",
    ]
    for category, values in primary["per_class"].items():
        lines.append(f"| {category} | {values['precision']:.4f} | {values['recall']:.4f} | {values['f1']:.4f} | {values['support']} |")
    lines += [
        "",
        f"Confusion matrix labels/order: `{', '.join(primary['confusion_matrix_labels'])}`.",
        "",
        "```text",
        json.dumps(primary["confusion_matrix"]),
        "```",
        "",
        "## Overlapping-category metrics",
        "",
        f"Micro precision/recall/F1: {report['multilabel_metrics']['micro_precision']:.4f} / {report['multilabel_metrics']['micro_recall']:.4f} / {report['multilabel_metrics']['micro_f1']:.4f}",
        f"Exact category-set accuracy: {report['multilabel_metrics']['exact_set_accuracy']:.4f}",
        f"Expected label counts: `{json.dumps(report['multilabel_metrics']['expected_label_counts'], sort_keys=True)}`",
        f"Detected label counts: `{json.dumps(report['multilabel_metrics']['predicted_label_counts'], sort_keys=True)}`",
        "",
        "## Misclassification categories",
        "",
    ]
    if report["misclassification_category_counts"]:
        for category, count in report["misclassification_category_counts"].items():
            lines.append(f"- `{category}`: {count}")
    else:
        lines.append("- No primary-category errors.")
    lines += [
        "",
        "Error details contain fixture IDs and labels only; comment text is omitted.",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {limitation}" for limitation in report["limitations"])
    lines += ["- The rule baseline is not a trained classifier and does not infer author psychology.", "- The results do not establish real-world social-media intent accuracy.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "reports" / "day15_intent_evaluation")
    args = parser.parse_args()
    report = evaluate()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "intent_evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (args.output_dir / "intent_evaluation.md").write_text(markdown_report(report), encoding="utf-8")
    print(json.dumps({
        "records": report["records"],
        "accuracy": report["primary_metrics"]["accuracy"],
        "macro_f1": report["primary_metrics"]["macro_f1"],
        "multilabel_micro_f1": report["multilabel_metrics"]["micro_f1"],
        "exact_set_accuracy": report["multilabel_metrics"]["exact_set_accuracy"],
        "misclassification_category_counts": report["misclassification_category_counts"],
        "output_dir": str(args.output_dir),
    }, indent=2))


if __name__ == "__main__":
    main()
