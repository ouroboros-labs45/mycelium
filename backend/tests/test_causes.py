import random

import pytest

from mycelium.business import PROCESSES, Brief, understand
from mycelium.causes import POSSIBLE, CaseLog, attribute, rate_gap, start_here, Link, trace


@pytest.fixture(autouse=True)
def rules_only(monkeypatch):
    monkeypatch.delenv("MYCELIUM_ENCODER", raising=False)


def links(text):
    return {(x.source, x.target): x.basis for x in understand(Brief(description=text)).links}


@pytest.mark.parametrize("text, source, target", [
    ("Suppliers deliver late, so we run out of parts.", "Supplier coordination", "Inventory"),
    ("Because suppliers deliver late, we have stockouts.", "Supplier coordination", "Inventory"),
    ("We have unpaid invoices because of late deliveries.", "Delivery", "Receivables"),
    ("Rework leads to material wastage.", "Quality", "Resource use"),
    ("No-shows, which means unfilled shifts.", "Scheduling", "Staffing"),
])
def test_stated_links_keep_direction_and_words(text, source, target):
    found = understand(Brief(description=text))
    link = next(x for x in found.links if x.basis == "stated")
    assert (link.source, link.target) == (source, target)
    assert link.evidence in text


@pytest.mark.parametrize("text", [
    "We have late deliveries, not because of supplier delays.",
    "If suppliers deliver late, we run out of parts.",
    "We have rework so that is that. We have no-shows.",
    "We have late deliveries and high churn so much that we worry.",
])
def test_no_stated_link_from_negation_conditions_or_filler(text):
    assert "stated" not in links(text).values()


def test_common_links_are_questions_and_the_owner_wins_on_direction():
    found = understand(Brief(description="We have stockouts. We have late deliveries."))
    link, = found.links
    assert link.basis == "possible" and link.check.endswith("?") and not link.evidence
    assert links("We have stockouts because of late deliveries.") == {("Delivery", "Inventory"): "stated"}


def test_library_uses_known_teams_and_has_no_loops():
    teams = {p.queue for p in PROCESSES}
    after = {}
    for a, b, _ in POSSIBLE:
        assert a in teams and b in teams
        after.setdefault(a, set()).add(b)

    def walk(team, path):
        assert team not in path
        for nxt in after.get(team, ()):
            walk(nxt, path | {team})
    for team in after:
        walk(team, frozenset())


def test_start_here_names_the_upstream_team_and_declines_on_ties_and_loops():
    found = understand(Brief(description="Suppliers deliver late. We have stockouts, delivery delays and unpaid invoices."))
    assert found.start_here.queue == "Supplier coordination"
    assert set(found.start_here.may_affect) == {"Inventory", "Delivery", "Receivables"}

    def link(a, b):
        return Link(source=a, target=b, basis="possible", check="?")
    assert start_here([link("A", "B"), link("B", "A")]) is None
    assert start_here([link("A", "C"), link("B", "C")]) is None
    assert start_here([]) is None


def log(*cases):
    """Each case is a list of (step, days late or None if open). Due dates are a week apart."""
    rows = ["case,step,due,done"]
    for i, steps in enumerate(cases):
        for k, (step, late) in enumerate(steps):
            done = "" if late is None else f"2026-0{k + 1}-{10 + late:02d}"
            rows.append(f"C{i},{step},2026-0{k + 1}-10,{done}")
    return CaseLog(csv="\n".join(rows))


def test_days_always_add_up_and_recovered_days_do_not_count():
    assert attribute([("A", 5), ("B", 2), ("C", 6)]) == {"A": 2, "C": 4}
    assert attribute([("A", 3), ("B", 0), ("C", 2)]) == {"C": 2}
    rng = random.Random(3)
    for _ in range(500):
        case = [(s, rng.randint(0, 9)) for s in "ABCDE"]
        assert sum(attribute(case).values()) == case[-1][1]


def test_start_is_where_delay_entered_not_the_step_that_is_late_most_often():
    report = trace(log(*[[("Parts", 5), ("Build", 5), ("Ship", 6)]] * 8,
                       *[[("Parts", 0), ("Build", 0), ("Ship", 1)]] * 3, *[[("Parts", 0), ("Build", 0), ("Ship", 0)]] * 9))
    assert (report.first_step, report.most_often_late) == ("Parts", "Ship")
    assert report.days_late == sum(s.days_added for s in report.steps) == 51
    first = report.handoffs[0]
    assert (first.verdict, first.late_after_late, first.late_after_on_time) == ("follows", (8, 8), (0, 12))


def test_declines_with_few_cases_ties_or_unstable_lead():
    few = trace(log(*[[("Parts", 5), ("Ship", 5)]] * 4))
    assert few.first_step is None and "at least 5" in few.message
    assert few.handoffs[0].verdict == "not enough records" and few.handoffs[0].low is None
    assert trace(log(*[[("Parts", 0), ("Ship", 0)]] * 9)).message.startswith("No finished case")
    tie = trace(log(*[[("Parts", 2), ("Ship", 4)]] * 6))
    assert tie.first_step is None and "same number" in tie.message
    close = trace(log(*[[("Parts", 4), ("Ship", 4)]] * 4, *[[("Parts", 0), ("Ship", 5)]] * 3))
    assert close.first_step is None and close.stability < .9


def test_open_steps_are_counted_but_never_bridged():
    report = trace(log(*[[("Parts", 5), ("Build", None), ("Ship", 5)]] * 6))
    assert report.open_rows == 6 and report.cases == 0
    assert report.handoffs == []


@pytest.mark.parametrize("csv, words", [
    ("order,step,due,done\n1,A,2026-01-01,", "header"),
    ("case,step,due,done", "at least one row"),
    ("case,step,due,done\n1,A,01/02/2026,", "Line 2: write dates"),
    ("case,step,due,done\n1,A,,2026-01-01", "Line 2: write dates"),
    ("case,step,due,done\n1,A,2026-01-01,\n1,a,2026-01-02,", "already has"),
    ("case,step,due,done\n1,A,2026-01-01", "expected 4 values"),
    ('case,step,due,done\n1,"A,2026-01-01,', "Line"),
    ("case,step,due,done\n" + "\n".join(f"1,S{i},2026-01-01," for i in range(13)), "12 different steps"),
])
def test_bad_records_are_named_and_nothing_is_analysed(csv, words):
    report = trace(CaseLog(csv=csv))
    assert words in " ".join(report.errors)
    assert not report.steps and report.first_step is None


def test_interval_matches_newcombe_worked_example():
    # Newcombe 1998, method 10: 56/70 against 48/80 gives 0.0524 to 0.3339.
    low, high = rate_gap(56, 70, 48, 80, 1.959964)
    assert (round(low, 4), round(high, 4)) == (0.0524, 0.3339)


def test_same_file_same_answer():
    records = log(*[[("Parts", 5), ("Ship", 6)]] * 9)
    assert trace(records) == trace(records)


def test_endpoint_reads_records_without_creating_a_company():
    from fastapi.testclient import TestClient
    from mycelium.api.custom import create_custom_app
    app = create_custom_app()
    with TestClient(app) as client:
        body = client.post("/api/custom/trace", json={"csv": log(*[[("Parts", 5), ("Ship", 6)]] * 9).csv})
        assert body.status_code == 200 and body.json()["first_step"] == "Parts"
        assert client.post("/api/custom/trace", json={"csv": "x" * 48_001}).status_code == 422
    assert not app.state.manager.sessions
    app.state.manager.close()
