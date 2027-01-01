from datetime import date

from mycelium.next.dream import tidy
from mycelium.next.ingest import parse_date, read_business, read_file
from mycelium.next.rewind import rewind


def test_parse_date_formats():
    assert parse_date("15/03/2026", month_first=False) == date(2026, 3, 15)
    assert parse_date("03/04/2026", month_first=False) == date(2026, 4, 3)

    assert parse_date("03/15/2026", month_first=True) == date(2026, 3, 15)
    assert parse_date("03/04/2026", month_first=True) == date(2026, 3, 4)

    assert parse_date("2026-12-12", month_first=False) == date(2026, 12, 12)
    assert parse_date("2026-12-03", month_first=True) == date(2026, 12, 3)
    assert parse_date("12 Dec 2026", month_first=False) == date(2026, 12, 12)
    assert parse_date("Dec 12, 2026", month_first=False) == date(2026, 12, 12)
    assert parse_date("Dec 12, 2026", month_first=True) == date(2026, 12, 12)


def test_file_level_date_detection_when_day_over_12():
    dmy_csv = (
        "PO,Supplier,Promised,Arrived\n"
        "PO-1,Acme,15/03/2026,16/03/2026\n"
        "PO-2,Acme,03/04/2026,05/04/2026\n"
    )
    rep_dmy = read_file("dmy.csv", dmy_csv, answers={})
    assert rep_dmy.date_style == "day first"
    assert not any(q.id == "dmy.csv:dates" for q in rep_dmy.questions)
    assert rep_dmy.rows[0].promised == date(2026, 3, 15)
    assert rep_dmy.rows[1].promised == date(2026, 4, 3)
    assert rep_dmy.rows[1].arrived == date(2026, 4, 5)

    mdy_csv = (
        "PO,Supplier,Promised,Arrived\n"
        "PO-1,Acme,03/15/2026,03/16/2026\n"
        "PO-2,Acme,03/04/2026,05/04/2026\n"
    )
    rep_mdy = read_file("mdy.csv", mdy_csv, answers={})
    assert rep_mdy.date_style == "month first"
    assert not any(q.id == "mdy.csv:dates" for q in rep_mdy.questions)
    assert rep_mdy.rows[0].promised == date(2026, 3, 15)
    assert rep_mdy.rows[1].promised == date(2026, 3, 4)
    assert rep_mdy.rows[1].arrived == date(2026, 5, 4)


def test_ambiguous_dates_ask_question_and_answer_changes_result():
    ambiguous_csv = (
        "PO,Supplier,Promised,Arrived\n"
        "PO-1,Acme,05/04/2026,06/04/2026\n"
        "PO-2,Acme,01/02/2026,01/02/2026\n"
    )
    files = [{"name": "orders.csv", "text": ambiguous_csv}]

    biz_unanswered = read_business(files, as_of="2026-12-01")
    date_qs = [q for q in biz_unanswered.questions if q.id == "orders.csv:dates"]
    assert len(date_qs) == 1
    assert date_qs[0].options == ["day first", "month first"]
    rw_default = rewind(biz_unanswered)
    assert rw_default.catches[0].days == 1  # 5 Apr -> 6 Apr

    biz_dmy = read_business(files, answers={"orders.csv:dates": "day first"}, as_of="2026-12-01")
    assert not any(q.id == "orders.csv:dates" for q in biz_dmy.questions)
    assert biz_dmy.files[0].rows[0].promised == date(2026, 4, 5)

    biz_mdy = read_business(files, answers={"orders.csv:dates": "month first"}, as_of="2026-12-01")
    assert not any(q.id == "orders.csv:dates" for q in biz_mdy.questions)
    assert biz_mdy.files[0].rows[0].promised == date(2026, 5, 4)
    assert biz_mdy.files[0].rows[0].arrived == date(2026, 6, 4)
    rw_mdy = rewind(biz_mdy)
    assert rw_mdy.catches[0].days == 31  # 4 May -> 4 Jun


def test_tidy_removes_impossible_dates_and_duplicates():
    csv_text = (
        "Invoice No,Retailer,Amount (GBP),Invoice date,Due date,Paid date\n"
        "INV-1,Maple,100.00,2026-07-01,2026-07-31,2026-08-05\n"
        "INV-1,Maple,100.00,2026-07-01,2026-07-31,2026-08-05\n"   # exact duplicate (line 3)
        "INV-2,Oak,200.00,2026-08-18,2026-09-17,2026-08-13\n"     # finished before started (line 4)
        "INV-3,Pine,300.00,2026-08-01,2026-08-31,2026-08-20\n"
    )
    biz = read_business([{"name": "rec.csv", "text": csv_text}], as_of="2026-12-01")
    assert len(biz.files[0].rows) == 4

    clean_biz, fixes = tidy(biz)
    assert [r.id for r in clean_biz.files[0].rows] == ["INV-1", "INV-3"]
    assert [(fx.kind, fx.line) for fx in fixes] == [("duplicate", 3), ("impossible_date", 4)]
