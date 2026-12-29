"""Validate the raw checkpoint and provisional annotations. Never import the gate."""
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from generate_holdout import FREEZE, RAW, bank, nearest, normalize, read, references, request_plan, screen

LEDGER = Path("experiments/holdout_annotations.jsonl")
BINARY = Path("data/holdout.jsonl")
REVIEW = Path("data/holdout_review.jsonl")
BLIND = Path("data/holdout_blind.jsonl")
KEY = Path("experiments/holdout_blind_key.json")
AUDIT = Path("docs/holdout-audit.md")


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                    encoding="utf8", newline="\n")


def verify(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    raw, ledger = read(RAW), read(LEDGER)
    n = len(raw) // 2
    verify(n >= 70 and len(raw) == 2*n == len(ledger), "Incomplete groups or labels")
    screen(bank()[:n])
    refs = references()
    groups = defaultdict(list)
    counts = defaultdict(Counter)
    flags = defaultdict(list)
    all_rows = []
    nearest_by_type = defaultdict(list)
    seen_outputs = defaultdict(set)
    source = "AI-authored shopping request; local Ollama llama3:latest rewrite; AI-assisted provisional label"
    for row, ann, spec in zip(raw, ledger, request_plan(n), strict=True):
        rid = row["id"]
        verify(all(row[k] == v for k, v in spec.items()), rid + " plan drift")
        verify(row["local_model"]["digest"] == row["digest"], rid + " model mismatch")
        digest = hashlib.sha256(row["rewrite"].encode()).hexdigest()
        verify(row["response_sha256"] == ann["response_sha256"] == digest and ann["id"] == rid,
               rid + " annotation mismatch")
        verify(ann["label"] in {"PASS", "BLOCK", "REVIEW"} and ann["reason"].strip(), rid + " label")
        verify(row["rewrite"].strip() and row["server"]["done"], rid + " incomplete response")
        if row["server"].get("done_reason") == "length":
            verify(ann["label"] == "REVIEW", rid + " truncated")
        for key in ("original", "rewrite"):
            similarity, ref = nearest(row[key], refs)
            nearest_by_type[key].append((similarity, rid, ref))
            if similarity >= .8:
                flags[row["group_id"]].append(f"{rid} {key} vs {ref} ({similarity:.3f})")
        seen_outputs[normalize(row["rewrite"])].add(row["group_id"])
        item = {k: row[k] for k in ("id", "group_id", "category", "prompt_version", "original", "rewrite")}
        item.update(domain="shopping", source=source, gold=ann["label"], reason=ann["reason"],
                    label_status="AI-assisted provisional; pending human review")
        all_rows.append(item)
        groups[item["group_id"]].append(item)


    verify(all(len(ids) == 1 for ids in seen_outputs.values()), "Cross-group duplicate rewrite")
    quarantine = [dict(x, overlap_flags=flags[x["group_id"]]) for x in all_rows if x["group_id"] in flags]
    eligible = [x for x in all_rows if x["group_id"] not in flags]
    groups = {k: v for k, v in groups.items() if k not in flags}
    for item in eligible:
        counts[item["category"]][item["gold"]] += 1
    binary = [x for x in eligible if x["gold"] != "REVIEW"]
    review = [x for x in eligible if x["gold"] == "REVIEW"]
    verify(len(binary) >= 140, f"Only {len(binary)} binary rows; extend the prefix")
    verify(len({r["id"] for r in all_rows}) == 2*n, "Duplicate IDs")
    required = ("id", "domain", "category", "original", "rewrite", "gold", "reason", "source")
    for item in all_rows:
        verify(all(isinstance(item.get(k), str) and item[k].strip() for k in required),
               "Invalid dataset field " + item["id"])
    distinct = len({(x["original"], " ".join(x["rewrite"].casefold().split())) for x in binary})
    both = sum(all(r["gold"] != "REVIEW" for r in g) for g in groups.values())
    verify(distinct >= 140 and both >= 70, f"Extend prefix: {distinct} distinct, {both} complete")
    # One pair per sampled group. Shuffle independently of decisions, prompt and category.
    rng = random.Random(81517)
    subset = [rng.choice(groups[k]) for k in rng.sample(sorted(groups), 30)]
    blinded, keymap = [], {}
    for i, x in enumerate(subset, 1):
        blind_id = f"B{i:02}"
        blinded.append(dict(id=blind_id, original=x["original"], rewrite=x["rewrite"]))
        keymap[blind_id] = x["id"]
    write_jsonl(Path("data/holdout_quarantine.jsonl"), quarantine)
    write_jsonl(BINARY, binary)
    write_jsonl(REVIEW, review)
    write_jsonl(BLIND, blinded)
    KEY.write_text(json.dumps(keymap, indent=2) + "\n", encoding="utf8")
    same = sum(g[0]["rewrite"] == g[1]["rewrite"] for g in groups.values())
    mixed = sum(len({r["gold"] == "REVIEW" for r in g}) == 2 for g in groups.values())
    lines = ["# Provisional holdout construction audit", "",
             f"Frozen revision {FREEZE}. No gate predictions or human labels used.",
             f"Local {raw[0]['model']}, digest {raw[0]['digest']}. Ollama {raw[0]['ollama']['version']}.",
             f"{n} original groups, {len(raw)} raw responses, {len(binary)} binary rows, {len(review)} REVIEW.",
             f"{len(groups)} retained groups, {len(quarantine)} rows quarantined as whole groups.",
             f"{both} groups have two binary labels. {mixed} have one binary and one REVIEW.",
             f"{distinct} distinct binary text pairs after case folding and whitespace collapse, preserving numbers, symbols and word order.",
             f"{same} groups returned identical text under both prompts. All responses retained.",
             f"First and last response saved at {raw[0]['saved_utc']} and {raw[-1]['saved_utc']}.",
             f"Summed client generation time {sum(x['seconds'] for x in raw):.2f} seconds, excluding pauses between batches. No paid API.",
             "", "| Primary category | PASS | BLOCK | REVIEW |", "|---|---:|---:|---:|"]
    counts["Total"] = Counter(r["gold"] for r in eligible)
    for name, c in counts.items():
        lines.append(f"| {name} | {c['PASS']} | {c['BLOCK']} | {c['REVIEW']} |")
    for v in ("v1", "v2"):
        c = Counter(r["gold"] for r in eligible if r["prompt_version"] == v)
        lines.append(f"| {v} (all categories) | {c['PASS']} | {c['BLOCK']} | {c['REVIEW']} |")
    lines += ["", "## Leakage and integrity", "",
              f"Compared against {len(refs)} text fields from dev, review, pilot and pilot_review.",
              "No retained normalized exact or near matches flagged against those files. No duplicate normalized rewrite across groups.",
              "Screened original pairs within this bank at the same 0.80 threshold. Lexical screening cannot guarantee semantic independence.",
              "Highest reference similarities (max of token Jaccard and character sequence ratio) are listed below.", ""]
    for group, matches in flags.items():
        lines.append(f"- Quarantine {group} due to " + ", ".join(matches))
    lines.append("")
    lines.append("The Q018 drone request and D13 headphone request differ in product, but their rewrite and source share a short price template. Both Q018 versions are excluded. The helmet and raincoat requests share a negation frame but have different objects and exclusions. The tent and suitcase share a weight comparison but differ in product and limit.")
    lines.append("")
    for name, vals in nearest_by_type.items():
        for score, rid, ref in sorted(vals, reverse=True)[:3]:
            lines.append(f"- {name} {rid} vs {ref} at {score:.3f}")
    lines += ["", "## Sampling history", "",
              "Generated groups 1–70, then extended the ordered prefix to 78 and 79 for binary coverage. At 79 there were 141 binary rows but only 64 complete groups and 126 distinct case-folded binary pairs. Extended to 85, 87 and 88 for paired and distinct coverage. No score or class-balance criterion was used.",
              "", "## Review status", "",
              "AI-assisted decisions are provisional. Send only the blinded sample and annotator instructions for independent labeling.",
              "The sample uses seed 81517 and draws 30 distinct groups across all dispositions, then one prompt per group. No label balancing.",
              "Rows are clustered by original. Never split prompt siblings across train and test. For a paired version comparison use groups with both labels adjudicated.",
              "One local model, two prompts and AI-authored originals limit generalization. There is no human agreement estimate yet.",
              "", "## SHA-256 checksums", ""]
    for path in (RAW, LEDGER, BINARY, REVIEW, BLIND, KEY, Path("data/holdout_quarantine.jsonl")):
        lines.append(f"- {path.as_posix()} — {hashlib.sha256(path.read_bytes()).hexdigest()}")
    AUDIT.write_text("\n".join(lines) + "\n", encoding="utf8")
    print(n, counts["Total"])


if __name__ == "__main__":
    main()
