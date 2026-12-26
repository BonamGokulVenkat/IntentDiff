"""Deterministic rule-based constraint extractor for IntentDiff."""

from decimal import Decimal
import re

from intentdiff.schema import Constraint, ExtractionResult

_OP_MAP = {
    "under": "<",
    "below": "<",
    "at most": "<=",
    "up to": "<=",
    "over": ">",
    "above": ">",
    "at least": ">=",
}

_CITY_ALIASES = {
    "bengaluru": "bengaluru",
    "bangalore": "bengaluru",
    "hyderabad": "hyderabad",
    "pune": "pune",
    "mumbai": "mumbai",
    "chennai": "chennai",
    "delhi": "delhi",
    "jaipur": "jaipur",
}

_SUBJECTIVE_PHRASES = (
    "near my office",
    "within walking distance",
    "not too expensive",
    "quality matters more",
    "close to the venue",
    "near the event venue",
    "top-rated",
    "high-end",
    "affordable",
    "convenient",
    "nearby",
    "cheap",
    "good",
    "best",
)

_BARE_DOMAIN_NOUNS = frozenset(
    {
        "hotels",
        "restaurants",
        "flights",
        "apartments",
        "laptops",
        "tablets",
        "headphones",
        "jobs",
        "cafes",
        "clinics",
        "rooms",
        "desserts",
        "shoes",
        "monitor",
        "running",
        "lunch",
        "spots",
        "software",
        "engineer",
        "data",
        "analyst",
    }
)

_OP_PATTERN = r"at\s+most|up\s+to|at\s+least|under|below|over|above"
_NUM_PATTERN = r"\d+(?:,\d{3})*(?:\.\d+)?"

_INR_RE = re.compile(
    rf"(?<!\w)(?:(?P<op>{_OP_PATTERN})(?:\s+|(?=₹)))?"
    rf"(?:(?:INR\s+|₹\s*)(?P<num1>{_NUM_PATTERN})(?![,.]\d)|(?P<num2>{_NUM_PATTERN})\s+INR)\b",
    re.IGNORECASE,
)

_SLEEVE_RE = re.compile(r"\blaptop[\s-]+sleeves?\b", re.IGNORECASE)

_RATING_RE = re.compile(
    rf"\b(?:(?P<op>{_OP_PATTERN})\s+)?(?P<num>{_NUM_PATTERN})\s+stars?\b",
    re.IGNORECASE,
)

_RAM_RE = re.compile(
    rf"\b(?P<num>{_NUM_PATTERN})\s+GB\s+RAM\b",
    re.IGNORECASE,
)

_STORAGE_RE = re.compile(
    rf"\b(?P<num>{_NUM_PATTERN})\s+GB\s+storage\b",
    re.IGNORECASE,
)

_ROOMS_RE = re.compile(
    rf"\b(?P<num>{_NUM_PATTERN})\s+rooms?\b",
    re.IGNORECASE,
)

