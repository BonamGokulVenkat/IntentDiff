"""Day 8 local feasibility check. Run from the repo root with Python 3.13."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

MODEL = "llama3:latest"
BASE = "http://127.0.0.1:11434/api/"
CLIENT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
OPTIONS = {"temperature": 0, "num_predict": 384}
UNITS = {"feature": None, "battery_capacity": "mAh", "weight": "kg",
         "volume": "ml", "height": "cm", "budget": "INR"}
OPS = ["==", "<", "<=", ">", ">="]
PROPERTIES = {
    "field": {"type": "string", "enum": list(UNITS)},
    "op": {"type": "string", "enum": OPS},
    "value": {"type": "string"},
    "unit": {"enum": list(UNITS.values())},
    "polarity": {"type": "string", "enum": ["require", "exclude"]},
    "evidence": {"type": "string"},
}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "constraints": {"type": "array", "items": {
            "type": "object", "properties": PROPERTIES,
            "required": list(PROPERTIES), "additionalProperties": False}},
        "unresolved": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["constraints", "unresolved"],
}
PROMPT = """Extract every explicit shopping filter in the query. Ignore the product itself.
Return JSON with constraints and unresolved arrays. Each constraint has field, op, value,
unit, polarity and evidence. Use field battery_capacity for mAh, weight for kg, volume
for ml, height for cm, budget for INR. Numeric value is a decimal string without units
or commas. Preserve strict vs inclusive limits using <, <=, >, >= or ==. Numeric
polarity is require. For feature use ==, null unit, and the complete lowercase feature
noun phrase without an article. Use exclude for unwanted features (including -less),
require for wanted ones. Evidence must be an exact continuous substring of the query
including the comparison or negation and its object. Put unclear spans in unresolved.
Use [] for unresolved when clear. Do not invent filters. Query (JSON string):
"""


def feature(noun, evidence):
    return ("feature", "==", noun, None, "exclude", evidence)


def number(field, op, value, evidence):
    return (field, op, value, UNITS[field], "require", evidence)


# Manual targets, used only after generation. Accept longer evidence if still grounded.
CASES = [
    ("H01", "Find me a raincoat that doesn't have a hood.",
     [feature("hood", "doesn't have a hood")]),
    ("H05", "I want a wall clock without a second hand.",
     [feature("second hand", "without a second hand")]),
    ("H11-v1 phrase", "Water bottle ≥ 750ml, strawless",
     [number("volume", ">=", "750", "≥ 750ml"), feature("straw", "strawless")]),
    ("H08", "I'm after a power bank rated at least 20,000 mAh.",
     [number("battery_capacity", ">=", "20000", "at least 20,000 mAh")]),
    ("H09", "Only show me suitcases that weigh less than 3 kg.",
     [number("weight", "<", "3", "less than 3 kg")]),
    ("H11", "I need a water bottle that holds at least 750 ml and has no straw.",
     [number("volume", ">=", "750", "at least 750 ml"), feature("straw", "no straw")]),
    ("H13", "Find a bookcase up to 120 cm tall without glass doors.",
     [number("height", "<=", "120", "up to 120 cm tall"),
      feature("glass doors", "without glass doors")]),
    ("development variant", "Blender no less than INR 3200",
     [number("budget", ">=", "3200", "no less than INR 3200")]),
]
BOUNDS = {"no less than": ">=", "not less than": ">=", "at least": ">=", "≥": ">=",
          "less than": "<", "under": "<", "up to": "<=", "at most": "<=", "over": ">"}
MEASURE = re.compile(
    r"(?P<op>no less than|not less than|at least|≥|less than|under|up to|at most|over)\s*"
    r"(?P<currency>INR\s+)?(?P<num>\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>mAh|kg|ml|cm)?",
    re.I,
)


def grounded(c, query):
    evidence = c["evidence"]
    if not evidence.strip() or evidence not in query:
        return "evidence must be copied verbatim"
    if c["field"] == "feature":
        if c["op"] != "==" or c["polarity"] != "exclude":
            return "feature operator or polarity lacks support"
        noun = re.escape(c["value"])
        pattern = rf"\b(?:(?:without|no|doesn't have)\s+(?:an? )?{noun}|{noun}less)\b"
        if not re.search(pattern, evidence, re.I) or c["value"] in ("a", "an"):
            return "feature evidence must include the exclusion and its object"
        return None
    if c["polarity"] != "require" or not re.fullmatch(r"\d+(?:\.\d+)?", c["value"]):
        return "expected required numeric filter with unsigned decimal string"
    for match in MEASURE.finditer(query):
        unit = "INR" if match["currency"] else match["unit"]
        if (unit == c["unit"] and match.group().strip() in evidence
                and BOUNDS[match["op"].lower()] == c["op"]
                and Decimal(match["num"].replace(",", "")) == Decimal(c["value"])):
            return None
    return "check comparison, value and unit against the full source evidence"


def validate(obj, query):
    if not isinstance(obj, dict) or set(obj) != {"constraints", "unresolved"}:
        return ["expected constraints and unresolved only"]
    if not all(isinstance(v, list) for v in obj.values()):
        return ["both properties must be arrays"]
    errors = []
    if any(not isinstance(s, str) or not s.strip() or s not in query for s in obj["unresolved"]):
        errors.append("unresolved must contain exact source spans")
    if not obj["constraints"] and not obj["unresolved"]:
        errors.append("empty extraction")
    for i, c in enumerate(obj["constraints"]):
        if (not isinstance(c, dict) or set(c) != set(PROPERTIES)
                or any(not isinstance(c[k], str) or not c[k].strip() for k in PROPERTIES if k != "unit")
                or c["field"] not in UNITS or c["unit"] != UNITS[c["field"]]
                or c["op"] not in OPS or c["polarity"] not in ("require", "exclude")):
            errors.append(f"constraint {i}: invalid schema or field/unit combination")
            continue
        error = grounded(c, query)
        if error:
            errors.append(f"constraint {i}: {error}")
    return errors


def api(endpoint, timeout, payload=None):
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(BASE + endpoint, data=body, headers={"Content-Type": "application/json"})
    with CLIENT.open(req, timeout=timeout) as response:
        return json.load(response)


def attempt(prompt, query, timeout):
    start = time.monotonic()
    record = {"prompt": prompt, "json_valid": False, "errors": []}
    try:
        result = api("generate", timeout, dict(model=MODEL, prompt=prompt, format=SCHEMA,
                                              stream=False, options=OPTIONS))
        record["raw"] = result["response"]
        record["server"] = {k: v for k, v in result.items() if k not in ("context", "response")}
        obj = json.loads(record["raw"])
        record["json_valid"] = True
        record["errors"] = validate(obj, query)
        if not result.get("done") or result.get("done_reason") == "length":
            record["errors"].append("incomplete generation")
    except json.JSONDecodeError as exc:
        record["errors"] = [f"invalid JSON: {exc}"]
    except urllib.error.HTTPError as exc:
        record["errors"] = [f"HTTP {exc.code}: {exc.read().decode(errors='replace')}"]
    except (OSError, KeyError) as exc:
        record["errors"] = [str(exc)]
    record["seconds"] = round(time.monotonic() - start, 4)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/day8_llama3_extraction.json"))
    args = parser.parse_args()
    start = time.monotonic()
    models = api("tags", 5)["models"]
    model = next((m for m in models if m["name"] == MODEL), None)
    if not model:
        raise SystemExit("Local llama3:latest unavailable")
    report = dict(model=model, version=api("version", 5), options=OPTIONS, schema=SCHEMA,
                  started=datetime.now(timezone.utc).isoformat(), cases=[])
    with args.out.open("x", encoding="utf8") as out:
        for case_id, query, targets in CASES:
            prompt = PROMPT + json.dumps(query, ensure_ascii=False)
            attempts = []
            for _ in range(2):
                remaining = 900 - (time.monotonic() - start)
                if remaining <= 0:
                    break
                record = attempt(prompt, query, min(remaining, 120))
                attempts.append(record)
                print(case_id, len(attempts), record["seconds"], record["errors"],
                      repr(record.get("raw")), flush=True)
                if not record["errors"] or "raw" not in record:
                    break
                prompt += "\nPrevious answer: " + record["raw"] + "\nCorrect these issues: " + str(record["errors"])
            if not attempts:
                break
            expected = [dict(zip(PROPERTIES, target)) for target in targets]
            for record in attempts:
                record["correct"] = False
                if not record["errors"]:
                    obj = json.loads(record["raw"])
                    actual = Counter(tuple(c[k] for k in PROPERTIES if k != "evidence")
                                     for c in obj["constraints"])
                    record["correct"] = not obj["unresolved"] and actual == Counter(t[:-1] for t in targets)
            report["cases"].append(dict(id=case_id, query=query, expected=expected, attempts=attempts))
            report["elapsed_seconds"] = round(time.monotonic() - start, 4)
            out.seek(0)
            json.dump(report, out, ensure_ascii=False, indent=2)
            out.truncate()
            out.flush()
            if "raw" not in attempts[-1]:
                break


if __name__ == "__main__":
    main()
