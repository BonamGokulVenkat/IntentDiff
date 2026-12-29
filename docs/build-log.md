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

## Day 6 ATOM log (draft)

Added a synthetic sleeve preview, INR symbol parsing and 12 shopping pairs. The handles rewrite dropped the price cap and reversed an exclusion. One product left, two entered and one remained unknown. All 40 tests passed. Validation found 48 development pairs and four separate REVIEW examples.

At 0.70 on the development set, rules got 48/48 correct, Jaccard 27/48, TF-IDF 26/48 and CPU MiniLM 26/48. MiniLM passed 21 of 26 rewrites labeled BLOCK, including the handles flip in D37. TF-IDF fitted and scored on the same development text. Pair latency includes inference and excludes model loading and TF-IDF fitting.

[Saved development report](../results/dev_eval_day6.json)

```bash
./.venv/Scripts/python.exe -m intentdiff.evaluate --data data/dev.jsonl --fit-data data/dev.jsonl --threshold 0.70 --minilm --out results/dev_eval_day6.json
```

Run environment used Python 3.13.7, scikit-learn 1.10.0, sentence-transformers 6.3.0, torch 2.16.0 and transformers 5.27.1. Cached MiniLM revision was `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. An offline rerun reproduced all 192 decisions.

## Day 7 - Reviewed shopping pilot

Local Ollama `llama3:latest` generated 30 rewrites from 15 shopping queries using two prompts. Review yielded 24 binary pairs (16 PASS, 8 BLOCK) and 6 REVIEW pairs. We preserved all raw responses.

Fixed strict price comparisons and inclusive versus exclusive centimetre height bounds. Follow-up fixes covered unsupported height wording, negated prices, trailing qualifiers and independent dimensions. All 55 tests passed.

Rules matched 15/24 proposed labels (62.5%) with 0/8 unsafe passes. Seven of the eight BLOCK cases were blocked and one went to REVIEW. These [reviewed pilot results](../results/pilot_eval_review_fixes.json) are development feedback. The final independent holdout remains pending.

## Day 8 - Shopping constraints and release review

Local [Llama 3 extraction](../results/day8_llama3_extraction.json) produced 11 parseable JSON responses across eight queries, including three repairs. Four queries met all extraction and evidence checks. No Groq key was configured. The gate stays offline. API spend was $0.

Extended negation, multiword features, comparison symbols and unit normalization for capacity, weight, volume and width. Fresh adversarial checks exposed missed filters, partial numeric matches, negation scope errors and misleading reasons for reordered bounds. Added uncertainty checks, duplicate handling and conflict isolation. The comparison CLI now exits 0 for PASS, 1 for BLOCK and 3 for REVIEW. The sleeve demo confirmed no changes for the equivalent version. The regressed version dropped the cap and reversed handles, adding Carry and Pro and removing Slim.

All 74 tests passed. At 0.70, with TF-IDF fit on development data and cached CPU MiniLM, all four methods retained their pre-review predictions. Rules matched [48/48 development pairs](../results/dev_eval_day8_review.json) and [23/24 reviewed pilot pairs](../results/pilot_eval_day8_review.json), with 0/26 and 0/8 unsafe passes. Rules p50/p95 were 0.1342/0.2337 ms and 0.3786/1.2959 ms respectively, excluding model loading and fitting. H03-v1 went to REVIEW for an unsupported dollar range. All ten separately labeled REVIEW cases went to REVIEW.

These are development results. The independent 140-pair evaluation remains pending.

## December 29, 2026 — MVP integration and provisional evaluation

Kept the frozen core at 76bf75e. Applied five audit referrals in a separate snapshot and added six local Llama 3 groups. Of 188 raw responses, 164 are provisionally binary, 22 require review and two remain quarantined. There are 143 distinct binary pairs and 72 fully labeled groups. Human annotation is pending.

Added a two-version release runner, Actions workflow, local Gradio demo and minimal Space packaging. All 82 tests passed. Verified approval, rejection, review and product transitions through the live Gradio endpoint. The [five-method provisional report](provisional-results.md) records 0/30 unsafe passes for rules with 51.22% abstention. The local judge completed every row. No paid API costs. No public Space deployment was performed.
