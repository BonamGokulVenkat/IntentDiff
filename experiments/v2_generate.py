"""Uses original transport, prompts, options and checkpoint verification."""
import ast
from pathlib import Path
import generate_holdout as g

FREEZE = "43443331a44fe339eb06d35d2ed5e1958fef8899"
RAW = Path("data/v2/raw.jsonl")
original_refs = g.references
original_plan = g.request_plan


def references():
    refs = original_refs()
    refs += [(x["id"],x[k]) for x in g.read("data/provisional/raw.jsonl")
             for k in ("original","rewrite")]
    tree = ast.parse(Path("tests/test_v2.py").read_text(encoding="utf8"))
    refs += [("probe",x.value) for x in ast.walk(tree)
             if isinstance(x,ast.Constant) and isinstance(x.value,str) and " " in x.value]
    return refs


def plan(n):
    for x in original_plan(n):
        for k in ("id","group_id"):
            x[k] = "V"+x[k][1:]
        yield x


g.FREEZE = FREEZE
g.BANK = Path(__file__).with_name("v2_bank.txt")
g.RAW = RAW
g.references = references
g.request_plan = plan
if __name__=="__main__":
    import sys
    RAW.parent.mkdir(exist_ok=True)
    g.generate(int(sys.argv[1]))
