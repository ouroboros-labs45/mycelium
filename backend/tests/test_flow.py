"""Lists with only the dates things happened: the order of the work, where days go, and what is stuck."""
import random
from datetime import date, timedelta

import pytest

from mycelium.causes import CaseLog
from mycelium.flow import check

TODAY = date(2026, 12, 31)
STAGES = ["Ordered", "Parts in", "Made", "Delivered", "Paid"]


def day(n):
    return date(2026, 8, 1) + timedelta(n)


def tracker(gaps, stages=STAGES, columns=None, case="Job"):
    """One row per job: days between stages. Fewer gaps than stages leaves the rest blank."""
    columns = columns or stages
    rows = [",".join([case, *columns])]
    for i, g in enumerate(gaps):
        at, dates = i * 3, {}
        for k, s in enumerate(stages[:len(g) + 1]):
            at += g[k - 1] if k else 0
            dates[s] = str(day(at))
        rows.append(",".join([f"J{i}", *(dates.get(c, "") for c in columns)]))
    return CaseLog(csv="\n".join(rows), today=TODAY)


SLOW_PAY = [[7, 3, 1, 20 + i % 5] for i in range(8)]


def test_it_finds_the_order_the_total_and_the_slow_stage():
    r = check(tracker(SLOW_PAY))
    f = r.flow
    assert not r.errors and f.stages == STAGES and f.finished == 8
    assert (f.gaps[f.slowest].source, f.gaps[f.slowest].target) == ("Delivered", "Paid")
    assert sum(g.average for g in f.gaps) == pytest.approx(f.average_total)          # the parts add up


def test_column_order_in_the_sheet_does_not_matter():
    mixed = ["Paid", "Made", "Ordered", "Delivered", "Parts in"]
    assert check(tracker(SLOW_PAY, columns=mixed)).flow == check(tracker(SLOW_PAY)).flow


def test_stuck_means_longer_than_nine_in_ten_finished_jobs():
    r = check(tracker([*SLOW_PAY, [7, 3, 1], [7, 3], []]))
    assert r.flow.finished == 8
    # J8 was delivered on day 35 and is unpaid; J9 is made and not delivered; J10 is ordered and has no parts.
    assert {s.case: (s.since, s.waiting_for) for s in r.flow.stuck} == {
        "J8": ("Delivered", "Paid"), "J9": ("Made", "Delivered"), "J10": ("Ordered", "Parts in")}
    assert all(s.days > s.limit for s in r.flow.stuck)
    early = tracker([*SLOW_PAY, [7, 3, 1]])
    early.today = day(8 * 3 + 11 + 24)                                               # as long as the slowest: not stuck yet
    assert not any(s.case == "J8" for s in check(early).flow.stuck)


def test_a_log_with_one_row_per_event():
    rows = [f"T{i},{s},{day(i * 2 + n)}" for i in range(6) for s, n in (("Won", 19), ("Received", 0), ("Quoted", 2))]
    r = check(CaseLog(csv="Ticket,Stage,Date\n" + "\n".join(rows), today=TODAY))
    assert r.flow.stages == ["Received", "Quoted", "Won"] and r.flow.slowest == 1


def test_two_dates_give_the_usual_time_and_who_is_still_waiting():
    rows = [f"{i},Sri Mills,{day(i)},{day(i + 5)}" for i in range(6)] + [f"9,Sri Mills,{day(100)},"]
    r = check(CaseLog(csv="PO,Supplier,Order date,Arrived\n" + "\n".join(rows), today=TODAY))
    assert r.message.startswith("5 days on average")
    assert [(s.case, s.who, s.waiting_for) for s in r.flow.stuck] == [("9", "Sri Mills", "Arrived")]


def test_few_jobs_and_even_stages_name_nothing():
    few = check(tracker(SLOW_PAY[:4])).flow
    assert few.slowest is None and few.stuck == []
    assert check(tracker([[5, 5, 5, 5]] * 9)).flow.slowest is None


def test_a_due_date_still_means_a_lateness_check():
    r = check(CaseLog(csv="Order,Order date,Promised,Arrived\n1,2026-09-01,2026-09-05,2026-09-07", today=TODAY))
    assert r.flow is None and r.finished_late == 1


def test_unclear_or_wrong_dates_stop_the_check():
    assert check(CaseLog(csv="Job,Ordered,Made\n1,03/04/2026,05/06/2026")).ask_dates
    assert not check(CaseLog(csv="Job,Ordered,Made\n1,03/04/2026,05/06/2026", dates="day first")).errors
    bad = check(CaseLog(csv="Job,Ordered,Made\n1,2026-09-01,2026-09-02\n2,2026-09-01,2026-09-03\n3,2026-09-01,soon"))
    assert "Line 4" in bad.errors[0] and bad.flow is None
    twice = check(CaseLog(csv="Job,Ordered,Made\n1,2026-09-01,2026-09-02\n1,2026-09-01,2026-09-03"))
    assert "listed twice" in twice.errors[0]


def test_a_job_with_dates_backwards_is_left_out_and_counted():
    r = check(tracker([*SLOW_PAY, [7, -30, 1, 20]]))
    assert r.flow.out_of_order == 1 and r.flow.finished == 8


def test_no_slow_stage_is_named_when_they_are_equally_slow():
    """200 random lists where every stage takes 1 to 9 days: a name here is a false alarm."""
    rng, named, right = random.Random(11), 0, 0
    for _ in range(200):
        even = [[rng.randint(1, 9) for _ in range(4)] for _ in range(20)]
        named += check(tracker(even)).flow.slowest is not None
        slow = [[*g[:2], g[2] + 8, g[3]] for g in even]
        right += check(tracker(slow)).flow.slowest == 2
    assert named <= 30 and right >= 190, (named, right)


def test_people_are_named_even_when_the_heading_is_new_to_us():
    rows = [f"Asha {i},{day(i)},{day(i + 9)},{day(i + 30)}" for i in range(6)] + [f"Kabir,{day(40)},{day(50)},"]
    r = check(CaseLog(csv="Candidate,Applied,Interview,Joined\n" + "\n".join(rows), today=TODAY))
    assert [(s.case, s.who) for s in r.flow.stuck] == [("Kabir", "")] and r.columns.who == "Candidate"
    late = check(CaseLog(csv="Property,Due,Paid\nFlat 2,2026-12-01,", today=TODAY))
    assert late.overdue[0].name == "Flat 2"


@pytest.mark.parametrize("sheet", [
    "My jobs 2026,,\nJob,Ordered,Made\n7,2026-09-01,2026-09-03",
    "My jobs, 2026\n\nJob\tOrdered\tMade\n7\t2026-09-01\t2026-09-03",
])
def test_a_title_above_the_headings_is_skipped(sheet):
    r = check(CaseLog(csv=sheet, today=TODAY))
    assert not r.errors and r.flow.stages == ["Ordered", "Made"] and r.columns.case == "Job"


def test_line_numbers_still_match_the_sheet_below_a_title():
    rows = "\n".join(f"{i},2026-09-01,{'soon' if i == 3 else '2026-09-04'}" for i in range(6))
    assert check(CaseLog(csv="My jobs 2026,,\nJob,Ordered,Made\n" + rows)).errors[0].startswith("Line 6:")
