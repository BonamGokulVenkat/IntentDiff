"""Evaluation metrics, latency benchmarking, and CLI runner for IntentDiff."""

import argparse
from functools import partial
import json
import math
from pathlib import Path
import time
from typing import Any

from intentdiff.baseline import MiniLMBaseline, TfidfCosineBaseline, compare_jaccard
from intentdiff.compare import compare
from intentdiff.dataset import load_dataset


def _safe_div(num: int, den: int) -> float | None:
    return num / den if den > 0 else None


def compute_metrics(y_true: list[str], y_pred: list[str]) -> dict[str, Any]:
    """Compute binary+REVIEW gate metrics with BLOCK as the positive class."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length.")

    n = len(y_true)
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == "BLOCK" and p == "BLOCK")
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == "PASS" and p == "PASS")
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == "PASS" and p == "BLOCK")
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == "BLOCK" and p == "PASS")

    review_gold_block = sum(1 for t, p in zip(y_true, y_pred) if t == "BLOCK" and p == "REVIEW")
    review_gold_pass = sum(1 for t, p in zip(y_true, y_pred) if t == "PASS" and p == "REVIEW")
    review_total = sum(1 for p in y_pred if p == "REVIEW")
    gold_block = sum(1 for t in y_true if t == "BLOCK")

    return {
        "N": n,
        "TP": tp,
        "TN": tn,
        "FP": fp,
        "FN": fn,
        "review_gold_block": review_gold_block,
        "review_gold_pass": review_gold_pass,
        "review_total": review_total,
        "accuracy_all": _safe_div(tp + tn, n),
        "precision_block": _safe_div(tp, tp + fp),
        "recall_block_all": _safe_div(tp, gold_block),
        "coverage": _safe_div(tp + tn + fp + fn, n),
        "unsafe_pass_rate": _safe_div(fn, gold_block),
        "gate_capture": _safe_div(tp + review_gold_block, gold_block),
    }


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = math.ceil((pct / 100.0) * len(sorted_vals)) - 1
    idx = max(0, min(idx, len(sorted_vals) - 1))
    return sorted_vals[idx]


def _fit_tfidf(fit_rows: list[dict[str, Any]] | None) -> TfidfCosineBaseline:
    if not fit_rows:
        raise ValueError("TF-IDF requires explicit development fit_rows.")
    corpus = [text for row in fit_rows for text in (row["original"], row["rewrite"])]
    return TfidfCosineBaseline().fit(corpus)


def evaluate_dataset(
    rows: list[dict[str, Any]],
    method: str = "rules",
    threshold: float = 0.70,
    *,
    fit_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate a dataset using the specified method and record per-case latencies."""
    y_true: list[str] = []
    y_pred: list[str] = []
    latencies_ms: list[float] = []
    predictions: list[dict[str, Any]] = []

    cosine_model = None
    if method == "rules":
        predict = compare
    elif method == "jaccard":
        predict = partial(compare_jaccard, threshold=threshold)
    elif method == "tfidf_cosine":
        cosine_model = _fit_tfidf(fit_rows)
    elif method == "minilm":
        cosine_model = MiniLMBaseline()
        cosine_model.load()  # Exclude download and construction from inference latency.
    else:
        raise ValueError(f"Unsupported evaluation method: {method!r}")

    for row in rows:
        t0 = time.perf_counter()
        if cosine_model is None:
            decision = predict(row["original"], row["rewrite"], case_id=row["id"])
        else:
            score = cosine_model.similarity(row["original"], row["rewrite"])
            decision = cosine_model.classify(score, threshold, row["id"])
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        y_true.append(row["gold"])
        y_pred.append(decision.decision.value)
        latencies_ms.append(elapsed_ms)
        predictions.append(
            {
                "id": row["id"],
                "category": row["category"],
                "gold": row["gold"],
                "pred": decision.decision.value,
                "original": row["original"],
                "rewrite": row["rewrite"],
                "reasons": [r.to_dict() for r in decision.reasons],
                "latency_ms": round(elapsed_ms, 4),
            }
        )

        if cosine_model is not None:
            predictions[-1]["cosine"] = score

    sorted_lat = sorted(latencies_ms)
    mean_ms = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0

    return {
        "method": method if method == "rules" else f"{method}_t{threshold:.2f}",
        "metrics": compute_metrics(y_true, y_pred),
        "latencies": {
            "p50_ms": round(_percentile(sorted_lat, 50), 4),
            "p95_ms": round(_percentile(sorted_lat, 95), 4),
            "mean_ms": round(mean_ms, 4),
        },
        "predictions": predictions,
    }


