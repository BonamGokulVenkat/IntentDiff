"""Dataset loading, validation, and summary utilities for IntentDiff."""

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any

REQUIRED_KEYS = (
    "id",
    "domain",
    "category",
    "original",
    "rewrite",
    "gold",
    "reason",
    "source",
)


def load_dataset(
    path: str | Path,
    allowed_gold: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Load a JSONL dataset, validating required keys, non-empty strings, unique IDs, and gold labels."""
    file_path = Path(path)
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    with file_path.open("r", encoding="utf-8") as f:
        for line_num, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_num} of {file_path}: {exc}") from exc

            if not isinstance(row, dict):
                raise ValueError(f"Expected JSON object on line {line_num} of {file_path}.")

            missing = [k for k in REQUIRED_KEYS if k not in row]
            if missing:
                raise ValueError(
                    f"Missing required keys {missing} on line {line_num} of {file_path}."
                )

            for key in REQUIRED_KEYS:
                val = row[key]
                if not isinstance(val, str) or not val.strip():
                    raise ValueError(
                        f"Field {key!r} must be a non-empty string on line {line_num} of {file_path}."
                    )

            row_id = row["id"]
            if row_id in seen_ids:
                raise ValueError(f"Duplicate id {row_id!r} on line {line_num} of {file_path}.")
            seen_ids.add(row_id)

            if allowed_gold is not None and row["gold"] not in allowed_gold:
                raise ValueError(
                    f"Invalid gold label {row['gold']!r} on line {line_num} of {file_path}; "
                    f"expected one of {sorted(allowed_gold)}."
                )

            rows.append(row)

    return rows


def summarize_dataset(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return total count, gold label counts, and category counts."""
    gold_counts = Counter(row["gold"] for row in rows)
    category_counts = Counter(row["category"] for row in rows)
    return {
        "total": len(rows),
        "gold_counts": dict(sorted(gold_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and summarize an IntentDiff JSONL dataset.")
    parser.add_argument("--data", required=True, help="Path to JSONL dataset file.")
    args = parser.parse_args()

    rows = load_dataset(args.data)
    summary = summarize_dataset(rows)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
