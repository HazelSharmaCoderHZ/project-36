"""Day 11 CPU sentiment baseline for explicitly licensed local records or fixtures.

This module performs no downloads and never loads serialized model artifacts.
It is safe to exercise with the authored synthetic fixtures while dataset rights
are unresolved. Its synthetic scores are engineering checks, not empirical claims.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import sklearn

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

LABELS = ("negative", "positive")
STRATA = ("source_domain", "label")
VALID_KEYS = {"id", "source_domain", "text", "label"}
CONFIGS = (
    {"ngram_range": (1, 1), "min_df": 1, "C": 0.5},
    {"ngram_range": (1, 1), "min_df": 1, "C": 1.0},
    {"ngram_range": (1, 2), "min_df": 1, "C": 0.5},
    {"ngram_range": (1, 2), "min_df": 1, "C": 1.0},
    {"ngram_range": (1, 2), "min_df": 2, "C": 1.0},
)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records = []
    with Path(path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSONL at line {line_number}; text omitted from error.") from None
            if not isinstance(row, dict) or set(row) != VALID_KEYS:
                raise ValueError(f"Unexpected schema at line {line_number}; text omitted from error.")
            if (
                not isinstance(row["id"], str)
                or not row["id"]
                or not isinstance(row["source_domain"], str)
                or not row["source_domain"]
                or (row["text"] is not None and not isinstance(row["text"], str))
                or (row["label"] is not None and not isinstance(row["label"], str))
            ):
                raise ValueError(f"Invalid field value at line {line_number}; text omitted from error.")
            records.append(row)
    return records


def _dedup_key(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    return " ".join(normalized.split()).casefold()


def clean_and_audit(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Collapse same-label normalized duplicates and remove conflicting groups."""
    by_text: dict[str, list[dict[str, Any]]] = defaultdict(list)
    missing = empty = invalid_label = 0
    for row in records:
        if row.get("label") not in LABELS:
            invalid_label += 1
            continue
        text = row.get("text")
        if text is None:
            missing += 1
            continue
        if not isinstance(text, str) or not text.strip():
            empty += 1
            continue
        by_text[_dedup_key(text)].append(row)

    kept: list[dict[str, Any]] = []
    duplicate_groups = duplicate_surplus = conflict_groups = conflict_rows = 0
    for key in sorted(by_text):
        group = sorted(by_text[key], key=lambda row: (row["id"], row["source_domain"]))
        labels = {row["label"] for row in group}
        if len(labels) > 1:
            conflict_groups += 1
            conflict_rows += len(group)
            continue
        duplicate_groups += int(len(group) > 1)
        duplicate_surplus += max(0, len(group) - 1)
        # Retain source text verbatim; normalized text is only an audit key.
        kept.append(dict(group[0]))

    return kept, {
        "input_records": len(records),
        "missing_text_records": missing,
        "empty_text_records": empty,
        "invalid_label_records": invalid_label,
        "normalized_duplicate_groups": duplicate_groups,
        "normalized_duplicate_surplus_removed": duplicate_surplus,
        "conflicting_label_groups_removed": conflict_groups,
        "records_removed_for_conflicting_labels": conflict_rows,
        "records_after_cleaning": len(kept),
    }


def assign_stratified_splits(
    records: list[dict[str, Any]], *, seed: int = 36, validation_fraction: float = 0.2,
    test_fraction: float = 0.2,
) -> list[dict[str, Any]]:
    """Deterministically split within source-domain x label strata."""
    if validation_fraction <= 0 or test_fraction <= 0 or validation_fraction + test_fraction >= 1:
        raise ValueError("Validation/test fractions must be positive and sum to less than one.")
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in records:
        grouped[(row["source_domain"], row["label"])].append(row)
    result: list[dict[str, Any]] = []
    for stratum in sorted(grouped):
        rows = sorted(grouped[stratum], key=lambda row: row["id"])
        if len(rows) < 3:
            raise ValueError("Each source-domain/label stratum needs at least 3 rows for three splits.")
        seed_material = f"{seed}:{stratum[0]}:{stratum[1]}".encode("utf-8")
        local_seed = int.from_bytes(hashlib.sha256(seed_material).digest()[:8], "big")
        random.Random(local_seed).shuffle(rows)
        test_count = max(1, round(len(rows) * test_fraction))
        validation_count = max(1, round(len(rows) * validation_fraction))
        if test_count + validation_count >= len(rows):
            raise ValueError("Split fractions leave no training rows in a stratum.")
        for index, row in enumerate(rows):
            split = "test" if index < test_count else (
                "validation" if index < test_count + validation_count else "train"
            )
            result.append({**row, "split": split})
    return sorted(result, key=lambda row: (row["split"], row["source_domain"], row["id"]))


