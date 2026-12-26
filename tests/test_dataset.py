"""Unit tests for dataset loading and validation."""

import json
from pathlib import Path
import tempfile
import unittest

from intentdiff.dataset import load_dataset, summarize_dataset

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestDataset(unittest.TestCase):
    def test_dev_dataset_valid_48_rows(self) -> None:
        rows = load_dataset(REPO_ROOT / "data" / "dev.jsonl", allowed_gold={"PASS", "BLOCK"})
        self.assertEqual(len(rows), 48)
        ids = [r["id"] for r in rows]
        self.assertEqual(len(set(ids)), 48)
        pairs = {(r["original"].casefold(), r["rewrite"].casefold()) for r in rows}
        self.assertEqual(len(pairs), len(rows))
        summary = summarize_dataset(rows)
        self.assertEqual(summary["total"], 48)

    def test_review_dataset_valid_at_least_3_rows(self) -> None:
        rows = load_dataset(REPO_ROOT / "data" / "review.jsonl", allowed_gold={"REVIEW"})
        self.assertGreaterEqual(len(rows), 3)
        ids = [r["id"] for r in rows]
        self.assertEqual(len(set(ids)), len(rows))

    def _write_temp_jsonl(self, records: list[dict]) -> Path:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        with tmp as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")
        return Path(tmp.name)

    def test_duplicate_id_raises(self) -> None:
        base = {
            "id": "X01",
            "domain": "travel",
            "category": "numeric",
            "original": "Hotels under INR 3000",
            "rewrite": "Hotels under INR 3000",
            "gold": "PASS",
            "reason": "Same",
            "source": "self-authored",
        }
        path = self._write_temp_jsonl([base, dict(base)])
        try:
            with self.assertRaises(ValueError):
                load_dataset(path)
        finally:
            path.unlink(missing_ok=True)

    def test_blank_original_or_rewrite_raises(self) -> None:
        for field in ("original", "rewrite"):
            rec = {
                "id": "X01",
                "domain": "travel",
                "category": "numeric",
                "original": "Hotels under INR 3000",
                "rewrite": "Hotels under INR 3000",
                "gold": "PASS",
                "reason": "Same",
                "source": "self-authored",
            }
            rec[field] = "   "
            path = self._write_temp_jsonl([rec])
            try:
                with self.assertRaises(ValueError):
                    load_dataset(path)
            finally:
                path.unlink(missing_ok=True)

    def test_invalid_gold_raises(self) -> None:
        rec = {
            "id": "X01",
            "domain": "travel",
            "category": "numeric",
            "original": "Hotels under INR 3000",
            "rewrite": "Hotels under INR 3000",
            "gold": "MAYBE",
            "reason": "Invalid",
            "source": "self-authored",
        }
        path = self._write_temp_jsonl([rec])
        try:
            with self.assertRaises(ValueError):
                load_dataset(path, allowed_gold={"PASS", "BLOCK"})
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