_CITY_RE = re.compile(
    r"\b(" + "|".join(re.escape(city) for city in sorted(_CITY_ALIASES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

_EXCLUDE_RE = re.compile(
    r"\b(?:with\s+no|without|excluding|exclude|no)\s+(?P<term>[a-zA-Z][a-zA-Z-]*)\b",
    re.IGNORECASE,
)

_WITH_FEATURE_RE = re.compile(
    r"\bwith\s+(?!no\b)(?!\d)(?P<term>[a-zA-Z][a-zA-Z-]*)\b",
    re.IGNORECASE,
)

_HARD_REQUIRE_FEATURE_RE = re.compile(
    r"\b(vegetarian|remote)\b",
    re.IGNORECASE,
)

_SUBJECTIVE_RE = re.compile(
    r"\b("
    + "|".join(
        re.sub(r"\\ ", r"\\s+", re.escape(phrase))
        for phrase in sorted(_SUBJECTIVE_PHRASES, key=len, reverse=True)
    )
    + r")\b",
    re.IGNORECASE,
)


def _normalize_op(raw_op: str | None, default: str = "==") -> str:
    if not raw_op:
        return default
    key = " ".join(raw_op.lower().split())
    return _OP_MAP[key]


def _to_decimal(raw_num: str) -> Decimal:
    return Decimal(raw_num.replace(",", ""))


def _overlaps(span: tuple[int, int], consumed: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(not (end <= c_start or start >= c_end) for c_start, c_end in consumed)


def _detect_contradictions(constraints: list[Constraint]) -> list[str]:
    contradictions: list[str] = []

    # 1. Same comparison_key with both require and exclude
    polarities_by_key: dict[tuple[str, str | None, str], set[str]] = {}
    for c in constraints:
        polarities_by_key.setdefault(c.comparison_key(), set()).add(c.polarity)
    for key, pols in polarities_by_key.items():
        if "require" in pols and "exclude" in pols:
            label = key[2] or key[0]
            contradictions.append(f"contradiction: {key[0]} '{label}' both required and excluded")

    # 2. Conflicting numeric bounds for the same (field, unit)
    numeric_by_field: dict[tuple[str, str | None], list[Constraint]] = {}
    for c in constraints:
        if isinstance(c.value, Decimal) and c.polarity == "require":
            numeric_by_field.setdefault((c.field, c.unit), []).append(c)

    for (field, _unit), group in numeric_by_field.items():
        if len(group) < 2:
            continue
        lower_val: Decimal | None = None
        lower_inc = True
        upper_val: Decimal | None = None
        upper_inc = True

        for c in group:
            val = c.value
            assert isinstance(val, Decimal)
            if c.op in (">", ">=", "=="):
                inc = c.op in (">=", "==")
                if lower_val is None or val > lower_val or (val == lower_val and not inc):
                    lower_val = val
                    lower_inc = inc
            if c.op in ("<", "<=", "=="):
                inc = c.op in ("<=", "==")
                if upper_val is None or val < upper_val or (val == upper_val and not inc):
                    upper_val = val
                    upper_inc = inc

        if lower_val is not None and upper_val is not None:
            if lower_val > upper_val or (lower_val == upper_val and not (lower_inc and upper_inc)):
                contradictions.append(f"contradiction: conflicting numeric bounds for {field}")

    return contradictions


def extract(query: str) -> ExtractionResult:
    """Extract structured hard constraints and unresolved spans from a query."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")

    normalized_query = " ".join(query.split())
    constraints: list[Constraint] = []
    consumed: list[tuple[int, int]] = []

    def add_constraint(c: Constraint, span: tuple[int, int]) -> None:
        c.validate(query)
        constraints.append(c)
        consumed.append(span)

    # 1. INR budget / salary
    for m in _INR_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        op = _normalize_op(m.group("op"))
        raw_num = m.group("num1") or m.group("num2")
        add_constraint(
            Constraint(
                field="budget",
                op=op,
                value=_to_decimal(raw_num),
                unit="INR",
                polarity="require",
                evidence=m.group(0),
            ),
            span,
        )

    # 2. Star ratings
    for m in _RATING_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        op = _normalize_op(m.group("op"))
        add_constraint(
            Constraint(
                field="rating",
                op=op,
                value=_to_decimal(m.group("num")),
                unit="stars",
                polarity="require",
                evidence=m.group(0),
            ),
            span,
        )

    # 3. Memory / Storage / Rooms
    for regex, field, unit in (
        (_RAM_RE, "ram", "GB"),
        (_STORAGE_RE, "storage", "GB"),
        (_ROOMS_RE, "rooms", "rooms"),
    ):
        for m in regex.finditer(query):
            span = m.span()
            if _overlaps(span, consumed):
                continue
            add_constraint(
                Constraint(
                    field=field,
                    op="==",
                    value=_to_decimal(m.group("num")),
                    unit=unit,
                    polarity="require",
                    evidence=m.group(0),
                ),
                span,
            )

    # 4. Locations with aliases
    for m in _CITY_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        canonical_city = _CITY_ALIASES[m.group(1).lower()]
        add_constraint(
            Constraint(
                field="location",
                op="==",
                value=canonical_city,
                unit=None,
                polarity="require",
                evidence=m.group(0),
            ),
            span,
        )

    # Keep sleeve identity even when the rewrite drops every filter.
    for m in _SLEEVE_RE.finditer(query):
        if not _overlaps(m.span(), consumed):
            add_constraint(
                Constraint("category", "==", "laptop_sleeve", None, "require", m.group()),
                m.span(),
            )

    # 5a. Exclusions
    for m in _EXCLUDE_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        term = m.group("term").lower()
        add_constraint(
            Constraint(
                field="feature",
                op="==",
                value=term,
                unit=None,
                polarity="exclude",
                evidence=m.group(0),
            ),
            span,
        )

    # 5b. Required features ("with <term>" and explicit hard requirements)
    for m in _WITH_FEATURE_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        term = m.group("term").lower()
        add_constraint(
            Constraint(
                field="feature",
                op="==",
                value=term,
                unit=None,
                polarity="require",
                evidence=m.group(0),
            ),
            span,
        )

    for m in _HARD_REQUIRE_FEATURE_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        term = m.group(1).lower()
        add_constraint(
            Constraint(
                field="feature",
                op="==",
                value=term,
                unit=None,
                polarity="require",
                evidence=m.group(0),
            ),
            span,
        )

    # Unresolved: a) subjective/ambiguous phrases
    unresolved: list[str] = []
    seen_unresolved: set[str] = set()
    for m in _SUBJECTIVE_RE.finditer(query):
        phrase = m.group(0)
        key = phrase.lower()
        if key not in seen_unresolved:
            seen_unresolved.add(key)
            unresolved.append(phrase)

    # Unresolved: b) contradictions within the same query
    for msg in _detect_contradictions(constraints):
        if msg not in seen_unresolved:
            seen_unresolved.add(msg)
            unresolved.append(msg)

    # Unresolved: c) fallback if no constraints and no unresolved spans yet
    if not constraints and not unresolved:
        tokens = re.findall(r"[a-zA-Z0-9]+", normalized_query.lower())
        if any(tok not in _BARE_DOMAIN_NOUNS for tok in tokens):
            unresolved.append(query)

    return ExtractionResult(
        query=query,
        normalized_query=normalized_query,
        constraints=constraints,
        unresolved=unresolved,
    )
