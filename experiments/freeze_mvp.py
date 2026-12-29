"""Build the reviewed snapshot once, before scoring. Never overwrite history."""
from pathlib import Path
from hashlib import sha256
from html import escape
import json
import re
import sys

import generate_holdout as g
from check_freeze import check

D = Path("data/provisional")
g.RAW = D / "raw.jsonl"


def save(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def build():
    print(check())
    raw = g.read(g.RAW)
    assert raw[:176] == g.read("data/holdout_raw.jsonl") and len(raw) == 188
    g.screen(g.bank()[:94])
    refs = g.references()
    old = {x["id"]: x for f in ("holdout", "holdout_review", "holdout_quarantine")
           for x in g.read("data/"+f+".jsonl")}
    audit = {r["id"]:r for r in g.read("experiments/holdout_label_audit.jsonl")}
    extra = [
        ("PASS","Six napkin rings sold together."), ("PASS","A set preserves the bundle of six."),
        ("PASS","1.5L+ preserves minimum capacity."),
        ("REVIEW","Large may be descriptive of the minimum or an extra restriction."),
        ("PASS","Dates remain seedless."), ("PASS","Dates remain seedless."),
        ("PASS","Rechargeable, wrist strap and strict weight retained."),
        ("PASS","Rechargeable, wrist strap and strict weight retained."),
        ("PASS","Pedals excluded."), ("PASS","Pedals excluded."),
        ("BLOCK","Under excludes the allowed 9500 rupee endpoint."),
        ("BLOCK","Under excludes the allowed 9500 rupee endpoint.")]
    splits = {"binary":[], "review":[], "quarantine":[]}
    seen = {}
    key = json.loads(Path("experiments/holdout_human_review_key.json").read_text())
    page = Path("docs/holdout-human-review.html").read_text(encoding="utf8")
    template = re.search(r'<article id="B174">.*?</article>',page,re.S)[0]
    cards = []
    for i,(x,spec) in enumerate(zip(raw,g.request_plan(94),strict=True)):
        rid = x["id"]
        assert all(x[k]==v for k,v in spec.items())
        assert x["server"]["done_reason"]=="stop" and x["rewrite"].strip()
        assert sha256(x["rewrite"].encode()).hexdigest()==x["response_sha256"]
        norm = g.normalize(x["rewrite"])
        assert seen.setdefault(norm,x["group_id"]) == x["group_id"]
        score, ref = g.nearest(x["rewrite"],refs)
        if score >= .80:
            print("Overlap",rid,ref,score)
            assert x["group_id"]=="Q018"
        if i < 176:
            item = old[rid]
            assert x["response_sha256"] == audit[rid]["response_sha256"]
            if audit[rid]["action"]=="adjudicate":
                item.update(gold="REVIEW",reason=audit[rid]["group_note"])
        else:
            gold,reason = extra[i-176]
            item = {k:x[k] for k in ("original","rewrite","id","group_id","category","prompt_version")}
            item.update(gold=gold,reason=reason,domain="shopping",source="Local Ollama llama3:latest",
                        label_status="AI-assisted provisional; pending human review")
            bid = f"B{i-1}"
            key[bid] = rid
            values = iter([x["original"],x["rewrite"]])
            cards.append(re.sub(r"<p>.*?</p>",lambda _: "<p>"+escape(next(values))+"</p>",
                                template.replace("B174",bid).replace("Q042",x["group_id"])))
        assert all(item[k]==x[k] for k in ("id","original","rewrite","group_id"))
        dest = "quarantine" if x["group_id"]=="Q018" else "review" if item["gold"]=="REVIEW" else "binary"
        splits[dest].append(item)
    for name,rows in splits.items():
        with (D/(name+".jsonl")).open("x",encoding="utf8",newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row,ensure_ascii=False)+"\n")
        print(name,len(rows))
    save(Path("experiments/mvp_private_key.json"),key)
    page = page.replace("144 additional","156 additional").replace("</section>","\n".join(cards)+"</section>")
    with Path("docs/mvp-review.html").open("x",encoding="utf8",newline="\n") as f:
        f.write(page)
    save(D/"checksums.json",{p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(D.glob("*.jsonl"))})


if __name__=="__main__":
    if "--resume" in sys.argv:
        g.generate(94)
    else:
        build()
