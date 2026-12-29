"""Summaries and paired cluster bootstrap. No inference."""
import json
from collections import Counter, defaultdict
from pathlib import Path
import random
from generate_holdout import read

rows=read("data/v2/binary.jsonl")
v1,v2=[json.loads(Path(f"results/fresh_{v}.json").read_text()) for v in ("v1","v2")]
runs={"V1":v1["binary"]["rules"],"V2":v2["binary"]["rules"],
      **{k:v for k,v in v2["binary"].items() if k!="rules"}}
preds={}
for method,run in runs.items():
    p=run["predictions"]
    assert all(all(a[k]==b[k] for k in ("id","gold","original","rewrite")) for a,b in zip(rows,p,strict=True))
    preds[method]=[x["pred"] for x in p]
preds["majority"]=["PASS"]*len(rows)
groups=defaultdict(list)
distinct={}
for i,r in enumerate(rows):
    groups[r["group_id"]].append(i)
    distinct.setdefault(tuple(" ".join(r[k].casefold().split()) for k in ("original","rewrite")),i)


def score(method,idx):
    cells=Counter((rows[i]["gold"],preds[method][i]) for i in idx)
    tn,fp,rp,fn,tp,rb=[cells[a,b] for a in ("PASS","BLOCK") for b in ("PASS","BLOCK","REVIEW")]
    p,b=tn+fp+rp,fn+tp+rb
    assert p and b
    return dict(acc=(tn+tp)/(p+b),balanced=(tn/p+tp/b)/2,precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/b,faithful=tn/p,unsafe=fn/b,review=(rp+rb)/(p+b),coverage=1-(rp+rb)/(p+b),
                matrix=[[tn,fp,rp],[fn,tp,rb]])


rng=random.Random(818)
samples=[sum(rng.choices(list(groups.values()),k=len(groups)),[]) for _ in range(2000)]
result={}
bootstrap={}
for m in preds:
    primary=score(m,range(len(rows)))
    series=[score(m,s) for s in samples]
    bootstrap[m]=series
    intervals={}
    for k in list(primary)[:-1]:
        data=sorted(x[k] for x in series if x[k] is not None)
        if data:
            intervals[k]=[data[int(q*len(data))] for q in (.025,.975)]
    result[m]=dict(primary=primary,distinct=score(m,distinct.values()),ci95=intervals,
                   latency=runs[m]["latencies"] if m in runs else None)
    print(m,primary["matrix"],*[round(100*v,2) if v is not None else "-" for v in list(primary.values())[:-1]],
          [round(100*v,1) for v in intervals["acc"]],result[m]["latency"],result[m]["distinct"]["acc"])
delta={}
for k in list(primary)[:-1]:
    changes=sorted(b[k]-a[k] for a,b in zip(bootstrap["V1"],bootstrap["V2"]) if None not in (a[k],b[k]))
    delta[k]=[changes[int(q*len(changes))] for q in (.025,.975)]
print("delta",delta["acc"],delta["faithful"])
Path("results/fresh_metrics.json").write_text(json.dumps(dict(
    provisional=True,n=len(rows),distinct=len(distinct),groups=len(groups),methods=result,
    paired_delta_ci95=delta),indent=2)+"\n")
