# IntentDiff

## V2 candidate · review before adoption

The V1 MVP remains on main at tag `intentdiff-v1`. This branch adds product identity, colors, material purity, packaging and residual checks while retaining the release contract. **[Fresh provisional comparison](docs/v2-results.md)** shows improved regression detection with fewer faithful approvals. Keep V1 deployed pending review. Labels are AI-assisted and independent human verification is pending. The Day 8 and older benchmark sections below describe historical V1 results.

Use the demo instructions below on this branch. To run beside V1 set `$env:GRADIO_SERVER_PORT='7893'` first. Try “blue mug under INR 300” as original and baseline, then change the candidate to “red mug under INR 300” or “torch under INR 300”. Both block. Only laptop sleeves have catalogue impact data.

### Reproduce the fresh comparison

With the evaluation dependencies below and cached MiniLM installed, run from the repository root in a clean clone with tags. The scorer creates new reports exclusively. Copy the published reports elsewhere and use a disposable checkout without the two fresh prediction files before rerunning. The summary command alone reads existing predictions.

```bash
git worktree add --detach .cache/v1-reference intentdiff-v1
python -B -m unittest discover
python -B experiments/v2_score.py v1
python -B experiments/v2_score.py v2
python -B experiments/v2_report.py
```

The scorer verifies snapshot digests and tracked engine files for each version. The independent [protocol](docs/v2-protocol.md) specifies construction. Generation used `python -B experiments/v2_generate.py 90`, then `100` with the same script. Original response text is authoritative. With the saved checkpoint and [judgments](experiments/v2_labels.txt), run `python -B experiments/v2_snapshot.py` to repeat the leakage and count audit. The optional `--freeze` writes new files exclusively. Never apply the ledger to regenerated outputs without fresh annotation.

For a separate V2 hosting bundle run `python prepare_space.py` with the demo environment and then `python experiments/smoke_v2.py`. This branch uses `.cache/intentdiff-v2-space`. Do not upload over V1.

Regression testing for shopping query rewriters. Compare the old and new rewrites of one request, inspect the evidence, and see which fictional products enter or leave. Only the candidate can authorize the release.

## Run the interactive demo

From the repository root with Python 3.13 in PowerShell, use a dedicated environment.

```powershell
py -3.13 -m venv .cache/demo
./.cache/demo/Scripts/python.exe -m pip install -r requirements-demo.txt
./.cache/demo/Scripts/python.exe app.py
```

Open the local URL printed by Gradio. Try **Faithful rewrite**, **Dropped price + reversed handles**, and **Ambiguous location**. The catalogue contains five synthetic sleeves. An unsupported preview means unknown impact. No LLM or network lookup is required for decisions.

## Release workflow

`app.py` and `release_gate.py` share one assessment function. The frozen extractor produces typed evidence for each original/rewrite comparison. The comparator reports additions, drops, changes, reversals and uncertainty. The catalogue independently computes membership transitions. An invalid baseline input or exception fails the entire run. A valid baseline decision is diagnostic, so a candidate can fix an earlier BLOCK.

```bash
python release_gate.py fixtures/faithful.json --out release/ok
python release_gate.py fixtures/regressed.json --out release/blocked
python release_gate.py fixtures/ambiguous.json --out release/review
```

Supply exactly three nonblank JSON strings named `original`, `baseline`, `candidate` (maximum 2,000 characters each). Read `gate.json` and `gate.txt`. The **release runner** exits 0 only on a valid candidate PASS and 1 on rejection. The single-pair CLI below has its own exit codes. The [Actions workflow](.github/workflows/release.yml) runs the suite and gates a faithful development fixture on pushes and PRs. Manual dispatch can demonstrate an intentionally failed run. Reports upload even on rejection. To gate real releases replace the fixture with your versioned candidate data and require the release job in branch protection. This demo does not configure branch protection or deploy a rewriter.

## Provisional benchmark and replay

[Full results and limitations](docs/provisional-results.md) · **AI-assisted labels, human review pending.** On 164 binary rows the rules passed zero of 30 proposed regressions, but deferred 84 rows and achieved 40.24% accuracy. Do not substitute the smaller development scores below. The original construction files and checksums are historical. Use only `data/provisional/` for this snapshot. Blinded sheets and keys stay local and separate. Annotators must not consult repository labels.

After installing the benchmark dependencies below, run from Git Bash. The offline MiniLM command needs previously cached weights.

```bash
python -m unittest discover
python -B experiments/check_freeze.py
export HF_HUB_OFFLINE=1 PYTHONIOENCODING=utf-8
python -B -m intentdiff.evaluate --data data/provisional/binary.jsonl --fit-data data/dev.jsonl --threshold 0.70 --minilm --out .cache/rerun.json
python -B experiments/report_mvp.py
```

