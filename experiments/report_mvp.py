"""Summarize fixed predictions. Keep duplicate versions, plus a distinct-text sensitivity analysis."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import math
from generate_holdout import read

root = Path("data/provisional")
for name,digest in json.loads((root/"checksums.json").read_text()).items():
    assert sha256((root/name).read_bytes()).hexdigest()==digest
rows = read(root/"binary.jsonl")
report = json.loads(Path("results/provisional_eval.json").read_text())
assert report["threshold"]==.70 and Path(report["tfidf_fit_data"])==Path("data/dev.jsonl")
methods = {m:report[m]["predictions"] for m in ("rules","jaccard","tfidf_cosine","minilm")}
judge = Path("results/provisional_judge.jsonl")
if judge.exists():
    predictions = read(judge)
    print("Judge completion",len(predictions),"/",len(rows))
    if len(predictions)==len(rows):
        methods["llama3"] = predictions


def measures(sample):
    cells = Counter((x["gold"],x["pred"]) for x in sample)
    tn,fp,rp,fn,tp,rb = [cells[a,b] for a in ("PASS","BLOCK") for b in ("PASS","BLOCK","REVIEW")]
    p,b,n = tn+fp+rp,tp+fn+rb,len(sample)
    return dict(accuracy=(tp+tn)/n,balanced=(tn/p+tp/b)/2 if p*b else None,
                precision=tp/(tp+fp) if tp+fp else None,recall=tp/b if b else None,
                unsafe=fn/b if b else None,review=(rp+rb)/n,coverage=(n-rp-rb)/n,
                matrix=[[tn,fp,rp],[fn,tp,rb]])


def summarize(predictions):
    groups = defaultdict(list)
    distinct = {}
    scored = []
    for x,y in zip(rows,predictions,strict=True):
        assert x["id"]==y["id"] and x["gold"]==y.get("gold",x["gold"])
        assert y["pred"] in ("PASS","BLOCK","REVIEW")
        for k in ("original","rewrite"):
            assert x[k]==y.get(k,x[k])
        row = dict(x,pred=y["pred"])
        groups[x["group_id"]].append(row)
        distinct.setdefault(tuple(" ".join(x[k].casefold().split()) for k in ("original","rewrite")),row)
        scored.append(row)
    rng = random.Random(818)
    stats = defaultdict(list)
    for _ in range(2000):
        sample = [x for g in rng.choices(list(groups.values()),k=len(groups)) for x in g]
        for k,v in measures(sample).items():
            if k!="matrix" and v is not None:
                stats[k].append(v)
    ci = {k:[sorted(v)[int(len(v)*q)] for q in (.025,.975)] for k,v in stats.items()}
    times = sorted(r["latency_ms"] for r in predictions)
    paired = {v:measures([x for g in groups.values() if len(g)==2 for x in g if x["prompt_version"]==v])
              for v in ("v1","v2")}
    return dict(n=len(rows),groups=len(groups),primary=measures(scored),cluster_ci95=ci,
                distinct_n=len(distinct),distinct=measures(list(distinct.values())),paired=paired,
                latency_ms=dict(p50=times[math.ceil(.50*len(times))-1],p95=times[math.ceil(.95*len(times))-1]),
                errors=[r["id"] for r in scored if r["gold"]!=r["pred"]])


summary = {name:summarize(p) for name,p in methods.items()}
for m,s in summary.items():
    print(m,s["primary"]["matrix"],*[round(100*v,2) if v!=None else "-" for v in list(s["primary"].values())[:-1]],
          [round(100*v,1) for v in s["cluster_ci95"]["accuracy"]],s["latency_ms"],s["distinct"]["accuracy"])
Path("results/provisional_metrics.json").write_text(json.dumps(dict(
    status="AI-assisted provisional, no independent human review",api_usd=0,
    judge_completed=len(predictions) if judge.exists() else 0,
    axes="gold PASS/BLOCK by predicted PASS/BLOCK/REVIEW",methods=summary),indent=2)+"\n")
