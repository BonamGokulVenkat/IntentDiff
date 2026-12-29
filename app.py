"""Local Gradio demo. The rules and catalogue run in-process."""
import os
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
from html import escape
import json
from pathlib import Path

import gradio as gr
from release_gate import FIELDS, assess
from intentdiff.catalogue import preview

CSS = """
.gradio-container {max-width:1150px!important;margin:auto!important}
.hero{background:#102c38;color:white;padding:28px 32px;border-radius:18px}
.hero h1{font:700 36px/1.1 system-ui!important;color:white!important;margin:8px 0!important}
.hero span{letter-spacing:2px;font-size:12px;color:#8ae9d4;font-weight:bold}
.verdict,.card{padding:18px;border-radius:14px;border:1px solid #cbd5df;margin:8px 0}
.verdict{font:700 19px system-ui}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.card{background:#f7fafb;color:#173646;overflow-wrap:anywhere;line-height:1.6}
.card strong,.card div{color:inherit}
.card small{color:#486574;letter-spacing:.08em}
.tag{padding:4px 10px;border-radius:8px;font-weight:700}
.PASS{background:#ccf5e8;color:#075543}
.BLOCK{background:#ffe0dd;color:#922d2c}
.REVIEW{background:#ffedba;color:#6a4905}
.fact{border-top:1px solid #d2dce1;margin-top:10px;padding-top:8px}
@media(max-width:700px){.grid{grid-template-columns:1fr;gap:0}.hero{padding:18px}}
"""


def examples():
    root = Path(__file__).parent / "fixtures"
    return [json.loads((root/f"{name}.json").read_text(encoding="utf8"))
            for name in ("faithful","regressed","ambiguous")]


def facts(items):
    return "".join(
        f'<div class="fact"><strong>{escape(c["field"])} · {escape(c["polarity"])}</strong> '
        f'{escape(c["op"])} {escape(str(c["value"]))} {escape(c["unit"] or "")}'
        f'<br>“{escape(c["evidence"])}”</div>' for c in items
    ) or "No supported filters"


def render(original, baseline, candidate):
    inputs = dict(zip(FIELDS,(original,baseline,candidate)))
    result = assess(inputs)
    if "error" in result:
        return '<div class="verdict BLOCK">Release rejected · '+escape(result["error"])+'</div>'
    status = result["candidate"]["decision"]
    title = {"PASS":"Release approved","BLOCK":"Release rejected","REVIEW":"Release paused · human review required"}
    output = f'<div class="verdict {status}">{title[status]} · {status}</div>'
    output += '<div class="card"><small>ORIGINAL EVIDENCE</small>'+facts(result["candidate"]["source_constraints"])+'</div>'
    output += '<div class="grid">'
    for k in FIELDS[1:]:
        d = result[k]
        label = d["decision"]
        output += f'<div class="card"><small>{k.upper()}</small> &nbsp; <span class="tag {label}">{label}</span>'
        for r in d["reasons"]:
            output += f'<div class="fact"><strong>{escape(r["code"])}</strong> · {escape(r["message"])}</div>'
        if d["uncertainties"]:
            output += '<div class="fact">Unresolved · ' + escape(" / ".join(d["uncertainties"])) + '</div>'
        output += facts(d["rewrite_constraints"])
        impact = preview(original,inputs[k])
        output += '<div class="fact"><small>CATALOGUE IMPACT</small></div>'
        if impact["original"]["unsupported"] or impact["rewrite"]["unsupported"]:
            output += "Unknown · preview supports sleeve category, handles and INR prices only."
        else:
            for field in ("entered","left"):
                output += f'<div>{field.title()} · {escape(", ".join(impact[field]) or "None")}</div>'
            output += '<div>Unknown after rewrite · '+escape(", ".join(impact["rewrite"]["unknown"]) or "None")+'</div>'
        output += '</div>'
    return output+'</div>'


def build():
    samples = examples()
    with gr.Blocks(title="IntentDiff | Release check") as demo:
        gr.HTML('<div class="hero"><span>SHOPPING SEARCH &nbsp; / &nbsp; RELEASE CHECK</span>'
                '<h1>IntentDiff V2</h1>Catch a lost price limit or reversed exclusion before a rewrite changes what shoppers see.</div>')
        gr.Markdown("### Try a release scenario")
        with gr.Row():
            buttons = [gr.Button(x) for x in ("Faithful rewrite","Dropped price + reversed handles","Ambiguous location")]
        original = gr.Textbox(label="Original customer query",value=samples[1]["original"])
        with gr.Row():
            base = gr.Textbox(label="Baseline · v1",value=samples[1]["baseline"])
            candidate = gr.Textbox(label="Candidate · v2",value=samples[1]["candidate"])
        run = gr.Button("Compare versions and check release",variant="primary")
        boxes = [original,base,candidate]
        out = gr.HTML(render(*(samples[1][k] for k in FIELDS)))
        for button, sample in zip(buttons,samples):
            def load_sample(sample=sample):
                values = [sample[k] for k in FIELDS]
                return (*values,render(*values))
            button.click(load_sample,outputs=boxes+[out],api_name=False)
        for box in boxes:
            box.input(lambda: "Inputs changed. Run the check again.",outputs=out,api_name=False)
        run.click(render,boxes,out,api_name="check_release")
        gr.Markdown("**Release policy** · Both versions are checked against the original. Only a candidate PASS permits approval. "
                    "BLOCK and REVIEW stop release. Checks known products, colors, materials, packs and limits. Unfamiliar wording can be missed or deferred. "
                    "The five-product sleeve catalogue is synthetic and separate from the decision. No external search.")
    return demo


if __name__=="__main__":
    build().launch(css=CSS,theme=gr.themes.Soft(primary_hue="teal"),share=False)
