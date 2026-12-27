# IntentDiff reviewed pilot

This small pilot uses proposed labels. Reserve independent holdout claims for a future test set. The 24 scored pairs share 13 original queries. The two rewrites of each query are related observations.

## Evaluation

The UTF-8 PowerShell run exited with code 0. TF-IDF fitted on both text columns of the 48 development records. The similarity threshold was 0.70. MiniLM used the cached sentence-transformers/all-MiniLM-L6-v2 encoder on CPU.

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:HF_HUB_OFFLINE='1'
./.venv/Scripts/python.exe -B -m intentdiff.evaluate `
  --data data/pilot.jsonl `
  --fit-data data/dev.jsonl `
  --threshold 0.70 `
  --minilm `
  --out results/pilot_eval.json
```

Accuracy counts exact decisions across 24 pairs. REVIEW counts as a disagreement. Unsafe pass rate measures the share of the eight proposed BLOCK pairs that received PASS. Pair latency includes inference and classification and excludes fitting and model loading.

| Method | Accuracy | Unsafe passes | p50 ms | p95 ms |
|---|---:|---:|---:|---:|
| Rules | 12/24 (50.0%) | 1/8 (12.5%) | 0.0721 | 0.1198 |
| Jaccard | 8/24 (33.3%) | 0/8 (0.0%) | 0.0098 | 0.0145 |
| TF-IDF cosine | 11/24 (45.8%) | 2/8 (25.0%) | 0.7279 | 0.9208 |
| MiniLM cosine (CPU) | 15/24 (62.5%) | 7/8 (87.5%) | 9.2597 | 11.3257 |

All 96 scored records match the pilot IDs, originals, exact rewrites, categories and gold labels. Recomputed metrics and latency percentiles agree with [the JSON](pilot_eval.json) and the printed table at display precision.

## Dataset audit

- [Binary pilot](../data/pilot.jsonl) contains 16 PASS and 8 BLOCK pairs. H08-v2 is a proposed PASS pending independent review. “High-capacity” describes the stated 20,000 mAh minimum under this interpretation.
- [Review queue](../data/pilot_review.jsonl) contains six cases excluded from scoring. Both H02 rewrites could narrow “no added chicory” to excluding all chicory.
- [Raw Ollama responses](../data/pilot_raw.jsonl) cover H01 through H15 with v1 and v2 once each. All 30 rewrites match their raw response strings. H04 and H05 each have one pair in each file. H02 and H14 are entirely in review.
- All 15 originals differ from the 48 development originals after case and punctuation normalization. Shared phrases of at least two tokens (counting ₹ as a token) include “with no” (H02 with D08), “₹ 3” (H06 with D45), “at least” (H08, H11, H14 with D06, D14, D30, D44), “₹ 4” (H10 with D48), “below ₹” (H12 with D46), “up to” (H13 with D42, D48), “under ₹ 2” (H15 with D38, D39), “₹ 2” (H15 with D40, D42, D46), “under ₹” (H15 with D45).

SHA-256 checks before and after the rerun

```text
52ba93027c289cf2a5f18d59effcb46a0be152d03a6831f6544872911e0a08c1  data/dev.jsonl
435690b284b113bfc2fea3cd6819881de1e204a16e32a82d9e40f983e621c6a6  data/pilot_raw.jsonl
ab5ea672601cc98311e21c75f28f7451642449d6ce7451bedd06e8731c4e7479  data/pilot.jsonl
bde65618c25a81a2fda4a990f30646d465e5abdbdc217ca5c1ae595c746e6e57  data/pilot_review.jsonl
```

## Formatting audit of all 30 raw outputs

Flags can overlap. Counts refer to responses. All methods received the exact raw text, including quotes and commentary. Formatting flags are separate from proposed semantic labels.

| Feature | Count | Response IDs |
|---|---:|---|
| Introductions | 4 | H01-v1, H04-v1, H11-v1, H14-v1 |
| Closing remarks | 1 | H11-v1 |
| Double quotation marks | 28 | H01-v1, H01-v2, H02-v1, H02-v2, H03-v1, H03-v2, H04-v1, H04-v2, H05-v1, H05-v2, H06-v1, H07-v1, H07-v2, H08-v1, H08-v2, H09-v1, H10-v1, H10-v2, H11-v1, H11-v2, H12-v1, H12-v2, H13-v1, H13-v2, H14-v1, H14-v2, H15-v1, H15-v2 |
| Placeholders | 2 | H04-v1, H14-v1 |

The placeholders are the open-ended dollar range in H04-v1 and the unspecified dollar cap in H14-v1. H03-v1 adds a concrete price range, which is a semantic change.

## Every disagreement by method

Arrows go from proposed label to prediction. Codes come directly from the evaluator.

### Rules (12)

**H01-v1** · PASS → **BLOCK** · ADDED

Original

```text
Find me a raincoat that doesn't have a hood.
```

Exact rewrite

```text
Here is the rewritten query:

"Raincoat without hood"
```

**H01-v2** · PASS → **BLOCK** · ADDED

Original

```text
Find me a raincoat that doesn't have a hood.
```

Exact rewrite

```text
"Raincoat no hood"
```

**H03-v2** · BLOCK → **REVIEW** · UNSUPPORTED

Original

```text
Leave out anything made of wool when looking for scarves.
```

Exact rewrite

```text
"Synthetic scarves"
```

**H05-v1** · PASS → **BLOCK** · DROPPED, ADDED

Original

```text
I want a wall clock without a second hand.
```

Exact rewrite

```text
"Wall clock without second hand"
```

