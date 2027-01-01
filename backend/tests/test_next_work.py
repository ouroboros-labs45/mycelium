from mycelium.next.ingest import read_business
from mycelium.next.rewind import rewind
from mycelium.next.work import Correction, LEVELS, draft, group_jobs, ladders, number


def _sample_jobs_and_catches():
    files = [
        {
            "name": "receivables.csv",
            "text": (
                "Invoice,Customer,Amount (KES),Due,Paid\n"
                "INV-1,Asha Foods,1500.00,2026-11-01,\n"
                "INV-2,Bora Mart,2200.00,2026-11-02,\n"
                "INV-3,Chai Corner,800.00,2026-11-03,2026-11-10\n"
            ),
        },
        {
            "name": "payables.csv",
            "text": (
                "Bill,Supplier,Amount (KES),Due,Paid\n"
                "BILL-1,Nairobi Millers,4000.00,2026-11-01,\n"
            ),
        },
    ]
    biz = read_business(files, as_of="2026-12-01")
    rw = rewind(biz)
    jobs = {j.id: j for j in group_jobs(rw.catches)}
    by_id = {c.id: c for c in rw.catches}
    return jobs, by_id


def test_edit_greeting_and_cut_line_applies_to_next_draft():
    jobs, by_id = _sample_jobs_and_catches()
    j1 = jobs["unpaid_in|Asha Foods"]
    j2 = jobs["unpaid_in|Bora Mart"]

    d1 = draft(j1, by_id, [], ladder=None)
    assert d1.text.startswith("Hi Asha Foods,")
    assert "Please settle it within 7 days." in d1.text

    edited = d1.text.replace("Hi Asha Foods,", "Salaam Asha Foods,").replace(
        "Please settle it within 7 days.\n", ""
    )
    corrections = number([
        Correction(
            job_id=j1.id,
            kind=j1.kind,
            helper=j1.helper,
            who=j1.who,
            verdict="edit",
            draft=d1.text,
            final=edited,
        )
    ])

    d2 = draft(j2, by_id, corrections, ladder=None)
    assert d2.text.startswith("Salaam Bora Mart,")
    assert "Please settle it within 7 days." not in d2.text
    assert len(d2.changed_by) == 2
    assert all(lesson.correction == 0 and "#1" in lesson.because for lesson in d2.changed_by)

    # Same work group ("reminders") with a different kind (paid_late) also inherits the greeting
    j3 = jobs["paid_late|Chai Corner"]
    d3 = draft(j3, by_id, corrections, ladder=None)
    assert d3.text.startswith("Salaam Chai Corner,")
    assert any(lesson.rule == "greeting" and "#1" in lesson.because for lesson in d3.changed_by)


def test_reject_i_call_them_myself_makes_customer_watch_only():
    jobs, by_id = _sample_jobs_and_catches()
    j1 = jobs["unpaid_in|Asha Foods"]
    d1 = draft(j1, by_id, [], ladder=None)

    corrections = number([
        Correction(
            job_id=j1.id,
            kind=j1.kind,
            helper=j1.helper,
            who=j1.who,
            verdict="reject",
            draft=d1.text,
            reason="I call them myself",
        )
    ])

    d_again = draft(j1, by_id, corrections, ladder=None)
    assert d_again.level == 0
    assert d_again.level_name == "watch"
    assert d_again.watch_only is True
    assert any(l.rule == "skip_who" and l.value == "Asha Foods" for l in d_again.changed_by)

    # Another customer in the same work group is not watch-only
    j2 = jobs["unpaid_in|Bora Mart"]
    d_other = draft(j2, by_id, corrections, ladder=None)
    assert d_other.level == 1
    assert d_other.watch_only is False


def test_trust_ladder_promotion_and_unpaid_out_ceiling():
    approvals_in = [
        Correction(job_id=f"unpaid_in|Cust{i}", kind="unpaid_in", helper="Money", who=f"Cust{i}", verdict="approve")
        for i in range(10)
    ]
    lad = ladders(number(approvals_in[:5]))
    in_lane = lad["Money|unpaid_in"]
    assert in_lane.level == 1
    assert in_lane.streak == 5
    assert in_lane.can_promote is True
    assert in_lane.ceiling == 3

    in_lane_top = ladders(
        number(approvals_in),
        promotions=[
            {"lane": "Money|unpaid_in", "level": 2, "after": 5},
            {"lane": "Money|unpaid_in", "level": 3, "after": 10},
        ],
    )["Money|unpaid_in"]
    assert in_lane_top.level == 3
    assert in_lane_top.name == "act alone under a limit"

    # unpaid_out: 5 approvals offers promotion to level 2 ("act after yes"),
    # but never reaches level 3 ("act alone under a limit") even with more approvals or explicit promotion request.
    approvals_out = [
        Correction(job_id=f"unpaid_out|Sup{i}", kind="unpaid_out", helper="Money", who=f"Sup{i}", verdict="approve")
        for i in range(10)
    ]
    lad_out_5 = ladders(number(approvals_out[:5]))["Money|unpaid_out"]
    assert lad_out_5.level == 1
    assert lad_out_5.can_promote is True
    assert lad_out_5.ceiling == 2
    assert LEVELS[2] == "act after yes"
    assert LEVELS[3] == "act alone under a limit"

    lad_out_promoted = ladders(
        number(approvals_out),
        promotions=[
            {"lane": "Money|unpaid_out", "level": 2, "after": 5},
            {"lane": "Money|unpaid_out", "level": 3, "after": 10},
        ],
    )["Money|unpaid_out"]
    assert lad_out_promoted.level == 2
    assert lad_out_promoted.name == "act after yes"
    assert lad_out_promoted.can_promote is False
