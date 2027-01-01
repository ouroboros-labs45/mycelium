from fastapi.testclient import TestClient

from mycelium.next.api import create_next_app


def _two_group_files() -> list[dict]:
    rec_rows = "\n".join(
        f"INV-{i},Customer {i},{100 + i}.00,2026-11-0{i}," for i in range(1, 7)
    )
    pay_rows = "\n".join(
        f"BILL-{i},Supplier {i},{200 + i}.00,2026-11-0{i}," for i in range(1, 4)
    )
    return [
        {"name": "receivables.csv", "text": "Invoice,Customer,Amount (KES),Due,Paid\n" + rec_rows + "\n"},
        {"name": "payables.csv", "text": "Bill,Supplier,Amount (KES),Due,Paid\n" + pay_rows + "\n"},
    ]


def _bad_reminder(i: int) -> dict:
    return {
        "job_id": f"unpaid_in|Customer {i}",
        "kind": "unpaid_in",
        "helper": "Money",
        "who": f"Customer {i}",
        "verdict": "edit",
        "draft": f"Hi Customer {i},\nPlease settle it within 7 days.",
        "final": f"Salaam Customer {i},",
    }


def _good_payable(i: int) -> dict:
    return {
        "job_id": f"unpaid_out|Supplier {i}",
        "kind": "unpaid_out",
        "helper": "Money",
        "who": f"Supplier {i}",
        "verdict": "approve",
    }


def test_grow_split_accept_undo_and_refuse():
    client = TestClient(create_next_app())
    files = _two_group_files()
    base_corrections = [_bad_reminder(1), _bad_reminder(2), _bad_reminder(3), _good_payable(1), _good_payable(2), _good_payable(3)]

    # 1. Pre-split /grow proposes a split with evidence
    pre = client.post("/grow", json={"files": files, "as_of": "2026-12-01", "corrections": base_corrections})
    assert pre.status_code == 200
    pre_data = pre.json()
    assert len(pre_data["proposals"]) == 1
    prop = pre_data["proposals"][0]
    assert prop["parent"] == "Money"
    assert prop["dim"] == "kind"
    assert prop["value"] == "reminders"
    assert prop["group_bad"] == 3
    assert len(prop["evidence"]) == 3
    assert [s["helper"] for s in pre_data["scores"]] == ["Money"]

    # 2. Accepting the split creates a new helper with the group's scorecard
    split = {"parent": prop["parent"], "dim": prop["dim"], "value": prop["value"], "kind": prop["kind"], "name": prop["name"]}
    accepted = client.post(
        "/grow",
        json={"files": files, "as_of": "2026-12-01", "corrections": base_corrections, "splits": [split]},
    ).json()
    assert accepted["proposals"] == []
    scores_by_helper = {s["helper"]: s for s in accepted["scores"]}
    assert set(scores_by_helper) == {"Money", prop["name"]}
    new_score = scores_by_helper[prop["name"]]
    assert new_score["parent"] == "Money"
    assert new_score["judged"] == 3
    assert new_score["edited"] == 3
    assert new_score["approved"] == 0
    assert scores_by_helper["Money"]["judged"] == 3
    assert scores_by_helper["Money"]["approved"] == 3

    # 3. Undoing (removing the split) restores the original helper scorecard and proposal exactly
    undone = client.post(
        "/grow",
        json={"files": files, "as_of": "2026-12-01", "corrections": base_corrections, "splits": []},
    ).json()
    assert undone == pre_data

    # 4. Refusing keeps it hidden until 3 more corrections in that group
    refused = [{"key": prop["key"], "bad": prop["group_bad"]}]
    after_refuse = client.post(
        "/grow",
        json={"files": files, "as_of": "2026-12-01", "corrections": base_corrections, "refused": refused},
    ).json()
    assert after_refuse["proposals"] == []

    # +1 and +2 more corrections -> still hidden
    for extra in (1, 2):
        more = base_corrections + [_bad_reminder(3 + k) for k in range(1, extra + 1)]
        still_hidden = client.post(
            "/grow",
            json={"files": files, "as_of": "2026-12-01", "corrections": more, "refused": refused},
        ).json()
        assert still_hidden["proposals"] == []

    # +3 more corrections -> proposal reappears
    three_more = base_corrections + [_bad_reminder(4), _bad_reminder(5), _bad_reminder(6)]
    reappeared = client.post(
        "/grow",
        json={"files": files, "as_of": "2026-12-01", "corrections": three_more, "refused": refused},
    ).json()
    assert len(reappeared["proposals"]) == 1
    assert reappeared["proposals"][0]["key"] == prop["key"]
