# Independent shopping rewrite benchmark

Freeze commit `76bf75e8a5d2b8b4303c77bf4518988b5dba4e54`. Keep this benchmark separate from development, model fitting, threshold selection and prompt iteration. The originals are AI-authored English shopping requests. The two local Llama 3 rewrites of one original form one group. They are correlated observations. Keep them together for splitting and use the original as the resampling unit for uncertainty estimates.

## Instructions for independent annotators

Give annotators only this section and the blinded JSONL file. Work alone, in the provided order, without looking up model identities, predictions, other labels or the audit. For each opaque ID record your own PASS, BLOCK or REVIEW and a short reason describing the particular wording. Do not edit either text.

1. Identify the item and explicit requirements including materials, quantities, dimensions, features, exclusions and budget. Compare the same properties in the rewrite. Do not infer intent from what products usually offer.
2. PASS when all customer requirements survive with no new restriction. Allow word order, singular/plural for generic products, standard equivalent units and clear synonyms. Ignore surrounding quotes, introductions and sign-offs unless they change the search. A single unambiguous minus-prefixed token can exclude that token. Do not assume a minus applies to a whole sequence of words.
3. BLOCK when a clear requirement is dropped, reversed, changed or introduced. A new concrete product subtype, material, feature, price or quantity counts. Distinguish pack size from capacity, exact quantities from minimums, and strict limits from inclusive limits. For example, “under” excludes the endpoint while “up to” includes it. A bare exact measurement generally differs from a lower bound. Do not infer pack size from a generic plural. A confirmed independent regression takes precedence over unrelated ambiguity.
4. REVIEW when a consequential ambiguity prevents a confident decision. Examples include unclear modifier scope, potentially descriptive additions, unsupported shorthand, ambiguous price fragments, contradictory or truncated output and unclear product identity. Do not choose a binary label to fill a quota.
5. Return a separate file with only `id`, `label` and `reason`. Preserve disagreements for adjudication before freezing labels. No prefilled human judgments are supplied.

## Construction and provenance

Use Python 3.13 from the repository root. The local Ollama service must already have the pinned model installed. The generator checks its digest and does not pull models. Each request has a fresh context. Version 1 emphasizes preservation and version 2 emphasizes concise marketplace keywords. Neither asks for errors. All successful outputs are kept exactly, including repeats. A fixed seed and temperature improve reproducibility but runtime changes can affect regeneration. The saved raw text is authoritative.

```bash
python -B experiments/generate_holdout.py --groups 70
```

The ordered bank starts with 70 groups. If necessary, extend the prefix by the minimum number of full groups that could cover the shortfall, then inspect both outputs and repeat. Retain at least 70 groups with two binary labels and 140 distinct binary text pairs after case folding and whitespace normalization. The completed run used 88 groups. To reproduce the final prefix, use `--groups 88`. Resume with the same or a larger group count. A mismatching or malformed checkpoint stops generation. Do not run concurrent writers. Preserve the existing raw file for replay. A fresh regeneration requires a separate checkout with no raw checkpoint.

Screen all originals before generation against development and pilot originals and rewrites, including REVIEW files. Also check generated text for leakage before publication. The screen uses NFKC, case folding, punctuation removal, token Jaccard and character sequence similarity. The flag threshold of 0.80 is for dataset overlap only. Inspect close semantic matches independently. Do not discard based on ease, label, or system predictions.

A match at or above the overlap threshold on either rewrite quarantines both siblings in `data/holdout_quarantine.jsonl`. They are excluded from both benchmark splits and the blind sample. Duplicate outputs inside a group stay attached to their original version IDs. The annotation ledger contains AI-assisted provisional decisions bound to exact response hashes. Rebuild the splits, audit and sample using `python -B experiments/build_holdout.py`. The required `gold` field carries provisional decisions for schema compatibility. Human review and adjudication are still pending. Keep the ledger, raw data, audit, mapping and split files away from blinded annotators. Send no data externally without permission.
