# Frozen benchmark · AI-assisted provisional labels

No independent human review has been completed. These are shopping rewrite checks on synthetic requests, not production safety estimates. The implementation remained at `76bf75e8a5d2b8b4303c77bf4518988b5dba4e54`. No rules or thresholds changed after scoring.

## Construction

Applied all five [audit referrals](holdout-label-quality.md) to a separate snapshot. Generated Q089–Q094 with the existing local Llama 3 digest, temperature 0, seed 8128 and both unchanged prompts. Twelve more responses took 33.27 seconds. Q090-v2 went to REVIEW because “Large” may add a size requirement. Both Q094 rewrites changed an inclusive ceiling to strict. Preserved all 188 exact outputs. Q018 remains the only quarantined group under the 0.80 lexical screen. Of 186 eligible rows, 22 are ambiguous and excluded from binary scoring. The [manifest](../data/provisional/checksums.json) was created before scoring.

164 scored rows comprise 134 PASS and 30 BLOCK, 92 original groups and 143 distinct pairs after case folding and whitespace normalization. 72 groups have both binary versions. The primary analysis includes every binary version. On complete groups, the proposed BLOCK count rises from 7/72 for v1 to 21/72 for v2. Rules blocked 4 and deferred 3 of those v1 regressions, then blocked 14 and deferred 7 of the v2 regressions. No causal claim follows from two prompts and one model.

## Measurements

All entries except latency are percentages. BLOCK is positive. REVIEW counts against accuracy and the corresponding class recall. Balanced accuracy averages PASS and BLOCK recall. Unsafe rate divides gold BLOCK predicted PASS by all gold BLOCK. Coverage is the non-REVIEW share.

| Method | Accuracy (95% group interval) | Balanced | Precision | Recall | Unsafe | REVIEW | Coverage | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rules | 40.24 (30.8–50.0) | 50.50 | 58.82 | 66.67 | 0 | 51.22 | 48.78 | 0.352 / 0.826 |
| Jaccard | 23.78 (17.0–31.1) | 53.36 | 19.35 | 100 | 0 | 0 | 100 | 0.023 / 0.035 |
| TF-IDF | 37.80 (29.8–46.0) | 59.35 | 21.88 | 93.33 | 6.67 | 0 | 100 | 2.322 / 3.828 |
| CPU MiniLM | 84.15 (78.0–89.5) | 57.96 | 83.33 | 16.67 | 83.33 | 0 | 100 | 22.697 / 62.595 |
| Local Llama 3 judge | 81.71 (74.4–88.0) | 68.11 | 50 | 46.67 | 53.33 | 0 | 100 | 1952.51 / 3015.10 |

Confusion rows below give predictions in PASS, BLOCK, REVIEW order. Distinct accuracy retains the first occurrence per normalized pair.

| Method | Gold PASS | Gold BLOCK | Distinct accuracy |
|---|---|---|---:|
| Rules | 46 / 14 / 74 | 0 / 20 / 10 | 41.96% |
| Jaccard | 9 / 125 / 0 | 0 / 30 / 0 | 25.17% |
| TF-IDF | 34 / 100 / 0 | 2 / 28 / 0 | 38.46% |
| MiniLM | 133 / 1 / 0 | 25 / 5 / 0 | 83.92% |
| Llama 3 | 120 / 14 / 0 | 16 / 14 / 0 | 81.12% |

The rules would approve only 46/164 candidates. They falsely blocked “unscented laundry detergent” (Q004) and “teapot -infuser” (Q001-v1), and deferred the price regression in Q094. MiniLM passed 25/30 regressions despite strong overall accuracy. Always predicting PASS would reach 81.71%. Jaccard rejected 125 faithful rewrites. Zero observed unsafe passes is weak evidence with just 30 correlated negatives. A bootstrap cannot infer unseen errors when the observed count is zero.

[Metrics and error IDs](../results/provisional_metrics.json) include 2,000 percentile bootstrap resamples of original groups with replacement, seed 818. Sibling versions stay together. Intervals are conditional on provisional labels. See [four-method predictions](../results/provisional_eval.json) and [local judge responses](../results/provisional_judge.jsonl). Threshold 0.70, TF-IDF fit only on development text. Pair times exclude fitting and model loading for the four-method run. Judge times include local HTTP and any cold start. Its 164 independent requests took 338.77 seconds and used only original and rewrite as variable prompt inputs. The same model generated and judged the rewrites, a potential bias. Runs overlapped on one machine so latency is indicative. Paid API spend was $0, excluding hardware and electricity.
