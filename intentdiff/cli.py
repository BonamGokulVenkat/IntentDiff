"""Command-line interface for comparing an original query and its rewrite."""

import argparse
import json

from intentdiff.baseline import MiniLMBaseline, compare_jaccard
from intentdiff.catalogue import preview
from intentdiff.compare import compare
from intentdiff.schema import DecisionLabel


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare original and rewritten queries.")
    parser.add_argument("--original", required=True, help="Original user query.")
    parser.add_argument("--rewrite", required=True, help="Rewritten query.")
    parser.add_argument(
        "--method",
        choices=("rules", "jaccard", "minilm"),
        default="rules",
        help="Comparison method (default: rules).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.70,
        help="Similarity threshold (default: 0.70).",
    )
    parser.add_argument("--catalogue", action="store_true", help="Preview synthetic laptop sleeves.")
    args = parser.parse_args()

    if args.method == "rules":
        decision = compare(args.original, args.rewrite)
    elif args.method == "minilm":
        try:
            decision = MiniLMBaseline().compare(args.original, args.rewrite, threshold=args.threshold)
        except (RuntimeError, OSError) as exc:
            parser.error(str(exc))
    else:
        decision = compare_jaccard(args.original, args.rewrite, threshold=args.threshold)

    output = decision.to_dict()
    if args.catalogue:
        output["catalogue"] = preview(args.original, args.rewrite)
    print(json.dumps(output, indent=2))
    # Only a verified PASS may let an automated comparison step succeed.
    return {DecisionLabel.PASS: 0, DecisionLabel.BLOCK: 1, DecisionLabel.REVIEW: 3}[decision.decision]


if __name__ == "__main__":
    raise SystemExit(main())
