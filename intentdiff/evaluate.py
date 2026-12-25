"""Evaluation metrics, latency benchmarking, and CLI runner for IntentDiff."""

import argparse
import json
import math
from pathlib import Path
import time
from typing import Any

from intentdiff.baseline import TfidfCosineBaseline, compare_jaccard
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


def evaluate_dataset(
    rows: list[dict[str, Any]],
    method: str = "rules",
    threshold: float = 0.70,
) -> dict[str, Any]:
    """Evaluate a dataset using the specified method and record per-case latencies."""
    y_true: list[str] = []
    y_pred: list[str] = []
    latencies_ms: list[float] = []
    predictions: list[dict[str, Any]] = []

    tfidf_baseline: TfidfCosineBaseline | None = None
    if method == "tfidf_cosine":
        corpus = [text for row in rows for text in (row["original"], row["rewrite"])]
        tfidf_baseline = TfidfCosineBaseline().fit(corpus)

    for row in rows:
        t0 = time.perf_counter()
        if method == "rules":
            decision = compare(row["original"], row["rewrite"], case_id=row["id"])
        elif method == "jaccard":
            decision = compare_jaccard(
                row["original"],
                row["rewrite"],
                threshold=threshold,
                case_id=row["id"],
            )
        elif method == "tfidf_cosine":
            assert tfidf_baseline is not None
            decision = tfidf_baseline.compare(
                row["original"],
                row["rewrite"],
                threshold=threshold,
                case_id=row["id"],
            )
        else:
            raise ValueError(f"Unsupported evaluation method: {method!r}")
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
    parser = argparse.ArgumentParser(description="Evaluate IntentDiff rules vs Jaccard and TF-IDF baselines.")
    parser.add_argument("--data", required=True, help="Path to JSONL dataset.")
    parser.add_argument("--out", help="Optional path to write combined JSON results.")
    parser.add_argument("--threshold", type=float, default=0.70, help="Similarity threshold for baselines.")
    args = parser.parse_args()

    rows = load_dataset(args.data)
    rules_res = evaluate_dataset(rows, method="rules")
    jaccard_res = evaluate_dataset(rows, method="jaccard", threshold=args.threshold)
    tfidf_res = evaluate_dataset(rows, method="tfidf_cosine", threshold=args.threshold)

    sweep_thresholds = [0.60, 0.70, 0.80, 0.85]
    tfidf_sweep = [
        {
            "threshold": t,
            "metrics": evaluate_dataset(rows, method="tfidf_cosine", threshold=t)["metrics"],
        }
        for t in sweep_thresholds
    ]

    combined = {
        "dataset": str(args.data),
        "rules": rules_res,
        "jaccard": jaccard_res,
        "tfidf_cosine": tfidf_res,
        "tfidf_cosine_sweep": tfidf_sweep,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(combined, indent=2), encoding="utf-8")

    # Print 3-column comparison table
    rm = rules_res["metrics"]
    jm = jaccard_res["metrics"]
    tm = tfidf_res["metrics"]
    print(f"Dataset: {args.data} (N={rm['N']})")
    print(f"{'Metric':<20} {'Rules':>10} {'Jaccard':>10} {'TF-IDF':>10}")
    print("-" * 53)
    for key in (
        "accuracy_all",
        "precision_block",
        "recall_block_all",
        "coverage",
        "unsafe_pass_rate",
        "gate_capture",
    ):
        print(f"{key:<20} {_fmt_metric(rm[key]):>10} {_fmt_metric(jm[key]):>10} {_fmt_metric(tm[key]):>10}")
    print(
        f"{'p50_ms':<20} {rules_res['latencies']['p50_ms']:>10.4f} "
        f"{jaccard_res['latencies']['p50_ms']:>10.4f} {tfidf_res['latencies']['p50_ms']:>10.4f}"
    )
    print(
        f"{'p95_ms':<20} {rules_res['latencies']['p95_ms']:>10.4f} "
        f"{jaccard_res['latencies']['p95_ms']:>10.4f} {tfidf_res['latencies']['p95_ms']:>10.4f}"
    )

    # Print dev-only TF-IDF threshold sweep
    print("\nTF-IDF Cosine Threshold Sweep (dev-only):")
    print(f"{'Threshold':<12} {'Accuracy':>10} {'Precision':>10} {'Recall':>10} {'UnsafePass':>12}")
    print("-" * 58)
    for entry in tfidf_sweep:
        sm = entry["metrics"]
        print(
            f"{entry['threshold']:<12.2f} {_fmt_metric(sm['accuracy_all']):>10} "
            f"{_fmt_metric(sm['precision_block']):>10} {_fmt_metric(sm['recall_block_all']):>10} "
            f"{_fmt_metric(sm['unsafe_pass_rate']):>12}"
        )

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