def _fmt_metric(val: float | None) -> str:
    return "N/A" if val is None else f"{val:.3f}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark independent rewrite checks.")
    parser.add_argument("--data", required=True, help="Binary JSONL to score.")
    parser.add_argument("--fit-data", type=Path, help="Development JSONL for TF-IDF.")
    parser.add_argument("--minilm", action="store_true", help="Also run the optional CPU encoder.")
    parser.add_argument("--out", help="Optional path to write combined JSON results.")
    parser.add_argument("--threshold", type=float, default=0.70, help="Similarity threshold for baselines.")
    args = parser.parse_args()

    dev = Path(__file__).resolve().parents[1] / "data" / "dev.jsonl"
    scoring_path = Path(args.data).resolve()
    if args.fit_data is None and scoring_path != dev:
        parser.error("Supply --fit-data data/dev.jsonl for separate evaluation.")
    fit_path = args.fit_data or dev
    if scoring_path != dev and fit_path.resolve() == scoring_path:
        parser.error("Use a separate development file for TF-IDF fitting.")
    rows = load_dataset(args.data, allowed_gold={"PASS", "BLOCK"})
    fit_rows = rows if scoring_path == dev == fit_path.resolve() else load_dataset(
        fit_path, allowed_gold={"PASS", "BLOCK"}
    )
    methods = ["rules", "jaccard", "tfidf_cosine"]
    if args.minilm:
        methods.append("minilm")
    try:
        results = {
            method: evaluate_dataset(rows, method, args.threshold, fit_rows=fit_rows)
            for method in methods
        }
    except (RuntimeError, OSError) as exc:
        parser.error(str(exc))

    combined = {
        "dataset": args.data,
        "tfidf_fit_data": str(fit_path),
        "threshold": args.threshold,
        "latency_scope": "Per pair, including inference, excluding fitting and model loading",
        **results,
    }
    if args.minilm:
        combined["minilm_model"] = MiniLMBaseline.model_id
    if scoring_path == dev:
        # Preserve the development sweep without exposing it on other inputs.
        scores = [p["cosine"] for p in results["tfidf_cosine"]["predictions"]]
        gold = [r["gold"] for r in rows]
        combined["tfidf_cosine_sweep"] = [
            {
                "threshold": t,
                "metrics": compute_metrics(gold, ["PASS" if s >= t else "BLOCK" for s in scores]),
            }
            for t in (0.60, 0.70, 0.80, 0.85)
        ]
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(combined, indent=2), encoding="utf-8")

    print(f"Dataset {args.data} (N={len(rows)}), TF-IDF fit on {fit_path}")
    print(f"Similarity threshold {args.threshold}. Pair latency includes inference, excludes loading and fitting.")
    print(f"{'Metric':<20}" + "".join(f"{name:>16}" for name in methods))
    for key in ("accuracy_all", "precision_block", "recall_block_all", "coverage",
                "unsafe_pass_rate", "gate_capture"):
        print(f"{key:<20}" + "".join(f"{_fmt_metric(r['metrics'][key]):>16}" for r in results.values()))
    for key in ("p50_ms", "p95_ms"):
        print(f"{key:<20}" + "".join(f"{r['latencies'][key]:>16.4f}" for r in results.values()))

    if "tfidf_cosine_sweep" in combined:
        print("\nDevelopment TF-IDF sweep (threshold, accuracy, unsafe pass rate)")
        for entry in combined["tfidf_cosine_sweep"]:
            metrics = entry["metrics"]
            print(f"{entry['threshold']:.2f}  {_fmt_metric(metrics['accuracy_all'])}  "
                  f"{_fmt_metric(metrics['unsafe_pass_rate'])}")

    rules_res = results["rules"]
    # Print failures or REVIEW cases for rules
    flagged = [
        p for p in rules_res["predictions"]
        if p["pred"] != p["gold"] or p["pred"] == "REVIEW"
    ]
    if flagged:
        print("\nRules Mismatches / REVIEW cases:")
        for p in flagged:
            print(f"  {p['id']} [{p['category']}] gold={p['gold']} pred={p['pred']}: {p['original']!r} -> {p['rewrite']!r}")


if __name__ == "__main__":
    main()
