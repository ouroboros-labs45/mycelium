"""Plain owner wording. Sentences live in scripts/owner_sentences.json so the benchmark and the tests agree."""
import json
import re
import time
from pathlib import Path

import pytest
from mycelium.business import PROCESSES, Brief, understand
from mycelium.owner_words import RULES, problems

SETS = json.loads((Path(__file__).parents[2] / "scripts/owner_sentences.json").read_text())
CASES = [tuple(c) for name in ("tune", "held_out") for c in SETS[name]]


def found(text):
    return {s.queue for s in understand(Brief(description=text)).suggestions}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("MYCELIUM_ENCODER", raising=False)


@pytest.mark.parametrize("text, expected", CASES)
def test_everyday_wording(text, expected):
    assert found(text) == set(expected)


def test_one_owner_sentence_gives_three_problems_and_a_chain():
    text = "I run a bakery with 6 staff. My flour supplier is always late so we run out of bread flour, and cafes pay me late."
    result = understand(Brief(description=text))
    assert [s.queue for s in result.suggestions] == ["Suppliers", "Stock", "Getting paid"]
    assert [s.evidence for s in result.suggestions] == [
        "My flour supplier is always late", "we run out of bread flour", "cafes pay me late"]
    link = next(l for l in result.links if l.basis == "stated")
    assert (link.source, link.target) == ("Suppliers", "Stock")


@pytest.mark.parametrize("text", [
    "We help restaurants cut food waste and reduce high energy bills.",
    "We are an insurance agency with high growth.",
    "Our prices include delivery and fitting.",
    "Members can cancel at any time.",
    "Staff leave at five and the night team takes over.",
    "We are open late on Fridays.",
    "If a supplier were late we would run out of flour.",
    "Our costs are not rising.",
])
def test_ordinary_descriptions_raise_nothing(text):
    result = understand(Brief(description=text))
    assert not result.suggestions and not result.unplaced


def test_not_understood_is_said_out_loud():
    result = understand(Brief(description="We make candles. The wicks keep drowning and it is a nightmare."))
    assert result.unplaced == ["The wicks keep drowning and it is a nightmare"]
    assert not result.suggestions


def test_what_you_owe_is_never_a_collection():
    for text in ("We pay our suppliers late.", "I owe the landlord two months of rent.", "We haven't paid the wholesaler yet."):
        assert "Getting paid" not in found(text)


def test_every_excerpt_is_the_owners_words_and_every_rule_has_a_team():
    teams = {p.queue for p in PROCESSES}
    assert {team for team, _ in RULES} == teams
    for text, _ in CASES:
        assert all(s.evidence in text for s in understand(Brief(description=text)).suggestions)
        for sentence in re.split(r"[.!?]\s*", text):
            spans = problems(sentence)
            assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))


def test_long_awkward_text_stays_fast():
    started = time.perf_counter()
    for text in ("our costs and " * 170, "customers " * 240, "late late, " * 218, "x" * 2400, "we need people who " * 126):
        understand(Brief(description=text[:2400]))
    assert time.perf_counter() - started < 5


def test_every_clause_we_could_not_place_is_listed():
    result = understand(Brief(description="The cook quit, VAT is not filed and the food arrives cold."))
    assert [s.queue for s in result.suggestions] == ["Staffing"]
    assert result.unplaced == ["VAT is not filed", "the food arrives cold"]
    assert {u.reason for u in result.unplaced_detail} == {"only another part of this sentence matched"}
    assert all(u.sentence.startswith("The cook quit") for u in result.unplaced_detail)


def test_arabic_is_listed_not_dropped():
    result = understand(Brief(description="المورد يتأخر دائما والعملاء لا يدفعون"))
    assert result.unplaced and result.unplaced_detail[0].reason == "no team matched"


def test_a_clean_sentence_adds_nothing():
    result = understand(Brief(description="I own a cafe in Deira and we have 12 staff. The cook quit."))
    assert [s.queue for s in result.suggestions] == ["Staffing"]
    assert result.unplaced == [] and result.unplaced_detail == []


def test_unplaced_is_capped_at_twenty():
    text = " ".join(f"The zork{i} keeps drowning." for i in range(30))
    assert len(understand(Brief(description=text)).unplaced) == 20