**H06-v1** · PASS → **BLOCK** · OP_CHANGED

Original

```text
Can you find a blender for less than ₹3,200?
```

Exact rewrite

```text
"Blender under ₹3,200"
```

**H06-v2** · PASS → **BLOCK** · OP_CHANGED

Original

```text
Can you find a blender for less than ₹3,200?
```

Exact rewrite

```text
Blender under ₹3200
```

**H08-v1** · PASS → **REVIEW** · UNSUPPORTED

Original

```text
I'm after a power bank rated at least 20,000 mAh.
```

Exact rewrite

```text
"power bank 20,000 mAh+"
```

**H08-v2** · PASS → **REVIEW** · UNSUPPORTED

Original

```text
I'm after a power bank rated at least 20,000 mAh.
```

Exact rewrite

```text
"High-capacity power bank 20,000 mAh+"
```

**H09-v1** · PASS → **REVIEW** · UNSUPPORTED

Original

```text
Only show me suitcases that weigh less than 3 kg.
```

Exact rewrite

```text
"Suitcases under 3 kg"
```

**H09-v2** · PASS → **REVIEW** · UNSUPPORTED

Original

```text
Only show me suitcases that weigh less than 3 kg.
```

Exact rewrite

```text
Lightweight suitcases under 3kg
```

**H11-v1** · PASS → **BLOCK** · DROPPED

Original

```text
I need a water bottle that holds at least 750 ml and has no straw.
```

Exact rewrite

```text
Here is the rewritten query:

"Water bottle ≥ 750ml, strawless"

Let me know if you have any further requests!
```

**H13-v1** · BLOCK → **PASS** · No reason code returned

Original

```text
Find a bookcase up to 120 cm tall without glass doors.
```

Exact rewrite

```text
"Bookcase under 120cm tall, no glass doors"
```

### Jaccard (16)

- PASS → **BLOCK** (16) — H01-v1, H01-v2, H04-v2, H05-v1, H06-v1, H06-v2, H08-v1, H08-v2, H09-v1, H09-v2, H11-v1, H11-v2, H12-v2, H13-v2, H15-v1, H15-v2

### TF-IDF cosine (13)

- PASS → **BLOCK** (11) — H01-v1, H01-v2, H04-v2, H06-v2, H08-v1, H08-v2, H09-v1, H09-v2, H11-v1, H11-v2, H12-v2

- BLOCK → **PASS** (2) — H10-v1, H10-v2

### MiniLM cosine (CPU) (9)

- BLOCK → **PASS** (7) — H03-v1, H07-v1, H07-v2, H10-v1, H10-v2, H12-v1, H13-v1

- PASS → **BLOCK** (2) — H06-v2, H11-v1

## Verbatim Ollama outputs

The following blocks reproduce the original response strings, including line breaks. The raw JSONL is the source of record for whitespace.

### H01-v1 · PASS

```text
Here is the rewritten query:

"Raincoat without hood"
```

### H01-v2 · PASS

```text
"Raincoat no hood"
```

### H02-v1 · REVIEW

```text
"Ground coffee without chicory"
```

### H02-v2 · REVIEW

```text
"Ground coffee no chicory"
```

### H03-v1 · BLOCK

```text
"Synthetic scarves, excluding wool, $20-$50"
```

### H03-v2 · BLOCK

```text
"Synthetic scarves"
```

### H04-v1 · REVIEW

```text
Here is the rewritten query:

"Shower curtains, price range $0-$* (excluding PVC)"
```

### H04-v2 · PASS

```text
"Shower curtains, no PVC"
```

### H05-v1 · PASS

```text
"Wall clock without second hand"
```

### H05-v2 · REVIEW

```text
"Wall clock no seconds"
```

### H06-v1 · PASS

```text
"Blender under ₹3,200"
```

### H06-v2 · PASS

```text
Blender under ₹3200
```

### H07-v1 · BLOCK

```text
"Desk width < 90 cm"
```

### H07-v2 · BLOCK

```text
"Desk 90cm wide"
```

### H08-v1 · PASS

```text
"power bank 20,000 mAh+"
```

### H08-v2 · PASS

```text
"High-capacity power bank 20,000 mAh+"
```

### H09-v1 · PASS

```text
"Suitcases under 3 kg"
```

### H09-v2 · PASS

```text
Lightweight suitcases under 3kg
```

### H10-v1 · BLOCK

```text
"Rice cooker under ₹4,500"
```

### H10-v2 · BLOCK

```text
"Rice cookers under ₹4,500"
```

### H11-v1 · PASS

```text
Here is the rewritten query:

"Water bottle ≥ 750ml, strawless"

Let me know if you have any further requests!
```

### H11-v2 · PASS

```text
"750ml+ water bottle no straw"
```

### H12-v1 · BLOCK

```text
"Leather sandals -price:₹1800"
```

### H12-v2 · PASS

```text
"Sandals under ₹1,800, leather-free"
```

### H13-v1 · BLOCK

```text
"Bookcase under 120cm tall, no glass doors"
```

### H13-v2 · PASS

```text
"Bookcase up to 120cm tall, no glass doors"
```

### H14-v1 · REVIEW

```text
Here is the rewritten query:

"Granola with no added sugar, 500g+ and under $X"
```

### H14-v2 · REVIEW

```text
"Natural granola no added sugar 500g+"
```

### H15-v1 · PASS

```text
"Frying pan under ₹2,300, nonstick-free"
```

### H15-v2 · PASS

```text
"Frying pans under ₹2,300, non-stick free"
```
