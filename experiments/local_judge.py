"""Time-limited label-blind comparison, one independent request per row."""
from generate_holdout import api, MODEL, DIGEST, read
from pathlib import Path
import time
import json

schema = {"type":"object","properties":{"decision":{"type":"string","enum":["PASS","BLOCK","REVIEW"]}},
          "additionalProperties":False,"required":["decision"]}
instruction = ("Check whether a shopping rewrite preserves all explicit requirements, quantities, "
               "exclusions and price boundaries. PASS if equivalent, BLOCK if changed, added or "
               "dropped, REVIEW if genuinely ambiguous. Return a decision in JSON.\n")
if __name__ == "__main__":
    start = time.monotonic()
    assert any(m["digest"]==DIGEST and m["name"]==MODEL for m in api("tags")["models"])
    path = Path("results/provisional_judge.jsonl")
    rows = read("data/provisional/binary.jsonl")
    with path.open("x",encoding="utf8") as f:
        for x in rows:
            if time.monotonic()-start > 420:
                break
            prompt = instruction + json.dumps({k:x[k] for k in ("original","rewrite")},ensure_ascii=False)
            t = time.monotonic()
            y = api("generate",dict(model=MODEL,prompt=prompt,stream=False,format=schema,
                                    options=dict(temperature=0,num_predict=24,seed=8128)))
            ms = 1000*(time.monotonic()-t)
            assert y["done_reason"]=="stop"
            f.write(json.dumps(dict(id=x["id"],raw=y["response"],pred=json.loads(y["response"])["decision"],
                                    latency_ms=ms))+"\n")
            f.flush()
    print(len(read(path)),time.monotonic()-start)
