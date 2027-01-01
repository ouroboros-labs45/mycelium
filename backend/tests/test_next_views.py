"""Ids, web addresses, findings, written sums, what a correction changed, /item."""
from fastapi.testclient import TestClient
from mycelium.next.api import create_next_app

c = TestClient(create_next_app())


def s(sample="repair", **kw):
    return {"files": [], "sample": sample, "answers": {}, "corrections": [], "splits": [], "refused": [],
            "promotions": [], "owner": "Rashid", **kw}


def test_ids_are_stable_and_unique():
    a, b = c.post("/rewind", json=s()).json(), c.post("/rewind", json=s()).json()
    assert [f["uid"] for f in a["findings"]] == [f["uid"] for f in b["findings"]]
    assert len({f["uid"] for f in a["findings"]}) == len(a["findings"])
    assert len({x["uid"] for x in a["catches"]}) == len(a["catches"])
    assert all(f["path"] == f"/past/{f['uid']}" for f in a["findings"])


def test_headline_and_top_three_money():
    r = c.post("/rewind", json=s()).json()
    assert r["headline"]["money"] == {"AED": 2499568}
    assert r["headline"]["sum_text"].endswith("= AED 24,995.68")
    assert r["top"][0] == "f-unpaid-in-marina-gate-estates" and len(r["top"]) == 3


def test_finding_sum_adds_up_to_its_rows():
    for sid in ("vendor", "repair", "distributor"):
        for f in c.post("/rewind", json=s(sid)).json()["findings"]:
            per = {}
            for row in f["rows"]:
                if row["money"]:
                    per[row["currency"]] = per.get(row["currency"], 0) + row["money"]
            assert per == f["money"], f["uid"]
            assert all(row["source"]["file"] and row["source"]["line"] > 1 for row in f["rows"])


def test_correction_effect_is_shown():
    w = c.post("/work", json=s()).json()
    d = next(x for x in w["drafts"] if x["job"]["kind"] == "paid_late" and x["text"])
    corr = {"job_id": d["job"]["id"], "kind": d["job"]["kind"], "helper": d["job"]["helper"], "who": d["job"]["who"],
            "branch": d["job"]["branch"], "verdict": "edit", "draft": d["text"],
            "final": d["text"].replace("Hi ", "Salaam "), "reason": ""}
    lc = c.post("/work", json=s(corrections=[corr])).json()["last_correction"]
    assert lc["correction"] == 1 and lc["drafts_changed"]
    ch = lc["drafts_changed"][0]["changes"][0]
    assert ch["before"][0].startswith("Hi ") and ch["after"][0].startswith("Salaam ")


def test_item_opens_every_kind_and_404s_unknown():
    r = c.post("/rewind", json=s()).json()
    w = c.post("/work", json=s()).json()
    for uid, typ in ((r["top"][0], "finding"), (w["drafts"][0]["uid"], "decision"), ("h-money", "helper"),
                     ("t-steady", "track"), (r["catches"][0]["uid"], "row")):
        x = c.post("/item", json=s(uid=uid))
        assert x.status_code == 200 and x.json()["type"] == typ
    assert c.post("/item", json=s(uid="f-nope")).status_code == 404
