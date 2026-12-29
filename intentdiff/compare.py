"""Deterministic constraint-diff comparator for IntentDiff."""

from collections import Counter
from decimal import Decimal

from intentdiff.extract import detect_contradictions, extract
from intentdiff.schema import Constraint, Decision, DecisionLabel, Reason, ReasonCode


def _constraint_repr(c: Constraint) -> str:
    unit_part = f" {c.unit}" if c.unit else ""
    return f"{c.polarity} {c.op} {c.value}{unit_part}"


def _compare_numeric_group(
    field: str,
    src_items: list[Constraint],
    rew_items: list[Constraint],
) -> list[Reason]:
    reasons: list[Reason] = []

    # Remove exact (op, value, polarity) matches 1-to-1
    rew_counter = Counter((c.op, c.value, c.polarity) for c in rew_items)
    unmatched_src: list[Constraint] = []
    for c in src_items:
        sig = (c.op, c.value, c.polarity)
        if rew_counter[sig] > 0:
            rew_counter[sig] -= 1
        else:
            unmatched_src.append(c)

    src_counter = Counter((c.op, c.value, c.polarity) for c in src_items)
    unmatched_rew: list[Constraint] = []
    for c in rew_items:
        sig = (c.op, c.value, c.polarity)
        if src_counter[sig] > 0:
            src_counter[sig] -= 1
        else:
            unmatched_rew.append(c)

    # Compare lower bounds with lower bounds even when the rewrite reorders
    # a range. Match the same direction first if one endpoint disappeared.
    def direction(c: Constraint) -> str:
        return c.op[0]

    common = Counter(map(direction, unmatched_src)) & Counter(map(direction, unmatched_rew))

    def ordered(items: list[Constraint]) -> list[Constraint]:
        shared, rest = [], []
        remaining = common.copy()
        for item in sorted(items, key=lambda c: (direction(c), c.value)):
            key = direction(item)
            if remaining[key]:
                shared.append(item)
                remaining[key] -= 1
            else:
                rest.append(item)
        return shared + rest

    if len(unmatched_src) > 1 or len(unmatched_rew) > 1:
        unmatched_src, unmatched_rew = ordered(unmatched_src), ordered(unmatched_rew)

    paired = min(len(unmatched_src), len(unmatched_rew))
    for i in range(paired):
        s = unmatched_src[i]
        r = unmatched_rew[i]
        if s.polarity != r.polarity:
            reasons.append(
                Reason(
                    code=ReasonCode.POLARITY_FLIPPED,
                    field=field,
                    message=f"{field} polarity flipped from {s.polarity} to {r.polarity}",
                    before=s.polarity,
                    after=r.polarity,
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            )
        if s.op != r.op:
            reasons.append(
                Reason(
                    code=ReasonCode.OP_CHANGED,
                    field=field,
                    message=f"{field} operator changed from {s.op} to {r.op}",
                    before=s.op,
                    after=r.op,
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            )
        if s.value != r.value:
            reasons.append(
                Reason(
                    code=ReasonCode.VALUE_CHANGED,
                    field=field,
                    message=f"{field} value changed from {s.value} to {r.value}",
                    before=str(s.value),
                    after=str(r.value),
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            )

    for s in unmatched_src[paired:]:
        reasons.append(
            Reason(
                code=ReasonCode.DROPPED,
                field=field,
                message=f"{field} constraint dropped: {_constraint_repr(s)}",
                before=_constraint_repr(s),
                evidence_before=s.evidence,
            )
        )

    for r in unmatched_rew[paired:]:
        reasons.append(
            Reason(
                code=ReasonCode.ADDED,
                field=field,
                message=f"{field} constraint added: {_constraint_repr(r)}",
                after=_constraint_repr(r),
                evidence_after=r.evidence,
            )
        )

    return reasons


def _compare_location_group(
    src_items: list[Constraint],
    rew_items: list[Constraint],
) -> list[Reason]:
    if len(src_items) == 1 and len(rew_items) == 1:
        s, r = src_items[0], rew_items[0]
        if s.value == r.value and s.polarity == r.polarity and s.op == r.op:
            return []
        if s.value != r.value:
            return [
                Reason(
                    code=ReasonCode.VALUE_CHANGED,
                    field="location",
                    message=f"location changed from {s.value} to {r.value}",
                    before=str(s.value),
                    after=str(r.value),
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            ]

    reasons: list[Reason] = []
    rew_counter = Counter((c.op, c.value, c.polarity) for c in rew_items)
    unmatched_src: list[Constraint] = []
    for c in src_items:
        sig = (c.op, c.value, c.polarity)
        if rew_counter[sig] > 0:
            rew_counter[sig] -= 1
        else:
            unmatched_src.append(c)

    src_counter = Counter((c.op, c.value, c.polarity) for c in src_items)
    unmatched_rew: list[Constraint] = []
    for c in rew_items:
        sig = (c.op, c.value, c.polarity)
        if src_counter[sig] > 0:
            src_counter[sig] -= 1
        else:
            unmatched_rew.append(c)

    for s in unmatched_src:
        reasons.append(
            Reason(
                code=ReasonCode.DROPPED,
                field="location",
                message=f"location constraint dropped: {s.value}",
                before=str(s.value),
                evidence_before=s.evidence,
            )
        )
    for r in unmatched_rew:
        reasons.append(
            Reason(
                code=ReasonCode.ADDED,
                field="location",
                message=f"location constraint added: {r.value}",
                after=str(r.value),
                evidence_after=r.evidence,
            )
        )
    return reasons


def _compare_key_group(
    src_items: list[Constraint],
    rew_items: list[Constraint],
) -> list[Reason]:
    reasons: list[Reason] = []

    rew_counter = Counter((c.op, c.value, c.polarity) for c in rew_items)
    unmatched_src: list[Constraint] = []
    for c in src_items:
        sig = (c.op, c.value, c.polarity)
        if rew_counter[sig] > 0:
            rew_counter[sig] -= 1
        else:
            unmatched_src.append(c)

    src_counter = Counter((c.op, c.value, c.polarity) for c in src_items)
    unmatched_rew: list[Constraint] = []
    for c in rew_items:
        sig = (c.op, c.value, c.polarity)
        if src_counter[sig] > 0:
            src_counter[sig] -= 1
        else:
            unmatched_rew.append(c)

    paired = min(len(unmatched_src), len(unmatched_rew))
    for i in range(paired):
        s = unmatched_src[i]
        r = unmatched_rew[i]
        if s.polarity != r.polarity:
            reasons.append(
                Reason(
                    code=ReasonCode.POLARITY_FLIPPED,
                    field=s.field,
                    message=f"{s.field} '{s.value}' polarity flipped from {s.polarity} to {r.polarity}",
                    before=s.polarity,
                    after=r.polarity,
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            )
        if s.op != r.op:
            reasons.append(
                Reason(
                    code=ReasonCode.OP_CHANGED,
                    field=s.field,
                    message=f"{s.field} '{s.value}' operator changed from {s.op} to {r.op}",
                    before=s.op,
                    after=r.op,
                    evidence_before=s.evidence,
                    evidence_after=r.evidence,
                )
            )

    for s in unmatched_src[paired:]:
        reasons.append(
            Reason(
                code=ReasonCode.DROPPED,
                field=s.field,
                message=f"{s.field} constraint dropped: {_constraint_repr(s)}",
                before=_constraint_repr(s),
                evidence_before=s.evidence,
            )
        )

    for r in unmatched_rew[paired:]:
        reasons.append(
            Reason(
                code=ReasonCode.ADDED,
                field=r.field,
                message=f"{r.field} constraint added: {_constraint_repr(r)}",
                after=_constraint_repr(r),
                evidence_after=r.evidence,
            )
        )

    return reasons


def _unique(items: list[Constraint]) -> list[Constraint]:
    """Compare repeated equivalent filters once, retaining the first source span."""
    by_filter = {}
    for c in items:
        by_filter.setdefault((c.field, c.unit, c.op, c.value, c.polarity), c)
    return list(by_filter.values())


def compare(original: str, rewrite: str, case_id: str | None = None) -> Decision:
    """Compare extracted constraints of original and rewrite queries."""
    src = extract(original, identity=True)
    rew = extract(rewrite, identity=True)

    reasons: list[Reason] = []

    source = _unique(src.constraints)
    rewritten = _unique(rew.constraints)

    # 1. Numeric fields grouped by (field, unit)
    src_num: dict[tuple[str, str | None], list[Constraint]] = {}
    rew_num: dict[tuple[str, str | None], list[Constraint]] = {}
    for c in source:
        if isinstance(c.value, Decimal):
            src_num.setdefault((c.field, c.unit), []).append(c)
    for c in rewritten:
        if isinstance(c.value, Decimal):
            rew_num.setdefault((c.field, c.unit), []).append(c)

    for key in sorted(set(src_num) | set(rew_num)):
        # The extractor already records conflicts in uncertainties. Avoid
        # reporting a drop or change inferred from an inconsistent group.
        if detect_contradictions(src_num.get(key, [])) or detect_contradictions(rew_num.get(key, [])):
            continue
        # Unparsed spans can explain missing bounds, but not a change to two clear bounds.
        for reason in _compare_numeric_group(key[0], src_num.get(key, []), rew_num.get(key, [])):
            if reason.code == ReasonCode.ADDED and key[0] in src.unresolved_fields:
                continue
            if reason.code == ReasonCode.DROPPED and key[0] in rew.unresolved_fields:
                continue
            reasons.append(reason)

    # 2. Location constraints
    src_loc = [c for c in source if not isinstance(c.value, Decimal) and c.field == "location"]
    rew_loc = [c for c in rewritten if not isinstance(c.value, Decimal) and c.field == "location"]
    if src_loc or rew_loc:
        reasons.extend(_compare_location_group(src_loc, rew_loc))

    # 3. Features and other string fields grouped by comparison_key()
    src_str: dict[tuple[str, str | None, str], list[Constraint]] = {}
    rew_str: dict[tuple[str, str | None, str], list[Constraint]] = {}
    for c in source:
        if not isinstance(c.value, Decimal) and c.field != "location":
            src_str.setdefault(c.comparison_key(), []).append(c)
    for c in rewritten:
        if not isinstance(c.value, Decimal) and c.field != "location":
            rew_str.setdefault(c.comparison_key(), []).append(c)

    uncertainties = list(dict.fromkeys(src.unresolved + rew.unresolved))
    for key in sorted(set(src_str) | set(rew_str)):
        left, right = src_str.get(key, []), rew_str.get(key, [])
        if key[0] == "product" and (not left or not right):
            missing = src if not left else rew
            if "feature" in missing.unresolved_fields or "product" in missing.unresolved_fields:
                continue
            if (not any(c.field == "product" for c in missing.constraints)
                    and any(c.evidence.lower().startswith(("skip ", "leave out ")) for c in missing.constraints)):
                continue
        if detect_contradictions(left) or detect_contradictions(right):
            continue
        if key[0] == "feature" and (not left or not right):
            # Ambiguous wording may account for an unmatched feature. A clear
            # polarity flip on a matched key still takes precedence.
            missing = rew if left else src
            if "feature" in missing.unresolved_fields:
                continue
            other = rew_str if left else src_str
            base = key[2].removeprefix("added ")
            alternate = base if base != key[2] else "added " + base
            candidates = other.get(("feature", None, alternate), [])
            if (any(c.polarity == "exclude" for c in (left or right))
                    and any(c.polarity == "exclude" for c in candidates)):
                msg = f"Unclear exclusion scope for '{base}' versus 'added {base}'"
                if msg not in uncertainties:
                    uncertainties.append(msg)
                continue
        reasons.extend(_compare_key_group(left, right))

    if src.unresolved != rew.unresolved and any("Unrecognized vocabulary" in u for u in uncertainties):
        uncertainties.append("Unexplained residual differences")
    # Strict gate precedence
    if reasons:
        return Decision(
            decision=DecisionLabel.BLOCK,
            reasons=reasons,
            source_constraints=src.constraints,
            rewrite_constraints=rew.constraints,
            uncertainties=uncertainties,
            method="rules_v2",
            case_id=case_id,
        )

    if uncertainties:
        return Decision(
            decision=DecisionLabel.REVIEW,
            reasons=[
                Reason(
                    code=ReasonCode.UNSUPPORTED,
                    field="unresolved",
                    message=f"Unresolved spans present: {', '.join(uncertainties)}",
                )
            ],
            source_constraints=src.constraints,
            rewrite_constraints=rew.constraints,
            uncertainties=uncertainties,
            method="rules_v2",
            case_id=case_id,
        )

    if not src.constraints and not rew.constraints:
        return Decision(
            decision=DecisionLabel.REVIEW,
            reasons=[
                Reason(
                    code=ReasonCode.UNSUPPORTED,
                    field="constraints",
                    message="No verifiable constraints extracted from either query.",
                )
            ],
            source_constraints=src.constraints,
            rewrite_constraints=rew.constraints,
            uncertainties=uncertainties,
            method="rules_v2",
            case_id=case_id,
        )

    return Decision(
        decision=DecisionLabel.PASS,
        reasons=[],
        source_constraints=src.constraints,
        rewrite_constraints=rew.constraints,
        uncertainties=uncertainties,
        method="rules_v2",
        case_id=case_id,
    )
