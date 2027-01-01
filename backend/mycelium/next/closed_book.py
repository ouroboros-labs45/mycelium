"""Closed-book checker: a sentence may only say what the records say.

Rules (blueprint v2):
- every sentence carries at least one source id, and every id must exist in the record;
- a name that is not in the record is dropped;
- a number that is not in the record is dropped.
Dropped sentences are returned with the reason, never silently removed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pydantic import BaseModel

# Ordinary words that start sentences or greet people. A capitalised word outside this list and outside
# the record's names counts as a name the writer made up.
COMMON = set("""
a about after again all also am an and any are as at be because been before being both but by can could day days dear
do does done due each even every few for from further good great had has have hello hi hope how i if in into is it its
just kind kindly last let like many may me month months more most much my need no not now of on once only or other our
out over paid pay payment payments please quick quickly regards salaam same see settle settled she short should since so
some soon still such sure team than thank thanks that the their them then there these they this those thursday to today
tomorrow too under until up us very was we week weeks well were what when where which while who why will with would yes
yet you your yours monday tuesday wednesday friday saturday sunday january february march april june july august september
october november december jan feb mar apr jun jul aug sep sept oct nov dec best warm cheers note just reminder invoice
invoices order orders bill bills fee fees account amount balance delivery deliveries late early open next reply message
sorry apologies unfortunately going keep overcharged unpaid suppliers supplier customers customer money
expected runs stake between about problems what if in on nothing slips standing good-standing here happy glad great following ahead
""".split())

CURRENCY = {"aed", "inr", "kes", "ksh", "usd", "eur", "gbp", "sar", "rs", "rs.", "dh", "dhs"}
NUM = re.compile(r"(?<![\w-])\d[\d,]*(?:\.\d+)?(?![\w-])")
REF = re.compile(r"\b[A-Za-z]{1,6}[-/]?\d{2,}[\w/-]*\b")
WORD = re.compile(r"[A-Za-z][A-Za-z'&.-]*")


class Sentence(BaseModel):
    text: str
    sources: list[str] = []


class Dropped(BaseModel):
    text: str
    reason: str


class CheckResult(BaseModel):
    kept: list[Sentence] = []
    dropped: list[Dropped] = []


@dataclass
class Record:
    ids: set[str] = field(default_factory=set)          # source ids like "invoices.csv:94"
    names: set[str] = field(default_factory=set)        # customer, supplier, owner, business names
    numbers: set[str] = field(default_factory=set)      # numbers as code wrote them
    refs: set[str] = field(default_factory=set)         # invoice / order references

    def add_text(self, text: str) -> None:
        """Let code-written text (a template) vouch for its own numbers, refs and names."""
        for r in REF.findall(text):
            self.refs.add(r)
        for n in NUM.findall(REF.sub(" ", text)):
            self.numbers.add(_norm(n))
        for w in WORD.findall(text):
            if w[:1].isupper() and w.casefold() not in COMMON:
                self.names.add(w)


def _norm(n: str) -> str:
    n = n.replace(",", "")
    if "." in n:
        n = n.rstrip("0").rstrip(".")
    return n


def _name_words(record: Record) -> set[str]:
    out: set[str] = set()
    for name in record.names:
        for w in WORD.findall(name):
            out.add(w.casefold().strip(".'"))
    return out


def split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts += [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", line) if p.strip()]
    return parts


def check_sentence(s: Sentence, record: Record) -> str | None:
    """Return the reason to drop the sentence, or None to keep it."""
    if not s.sources:
        return "no source id"
    bad = [x for x in s.sources if x not in record.ids]
    if bad:
        return f"no valid source: {bad[0]}"
    text = s.text
    refs_lower = {r.casefold() for r in record.refs}
    for r in REF.findall(text):
        if r.casefold() not in refs_lower:
            return f"invented reference: {r}"
    rest = REF.sub(" ", text)
    allowed = {_norm(n) for n in record.numbers}
    for n in NUM.findall(rest):
        if _norm(n) not in allowed:
            return f"invented number: {n}"
    known = _name_words(record)
    for w in WORD.findall(rest):
        key = w.casefold().strip(".'")
        if not w[:1].isupper() or key in COMMON or key in CURRENCY or key in known:
            continue
        return f"invented name: {w}"
    return None


def check(sentences: list[Sentence | dict], record: Record) -> CheckResult:
    out = CheckResult()
    for raw in sentences:
        s = raw if isinstance(raw, Sentence) else Sentence(**raw)
        reason = check_sentence(s, record)
        if reason:
            out.dropped.append(Dropped(text=s.text, reason=reason))
        else:
            out.kept.append(s)
    return out


def check_text(text: str, sources: list[str], record: Record) -> CheckResult:
    """A block of free text (a reworded draft): every sentence inherits the draft's sources."""
    return check([Sentence(text=t, sources=sources) for t in split_sentences(text)], record)
