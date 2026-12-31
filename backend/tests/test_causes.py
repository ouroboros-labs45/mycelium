import random
from datetime import date, timedelta

import pytest

from mycelium.business import PROCESSES, Brief, understand
from mycelium.causes import POSSIBLE, CaseLog, attribute, rate_gap, start_here, Link, trace


@pytest.fixture(autouse=True)
def rules_only(monkeypatch):
    monkeypatch.delenv("MYCELIUM_ENCODER", raising=False)


def links(text):
    return {(x.source, x.target): x.basis for x in understand(Brief(description=text)).links}


@pytest.mark.parametrize("text, source, target", [
    ("Suppliers deliver late, so we run out of parts.", "Suppliers", "Stock"),
    ("Because suppliers deliver late, we have stockouts.", "Suppliers", "Stock"),
    ("We have unpaid invoices because of late deliveries.", "Delivery", "Getting paid"),
    ("Rework leads to material wastage.", "Quality", "Waste"),
    ("No-shows, which means unfilled shifts.", "Bookings", "Staffing"),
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
    assert links("We have stockouts because of late deliveries.") == {("Delivery", "Stock"): "stated"}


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
    assert found.start_here.queue == "Suppliers"
    assert set(found.start_here.may_affect) == {"Stock", "Delivery", "Getting paid"}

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
    ("order,step,done\n1,A,2026-01-01", "promised or due date"),
    ("order,due\n1,2026-01-01", "date it was done"),
    ("case,step,due,done", "at least one row"),
    ("case,step,due,done\n1,A,01/02/2026,", "3rd of April or March 4th"),
    ("case,step,due,done\n1,A,13/02/2026,\n2,A,02/13/2026,", "Use one style"),
    ("case,step,due,done\n1,A,31/02/2026,", "Line 2: “31/02/2026”"),
    ("order,promised,arrived,delivered\n1,2026-01-01,2026-01-01,2026-01-01", "Several columns look like dates"),
    ("order,due,done\n1,2026-01-01,\n1,2026-01-01,", "listed twice"),
    ("case,step,due,done\n1,A,,2026-01-01", "Line 2: “blank”"),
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


BAKERY = """Order no\tSupplier\tOrder date\tPromised\tArrived\tAmount
101\tSri Mills\t01/09/2026\t03/09/2026\t07/09/2026\t4,200
102\tSri Mills\t08/09/2026\t10/09/2026\t15/09/2026\t4,100
103\tCity Dairy\t08/09/2026\t09/09/2026\t09/09/2026\t900
104\tSri Mills\t15/09/2026\t17/09/2026\t17/09/2026\t4,300
105\tCity Dairy\t29/09/2026\t01/10/2026\t30/09/2026\t950
106\tSri Mills\t01/10/2026\t03/10/2026\t09/10/2026\t4,250
107\tSri Mills\t08/10/2026\t10/10/2026\t12/10/2026\t4,250
108\tSri Mills\t15/10/2026\t17/10/2026\t20/10/2026\t4,250
109\tCity Dairy\t15/10/2026\t17/10/2026\tpending\t950"""


def test_an_owners_own_list_pasted_from_a_spreadsheet():
    report = trace(CaseLog(csv=BAKERY))
    assert not report.errors
    assert (report.columns.case, report.columns.who, report.columns.due, report.columns.done) == ("Order no", "Supplier", "Promised", "Arrived")
    assert report.columns.ignored == ["Order date", "Amount"]          # said out loud, never silently dropped
    assert (report.cases, report.finished_late, report.open_rows) == (8, 5, 1)
    assert [(w.name, w.on_time, w.finished, w.typical_days) for w in report.who] == [("Sri Mills", 1, 6, 4), ("City Dairy", 2, 2, None)]
    assert [(m.name, m.on_time, m.finished) for m in report.months] == [("2026-09", 2, 4), ("2026-10", 1, 4)]
    assert report.first_step is None                                   # one date pair cannot show where delay starts
    assert report.message.startswith("5 of 8 were late, usually by 4 days.")


def test_ambiguous_dates_are_asked_about_not_guessed():
    text = "invoice no,customer,due,paid\n1,Cafe A,03/04/2026,05/04/2026"
    asked = trace(CaseLog(csv=text))
    assert asked.ask_dates and asked.errors and not asked.cases
    assert trace(CaseLog(csv=text, dates="day first")).steps[0].typical_days == 2
    assert trace(CaseLog(csv=text, dates="month first")).steps[0].typical_days == 61


@pytest.mark.parametrize("due, done", [("2026-09-03", "2026-09-05"), ("3 Sep 2026", "5 Sep 2026"), ("03-Sep-26", "05-Sep-26"),
                                       ("13/09/26", "15/09/26"), ("13.09.2026", "15.09.2026"), ("2026-09-03 00:00:00", "2026-09-05 00:00:00")])
def test_date_styles(due, done):
    report = trace(CaseLog(csv=f"job,due,done\n1,{due},{done}"))
    assert not report.errors and report.steps[0].typical_days == 2


def test_one_row_per_order_with_a_pair_of_dates_for_each_step():
    long, wide = ["case,step,due,done"], ["Job,Parts due,Parts received,Dispatch due,Dispatch done"]
    for i in range(12):
        late = 5 if i % 2 else 0
        a, b = date(2026, 1, 1) + timedelta(i), date(2026, 1, 10) + timedelta(i)
        long += [f"{i},Parts,{a},{a + timedelta(late)}", f"{i},Dispatch,{b},{b + timedelta(late)}"]
        wide += [f"{i},{a},{a + timedelta(late)},{b},{b + timedelta(late)}"]
    one, two = trace(CaseLog(csv="\n".join(long))), trace(CaseLog(csv="\n".join(wide)))
    assert two.first_step == one.first_step == "Parts"
    assert [s.model_dump() for s in one.steps] == [s.model_dump() for s in two.steps]
