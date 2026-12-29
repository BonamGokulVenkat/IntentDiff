# Step 6 · AI label-quality review

**Do not evaluate yet.** The audit supports 135 distinct binary text pairs and 67 complete binary groups. The construction targets are 140 and 70 respectively. Keep the original splits intact pending human adjudication. This is a second AI reading by the same assistant with access to the provisional labels, not an independent human annotation or an agreement study.

## Scope and disposition

Read the paired raw texts in original group order, judged them against the labeling guide, and compared those judgments with the annotation ledger. All 174 eligible rows were examined across all seven categories and both prompts. Two rows in Q018 remain quarantined. The review used no IntentDiff predictions.

| Provisional | Examined | Upheld | Refer to adjudication |
|---|---:|---:|---:|
| PASS | 129 | 125 | 4 |
| BLOCK | 29 | 28 | 1 |
| REVIEW | 16 | 16 | 0 |
| Total | 174 | 169 | 5 |

Upheld REVIEW means that uncertainty remains. The audit view has 153 binary rows and 21 unresolved rows. The original data files still hold 158 binary and 16 REVIEW rows. Of the 153 supported binary rows, 141 are exact distinct pairs and 135 remain after case folding and whitespace collapse. Use the latter for the target. No punctuation, numeric signs or quotes were stripped for this count.

## Proposed adjudications

| Original ID | Previous | Proposed | Decision needed |
|---|---|---|---|
| Q017-v1 | BLOCK | REVIEW | The grinder request says below ₹4,299. The price range ₹0-₹4299 gives no explicit endpoint convention. Do not assume a closed interval. |
| Q024-v2 | PASS | REVIEW | Does a 16 jar spice rack unambiguously promise capacity for 16, or describe a kit containing jars? |
| Q029-v2 | PASS | REVIEW | Does “Two panel curtains per pack” count loose panels or describe curtain construction? |
| Q048-v2 | PASS | REVIEW | The original identifies tank volume. A bare 3.5 L humidifier rating leaves the measured property implicit. |
| Q068-v2 | PASS | REVIEW | Kitchen trash can is a category synonym. The question is whether foot pedal narrows foot operation to a specific mechanism. |

The [AI review ledger](../experiments/holdout_label_audit.jsonl) records each original version ID, group, response digest, previous decision, second reading, disposition and group note. Group notes refer to v1 then v2. No new gold labels were written.

## Interpretation rules used

- Strict limits exclude the endpoint. Inclusive phrases and a trailing plus include it. Q016 and Q049 lost equality. Q080-v1 introduced it. In Q015-v1 the plus sign alone changes the boundary, independently of what quantity one modifies.
- Bare fixed sizes differ from minima or maxima when the measured property is clear. A bare price can instead be search shorthand for a budget, hence Q012-v1 stays unresolved. A stated rupee denomination is explicit. No marketplace currency default was supplied, so dropping it counts as lost information in Q011-v2, Q017-v2, Q052-v2 and Q085-v2. Revisit this policy if a default is later documented.
- Generic plurals do not preserve a pair. The count alone does not preserve a physical roll in Q026-v2. A bundle of identical units and individual purchases may look the same in search shorthand. Keep Q059-v1, Q075-v2, Q078-v2 and Q082-v1 unresolved. Explicit count-per-pack wording is stronger. A six-piece set need not contain six cups.
- Q033-v2 and Q039-v2 lose explicit purity guarantees. This does not assert the resulting products are blends. A product synonym, changed word order or generic singular/plural does not add a filter. In Q023-v2, large modifies physical sketchbook size independently of the sheet count. In Q041-v2, lightweight may simply restate the given weight bound.
- Outer quotes, case, punctuation and thousands separators alone do not affect judgments. Preserve minus tokens, plus signs and comparison operators with semantic force. Raw responses and the original ledger are unchanged.

## Verification and next steps

The overlap screen used all 164 development and pilot reference fields including REVIEW. Q018-v1 vs D13 scored 0.8511 and both siblings remain excluded. Maximum retained similarity was 0.7111 for originals and 0.7246 for rewrites. No retained hits at 0.80 or normalized duplicate rewrites across groups. Lexical screening does not rule out all semantic similarities.

The frozen commit is `76bf75e8a5d2b8b4303c77bf4518988b5dba4e54`. From the repository root run `python -B experiments/check_freeze.py` to compare the index and worktree with its 20 tracked implementation, test, requirements and catalogue files. Run `python -B experiments/verify_label_audit.py` for the snapshot-specific checks including the seven original artifact checksums, plan and response integrity, ledger joins, overlap, counts and sheet fields. Neither command imports the application.

Give annotators only [the standalone review sheet](holdout-human-review.html). Open locally in a browser. The first 30 use the existing sample IDs. The remaining 144 were shuffled from sorted remaining IDs with seed 81603. No provisional labels or version IDs are included. Export before closing. Keep the mapping private. Have humans resolve disagreements and document the policy used before revising any labels.

If current dispositions stand, the best-case minimum addition is three fresh complete groups. Generate a buffer of six groups from the next unused bank entries, using both prompts unchanged. Apply the same overlap checks, blind labeling and audit before recounting. Count only distinct binary text pairs and retain all outcomes. Preserve the present snapshot and order. Do not rebuild from the old provisional ledger alone, as that would reinstate disputed rows. No new inference was performed during this audit.
