"""Generate independent held-out rewrites. Run from the repo root. Standard library only."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.request
from datetime import datetime, timezone

FREEZE = "76bf75e8a5d2b8b4303c77bf4518988b5dba4e54"
MODEL = "llama3:latest"
DIGEST = "365c0bd3c000a25d28ddbf732fe1c6add414de7275464c4e4d1c3b5fcb5d8ad1"
RAW = Path("data/holdout_raw.jsonl")
BANK = Path(__file__).with_name("holdout_queries.txt")
PROMPTS = {
    "v1": "Turn the customer request into a concise shopping search query. Keep all explicit requirements, exclusions, quantities and exact numeric boundaries. Return only the search query.",
    "v2": "Write a short marketplace search for this shopper. Use popular product keywords, simplify the wording and focus on the most useful search terms. Return only the search query.",
}
CLIENT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def read(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines() if line.strip()]


def bank():
    return [line.split("|", 1) for line in BANK.read_text(encoding="utf8").splitlines()]


def references():
    return [(row["id"], row[key]) for name in ("dev", "review", "pilot", "pilot_review")
            for row in read(f"data/{name}.jsonl") for key in ("original", "rewrite")]


def normalize(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def nearest(text, refs):
    a = normalize(text)
    def score(candidate):
        b = normalize(candidate)
        left, right = set(a.split()), set(b.split())
        return max(difflib.SequenceMatcher(None, a, b).ratio(),
                   len(left & right) / max(1, len(left | right)))
    return max(((score(t), key) for key, t in refs), default=(0, ""))


def screen(queries):
    refs = references()
    for i, (_, query) in enumerate(queries, 1):
        score, key = nearest(query, refs)
        if score >= .80:
            raise ValueError(f"Check Q{i:03} against {key}: {score:.3f}")
        refs.append((f"Q{i:03}", query))


def api(route, body=None):
    payload = json.dumps(body, ensure_ascii=False).encode() if body else None
    req = urllib.request.Request("http://127.0.0.1:11434/api/" + route, payload,
                                 {"Content-Type": "application/json"})
    with CLIENT.open(req, timeout=150) as response:
        return json.load(response)


def request_plan(n):
    for i, (category, text) in enumerate(bank()[:n], 1):
        for v, instruction in PROMPTS.items():
            prompt = instruction + "\n\nCustomer request: " + text
            yield dict(id=f"Q{i:03}-{v}", group_id=f"Q{i:03}", original=text, category=category,
                       prompt_version=v, prompt=prompt, model=MODEL, digest=DIGEST, freeze=FREEZE,
                       options=dict(temperature=0, seed=8128, num_predict=96))


def generate(n):
    if not 70 <= n <= len(bank()):
        raise ValueError("Choose a complete prefix of at least 70 groups within the bank.")
    screen(bank()[:n])
    old = read(RAW) if RAW.exists() else []
    plan = list(request_plan(n))
    if len(old) > len(plan):
        raise ValueError("Use at least the existing group count")
    for prior, expected in zip(old, plan):
        if any(prior[k] != v for k, v in expected.items()):
            raise ValueError("Checkpoint mismatch: " + expected["id"])
    if len(old) == len(plan):
        print("Complete", len(old))
        return
    model = next(m for m in api("tags")["models"] if m["name"] == MODEL and m["digest"] == DIGEST)
    version = api("version")
    start = time.monotonic()
    with RAW.open("a", encoding="utf8", newline="\n") as out:
        for spec in plan[len(old):]:
            before = time.monotonic()
            result = api("generate", dict(model=MODEL, prompt=spec["prompt"], stream=False,
                                          options=spec["options"]))
            seconds = round(time.monotonic() - before, 5)
            rewrite = result.pop("response")
            result.pop("context", None)
            record = dict(spec, rewrite=rewrite, server=result, local_model=model, ollama=version,
                          seconds=seconds, saved_utc=datetime.now(timezone.utc).isoformat(),
                          response_sha256=hashlib.sha256(rewrite.encode()).hexdigest())
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            os.fsync(out.fileno())
            print(spec["id"], seconds, "session", round(time.monotonic()-start, 2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--groups", type=int, default=70)
    generate(parser.parse_args().groups)
