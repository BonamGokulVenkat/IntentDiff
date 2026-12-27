"""Core data structures and validation for IntentDiff."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any


class DecisionLabel(str, Enum):
    PASS = "PASS"
    BLOCK = "BLOCK"
    REVIEW = "REVIEW"


class ReasonCode(str, Enum):
    VALUE_CHANGED = "VALUE_CHANGED"
    OP_CHANGED = "OP_CHANGED"
    POLARITY_FLIPPED = "POLARITY_FLIPPED"
    DROPPED = "DROPPED"
    ADDED = "ADDED"
    UNSUPPORTED = "UNSUPPORTED"


VALID_OPERATORS = {"<", "<=", ">", ">=", "=="}
VALID_POLARITIES = {"require", "exclude"}


@dataclass(frozen=True)
class Constraint:
    field: str
    op: str
    value: Decimal | str
    unit: str | None
    polarity: str
    evidence: str

    def validate(self, source_query: str | None = None) -> None:
        if not self.field.strip():
            raise ValueError("Constraint.field must not be blank.")
        if not self.evidence.strip():
            raise ValueError("Constraint.evidence must not be blank.")
        if self.op not in VALID_OPERATORS:
            raise ValueError(
                f"Invalid operator {self.op!r}; expected one of {sorted(VALID_OPERATORS)}."
            )
        if self.polarity not in VALID_POLARITIES:
            raise ValueError(
                f"Invalid polarity {self.polarity!r}; expected one of {sorted(VALID_POLARITIES)}."
            )
        if source_query is not None and self.evidence.lower() not in source_query.lower():
            raise ValueError(
                f"Evidence {self.evidence!r} not found in source query {source_query!r}."
            )

    def comparison_key(self) -> tuple[str, str | None, str]:
        if isinstance(self.value, Decimal):
            return (self.field, self.unit, "")
        return (self.field, self.unit, str(self.value).strip().lower())

    def to_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "op": self.op,
            "value": str(self.value) if isinstance(self.value, Decimal) else self.value,
            "unit": self.unit,
            "polarity": self.polarity,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class Reason:
    code: ReasonCode
    field: str
    message: str
    before: str | None = None
    after: str | None = None
    evidence_before: str | None = None
    evidence_after: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "field": self.field,
            "message": self.message,
            "before": self.before,
            "after": self.after,
            "evidence_before": self.evidence_before,
            "evidence_after": self.evidence_after,
        }


@dataclass
class ExtractionResult:
    query: str
    normalized_query: str
    constraints: list[Constraint]
    unresolved: list[str]
    unresolved_fields: list[str] = field(default_factory=list)


@dataclass
class Decision:
    decision: DecisionLabel
    reasons: list[Reason]
    source_constraints: list[Constraint]
    rewrite_constraints: list[Constraint]
    uncertainties: list[str]
    method: str = "rules_v1"
    case_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "reasons": [r.to_dict() for r in self.reasons],
            "source_constraints": [c.to_dict() for c in self.source_constraints],
            "rewrite_constraints": [c.to_dict() for c in self.rewrite_constraints],
            "uncertainties": list(self.uncertainties),
            "method": self.method,
            "case_id": self.case_id,
        }
