"""Run separately for v1 and v2 against the same snapshot, using a detached worktree."""
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

versions = {"v1":"310b3e163ae5fd172a0c6113d26380c66b1c1461","v2":"43443331a44fe339eb06d35d2ed5e1958fef8899"}
version = sys.argv[1]
root = Path(".cache/v1-reference" if version=="v1" else ".").resolve()
for name,digest in json.loads(Path("data/v2/manifest.json").read_text()).items():
    assert sha256(Path(name).read_bytes()).hexdigest()==digest
subprocess.run(["git","-C",str(root),"diff","--exit-code",versions[version],"--","intentdiff"],check=True)
sys.path.insert(0,str(root))
os.environ["HF_HUB_OFFLINE"]="1"
from intentdiff import evaluate
assert Path(evaluate.__file__).resolve().parents[1]==root
results = {}
for split in ("binary","substitutions"):
    rows=evaluate.load_dataset(f"data/v2/{split}.jsonl",allowed_gold={"PASS","BLOCK"})
    fit=evaluate.load_dataset("data/dev.jsonl",allowed_gold={"PASS","BLOCK"})
    methods=["rules"]
    if version=="v2" and split=="binary":
        methods.extend(["jaccard","tfidf_cosine","minilm"])
    results[split]={m:evaluate.evaluate_dataset(rows,m,.70,fit_rows=fit) for m in methods}
    for name,record in results[split].items():
        print(split,name,record["metrics"],record["latencies"])
with Path(f"results/fresh_{version}.json").open("x",encoding="utf8") as f:
    json.dump(dict(freeze=versions[version],threshold=.70,fit="data/dev.jsonl",**results),f,indent=2)
