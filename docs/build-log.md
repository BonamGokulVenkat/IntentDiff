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


## 2026-12-25 (Day 5)

- Expanded `data/dev.jsonl` from 24 to 36 binary pairs (`D25`–`D36`, balanced 6 `PASS` and 6 `BLOCK`; total 19 `BLOCK`, 17 `PASS`) adding e-commerce/shopping and multi-constraint pairs across numeric (`over`/`above`, `under`/`below`), negation/exclusion, location, quantity, and added/dropped constraints.
- Added `TfidfCosineBaseline` to `intentdiff/baseline.py` using `TfidfVectorizer(lowercase=True, token_pattern=r"(?u)\b[a-z0-9]+\b", stop_words=None)` to preserve negation words and single-digit numbers, with `fit`, `similarity`, and `compare` (`method="tfidf_cosine_t{threshold:.2f}"`).
- Updated `intentdiff/evaluate.py` to support `method="tfidf_cosine"` (fit strictly on dev corpus), print a 3-column comparison table (`Rules`, `Jaccard`, `TF-IDF`), and run a dev-only TF-IDF threshold sweep over `[0.60, 0.70, 0.80, 0.85]`. On `data/dev.jsonl` (`N=36`), Rules achieved `accuracy_all=1.000` (`unsafe_pass_rate=0.000`), Jaccard (`t=0.70`) achieved `0.583` (`unsafe_pass_rate=0.105`), and TF-IDF (`t=0.70`) achieved `0.528` (`unsafe_pass_rate=0.526`).
- Updated `tests/test_dataset.py` (36-row validation) and `tests/test_evaluate.py` (`TfidfCosineBaseline` unit tests); all 29 unit tests pass (`python -m unittest discover -s tests -v`).