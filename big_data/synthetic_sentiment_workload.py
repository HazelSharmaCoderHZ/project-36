"""Incremental deterministic generator for fictional synthetic sentiment workloads."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Iterator

SUPPORTED_RECORD_COUNTS = (1_000, 10_000, 100_000, 1_000_000)
SYNTHETIC_TEMPLATES = {
    "positive": (
        "Love this small demo update, it works great",
        "Such a nice little sample, everything feels smooth",
        "Really happy with this simple test feature",
        "This tiny example is delightful and easy to use",
    ),
    "neutral": (
        "The sample screen has three buttons and a title",
        "This test item contains a blue label and two fields",
        "The demo record was created for a local processing run",
        "The example page shows a list with four rows",
    ),
    "negative": (
        "This small demo update is frustrating and slow",
        "The sample feature feels awkward and does not work well",
        "Not happy with this broken test example",
        "This tiny mockup is confusing and disappointing",
    ),
}


def iter_synthetic_records(count: int, *, seed: int = 36) -> Iterator[dict[str, object]]:
    """Yield one fictional record at a time without materializing the workload."""
    if count not in SUPPORTED_RECORD_COUNTS:
        raise ValueError(f"count must be one of {SUPPORTED_RECORD_COUNTS}.")
    rng = random.Random(seed)
    labels = tuple(SYNTHETIC_TEMPLATES)
    for index in range(count):
        label = labels[index % len(labels)]
        template = rng.choice(SYNTHETIC_TEMPLATES[label])
        yield {
            "record_id": f"synthetic-post-{index:08d}",
            "text": f"{template}. Sample item {index:08d}.",
            "label": label,
            "is_synthetic": True,
        }


def write_synthetic_workload(path: str | Path, count: int, *, seed: int = 36) -> dict[str, object]:
    """Write JSONL incrementally and return aggregate metadata only."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    label_counts = {label: 0 for label in SYNTHETIC_TEMPLATES}
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for record in iter_synthetic_records(count, seed=seed):
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            label_counts[str(record["label"])] += 1
    return {
        "path": str(path),
        "records": count,
        "seed": seed,
        "label_counts": label_counts,
        "all_synthetic": True,
        "generation_mode": "incremental JSONL; no in-memory corpus collection",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, choices=SUPPORTED_RECORD_COUNTS, required=True)
    parser.add_argument("--seed", type=int, default=36)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = write_synthetic_workload(args.output, args.count, seed=args.seed)
    print(json.dumps({key: value for key, value in summary.items() if key != "path"} | {"path": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
