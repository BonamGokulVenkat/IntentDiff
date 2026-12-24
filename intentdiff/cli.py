"""Command-line interface for comparing an original query and its rewrite."""

import argparse
import json

from intentdiff.baseline import compare_jaccard
from intentdiff.compare import compare


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare original and rewritten queries.")
    parser.add_argument("--original", required=True, help="Original user query.")
    parser.add_argument("--rewrite", required=True, help="Rewritten query.")
    parser.add_argument(
        "--method",
        choices=("rules", "jaccard"),
        default="rules",
        help="Comparison method (default: rules).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.70,
        help="Jaccard similarity threshold (default: 0.70).",
    )
    args = parser.parse_args()

    if args.method == "rules":
        decision = compare(args.original, args.rewrite)
    else:
        decision = compare_jaccard(args.original, args.rewrite, threshold=args.threshold)

    print(json.dumps(decision.to_dict(), indent=2))


if __name__ == "__main__":
    main()
