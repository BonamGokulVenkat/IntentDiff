"""Deterministic rule-based constraint extractor for IntentDiff."""

from decimal import Decimal
import re

from intentdiff import shopping
from intentdiff.schema import Constraint, ExtractionResult

_OP_MAP = {
    "<=": "<=", ">=": ">=", "≤": "<=", "≥": ">=", "<": "<", ">": ">", "=": "==",
    "no more than": "<=", "not more than": "<=", "more than": ">",
    "maximum": "<=", "minimum": ">=", "exactly": "==",
    "less than": "<",
    "no less than": ">=",
    "not less than": ">=",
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
    "natural",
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

_OP_PATTERN = "|".join(re.escape(op).replace(r"\ ", r"\s+") for op in _OP_MAP)
_NUM_PATTERN = r"\d+(?:,\d{3})*(?:\.\d+)?"

_PREFIX = rf"(?:(?P<op>{_OP_PATTERN})(?![a-z])\s*)?"
_SUFFIX = (
    r"(?:\s*(?P<suffix>\+|or\s+(?:less|more)\b|at\s+(?:the\s+)?(?:most|least)\b)"
    r"(?!\s*(?:₹|INR\b|\d)))?"
)
_INR_RE = re.compile(
    rf"(?<!\w){_PREFIX}(?:(?:INR\s*|₹\s*)(?P<num1>{_NUM_PATTERN})(?![,.]\d)"
    rf"|(?P<num2>{_NUM_PATTERN})\s+INR)\b{_SUFFIX}", re.I,
)

_UNSUPPORTED_NEGATION = re.compile(
    r"\b(?:never|not|no|isn't|isn’t|cannot|can't|can’t)(?:\s+(?:any|ever|even))*\s+$",
    re.IGNORECASE,
)

# Canonical units are shared by the comparator. Keep monetary and physical units separate.
_UNITS = {
    "mah": ("battery_capacity", "mAh", "1"), "ah": ("battery_capacity", "mAh", "1000"),
    "kg": ("weight", "kg", "1"), "g": ("weight", "kg", "0.001"),
    "ml": ("volume", "ml", "1"), "l": ("volume", "ml", "1000"),
    "mm": ("width", "cm", "0.1"), "cm": ("width", "cm", "1"), "m": ("width", "cm", "100"),
}
_MEASURE_RE = re.compile(
    r"(?<!\w)(?:(?P<label>height|width|weight|volume|battery\s+capacity)\b\s*(?:(?:of|is)\s+|:\s*)?)?"
    rf"(?:(?P<width_op>no wider than|wider than)\s+|{_PREFIX})"
    rf"(?P<num>{_NUM_PATTERN})\s*(?P<unit>{'|'.join(_UNITS)})\b"
    r"(?:\s+(?P<axis>tall|high|wide|(?:in\s+)?(?:height|width))\b)?"
    rf"{_SUFFIX}", re.I,
)
_HINTS = {
    "width": r"\b(?:width|wide|wider)\b",
    "weight": r"\d\s*(?:lbs?|pounds?|grams?|kilograms?|kg|g)\b|\bweight\b",
    "volume": r"\d\s*(?:lit(?:er|re)s?|millilit(?:er|re)s?|ml|l|oz)\b|\bvolume\b",
    "battery_capacity": r"\d\s*(?:m?ah|wh)\b|\bbattery capacity\b",
    "budget": r"[₹$€£¥]|\b(?:INR|USD|EUR|GBP|JPY|CAD|AUD|rupees?|dollars?|euros?)\b",
}
_HEIGHT_HINT_RE = re.compile(
    r"\b(?:height|tall|taller)\b|\d\s*(?:[a-z]+|['′])\s+high\b|"
    r"\d\s*cm\b(?!\s+(?:in\s+)?(?:wide|long|deep|thick|width|length|depth|thickness)\b)",
    re.IGNORECASE,
)
_FIELD_HINTS = {name: re.compile(pattern, re.I) for name, pattern in _HINTS.items()}
_MATERIAL_RE = re.compile(
    r"\b(?:leather|suede|wool|silk|cotton|polyester|pvc|linen|nylon|titanium|alumini?um)\b", re.I,
)
_FIELD_HINTS["height"] = _HEIGHT_HINT_RE
_UNCLEAR_PREFIX = re.compile(
    r"(?:\b(?:about|around|approx\.?|approximately|roughly|nearly|almost|circa|not|than|between|"
    r"max(?:imum)?|min(?:imum)?|never|to|or)|\bbetween\s+(?:(?:INR|₹)\s*)?[\d,.]+\s*(?:[a-z]+)?\s+and|[~=<>≈≤≥–—-]|[./×]|\b\d+\s*x|\d[,.])\s*$",
    re.IGNORECASE,
)
_UNCLEAR_SUFFIX = re.compile(
    r"\s*(?:[+±]|(?:or|except|unless)\b|and\s+(?:above|below|under|over)\b(?!\s+(?:₹|INR\b|\d))|to\s+(?:₹|INR\b|\d)|[/×]|x\s*\d|"
    r"at\s+(?:the\s+)?(?:most|least)\b(?!\s*(?:₹|INR\b|\d))|"
    r"max(?:imum)?\b|min(?:imum)?\b|wide\b|[-–]\s*\d|approximately\b)",
    re.IGNORECASE,
)

_SLEEVE_RE = re.compile(r"\blaptop[\s-]+sleeves?\b", re.IGNORECASE)

_RATING_RE = re.compile(
    rf"(?<!\w){_PREFIX}(?P<num>{_NUM_PATTERN})\s*stars?\b{_SUFFIX}",
    re.IGNORECASE,
)

_RAM_RE = re.compile(
    rf"(?<!\w){_PREFIX}(?P<num>{_NUM_PATTERN})\s+GB\s+RAM\b{_SUFFIX}",
    re.IGNORECASE,
)

_STORAGE_RE = re.compile(
    rf"(?<!\w){_PREFIX}(?P<num>{_NUM_PATTERN})\s+GB\s+storage\b{_SUFFIX}",
    re.IGNORECASE,
)

_ROOMS_RE = re.compile(
    rf"(?<!\w){_PREFIX}(?P<num>{_NUM_PATTERN})\s+rooms?\b{_SUFFIX}",
    re.IGNORECASE,
)

_CITY_RE = re.compile(
    r"\b(" + "|".join(re.escape(city) for city in sorted(_CITY_ALIASES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

_NEGATIVE = (
    r"with\s+no|without|excluding|exclude|no|avoid|skip|free\s+of|leave\s+out|"
    r"(?:doesn['’]t|don['’]t|does\s+not|do\s+not|must\s+not|should\s+not)"
    r"\s+(?:have|include|contain|want|come\s+with)"
)
# Stop at the next clause, comparison or modifier. Never infer arbitrary -less stems.
_WORD = (
    r"(?!(?:a|an|the|any|and|or|but|in|for|when|that|with|without|has|no|at|up|over|under|below|above|"
    r"less|more|than|from|is|to|not|only|must|except|made|unless|around|about|height|width|weight|volume|minimum|maximum)\b)"
    r"[a-z]+(?:-[a-z]+)*\b"
)
_FEATURE_RE = re.compile(
    rf"\b(?:(?P<negative>{_NEGATIVE})|must\s+(?:have|include|contain)|with|has|includes|contains)\s+"
    r"(?:anything\s+made\s+of\s+)?(?:(?:a|an|the|any)\s+)?"
    rf"(?P<term>{_WORD}(?:\s+{_WORD}){{0,2}})", re.I,
)
_ALIAS_RE = re.compile(
    r"\b(?:(?P<less>straw|hood|collar)less|(?P<free>non-?stick|leather|pvc|wool|gluten|sugar|"
    r"peanut|dairy|straw|hood)[ -]free)\b", re.I,
)
_AMBIGUOUS_LIST = re.compile(
    rf"\s+(?:or\b|and\s+(?!(?:{_NEGATIVE}|with|has|at|under|over|keep|up|below|above)\b)[a-z])", re.I,
)
_LIST_TAIL = re.compile(r"\s*,\s*(?P<word>[a-z-]+)", re.I)
_LIST_OR_EXCEPTION = re.compile(
    r"\s*(?:(?:except|unless)\b|,\s*[a-z-]+\s+(?:or|and)\s+[a-z-]+)", re.I,
)
# Catch common hard requirements left outside a recognized evidence span.
_UNPARSED_FILTER = re.compile(
    r"\b(?:made\s+(?:of|from)|material|must|requires?|needs?\s+to|except|unless|only(?!\s+(?:show|find|give)\b))\b|\d+", re.I,
)
_NEGATION_HINT = re.compile(rf"\b(?:{_NEGATIVE}|not|never|doesn['’]t|don['’]t)\b|\b[a-z]+-free\b", re.I)


def _canonical_feature(term: str) -> str:
    term = " ".join(term.lower().split()).replace("non-stick", "nonstick")
    if term in ("nonstick coating", "nonstick coatings"):
        return "nonstick"
    return term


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


def detect_contradictions(constraints: list[Constraint]) -> list[str]:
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


def _bound(query: str, m: re.Match[str]) -> str | None:
    before, after = query[:m.start()], query[m.end():]
    if (re.search(r"\b(?:without|excluding|no|about|around)\s*$", before, re.I)
            or _UNSUPPORTED_NEGATION.search(before) or _UNCLEAR_PREFIX.search(before)
            or _UNCLEAR_SUFFIX.match(after) or (m["op"] and m["suffix"])):
        return None
    if m["suffix"]:
        suffix = m["suffix"].lower()
        return "<=" if suffix.endswith(("less", "most")) else ">="
    return _normalize_op(m["op"])


def _measurement(query: str, m: re.Match[str]) -> tuple[str, Constraint | None]:
    raw = m["unit"].lower()
    field, unit, scale = _UNITS[raw]
    op = _bound(query, m)
    axes = set()
    if m["label"]:
        label = "_".join(m["label"].lower().split())
        if label in {"height", "width"}:
            axes.add(label)
        elif label != field:
            return label, None
    if m["axis"]:
        axes.add("width" if m["axis"].lower().endswith(("width", "wide")) else "height")
    if m["width_op"]:
        axes.add("width")
        if op and not m["suffix"]:
            op = "<=" if m["width_op"].lower().startswith("no") else ">"
        else:
            op = None
    if field == "width":
        if not axes or len(axes) > 1:
            return "height", None
        field = axes.pop()
        if field == "height" and raw != "cm":
            return field, None
    elif axes:
        return field, None
    if not op:
        return field, None
    value = _to_decimal(m["num"]) * Decimal(scale)
    return field, Constraint(field, op, value, unit, "require", m.group())


def extract(query: str, *, identity: bool = False) -> ExtractionResult:
    """Extract structured hard constraints and unresolved spans from a query."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be a non-empty string.")

    normalized_query = " ".join(query.split())
    constraints: list[Constraint] = []
    consumed: list[tuple[int, int]] = []
    exclusion_ends: list[int] = []
    unresolved_fields: set[str] = set()

    def add_constraint(c: Constraint, span: tuple[int, int]) -> None:
        if query[slice(*span)] != c.evidence:
            raise ValueError("Constraint evidence must match its exact source span.")
        c.validate(query)
        constraints.append(c)
        if c.field == "feature" and c.polarity == "exclude":
            exclusion_ends.append(span[1])
        consumed.append(span)

    # 1. INR budget / salary
    for m in _INR_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        op = _bound(query, m)
        if not op:
            unresolved_fields.add("budget")
            consumed.append(span)
            continue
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

    for m in _MEASURE_RE.finditer(query):
        if _overlaps(m.span(), consumed):
            continue
        field, constraint = _measurement(query, m)
        if constraint:
            add_constraint(constraint, m.span())
        else:
            unresolved_fields.add(field)
            consumed.append(m.span())

    for field, pattern in _FIELD_HINTS.items():
        for m in pattern.finditer(query):
            if not _overlaps(m.span(), consumed):
                unresolved_fields.add(field)
                consumed.append(m.span())

    # Apply the same strict/inclusive and uncertainty checks to existing quantities.
    for regex, field, unit in (
        (_RATING_RE, "rating", "stars"),
        (_RAM_RE, "ram", "GB"),
        (_STORAGE_RE, "storage", "GB"),
        (_ROOMS_RE, "rooms", "rooms"),
    ):
        for m in regex.finditer(query):
            if _overlaps(m.span(), consumed):
                continue
            op = _bound(query, m)
            if op:
                add_constraint(
                    Constraint(field, op, _to_decimal(m["num"]), unit, "require", m.group()),
                    m.span(),
                )
            else:
                unresolved_fields.add(field)
                consumed.append(m.span())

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

    # Prefer explicit aliases over a broad "with <noun>" match.
    for m in _ALIAS_RE.finditer(query):
        if not _overlaps(m.span(), consumed):
            term = _canonical_feature(m["less"] or m["free"])
            if (_UNSUPPORTED_NEGATION.search(query[:m.start()])
                    or re.search(rf"\b(?:{_NEGATIVE})\s+(?:(?:a|an|the|any)\s+)?$", query[:m.start()], re.I)):
                unresolved_fields.add("feature")
                consumed.append(m.span())
            else:
                field = "material" if term in shopping.MATERIALS else "feature"
                add_constraint(Constraint(field, "==", term, None, "exclude", m.group()), m.span())

    for m in _FEATURE_RE.finditer(query):
        if _overlaps(m.span(), consumed):
            # A nested exclusion does not prove the whole noun phrase was preserved.
            if _ALIAS_RE.search(m["term"]) and not _ALIAS_RE.fullmatch(m["term"]):
                unresolved_fields.add("feature")
            continue
        term = _canonical_feature(m["term"])
        # Material + product exclusions describe the material within a shopping category.
        material = re.fullmatch(r"(leather|wool|pvc|silk|cotton) (?:sandals|shoes|bags|jackets|scarves)", term)
        if material and m["negative"]:
            term = material[1]
            product = m.group().split()[-1]
            if identity and product.lower() in shopping.NAMES:
                add_constraint(Constraint("product", "==", shopping.NAMES[product.lower()], None,
                                          "require", product), (m.end()-len(product),m.end()))
        if (term == "seconds"
                or _UNSUPPORTED_NEGATION.search(query[:m.start()])
                or re.match(rf"\s+{_WORD}", query[m.end():], re.I)
                or _AMBIGUOUS_LIST.match(query[m.end():])
                or _LIST_OR_EXCEPTION.match(query[m.end():])):
            unresolved_fields.add("feature")
            continue
        polarity = "exclude" if m["negative"] else "require"
        field = "color" if term in shopping.COLORS else "material" if term in shopping.MATERIALS else "feature"
        add_constraint(Constraint(field, "==", term, None, polarity, m.group()), m.span())

    for m in _NEGATION_HINT.finditer(query):
        if not _overlaps(m.span(), consumed):
            unresolved_fields.add("feature")

    for m in _HARD_REQUIRE_FEATURE_RE.finditer(query):
        span = m.span()
        if _overlaps(span, consumed):
            continue
        if _UNSUPPORTED_NEGATION.search(query[:m.start()]):
            unresolved_fields.add("feature")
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

    # A comma can continue an exclusion list. A separately parsed filter
    # after the comma is safe, but a bare continuation has uncertain scope.
    for end in exclusion_ends:
        tail = _LIST_TAIL.match(query, end)
        if tail and not _overlaps(tail.span("word"), consumed):
            unresolved_fields.add("feature")

    shopping.enrich(query, consumed, add_constraint, unresolved_fields, identity)
    # Check materials after explicit exclusions and features have claimed their spans.
    for m in _MATERIAL_RE.finditer(query):
        if not _overlaps(m.span(), consumed):
            unresolved_fields.add("material")
    for m in _UNPARSED_FILTER.finditer(query):
        if not _overlaps(m.span(), consumed):
            unresolved_fields.add("quantity" if m.group().isdigit() else "requirement")

    # Unresolved: a) subjective/ambiguous phrases
    unresolved: list[str] = []
    for field in sorted(unresolved_fields):
        unresolved.append(f"Unsupported or ambiguous {field}: {query}")
    seen_unresolved: set[str] = set()
    for m in _SUBJECTIVE_RE.finditer(query):
        phrase = m.group(0)
        key = phrase.lower()
        if key not in seen_unresolved:
            seen_unresolved.add(key)
            unresolved.append(phrase)

    # Unresolved: b) contradictions within the same query
    for msg in detect_contradictions(constraints):
        if msg not in seen_unresolved:
            seen_unresolved.add(msg)
            unresolved.append("Contradictory requirements: " + msg)

    # Unresolved: c) fallback if no constraints and no unresolved spans yet
    if not constraints and not unresolved:
        tokens = re.findall(r"[a-zA-Z0-9]+", normalized_query.lower())
        if any(tok not in _BARE_DOMAIN_NOUNS for tok in tokens):
            unresolved.append(query)

    if (identity and len(constraints) == 1 and constraints[0].field == "product"
            and query.lower() in _BARE_DOMAIN_NOUNS | {"boots"}):
        unresolved.append("Unrecognized vocabulary: bare domain without filters")
    if len({c.value for c in constraints if c.field == "product"}) > 1:
        unresolved.append("Unexplained residual differences: multiple product roles")
    if re.search(r"\b(?:wired|wireless)\b",query,re.I) and {"wired","wireless"} <= {c.value for c in constraints}:
        unresolved.append("Contradictory requirements: wired and wireless")
    if re.search(r"(?:\band|\bwith|\bof|\bunder|\babove|\bbelow|\bwithout|\bor|[+-])\s*$",query,re.I) and not any(c.evidence.endswith("+") for c in constraints):
        unresolved.append("Malformed input: dangling modifier")
    remaining = shopping.residual(query, consumed)
    if remaining:
        unresolved.append("Unrecognized vocabulary: " + remaining)
    if re.search(r"\b(?:or|either|unless)\b", remaining):
        unresolved.append("Unsupported exclusion or alternative")
    if any(f in unresolved_fields for f in ("quantity","weight","height","width","budget","volume","battery_capacity")):
        unresolved.append("Ambiguous measurement")
    if "feature" in unresolved_fields:
        unresolved.append("Unsupported exclusion or feature scope")
    if len({c.value for c in constraints if c.field == "color" and c.polarity == "require"}) > 1:
        unresolved.append("Contradictory requirements or multiple color scope")
    if query.count('"') % 2 or re.search(r"[\x00-\x08]|[<>]=?\s*$",query):
        unresolved.append("Malformed input")
    return ExtractionResult(
        query=query,
        normalized_query=normalized_query,
        constraints=constraints,
        unresolved=unresolved,
        unresolved_fields=sorted(unresolved_fields),
    )
