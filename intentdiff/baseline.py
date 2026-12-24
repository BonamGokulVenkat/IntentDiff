"""Surface-similarity Jaccard baseline for IntentDiff."""

import re

from intentdiff.schema import Decision, DecisionLabel, Reason, ReasonCode

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input query must be a non-empty string.")
    return set(_TOKEN_RE.findall(text.lower()))


def jaccard_similarity(original: str, rewrite: str) -> float:
    """Compute token-level Jaccard similarity preserving negation and qualifier words."""
    tokens_a = _tokenize(original)
    tokens_b = _tokenize(rewrite)
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(tokens_a & tokens_b) / len(union)


def compare_jaccard(
    original: str,
    rewrite: str,
    threshold: float = 0.70,
    case_id: str | None = None,
) -> Decision:
    """Classify rewrite using Jaccard similarity threshold."""
    score = jaccard_similarity(original, rewrite)
    method = f"jaccard_t{threshold:.2f}"
    if score >= threshold:
        return Decision(
            decision=DecisionLabel.PASS,
            reasons=[],
            source_constraints=[],
            rewrite_constraints=[],
            uncertainties=[],
            method=method,
            case_id=case_id,
        )
    return Decision(
        decision=DecisionLabel.BLOCK,
        reasons=[
            Reason(
                code=ReasonCode.VALUE_CHANGED,
                field="jaccard_similarity",
                message=f"Jaccard similarity {score:.4f} is below threshold {threshold:.2f}",
                before=f"{threshold:.2f}",
                after=f"{score:.4f}",
            )
        ],
        source_constraints=[],
        rewrite_constraints=[],
        uncertainties=[],
        method=method,
        case_id=case_id,
    )
