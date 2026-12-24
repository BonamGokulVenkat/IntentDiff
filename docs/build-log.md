# Build Log

## 2026-12-24 (Day 1)

- Created `intentdiff/schema.py` using Python 3.13 standard library only (`dataclasses`, `decimal.Decimal`, `enum`, `typing`), defining `DecisionLabel`, `ReasonCode`, `VALID_OPERATORS`, `VALID_POLARITIES`, `Constraint`, `Reason`, `ExtractionResult`, and `Decision`.
- Wrote `README.md` documenting the problem statement, scope, decision contract (`PASS`/`BLOCK`/`REVIEW`), and target users.

## 2026-12-24 (Day 2)

- Created `data/dev.jsonl` with 24 labeled binary pairs (`D01`–`D24`, `PASS`/`BLOCK`) covering numeric, negation, location, quantity, added/dropped, and paraphrase cases.
- Created `data/review.jsonl` with 4 ambiguous/subjective pairs (`R01`–`R04`, `REVIEW`).
- Created `intentdiff/dataset.py` with `load_dataset`, `summarize_dataset`, and CLI validation (`python -m intentdiff.dataset --data data/dev.jsonl`).
- Added `tests/test_dataset.py` covering dataset schema, uniqueness, and error handling.

## 2026-12-24 (Day 3)

- Created `intentdiff/extract.py` with deterministic rule-based extraction (`extract`) for INR budget/salary, star ratings, RAM/storage/rooms, canonicalized city locations, exclusions/required features, subjective/ambiguous spans, intra-query contradictions, and bare-noun fallback.
- Created `tests/test_extract.py` with 10 unit tests covering operators, synonyms, units, city aliases, polarity, contradictions, ambiguity, invalid inputs, and bare nouns.

## 2026-12-24 (Day 4)

- Created `intentdiff/compare.py` with multiset-based bidirectional constraint diffing (`VALUE_CHANGED`, `OP_CHANGED`, `POLARITY_FLIPPED`, `DROPPED`, `ADDED`) and strict `BLOCK > REVIEW > PASS` gate precedence.
- Created `intentdiff/baseline.py` with token-level `jaccard_similarity` (preserving negation/qualifier words) and `compare_jaccard`.
- Created `intentdiff/evaluate.py` with `compute_metrics`, `evaluate_dataset` (per-case `perf_counter` latency tracking), and CLI comparison runner (`python -m intentdiff.evaluate`).
- Created `intentdiff/cli.py` for single-pair JSON inspection (`rules` or `jaccard`).
- Added `tests/test_compare.py` and `tests/test_evaluate.py`.
