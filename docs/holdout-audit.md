# Provisional holdout construction audit

Frozen revision 76bf75e8a5d2b8b4303c77bf4518988b5dba4e54. No gate predictions or human labels used.
Local llama3:latest, digest 365c0bd3c000a25d28ddbf732fe1c6add414de7275464c4e4d1c3b5fcb5d8ad1. Ollama 0.40.26.
88 original groups, 176 raw responses, 158 binary rows, 16 REVIEW.
87 retained groups, 2 rows quarantined as whole groups.
72 groups have two binary labels. 14 have one binary and one REVIEW.
140 distinct binary text pairs after case folding and whitespace collapse, preserving numbers, symbols and word order.
12 groups returned identical text under both prompts. All responses retained.
First and last response saved at 2026-12-28T17:24:02.357164+00:00 and 2026-12-28T17:31:46.090745+00:00.
Summed client generation time 362.34 seconds, excluding pauses between batches. No paid API.

| Primary category | PASS | BLOCK | REVIEW |
|---|---:|---:|---:|
| exclusion | 23 | 0 | 3 |
| price | 11 | 11 | 2 |
| quantity | 16 | 5 | 3 |
| material | 23 | 2 | 1 |
| measurement | 13 | 7 | 4 |
| compound | 19 | 4 | 3 |
| paraphrase | 24 | 0 | 0 |
| Total | 129 | 29 | 16 |
| v1 (all categories) | 73 | 7 | 7 |
| v2 (all categories) | 56 | 22 | 9 |

## Leakage and integrity

Compared against 164 text fields from dev, review, pilot and pilot_review.
No retained normalized exact or near matches flagged against those files. No duplicate normalized rewrite across groups.
Screened original pairs within this bank at the same 0.80 threshold. Lexical screening cannot guarantee semantic independence.
Highest reference similarities (max of token Jaccard and character sequence ratio) are listed below.

- Quarantine Q018 due to Q018-v1 rewrite vs D13 (0.851)

The Q018 drone request and D13 headphone request differ in product, but their rewrite and source share a short price template. Both Q018 versions are excluded. The helmet and raincoat requests share a negation frame but have different objects and exclusions. The tent and suitcase share a weight comparison but differ in product and limit.

- original Q009-v2 vs H01-v2 at 0.711
- original Q009-v1 vs H01-v2 at 0.711
- original Q053-v2 vs H14-v2 at 0.685
- rewrite Q018-v1 vs D13 at 0.851
- rewrite Q041-v2 vs H09-v2 at 0.725
- rewrite Q015-v2 vs D31 at 0.706

## Sampling history

Generated groups 1–70, then extended the ordered prefix to 78 and 79 for binary coverage. At 79 there were 141 binary rows but only 64 complete groups and 126 distinct case-folded binary pairs. Extended to 85, 87 and 88 for paired and distinct coverage. No score or class-balance criterion was used.

## Review status

AI-assisted decisions are provisional. Send only the blinded sample and annotator instructions for independent labeling.
The sample uses seed 81517 and draws 30 distinct groups across all dispositions, then one prompt per group. No label balancing.
Rows are clustered by original. Never split prompt siblings across train and test. For a paired version comparison use groups with both labels adjudicated.
One local model, two prompts and AI-authored originals limit generalization. There is no human agreement estimate yet.

## SHA-256 checksums

- data/holdout_raw.jsonl — 271e45905613f991cc37b1a56614a434a89996426e3a595511b7c2ad2f4a55f6
- experiments/holdout_annotations.jsonl — 19f87f9c5aaa873045bfa7326769dd039c0d20bda1d8cf2beea29a3748a603f7
- data/holdout.jsonl — fb596c5da38723efd581aceaf484065d61504205c72f9c21f2f26bff9a0ba209
- data/holdout_review.jsonl — c0358687d658c49d42ac2278b17686b8c43f377a074ea477d24654c8f4b621dd
- data/holdout_blind.jsonl — 7af6f832a9f54c8a4b3b3d1936c378ed29acae7efb2d67c097f126fe3fbecf6c
- experiments/holdout_blind_key.json — 0f7ba42c9d0d8367a19884424027c57eb405cc2dcb9141130bbb7c277237d090
- data/holdout_quarantine.jsonl — dfb1b8e383fa655f17f2d05b13ede09a1cb459aa7d0241d7ec0a05bc2f538c67
