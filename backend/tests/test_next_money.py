import pytest

from mycelium.next.ingest import parse_money, read_business
from mycelium.next.rewind import expected_fee, rewind


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1,234.56", (123456, "")),
        ("1.234,56", (123456, "")),
        ("1,20,000", (12000000, "")),
        ("KSh 3,579.06", (357906, "KES")),
        ("AED 2,770.59", (277059, "AED")),
        ("€12,50", (1250, "EUR")),
    ],
)
def test_parse_money_valid(raw: str, expected: tuple[int, str]):
    assert parse_money(raw) == expected


@pytest.mark.parametrize("raw", ["-", ""])
def test_parse_money_rejects_empty_or_dash(raw: str):
    with pytest.raises(ValueError):
        parse_money(raw)


@pytest.mark.parametrize(
    ("base", "rate", "expected"),
    [
        (100050, 2.9, 2901),    # 100050 * 2.9% = 2901.45 -> 2901
        (1000, 2.45, 25),       # exact .5 minor unit (24.5) rounds half-up to 25 (not banker's 24)
        (1000, 2.55, 26),       # exact .5 minor unit (25.5) rounds half-up to 26
        (1000, 2.449, 24),      # 24.49 -> 24
        (100, 1.5, 2),          # 1.5 -> 2
        (100, 1.499, 1),        # 1.499 -> 1
        (0, 2.9, 0),
        (10000, 0.0, 0),
    ],
)
def test_expected_fee_half_up(base: int, rate: float, expected: int):
    assert expected_fee(base, rate) == expected


def test_rewind_never_mixes_currencies():
    files = [
        {
            "name": "kenya_bills.csv",
            "text": (
                "Invoice,Customer,Amount (KES),Due,Paid\n"
                "K-1,Asha,1000.00,2026-11-01,\n"
                "K-2,Bora,250.50,2026-11-05,2026-11-10\n"
            ),
        },
        {
            "name": "dubai_bills.csv",
            "text": (
                "Invoice,Customer,Amount (AED),Due,Paid\n"
                "D-1,Nabil,500.25,2026-11-02,\n"
                "D-2,Salma,300.75,2026-11-04,2026-11-08\n"
            ),
        },
    ]
    biz = read_business(files, as_of="2026-12-01")
    assert biz.currency == ""
    assert any("AED" in e and "KES" in e for e in biz.errors)

    rw = rewind(biz)
    by_kind = {t.kind: t for t in rw.totals}
    assert by_kind["unpaid_in"].count == 2
    assert by_kind["unpaid_in"].money == {"KES": 100000, "AED": 50025}
    assert by_kind["paid_late"].count == 2
    assert by_kind["paid_late"].money == {"KES": 25050, "AED": 30075}


def test_catch_money_and_totals_match_hand_sum():
    files = [
        {
            "name": "deliveries.csv",
            "text": (
                "PO,Supplier,Item,Cost (KES),Promised,Arrived\n"
                "PO-1,Alpha,Flour,\"1,234.56\",2026-11-01,2026-11-03\n"
                "PO-2,Alpha,Sugar,500.00,2026-11-05,\n"
                "PO-3,Beta,Salt,200.00,2026-11-10,2026-11-10\n"
            ),
        },
        {
            "name": "bills.csv",
            "text": (
                "Invoice,Customer,Amount (KES),Due,Paid\n"
                "INV-1,Juma,750.25,2026-11-01,\n"
                "INV-2,Mercy,420.10,2026-11-02,-\n"
                "INV-3,Lydia,300.00,2026-11-03,2026-11-01\n"
            ),
        },
        {
            "name": "fees.csv",
            "text": (
                "Txn,Provider,Date,Amount (KES),Agreed %,Fee\n"
                "F-1,PesaPoa,2026-11-04,1000.50,2.9,30.00\n"   # expected 2901, charged 3000 -> overcharge 99
                "F-2,PesaPoa,2026-11-05,2000.00,2.9,58.50\n"   # expected 5800, charged 5850 -> overcharge 50
                "F-3,PesaPoa,2026-11-06,1000.00,2.9,29.00\n"   # expected 2900, charged 2900 -> clean
            ),
        },
    ]
    biz = read_business(files, answers={"fees.csv:who": "PesaPoa"}, as_of="2026-12-01")
    assert not biz.questions
    assert not biz.errors

    rw = rewind(biz)
    by_id = {c.id: c for c in rw.catches}

    # Hand-verified money per catch from source rows
    assert by_id["deliveries.csv:2"].kind == "late_in"
    assert by_id["deliveries.csv:2"].money == 123456
    assert by_id["deliveries.csv:3"].kind == "late_in"
    assert by_id["deliveries.csv:3"].money == 50000
    assert "deliveries.csv:4" not in by_id

    assert by_id["bills.csv:2"].kind == "unpaid_in"
    assert by_id["bills.csv:2"].money == 75025
    assert by_id["bills.csv:3"].kind == "unpaid_in"
    assert by_id["bills.csv:3"].money == 42010
    assert "bills.csv:4" not in by_id

    assert by_id["fees.csv:2"].kind == "fee"
    assert by_id["fees.csv:2"].expected_fee == 2901
    assert by_id["fees.csv:2"].money == 3000 - 2901
    assert by_id["fees.csv:3"].kind == "fee"
    assert by_id["fees.csv:3"].expected_fee == 5800
    assert by_id["fees.csv:3"].money == 5850 - 5800
    assert "fees.csv:4" not in by_id

    # Totals equal exact sum of catches per kind & currency
    for total in rw.totals:
        matching = [c for c in rw.catches if c.kind == total.kind]
        assert total.count == len(matching)
        for cur, amt in total.money.items():
            assert amt == sum(c.money or 0 for c in matching if c.currency == cur)
    totals_map = {t.kind: t.money["KES"] for t in rw.totals}
    assert totals_map == {
        "late_in": 123456 + 50000,
        "unpaid_in": 75025 + 42010,
        "fee": 99 + 50,
    }
