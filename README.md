# IntentDiff

## Problem Statement

LLM-based query rewriters frequently introduce silent constraint regressions—such as altering numeric thresholds, flipping comparison operators, inverting require/exclude polarity, or dropping and adding filters—while preserving high surface or cosine similarity to the original user query. IntentDiff detects and classifies these semantic constraint regressions deterministically.

## Scope

- **Language & Domains**: English synthetic queries across travel, shopping, restaurants, local services, and jobs.
- **Architecture**: CPU-first Python 3.13 standard library core (`intentdiff/schema.py`).

## Decision Contract

- **PASS** requires at least one verifiable constraint, equivalent extracted constraints on both sides, and no detected uncertainty. The extractor can miss unfamiliar wording.
- **BLOCK**: One or more constraint regressions are detected (`VALUE_CHANGED`, `OP_CHANGED`, `POLARITY_FLIPPED`, `DROPPED`, or `ADDED`).
- **REVIEW** applies when the rules find no definite change and either detect uncertainty or find no verifiable constraints on either side. A confirmed change takes precedence.

## Run locally in Git Bash

From the repository root, use the existing Python 3.13 environment. For a fresh checkout, create it first with `py -3.13 -m venv .venv`.

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m intentdiff.dataset --data data/dev.jsonl
python -m intentdiff.dataset --data data/review.jsonl
```

The rules use the standard library. The default CLI and benchmark use scikit-learn. All unit tests run offline once the base dependencies are installed.

## Synthetic catalogue demo

```bash
python -m intentdiff.cli --catalogue \
  --original 'Laptop sleeve without handles under INR 2000' \
  --rewrite 'Laptop sleeve with handles'
```

The rules return **BLOCK**. The rewrite requires handles and drops the price cap. One sleeve leaves the confirmed matches and two enter, including a handled sleeve priced above the old cap. One product has unknown handle status. Keep `under INR 2000` on both sides to isolate the handles change.

`data/catalogue.json` contains five fictional sleeves. The preview filters these records locally with no ranking, inventory lookup or production retrieval. It uses the same extractor as the rules and reports its own results independently of the decision.

- Give each side the category “laptop sleeve” or “laptop sleeves”. The preview checks `category`, whole-rupee `price_inr` and boolean `handles`. Filters apply together. Use “with handles”, “without handles” or “with no handles”.
- English INR expressions include `INR 2000`, `2000 INR`, `₹2000` and `₹ 2,000`. The extractor keeps the original evidence and compares decimal values. Use ungrouped digits or three-digit comma groups. “Under” and “below” exclude the boundary, while “at most” and “up to” include it. “Over” and “above” are strict, “at least” is inclusive and a bare amount means equality.
- An unsupported filter, contradiction, missing query category or leftover text such as “red” makes that side unknown. The preview accepts a narrow English grammar. A known failing filter excludes a product. Otherwise missing required information gives `unknown`. Only definite transitions between excluded and matching IDs appear in `entered` and `left`.

## Development benchmark

```bash
python -m intentdiff.evaluate --data data/dev.jsonl --fit-data data/dev.jsonl --threshold 0.70
```

The 48 synthetic development pairs include 26 BLOCK and 22 PASS labels. D37–D48 are AI-generated shopping examples. The four REVIEW examples in `data/review.jsonl` are validated separately. The benchmark expects binary gold labels. The rules can abstain with REVIEW, which counts against overall accuracy. Unsafe pass rate measures the share of gold BLOCK cases predicted PASS.

Each column scores the same pairs independently. Rules compare structured constraints. Jaccard measures token overlap. TF-IDF compares weighted token vectors by cosine. Optional MiniLM compares sentence embeddings by cosine. Each similarity method returns PASS at or above the configured threshold and BLOCK below it. A high similarity score can hide a flipped exclusion or a changed number. The default 0.70 is a comparison setting.

TF-IDF learns vocabulary and document frequencies from both text columns of the supplied development file. Scoring only transforms each pair. The bundled dev file can serve both roles for development, so these scores are in-sample. Only the bundled development scoring path runs the TF-IDF threshold sweep, reusing cached similarities.

For a separate binary file, supply `--data "$EVAL_FILE" --fit-data data/dev.jsonl` with a fixed threshold. Choose disjoint rows before evaluation. The CLI checks paths but cannot detect every overlap between files. The Python API requires explicit `fit_rows` for TF-IDF. Keep holdout text out of fitting and threshold selection. Use `--out results/my_run.json` for per-case predictions and fit provenance.

Latency measures one pair at a time, including rule comparison or inference and classification. It excludes dataset I/O, TF-IDF fitting, model loading and download. The first inference is timed and can include initialization overhead.

## Optional MiniLM on CPU

```bash
python -m pip install -r requirements-minilm.txt
python -m intentdiff.cli --method minilm --threshold 0.70 \
  --original 'Laptop sleeve without handles' --rewrite 'Laptop sleeve with handles'
python -m intentdiff.evaluate --data data/dev.jsonl --fit-data data/dev.jsonl --threshold 0.70 --minilm --out results/dev_eval_day6.json
```

Only an explicit MiniLM run imports sentence-transformers and loads `sentence-transformers/all-MiniLM-L6-v2` on CPU. The first model download requires internet. The evaluator reuses the encoder across pairs without fine-tuning. The offline tests inject a fake encoder to verify cosine, thresholds, loading and CLI behavior. The [Day 6 development report](results/dev_eval_day6.json) includes a real CPU MiniLM run on 48 pairs. With the model cached, set `HF_HUB_OFFLINE=1` to skip network retries.

## Target Users

- Search and relevance engineers evaluating LLM query rewriters.
- ML platform teams gating query-rewriting pipelines against constraint-preservation regressions.
