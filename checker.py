"""Deterministic sentence-level policy matching."""

import re
from dataclasses import dataclass
from decimal import Decimal

FULL = 0.80
PARTIAL = 0.40
STOP = set("a an the is are be been was were do does did of to for by in on and".split())
ALIASES = {
    "employees": "employee", "staff": "employee", "workers": "employee",
    "refunds": "refund", "days": "day", "hours": "hour", "weeks": "week",
    "months": "month", "years": "year", "dollars": "dollar",
    "get": "receive", "receives": "receive", "gets": "receive",
    "can": "may", "allowed": "may", "permitted": "may", "available": "may",
    "required": "must", "shall": "must", "cannot": "not",
    "never": "not", "no": "not", "prohibited": "not", "forbidden": "not",
    "deadline": "within", "maximum": "within",
}
MODES = {"not", "must", "may"}
GENERIC = {"employee", "receive", "user", "users", "customer", "customers", "have", "has"}
BOUNDS = {"within", "minimum", "under", "over"}
UNITS = set("day hour week month year dollar %".split())
TOKEN = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+|[%$]")


def split_claims(text: str) -> list[str]:
    text = re.sub(r"(?m)^[ \t]*(?:[-*•]|\d+[.)])\s+", "", text)
    parts = re.split(r"[\r\n;•]+|(?<=[.!?])(?=\s|$)", text)
    return [part.strip() for part in parts if TOKEN.search(part)]


def normalize(text: str) -> list[str]:
    text = text.casefold().replace("’", "'").replace("can't", "cannot")
    text = re.sub(r"n't\b", " not", text)
    text = re.sub(r"\b(?:at most|up to|no more than)\b", "within", text)
    text = re.sub(r"\b(?:at least|no less than)\b", "minimum", text)
    text = re.sub(r"\bless than\b", "under", text)
    text = re.sub(r"\bmore than\b", "over", text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\$(\d+(?:\.\d+)?)", r"\1 dollar", text)
    return [ALIASES.get(t, t) for t in TOKEN.findall(text) if t not in STOP]


@dataclass(frozen=True)
class Statement:
    text: str
    words: frozenset[str]
    topic: frozenset[str]
    quantities: tuple[tuple[str, str, Decimal], ...]

    @classmethod
    def parse(cls, text: str):
        tokens = normalize(text)
        quantities = []
        for i, token in enumerate(tokens):
            if token[0].isdigit():
                unit = tokens[i + 1] if i + 1 < len(tokens) else ""
                bound = tokens[i - 1] if i else ""
                quantities.append((unit if unit in UNITS else "",
                                   bound if bound in BOUNDS else "", Decimal(token)))
        words = frozenset(tokens)
        topic = frozenset(t for t in words - MODES - BOUNDS - UNITS if not t[0].isdigit())
        return cls(text, words, topic, tuple(quantities))


def _coverage(c: Statement, e: Statement) -> float:
    return len(c.words & e.words) / max(1, len(c.words))


def calculate_coverage(claim: str, evidence: str) -> float:
    return _coverage(Statement.parse(claim), Statement.parse(evidence))


def _interval(bound, value):
    # Each endpoint consists of a value and an inclusive flag.
    if bound in {"within", "under"}:
        return (Decimal("-Infinity"), False), (value, bound == "within")
    if bound in {"minimum", "over"}:
        return (value, bound == "minimum"), (Decimal("Infinity"), False)
    return (value, True), (value, True)


def _conflict(c: Statement, e: Statement) -> str | None:
    if not c.topic or c.topic != e.topic:
        return None
    if ("not" in c.words) != ("not" in e.words):
        negative, positive = (c, e) if "not" in c.words else (e, c)
        if "must" in negative.words and "may" in positive.words and re.search(
            r"\bnot required\b", negative.text, re.I
        ):
            return None
        if c.quantities == e.quantities or not (c.quantities and e.quantities):
            return "The claim and policy have opposite polarity."
        return None
    if "not" in c.words or len(c.quantities) != 1 or len(e.quantities) != 1:
        return None
    unit, bound, value = c.quantities[0]
    other_unit, other_bound, other_value = e.quantities[0]
    if unit != other_unit:
        return None
    low, high = _interval(bound, value)
    other_low, other_high = _interval(other_bound, other_value)
    for upper, lower in ((high, other_low), (other_high, low)):
        if upper[0] < lower[0] or (upper[0] == lower[0] and not (upper[1] and lower[1])):
            return "The numeric constraints are incompatible."
    if bound and bound == other_bound and value != other_value:
        return "The stated policy limit differs."
    return None


def detect_contradiction(claim: str, evidence: str) -> str | None:
    return _conflict(Statement.parse(claim), Statement.parse(evidence))


def _evaluate(claim: str, policy: list[Statement]) -> dict:
    c = Statement.parse(claim)

    def result(verdict, evidence, reason):
        return dict(claim=claim, verdict=verdict, evidence=evidence, reason=reason)

    candidates = []
    for e in policy:
        shared = c.topic & e.topic
        if not shared or (c.topic != e.topic and not shared - GENERIC):
            continue
        if reason := _conflict(c, e):
            return result("CONTRADICTED", e.text, reason)
        score = _coverage(c, e)
        if score < PARTIAL:
            continue
        full = (score >= FULL and c.topic == e.topic and c.quantities == e.quantities
                and c.words & MODES == e.words & MODES)
        candidates.append((full, score, e.text))
    if not candidates:
        return result("UNSUPPORTED", None, "No sufficiently relevant policy statement.")
    full, _, evidence = max(candidates, key=lambda item: item[:2])
    if full:
        return result("SUPPORTED", evidence, "Terms, quantities and obligations match.")
    return result("PARTIALLY_SUPPORTED", evidence, "Only some claim details match.")


def evaluate_claim(claim: str, statements: list[str]) -> dict:
    return _evaluate(claim, [Statement.parse(s) for s in statements])


def check_answer(policy: str, answer: str) -> list[dict]:
    statements = []
    for s in split_claims(policy):
        statements.append(Statement.parse(s))
        # Keep the full row, but also index notes that repeat the category
        # so unrelated price columns don't obscure a standalone rule.
        if "|" in s:
            category, *_, note = s.split("|")
            label = category.partition("(")[0].strip()
            if label and set(normalize(label)) & set(normalize(note)):
                statements.append(Statement.parse(note.strip()))
    return [_evaluate(claim, statements) for claim in split_claims(answer)]
