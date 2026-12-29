"""Check the Step 6 audit against source files. No evaluation or gate imports."""
from collections import Counter, defaultdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from check_freeze import check, FROZEN
from generate_holdout import RAW, read, references, nearest, normalize, request_plan, screen, bank


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return Path(path).read_text(encoding="utf8")


def main():
    print(check())
    for line in load("docs/holdout-audit.md").splitlines():
        if line.startswith(("- data/", "- experiments/")):
            file, expected = line[2:].split(" — ")
            require(sha256(Path(file).read_bytes()).hexdigest() == expected, file)
    raw = read(RAW)
    ledger = read("experiments/holdout_annotations.jsonl")
    audited = read("experiments/holdout_label_audit.jsonl")
    splits = {}
    for suffix, allowed in (("", {"PASS", "BLOCK"}), ("_review", {"REVIEW"}),
                            ("_quarantine", {"PASS", "BLOCK", "REVIEW"})):
        for row in read(f"data/holdout{suffix}.jsonl"):
            require(row["id"] not in splits and row["gold"] in allowed, row["id"])
            splits[row["id"]] = (suffix, row)
    require(len(raw) == len(splits) == 176, "Step 6 snapshot changed")
    screen(bank()[:88])
    refs = references()
    flags, excluded = set(), set()
    actions, counts, strata, complete = Counter(), Counter(), Counter(), Counter()
    unique, initial, exact, lookup = set(), set(), set(), {}
    maxima = defaultdict(float)
    outputs = defaultdict(set)
    for row, spec, prior, audit in zip(raw, request_plan(88), ledger, audited, strict=True):
        rid, gid = row["id"], row["group_id"]
        suffix, split = splits[rid]
        require(all(row[k] == v for k, v in spec.items()) and row["freeze"] == FROZEN, rid)
        require(all(split[k] == row[k] for k in ("original", "rewrite", "group_id", "category", "prompt_version")), rid)
        require(row["server"]["done_reason"] == "stop" and row["rewrite"].strip(), rid)
        require(audit["id"] == prior["id"] == rid and audit["group_id"] == gid, rid)
        require(prior["label"] == split["gold"] == audit["provisional"] and prior["reason"] == split["reason"], rid)
        require(sha256(row["rewrite"].encode()).hexdigest() == row["response_sha256"]
                == audit["response_sha256"] == prior["response_sha256"], rid)
        for k in ("original", "rewrite"):
            score, ref = nearest(row[k], refs)
            if score >= 0.8:
                flags.add(gid)
                print("Overlap", rid, k, ref, round(score, 4))
            if suffix != "_quarantine":
                maxima[k] = max(maxima[k], score)
        if suffix == "_quarantine":
            require(audit["action"] == "quarantined" and audit["audit"] == "QUARANTINE", rid)
            excluded.add(gid)
            continue
        lookup[rid] = row
        outputs[normalize(row["rewrite"])].add(gid)
        actions[prior["label"], audit["action"]] += 1
        counts[audit["audit"]] += 1
        pair = tuple(" ".join(row[k].casefold().split()) for k in ("original", "rewrite"))
        if suffix == "":
            initial.add(pair)
        if audit["action"] == "adjudicate":
            require(audit["audit"] == "REVIEW" and suffix == "", rid)
            print("Disputed", rid, prior["label"])
        else:
            require(audit["action"] == "upheld" and audit["audit"] == prior["label"], rid)
        if audit["audit"] in ("PASS", "BLOCK"):
            unique.add(pair)
            exact.add((row["original"], row["rewrite"]))
            complete[gid] += 1
            strata[row["category"]] += 1
    require(flags == excluded and not flags.intersection(r["group_id"] for r in lookup.values()), "Leakage")
    require(all(len(g) == 1 for g in outputs.values()), "Duplicate outputs across groups")
    key = json.loads(load("experiments/holdout_human_review_key.json"))
    original_key = json.loads(load("experiments/holdout_blind_key.json"))
    require(len(key) == len(lookup) and set(key.values()) == set(lookup), "Sheet coverage")
    require(all(key[k] == v for k, v in original_key.items()), "Sample changed")
    page = load("docs/holdout-human-review.html")
    require(page.count("<article ") == len(key), "Sheet size")
    for code, rid in key.items():
        entry = page.split(f'<article id="{code}">', 1)[1].split("</article>", 1)[0]
        require(all(escape(lookup[rid][k]) in entry for k in ("original", "rewrite", "group_id")), code)
        require('<option value=""></option>' in entry and 'selected' not in entry
                and '<textarea autocomplete="off"></textarea>' in entry, code)
    print("Checked", len(refs), "reference fields. Max retained similarities", dict(maxima))
    print(actions, counts, strata)
    print("Distinct before/after", len(initial), len(unique), "exact after", len(exact),
          "complete binary groups", sum(n == 2 for n in complete.values()))
    print("Sheet and original sample verified", len(key), len(original_key))


if __name__ == "__main__":
    main()
