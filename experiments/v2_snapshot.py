"""Independent of either engine. Run with --freeze only once after labeling."""
import sys
from collections import Counter
from hashlib import sha256
import json
from v2_generate import g, RAW, plan, references

root = RAW.parent
raw = g.read(RAW)
notes_file = g.Path("experiments/v2_labels.txt")
notes = notes_file.read_text(encoding="utf8").splitlines()
assert len(raw)==2*len(notes)
refs = references()
seen = {}
excluded = {}
rows = []
for i,(x,spec) in enumerate(zip(raw,plan(len(notes)),strict=True)):
    assert all(x[k]==v for k,v in spec.items())
    assert x["server"]["done_reason"]=="stop"
    assert sha256(x["rewrite"].encode()).hexdigest()==x["response_sha256"]
    group = x["group_id"]
    if i%2==0:
        s,key = g.nearest(x["original"],refs)
        if s>=.8:
            excluded[group]=[key,s]
        refs.append((group,x["original"]))
    normalized=g.normalize(x["rewrite"])
    if seen.setdefault(normalized,group)!=group:
        excluded[group]=[seen[normalized],1]
    if normalized!=g.normalize(x["original"]):
        s,key=g.nearest(x["rewrite"],[p for p in refs if not p[0].startswith("V")])
        if s>=.8:
            excluded[group]=[key,s]
    labels,reason=notes[i//2].split(" ",1)
    item={k:x[k] for k in ("id","original","rewrite","category","group_id","prompt_version")}
    item.update(gold=dict(P="PASS",B="BLOCK",R="REVIEW")[labels[i%2]],reason=reason,
                source="Local llama3:latest; group note in v1/v2 order",domain="shopping",
                label_status="AI-assisted provisional; no human verification")
    rows.append(item)

splits={name:[] for name in ("binary","review","quarantine","substitutions")}
for row in rows:
    if row["group_id"] in excluded:
        row["overlap"]=excluded[row["group_id"]]
        splits["quarantine"].append(row)
    else:
        splits["review" if row["gold"]=="REVIEW" else "binary"].append(row)
for i in range(10):
    a,b=rows[2*i],rows[2*((i+1)%10)]
    if a["group_id"] in excluded or b["group_id"] in excluded:
        continue
    splits["substitutions"].append(dict(a,id=f"S{i+1:02}",rewrite=b["rewrite"],donor=b["id"],
        gold="BLOCK",reason="Controlled cross-product substitution; not a natural rewrite."))
binary=splits["binary"]
unique=len({tuple(" ".join(x[k].casefold().split()) for k in ("original","rewrite")) for x in binary})
both=sum(n==2 for n in Counter(x["group_id"] for x in binary).values())
print(excluded,{k:len(v) for k,v in splits.items()},Counter(x["gold"] for x in binary),unique,both)
if "--freeze" in sys.argv:
    assert unique>=140 and both>=70
    for name,items in splits.items():
        with (root/(name+".jsonl")).open("x",encoding="utf8",newline="\n") as f:
            for item in items:
                f.write(json.dumps(item,ensure_ascii=False)+"\n")
    with (root/"manifest.json").open("x",encoding="utf8") as f:
        json.dump({p.as_posix():sha256(p.read_bytes()).hexdigest() for p in
                   [*sorted(root.glob("*.jsonl")),notes_file,g.BANK.relative_to(g.Path.cwd())]},f,indent=2)