The last command verifies snapshot checksums and summarizes the published predictions, leaving reruns separate. To repeat the optional local judge, use a disposable checkout without the existing judge output and run `python -B experiments/local_judge.py` with the pinned Ollama model already installed. A 420-second budget is checked between requests. The judge never receives labels. Generation checkpoints and audit steps are documented in [labeling guidelines](docs/holdout-labeling.md). The snapshot builder is a maintainer script using local annotation materials. Preserve the checkpoint and labels when reproducing scores.

## Free Gradio Space

Run `python prepare_space.py` once to assemble a clean `.cache/intentdiff-v2-space` folder. After review, create a separate Gradio Space using CPU Basic free hardware. Upload the contents of that folder including its README metadata, requirements, fixtures, data and intentdiff subfolders. No keys, model weights or benchmark files belong in the Space.

## Problem Statement

LLM-based query rewriters frequently introduce silent constraint regressions—such as altering numeric thresholds, flipping comparison operators, inverting require/exclude polarity, or dropping and adding filters—while preserving high surface or cosine similarity to the original user query. IntentDiff detects and classifies these semantic constraint regressions deterministically.

## Scope

- **Language & Domains**: English synthetic queries across travel, shopping, restaurants, local services, and jobs.
- **Architecture**: CPU-first Python 3.13 standard library core (`intentdiff/schema.py`).

## Decision Contract

- **PASS** requires at least one verifiable constraint, equivalent extracted constraints on both sides, and no detected uncertainty. The extractor can miss unfamiliar wording.
- **BLOCK**: One or more constraint regressions are detected (`VALUE_CHANGED`, `OP_CHANGED`, `POLARITY_FLIPPED`, `DROPPED`, or `ADDED`).
- **REVIEW** applies when the rules find no definite change and either detect uncertainty or find no verifiable constraints on either side. A confirmed change takes precedence.

## Release checks for shopping rewriters

Compare each version's rewrite against the same original with `python -m intentdiff.cli --method rules`. Keep the JSON for each pair. The comparison CLI now returns **0 for PASS, 1 for BLOCK and 3 for REVIEW**. Require a successful command and a PASS decision on every required comparison for automatic approval. A BLOCK stops release. A REVIEW requires human assessment. Treat errors and missing results as failures. The benchmark command reports metrics and its exit status only indicates whether evaluation ran successfully. Similarity baselines are for comparison only.

The rules recognize common exclusions, articles, multiword features, strict and inclusive limits and selected comparison symbols. They normalize Ah/mAh, kg/g, L/ml and explicit widths in m/cm/mm. Heights require explicit centimetres. Evidence retains the original wording. Duplicate filters compare once. Contradictory bounds or polarities require review unless an independent change is confirmed.

The parser covers a bounded vocabulary. It flags common unsupported currencies, material terms, fractional amounts, ranges and ambiguous lists. It can still miss unfamiliar requirements or abstain on model numbers. The catalogue preview covers only the sleeve filters described below.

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

This example deliberately exits 1 with **BLOCK**. The rewrite requires handles and drops the price cap. Slim leaves the confirmed matches and Carry and Pro enter. One product has unknown handle status. For the passing version, use the same original with `--rewrite 'Laptop sleeves below INR 2000 with no handles'`. No products enter or leave.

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

## Day 8 development results

| Rules | Correct | Unsafe passes | REVIEW | p50 / p95 per pair |
|---|---:|---:|---:|---:|
| [Development](results/dev_eval_day8_review.json) | 48/48 | 0/26 | 0/48 | 0.1342 / 0.2337 ms |
| [Reviewed pilot](results/pilot_eval_day8_review.json) | 23/24 | 0/8 | 1/24 | 0.3786 / 1.2959 ms |

The pilot informed changes to the rules. H03-v1 added a dollar range and received REVIEW against a proposed BLOCK. All four separate development REVIEW cases and six pilot REVIEW cases received REVIEW. These are development checks. The independent evaluation target remains 140 LLM-generated pairs.

With the CPU model cached, rerun from Git Bash using fresh output paths to preserve saved reports.

```bash
export HF_HUB_OFFLINE=1 PYTHONIOENCODING=utf-8
python -m intentdiff.evaluate --data data/dev.jsonl --fit-data data/dev.jsonl --threshold 0.70 --minilm --out results/dev_rerun.json
python -m intentdiff.evaluate --data data/pilot.jsonl --fit-data data/dev.jsonl --threshold 0.70 --minilm --out results/pilot_rerun.json
```

## Target Users

- Search and relevance engineers evaluating LLM query rewriters.
- ML platform teams gating query-rewriting pipelines against constraint-preservation regressions.
