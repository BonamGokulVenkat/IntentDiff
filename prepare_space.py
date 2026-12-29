"""Assemble only the files needed by the public inference demo."""
from pathlib import Path
from shutil import copyfile

out = Path(".cache/intentdiff-v2-space")
out.mkdir(parents=True, exist_ok=False)
for path in ("app.py","release_gate.py","data/catalogue.json",
             "intentdiff/__init__.py","intentdiff/schema.py","intentdiff/compare.py",
             "intentdiff/catalogue.py","intentdiff/extract.py","intentdiff/shopping.py",
             "fixtures/faithful.json","fixtures/regressed.json","fixtures/ambiguous.json"):
    (out/path).parent.mkdir(exist_ok=True)
    copyfile(path,out/path)
copyfile("requirements-demo.txt",out/"requirements.txt")
(out/"README.md").write_text("""---
title: IntentDiff
emoji: 🔍
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.34.0
python_version: "3.13"
app_file: app.py
---
Compare two shopping rewrites against the same customer request using local rules and fictional products.
Use synthetic examples only. No hosted model credentials are required.
""",encoding="utf8")
print(out)