def _scores(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 6),
        "precision_macro": round(float(precision_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 6),
        "recall_macro": round(float(recall_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 6),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 6),
        "per_class_f1": {
            label: round(float(value), 6)
            for label, value in zip(LABELS, f1_score(y_true, y_pred, labels=LABELS, average=None, zero_division=0))
        },
        "confusion_matrix_labels_negative_positive": confusion_matrix(y_true, y_pred, labels=LABELS).tolist(),
        "records": len(y_true),
    }


def _build_vectorizer(config: dict[str, Any]) -> TfidfVectorizer:
    return TfidfVectorizer(
        lowercase=True,
        ngram_range=tuple(config["ngram_range"]),
        min_df=int(config["min_df"]),
        sublinear_tf=True,
        max_features=20_000,
    )


def fit_validation_selected_model(
    split_records: list[dict[str, Any]], *, seed: int = 36,
) -> tuple[TfidfVectorizer, LogisticRegression, dict[str, Any]]:
    """Fit the existing binary pipeline on train only and choose by validation macro-F1."""
    train_rows = [row for row in split_records if row["split"] == "train"]
    validation_rows = [row for row in split_records if row["split"] == "validation"]
    train_x = [row["text"] for row in train_rows]
    train_y = [row["label"] for row in train_rows]
    validation_x = [row["text"] for row in validation_rows]
    validation_y = [row["label"] for row in validation_rows]
    if not train_rows or not validation_rows or set(train_y) != set(LABELS):
        raise ValueError("Train/validation data must be non-empty and train must contain both binary labels.")

    candidate_reports = []
    best: tuple[float, int, dict[str, Any], TfidfVectorizer, LogisticRegression] | None = None
    for order, config in enumerate(CONFIGS):
        vectorizer = _build_vectorizer(config)
        train_matrix = vectorizer.fit_transform(train_x)
        classifier = LogisticRegression(C=config["C"], max_iter=1000, solver="liblinear", random_state=seed)
        classifier.fit(train_matrix, train_y)
        prediction = classifier.predict(vectorizer.transform(validation_x)).tolist()
        score = _scores(validation_y, prediction)["macro_f1"]
        candidate_reports.append({**config, "validation_macro_f1": score})
        candidate = (score, -order, config, vectorizer, classifier)
        if best is None or candidate[:2] > best[:2]:
            best = candidate
    assert best is not None
    _, _, selected, vectorizer, classifier = best
    return vectorizer, classifier, {
        "metric": "validation macro-F1",
        "selected_parameters": {**selected, "C": float(selected["C"])},
        "validation_candidates": candidate_reports,
        "fit_scope": "vectorizer and logistic regression fit on training split only; not refit on validation",
    }


