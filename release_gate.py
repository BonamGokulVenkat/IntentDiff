"""Compare two rewrites against one original. Fail closed on missing or invalid evidence."""
import argparse
import json
from pathlib import Path
from intentdiff.compare import compare

FIELDS = ("original", "baseline", "candidate")


def assess(inputs):
    try:
        if not isinstance(inputs, dict) or set(inputs) != set(FIELDS):
            raise ValueError("Expected exactly original, baseline and candidate")
        for k in FIELDS:
            v = inputs[k]
            if not isinstance(v, str) or not v.strip() or len(v) > 2000 or "\0" in v:
                raise ValueError(f"{k} must contain 1–2000 characters of text")
        result = {}
        for version in FIELDS[1:]:
            d = compare(inputs["original"], inputs[version]).to_dict()
            if d["decision"] not in ("PASS", "BLOCK", "REVIEW"):
                raise RuntimeError("Unknown engine decision")
            if d["decision"] == "PASS" and (
                d["uncertainties"] or d["reasons"] or not d["source_constraints"]
                or not d["rewrite_constraints"]
            ):
                raise RuntimeError("Inconsistent PASS evidence")
            result[version] = d
        return dict(approved=result["candidate"]["decision"] == "PASS", inputs=inputs, **result)
    except ValueError as exc:
        return dict(approved=False, error=str(exc))
    except Exception as exc:
        return dict(approved=False, error="Comparison failed: " + type(exc).__name__)


def summary(result):
    lines = ["APPROVED" if result["approved"] else "REJECTED"]
    if "error" in result:
        return "\n".join(lines + [result["error"]])
    for k in FIELDS[1:]:
        d = result[k]
        lines.append(f"{k}: {d['decision']}")
        lines.extend(f"  {r['code']} | {r['message']}" for r in d["reasons"])
    return "\n".join(lines)


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate JSON key")
    return dict(items)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--out", type=Path, default=Path("release"))
    args = parser.parse_args()
    try:
        result = assess(json.loads(args.fixture.read_text(encoding="utf8"),object_pairs_hook=unique))
    except (OSError, ValueError, RecursionError):
        result = dict(approved=False,error="Unreadable or invalid JSON fixture")
    args.out.mkdir(exist_ok=True,parents=True)
    (args.out/"gate.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    (args.out/"gate.txt").write_text(summary(result)+"\n",encoding="utf8")
    print(summary(result))
    return 0 if result["approved"] else 1


if __name__=="__main__":
    raise SystemExit(main())
