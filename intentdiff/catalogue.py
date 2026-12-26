"""Three-state filtering over a synthetic catalogue of laptop sleeves."""

import json
import operator
from pathlib import Path

from intentdiff.extract import extract
from intentdiff.schema import Constraint

CATALOGUE = Path(__file__).resolve().parents[1] / "data" / "catalogue.json"
PRICE_OPS = {
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    ">": operator.gt,
    ">=": operator.ge,
}


def _matches(product: dict, constraint: Constraint) -> bool | None:
    if constraint.field == "category":
        category = product.get("category")
        if not isinstance(category, str) or not category.strip():
            return None
        return category == constraint.value
    if constraint.field == "budget":
        price = product.get("price_inr")
        if type(price) is not int or price < 0:
            return None
        return PRICE_OPS[constraint.op](price, constraint.value)
    handles = product.get("handles")
    if not isinstance(handles, bool):
        return None
    return handles == (constraint.polarity == "require")


def _classify(query: str, products: list[dict]) -> dict:
    result = extract(query)
    unsupported = list(result.unresolved)
    if not any(c.field == "category" for c in result.constraints):
        unsupported.append("Expected laptop sleeve category")

    # Reject unparsed modifiers even when another filter was recognized.
    remainder = query
    for c in result.constraints:
        if c.field not in {"category", "budget"} and not (
            c.field == "feature" and c.value == "handles"
        ):
            unsupported.append(c.evidence)
        remainder = remainder.replace(c.evidence, " ", 1)
    if remainder.strip(" \t\r\n,"):
        unsupported.append(remainder.strip())

    groups = {
        "matches": [],
        "excluded": [],
        "unknown": [],
        "unsupported": list(dict.fromkeys(unsupported)),
    }
    for product in products:
        if unsupported:
            groups["unknown"].append(product["id"])
            continue
        checks = [_matches(product, c) for c in result.constraints]
        if False in checks:
            groups["excluded"].append(product["id"])
        elif None in checks:
            groups["unknown"].append(product["id"])
        else:
            groups["matches"].append(product["id"])
    return groups


def preview(original: str, rewrite: str, products: list[dict] | None = None) -> dict:
    """Only confirmed nonmatch-to-match transitions count as entries, and vice versa."""
    if products is None:
        products = json.loads(CATALOGUE.read_text(encoding="utf-8"))["products"]
    before = _classify(original, products)
    after = _classify(rewrite, products)
    return {
        "synthetic": True,
        "original": before,
        "rewrite": after,
        "entered": sorted(set(after["matches"]) & set(before["excluded"])),
        "left": sorted(set(before["matches"]) & set(after["excluded"])),
    }