def train_evaluate_and_save(
    split_records: list[dict[str, Any]], social_records: list[dict[str, Any]], *,
    output_dir: str | Path, seed: int, provenance: dict[str, Any],
) -> dict[str, Any]:
    """Tune on validation, fit only training data, then evaluate test once."""
    by_split = {name: [row for row in split_records if row["split"] == name] for name in ("train", "validation", "test")}
    if not all(by_split.values()):
        raise ValueError("Training, validation, and test splits must all contain records.")
    if set(row["label"] for row in by_split["train"]) != set(LABELS):
        raise ValueError("Training split must contain both sentiment labels.")
    train_y = [row["label"] for row in by_split["train"]]
    validation_y = [row["label"] for row in by_split["validation"]]
    vectorizer, classifier, selection = fit_validation_selected_model(split_records, seed=seed)

    # Test labels are first consulted here, after validation-only selection.
    test_x = [row["text"] for row in by_split["test"]]
    test_y = [row["label"] for row in by_split["test"]]
    test_prediction = classifier.predict(vectorizer.transform(test_x)).tolist()
    test_scores = _scores(test_y, test_prediction)
    majority_label = sorted(Counter(train_y).items(), key=lambda pair: (-pair[1], pair[0]))[0][0]
    majority_scores = _scores(test_y, [majority_label] * len(test_y))

    social_x = [row["text"] for row in social_records]
    social_y = [row["label"] for row in social_records]
    social_prediction = classifier.predict(vectorizer.transform(social_x)).tolist() if social_records else []
    social_scores = _scores(social_y, social_prediction) if social_records else None

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path, vectorizer_path = output_dir / "logistic_regression.joblib", output_dir / "tfidf_vectorizer.joblib"
    joblib.dump(classifier, model_path)
    joblib.dump(vectorizer, vectorizer_path)
    artifact_hashes = {
        model_path.name: hashlib.sha256(model_path.read_bytes()).hexdigest(),
        vectorizer_path.name: hashlib.sha256(vectorizer_path.read_bytes()).hexdigest(),
    }
    report = {
        "evaluation_scope": "Authored synthetic fixture only; these metrics are an engineering demonstration and do not estimate real review or social-media performance.",
        "provenance": provenance,
        "label_mapping": {"negative": 0, "positive": 1},
        "random_seed": seed,
        "runtime_versions": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "split_counts": {key: len(rows) for key, rows in by_split.items()},
        "split_distribution_by_source_and_label": {
            split: dict(sorted(Counter(f"{row['source_domain']}|{row['label']}" for row in rows).items()))
            for split, rows in by_split.items()
        },
        "selection": selection,
        "test": {"baseline": "training-set majority class", "majority_class": majority_label, "majority_class_metrics": majority_scores, "tfidf_logistic_regression_metrics": test_scores, "evaluated_once_after_validation_selection": True},
        "synthetic_social_domain_transfer": {
            "status": "illustration only; not real-world social-media accuracy",
            "records": len(social_records),
            "metrics": social_scores,
        },
        "artifacts": {"files": artifact_hashes, "directory": str(output_dir.resolve()), "format": "joblib files created by this local run; never load artifacts from untrusted sources"},
    }
    metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_scope": report["evaluation_scope"],
        "provenance": provenance,
        "label_mapping": report["label_mapping"],
        "random_seed": seed,
        "split_counts": report["split_counts"],
        "selected_parameters": report["selection"]["selected_parameters"],
        "test_metrics_synthetic_only": report["test"]["tfidf_logistic_regression_metrics"],
        "majority_baseline_synthetic_only": report["test"]["majority_class_metrics"],
        "runtime_versions": report["runtime_versions"],
        "sha256": artifact_hashes,
    }
    metadata_path = output_dir / "artifact_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    report["artifacts"]["metadata_file"] = metadata_path.name
    return report


def _write_eda_plots(spark_report: dict[str, Any], output_dir: Path) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    observed = spark_report["observed"]
    written = []

    labels = observed["label_distribution"]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(list(labels), list(labels.values()), color=["#635BDB" if label == "positive" else "#9A94E8" for label in labels])
    ax.set(title="Synthetic fixture sentiment labels", ylabel="Records")
    fig.tight_layout()
    target = output_dir / "label_distribution.png"
    fig.savefig(target, dpi=140)
    plt.close(fig)
    written.append(target.name)

    sources = observed["records_by_source_domain"]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(list(sources), list(sources.values()), color="#635BDB")
    ax.set(title="Synthetic fixture records by source domain", ylabel="Records")
    fig.tight_layout()
    target = output_dir / "source_distribution.png"
    fig.savefig(target, dpi=140)
    plt.close(fig)
    written.append(target.name)

    histogram = observed["normalized_text_length_histogram_20_char_bins"]
    fig, ax = plt.subplots(figsize=(6, 4))
    keys = sorted(histogram, key=int)
    ax.bar([int(key) for key in keys], [histogram[key] for key in keys], width=17, color="#635BDB")
    ax.set(title="Synthetic fixture normalized text lengths", xlabel="Characters (20-character bins)", ylabel="Records")
    fig.tight_layout()
    target = output_dir / "text_length_distribution.png"
    fig.savefig(target, dpi=140)
    plt.close(fig)
    written.append(target.name)
    return written


