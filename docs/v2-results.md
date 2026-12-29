# V2 release review · retain V1 on main

**AI-assisted provisional judgments. No independent human annotations.** V1 is tagged `intentdiff-v1` (310b3e163ae5fd172a0c6113d26380c66b1c1461). V2 code and [protocol](v2-protocol.md) froze at 43443331a44fe339eb06d35d2ed5e1958fef8899 before the new bank was written. Both engines scored the same binary file. Neither was adjusted after scoring.

## Design

V1 compares typed numeric, location and feature constraints. V2 adds a bounded shopping vocabulary with product synonyms and inflections, color, material, purity, attributes, counts and package types. Identity extraction is enabled by the comparator. The catalogue still supports only its original sleeve filters. Recognized source spans supply verbatim evidence. Unclaimed tokens can add vocabulary and residual uncertainty. Conflicting requirements, ambiguous measurements and unsupported negation also defer. Exact strings use the same checks as paraphrases. A verified identity such as “ceramic mixing jug” supplies evidence even when there is no price. Unknown text alone cannot establish equivalence.

A confirmed change blocks before REVIEW. The release runner permits only a valid candidate PASS. No model dependencies were added to decisions. V2 matched 48/48 on the existing development split at 0.217/0.365 ms p50/p95. These are development checks.

## Fresh evidence

The fixed local Ollama prompts generated 200 rewrites from 100 new AI-authored originals, in batches of 90 then 10 groups. The first batch had at most 135 distinct binary pairs. All outputs were retained with the V2 freeze, model digest, options and prompt. No paid inference. Provisional judgments in the group ledger use P, B and R in prompt order. V010, V062 and V082 were quarantined as whole groups for lexical overlap with a probe or earlier bank. The 0.80 overlap screen cannot rule out semantic similarity. The 20 ambiguous rows were separated. The 174 binary rows represent 143 proposed PASS and 31 proposed BLOCK across 97 groups including 77 complete pairs of versions. There are 144 distinct case-folded, whitespace-normalized text pairs.

The [manifest](../data/v2/manifest.json) was recorded before evaluation. [V1 predictions](../results/fresh_v1.json), [V2 and similarity predictions](../results/fresh_v2.json) and [summary with all intervals](../results/fresh_metrics.json) are separate from V1 historical artifacts. TF-IDF was fit on development only. Similarity threshold 0.70. CPU MiniLM used cached weights. Pair latency includes inference and excludes fitting and loading.

| Method | Accuracy, 95% interval | Balanced | BLOCK precision | BLOCK recall | Faithful approval | Unsafe | REVIEW | Coverage | p50/p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1 | 36.78 [27.8,47.0] | 46.38 | 54.29 | 61.29 | 31.47 | 9.68 | 52.30 | 47.70 | 0.113/0.223 |
| V2 | 32.76 [24.7,41.5] | 52.77 | 59.09 | 83.87 | 21.68 | 0 | 56.90 | 43.10 | 0.255/0.462 |
| Jaccard | 21.26 [14.9,28.2] | 52.10 | 18.45 | 100 | 4.20 | 0 | 0 | 100 | 0.007/0.010 |
| TF-IDF | 40.80 [32.6,49.2] | 58.93 | 21.43 | 87.10 | 30.77 | 12.90 | 0 | 100 | 0.684/0.890 |
| MiniLM | 85.06 [79.5,90.3] | 58.06 | 100 | 16.13 | 100 | 83.87 | 0 | 100 | 9.435/10.958 |
| Always PASS | 82.18 [76.1,87.8] | 50 | undefined | 0 | 100 | 100 | 0 | 100 | n/a |

Percentages above. REVIEW counts as incorrect and reduces class recall. Balanced accuracy averages faithful approval and BLOCK recall. Unsafe means PASS among gold BLOCK. Intervals use 2,000 paired bootstrap draws of whole original groups, seed 818. The paired V2 minus V1 accuracy interval spans −14.5 to +6.9 percentage points. Faithful approval spans −21.3 to +2.6 points. These intervals do not include annotation uncertainty. No observed unsafe approvals cannot establish a zero population rate.

| Method | Gold PASS → PASS / BLOCK / REVIEW | Gold BLOCK → PASS / BLOCK / REVIEW | First distinct accuracy |
|---|---|---|---:|
| V1 | 45 / 16 / 82 | 3 / 19 / 9 | 40.28% |
| V2 | 31 / 18 / 94 | 0 / 26 / 5 | 35.42% |
| Jaccard | 6 / 137 / 0 | 0 / 31 / 0 | 23.61% |
| TF-IDF | 44 / 99 / 0 | 4 / 27 / 0 | 43.06% |
| MiniLM | 143 / 0 / 0 | 26 / 5 / 0 | 83.33% |
| Always PASS | 143 / 0 / 0 | 31 / 0 / 0 | 79.86% |

Eight separate substitution controls remained after removing both controls touching quarantined V010. V1 reviewed all eight, V2 blocked all eight. Each swapped product also changes attributes, so this is not an isolated measure of identity detection. The development mug-to-torch test isolates identity with a matching budget.

## Failure analysis

V2 blocked the added reusable requirement (V013-v2) and added steel material (V054-v2). It deferred the added “silent” attribute (V057-v2). V1 passed all three. Among faithful rewrites V2 recovered 16 approvals but lost 30 to REVIEW. “Desk fan” and “phone case” triggered multiple product roles. “I'm after” left unexplained vocabulary. The minus-orange syntax caused a false color reversal, and “100%” after linen appeared to drop purity. These errors remain in the frozen implementation.

V2 meets the observed unsafe and latency goals. It misses the 65% faithful approval and 30% maximum REVIEW goals. Keep the V1 deployment while requiring manual review for consequential changes. Address compound product heads and harmless request phrasing in a future development cycle with a new independent benchmark.
