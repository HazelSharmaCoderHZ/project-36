"""Independent, frozen-label VADER evaluation and Day 11 binary comparison."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from ml.sentiment_baseline import (
    assign_stratified_splits,
    clean_and_audit,
    fit_validation_selected_model,
    read_jsonl,
)
from ml.sentiment_service import SentimentService

THREE_LABELS = ["negative", "neutral", "positive"]
BINARY_LABELS = ["negative", "positive"]


def _read_vader_fixture(path: str | Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    expected_keys = {"id", "text", "label", "category"}
    with Path(path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Invalid evaluation JSONL at line {line_number}.") from None
            if not isinstance(row, dict) or set(row) != expected_keys:
                raise ValueError(f"Unexpected evaluation schema at line {line_number}.")
            if any(not isinstance(row[key], str) or not row[key] for key in expected_keys):
                raise ValueError(f"Invalid evaluation field at line {line_number}.")
            records.append(row)
    return records


def _binary_metrics_with_abstain(
    truth: list[str], predicted: list[str], *, abstain_label: str = "abstain",
) -> dict[str, Any]:
    """Score neutral as an abstention: wrong for accuracy and a miss for recall."""
    matrix = [[0, 0, 0], [0, 0, 0]]  # rows: negative/positive; cols: negative/positive/abstain
    for actual, guess in zip(truth, predicted):
        row = BINARY_LABELS.index(actual)
        column = 2 if guess == abstain_label else BINARY_LABELS.index(guess)
        matrix[row][column] += 1
    per_class = {}
    for label in BINARY_LABELS:
        tp = matrix[BINARY_LABELS.index(label)][BINARY_LABELS.index(label)]
        fp = sum(matrix[row][BINARY_LABELS.index(label)] for row in range(2) if row != BINARY_LABELS.index(label))
        fn = sum(matrix[BINARY_LABELS.index(label)]) - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": round(precision, 6), "recall": round(recall, 6), "f1": round(f1, 6)}
    macro = {
        name: round(sum(per_class[label][name] for label in BINARY_LABELS) / len(BINARY_LABELS), 6)
        for name in ("precision", "recall", "f1")
    }
    return {
        "accuracy": round(accuracy_score(truth, predicted), 6),
        "macro_precision": macro["precision"],
        "macro_recall": macro["recall"],
        "macro_f1": macro["f1"],
        "per_class": per_class,
        "confusion_matrix": matrix,
        "confusion_matrix_rows": BINARY_LABELS,
        "confusion_matrix_columns": BINARY_LABELS + [abstain_label],
        "neutral_prediction_policy": "VADER neutral is an abstention. It counts as an incorrect prediction for accuracy and as a false negative for recall of the true binary class; it is shown in a separate confusion-matrix column.",
        "abstentions": sum(label == abstain_label for label in predicted),
        "records": len(truth),
    }


def evaluate_frozen_fixture(
    fixture_path: str | Path,
    manifest_path: str | Path,
    day11_fixture_path: str | Path,
    *,
    seed: int = 36,
) -> dict[str, Any]:
    fixture_path, manifest_path = Path(fixture_path), Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    fixture_hash = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    if fixture_hash != manifest.get("input_sha256"):
        raise ValueError("Frozen evaluation fixture checksum does not match its manifest.")
    records = _read_vader_fixture(fixture_path)
    if len(records) != manifest.get("records"):
        raise ValueError("Frozen evaluation fixture row count does not match its manifest.")
    actual_distribution = Counter(row["label"] for row in records)
    if dict(sorted(actual_distribution.items())) != dict(sorted(manifest.get("labels", {}).items())):
        raise ValueError("Frozen evaluation fixture label distribution does not match its manifest.")
    if not manifest.get("label_policy") or manifest.get("uses_external_corpus") is not False:
        raise ValueError("Evaluation fixture manifest must declare frozen labels and synthetic provenance.")
    if any(not row["text"].strip() for row in records):
        raise ValueError("Evaluation fixture contains empty text.")
    truth = [row["label"] for row in records]
    if any(label not in THREE_LABELS for label in truth):
        raise ValueError("Evaluation fixture contains a label outside the declared three-class scheme.")

    service = SentimentService()
    results = service.analyze_batch([row["text"] for row in records])
    predicted = [result["label"] for result in results]
    three_class = {
        "accuracy": round(float(accuracy_score(truth, predicted)), 6),
        "macro_f1": round(float(f1_score(truth, predicted, labels=THREE_LABELS, average="macro", zero_division=0)), 6),
        "per_class": classification_report(
            truth, predicted, labels=THREE_LABELS, output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(truth, predicted, labels=THREE_LABELS).tolist(),
        "confusion_matrix_labels": THREE_LABELS,
        "records": len(records),
    }
    failures = [
        {"id": row["id"], "category": row["category"], "expected": row["label"], "actual": result["label"]}
        for row, result in zip(records, results)
        if row["label"] != result["label"]
    ]
    failure_categories = dict(sorted(Counter(item["category"] for item in failures).items()))

    binary_rows = [row for row in records if row["label"] in BINARY_LABELS]
    binary_truth = [row["label"] for row in binary_rows]
    vader_binary_predictions = [
        service.analyze(row["text"])["label"] for row in binary_rows
    ]
    vader_binary_scored = ["abstain" if label == "neutral" else label for label in vader_binary_predictions]

    day11_rows = read_jsonl(day11_fixture_path)
    clean_rows, _ = clean_and_audit(day11_rows)
    training_splits = assign_stratified_splits(clean_rows, seed=seed)
    vectorizer, classifier, selection = fit_validation_selected_model(training_splits, seed=seed)
    ml_binary_predictions = classifier.predict(
        vectorizer.transform([row["text"] for row in binary_rows])
    ).tolist()

    return {
        "dataset": manifest["dataset"],
        "revision": manifest["revision"],
        "label_freeze": manifest["label_policy"],
        "fixture_sha256_verified": fixture_hash,
        "provenance": service.engine_info,
        "evaluation_scope": "Small authored evaluation set with labels frozen before VADER; not representative social-media accuracy.",
        "expected_label_distribution": manifest["labels"],
        "observed_label_distribution": dict(sorted(Counter(truth).items())),
        "vader_three_class": three_class,
        "vader_failure_categories": failure_categories,
        "vader_misclassified_examples_by_id": failures,
        "binary_comparison": {
            "scope": "Same frozen fixture rows labelled positive or negative; neutral ground-truth rows excluded.",
            "records": len(binary_rows),
            "labels": BINARY_LABELS,
            "vader": _binary_metrics_with_abstain(binary_truth, vader_binary_scored),
            "experimental_ml": {
                **_binary_metrics_with_abstain(binary_truth, ml_binary_predictions),
                "model": "Day 11 synthetic-review TF-IDF + Logistic Regression pipeline, retrained locally from authored training split only",
                "training_split_only": True,
                "validation_selection": selection,
            },
        },
        "limitations": manifest["limitations"],
    }


def write_evaluation_reports(report: dict[str, Any], output_dir: str | Path) -> None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "day12_vader_evaluation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    vader = report["vader_three_class"]
    comparison = report["binary_comparison"]
    md = [
        "# Day 12 VADER evaluation", "",
        "> Authored synthetic fixture only. This is not representative social-media accuracy. VADER scores are not probabilities or model confidence.", "",
        f"- Engine: {report['provenance']['engine']} {report['provenance']['engine_version']} ({report['provenance']['engine_type']})",
        f"- Frozen fixture: {report['dataset']} / {report['revision']}; SHA-256 verified.",
        f"- Expected/observed labels: `{json.dumps(report['expected_label_distribution'], sort_keys=True)}` / `{json.dumps(report['observed_label_distribution'], sort_keys=True)}`",
        f"- VADER 3-class accuracy: {vader['accuracy']}; macro-F1: {vader['macro_f1']}",
        f"- VADER confusion matrix, order negative/neutral/positive: `{vader['confusion_matrix']}`",
        f"- VADER error categories: `{json.dumps(report['vader_failure_categories'], sort_keys=True)}`",
        f"- Binary same-row subset size: {comparison['records']}; neutral policy: abstention, counted wrong for accuracy and as a true-class miss for recall.",
        f"- VADER binary subset metrics: `{json.dumps(comparison['vader'], sort_keys=True)}`",
        f"- Experimental ML binary subset metrics: `{json.dumps(comparison['experimental_ml'], sort_keys=True)}`",
        "", "## Limitations", "",
    ]
    md.extend(f"- {item}" for item in report["limitations"])
    (output_dir / "day12_vader_evaluation.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    report = evaluate_frozen_fixture(
        root / "data/samples/day12_vader_evaluation.jsonl",
        root / "docs/day12_vader_evaluation_manifest.json",
        root / "data/samples/day11_synthetic_reviews.jsonl",
    )
    output = root / "data/reports/day12"
    write_evaluation_reports(report, output)
    print(json.dumps({"dataset": report["dataset"], "records": report["vader_three_class"]["records"], "accuracy": report["vader_three_class"]["accuracy"], "macro_f1": report["vader_three_class"]["macro_f1"], "report": str(output / "day12_vader_evaluation.json")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