def run_experiment(
    input_path: str | Path, social_path: str | Path, output_dir: str | Path,
    model_dir: str | Path, *, seed: int = 36,
) -> dict[str, Any]:
    """Run the authored fixture EDA/Spark ingestion and CPU baseline end to end."""
    started = time.perf_counter()
    input_path, social_path = Path(input_path), Path(social_path)
    raw_records = read_jsonl(input_path)
    social_records = read_jsonl(social_path)
    clean_records, duplicate_audit = clean_and_audit(raw_records)
    split_records = assign_stratified_splits(clean_records, seed=seed)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError("Choose a new or empty ignored output directory.")
    output_dir.mkdir(parents=True, exist_ok=True)

    prepared = output_dir / "prepared_records.jsonl"
    with prepared.open("w", encoding="utf-8", newline="\n") as stream:
        for ordinal, row in enumerate(split_records):
            record = {
                "source_ordinal": ordinal,
                "split": row["split"],
                "text": row["text"],
                "source_label": "0" if row["label"] == "negative" else "1",
                "source_domain": row["source_domain"],
            }
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    fixture_hash = hashlib.sha256(input_path.read_bytes()).hexdigest()
    manifest = {
        "dataset": "vibly-authored-synthetic-review-fixture",
        "revision": "day11-synthetic-v1",
        "source_url": None,
        "source_citation": "Original fictional examples authored for Project 36; no external review text.",
        "label_semantics": "Synthetic demonstration labels, not real benchmark ground truth or model predictions.",
        "label_map": {"0": "negative", "1": "positive"},
        "expected_split_counts": {split: sum(row["split"] == split for row in split_records) for split in ("train", "validation", "test")},
        "artifact_checksums": [],
        "source_domains": sorted({row["source_domain"] for row in split_records}),
        "random_seed": seed,
        "split_method": "deterministic stratification by source_domain x label; duplicate audit before splitting",
        "input_sha256": fixture_hash,
    }
    manifest_path = output_dir / "synthetic_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Import Spark only for the explicit end-to-end pipeline; model-only unit
    # tests remain runnable without creating a JVM.
    from big_data.dataset_ingestion import run_ingestion
    from big_data.spark_runtime import create_local_spark

    spark = create_local_spark("Vibly-Day11-Synthetic-EDA")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spark_report = run_ingestion(spark, prepared, output_dir / "spark", manifest)
    finally:
        spark.stop()

    provenance = {
        "dataset": manifest["dataset"],
        "revision": manifest["revision"],
        "citation": manifest["source_citation"],
        "input_sha256": fixture_hash,
        "labels_are_synthetic": True,
    }
    model_report = train_evaluate_and_save(
        split_records,
        social_records,
        output_dir=model_dir,
        seed=seed,
        provenance=provenance,
    )
    plots = _write_eda_plots(spark_report, output_dir / "plots")
    report = {
        "dataset_kind": "synthetic authored fixture; not UCI or benchmark data",
        "seed": seed,
        "duplicate_audit_before_split": duplicate_audit,
        "spark_eda": spark_report["observed"],
        "plots": plots,
        "model": model_report,
        "processing_duration_seconds": round(time.perf_counter() - started, 3),
        "limitations": [
            "UCI Sentiment Labelled Sentences was not downloaded or used because source-text permissions remain unresolved.",
            "All labels and examples in this run are authored synthetic fixtures; metric values are not empirical performance estimates.",
            "The social-style transfer fixture has only six authored examples and cannot establish social-media accuracy.",
            "The review-like fixture is intentionally small and class/domain-balanced; it does not represent natural prevalence.",
        ],
    }
    report_path = output_dir / "day11_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    markdown = [
        "# Day 11 synthetic EDA and baseline report", "",
        "> Synthetic engineering check only. These metrics do not estimate real review or social-media performance.", "",
        f"- Records: {report['spark_eda']['total_records']}",
        f"- Label distribution: `{json.dumps(report['spark_eda']['label_distribution'], sort_keys=True)}`",
        f"- Source domains: `{json.dumps(report['spark_eda']['records_by_source_domain'], sort_keys=True)}`",
        f"- Length statistics: `{json.dumps(report['spark_eda']['normalized_text_length_characters'], sort_keys=True)}`",
        f"- Pre-split duplicate audit: `{json.dumps(duplicate_audit, sort_keys=True)}`",
        f"- Split sizes: `{json.dumps(model_report['split_counts'], sort_keys=True)}`",
        f"- Test metrics (synthetic only): `{json.dumps(model_report['test']['tfidf_logistic_regression_metrics'], sort_keys=True)}`",
        f"- Majority baseline (synthetic only): `{json.dumps(model_report['test']['majority_class_metrics'], sort_keys=True)}`",
        f"- Synthetic social-style rows: {len(social_records)}; see JSON report, not a real-world accuracy estimate.",
        f"- Plots: {', '.join(plots)}",
        "", "## Limitations", "",
    ]
    markdown.extend(f"- {item}" for item in report["limitations"])
    (output_dir / "day11_report.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/samples/day11_synthetic_reviews.jsonl"))
    parser.add_argument("--social-input", type=Path, default=Path("data/samples/day11_synthetic_social_comments.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/day11-synthetic"))
    parser.add_argument("--model-dir", type=Path, default=Path("ml/artifacts/day11-synthetic"))
    parser.add_argument("--seed", type=int, default=36)
    args = parser.parse_args()
    report = run_experiment(args.input, args.social_input, args.output, args.model_dir, seed=args.seed)
    print(json.dumps({"dataset_kind": report["dataset_kind"], "report": str(args.output / "day11_report.json"), "plots": report["plots"], "model_artifacts": str(args.model_dir)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
