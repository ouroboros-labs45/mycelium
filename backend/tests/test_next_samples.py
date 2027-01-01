from collections import Counter
from datetime import date

import pytest
from fastapi.testclient import TestClient

from mycelium.next.api import _sample, create_next_app
from mycelium.next.ingest import read_business


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_next_app())


@pytest.mark.parametrize("sid", ["vendor", "repair", "distributor"])
def test_sample_rewind_clean_and_no_open_questions(client: TestClient, sid: str):
    resp = client.post("/rewind", json={"sample": sid})
    assert resp.status_code == 200
    data = resp.json()
    assert data["errors"] == []
    assert data["questions"] == []
    for f in data["business"]:
        assert f["errors"] == []


def test_vendor_planted_patterns(client: TestClient):
    data = client.post("/rewind", json={"sample": "vendor"}).json()
    late_in = Counter(c["who"] for c in data["catches"] if c["kind"] == "late_in")
    assert late_in.most_common(1)[0][0] == "Savannah Maize & Flour"

    fee_catches = [c for c in data["catches"] if c["kind"] == "fee"]
    assert fee_catches
    assert all(c["who"] == "PesaPoa" for c in fee_catches)
    assert all(date.fromisoformat(c["arrived"]) >= date(2026, 11, 2) for c in fee_catches)


def test_repair_planted_patterns(client: TestClient):
    data = client.post("/rewind", json={"sample": "repair"}).json()

    # Deira Cooling Components late share rises in December
    meta, files = _sample("repair")
    biz = read_business(files, as_of=meta["as_of"])
    parts = next(f for f in biz.files if f.name == "parts.csv")
    deira_rows = [r for r in parts.rows if r.who == "Deira Cooling Components" and r.promised]
    late_ids = {c["id"] for c in data["catches"] if c["kind"] == "late_in"}
    pre_rows = [r for r in deira_rows if r.promised.month < 12]
    dec_rows = [r for r in deira_rows if r.promised.month == 12]
    pre_share = sum(1 for r in pre_rows if f"parts.csv:{r.line}" in late_ids) / len(pre_rows)
    dec_share = sum(1 for r in dec_rows if f"parts.csv:{r.line}" in late_ids) / len(dec_rows)
    assert dec_share > pre_share

    # Friday TapGulf fee catches exist
    fee_catches = [c for c in data["catches"] if c["kind"] == "fee"]
    assert fee_catches
    assert all(c["who"] == "TapGulf" for c in fee_catches)
    assert all(date.fromisoformat(c["arrived"]).weekday() == 4 for c in fee_catches)

    # The 3 corporate customers are the top paid_late
    paid_late = Counter(c["who"] for c in data["catches"] if c["kind"] == "paid_late")
    top3 = {who for who, _ in paid_late.most_common(3)}
    assert top3 == {
        "Palm Horizon Facility Mgmt",
        "Dune Tower Property Services",
        "Marina Gate Estates",
    }


def test_distributor_planted_patterns(client: TestClient):
    rw = client.post("/rewind", json={"sample": "distributor"}).json()

    late_in = Counter(c["who"] for c in rw["catches"] if c["kind"] == "late_in")
    top2 = [who for who, _ in late_in.most_common(2)]
    assert set(top2) == {"Harbourside Provisions", "Clyde Bottling Works"}

    fee_catches = [c for c in rw["catches"] if c["kind"] == "fee"]
    assert fee_catches
    assert all(c["who"] == "Northway Freight" and c["branch"] == "Bramley" for c in fee_catches)

    dream_data = client.post("/dream", json={"sample": "distributor"}).json()
    dups = [fx for fx in dream_data["fixes"] if fx["kind"] == "duplicate" and fx["file"] == "receivables.csv"]
    assert len(dups) == 2

    imp = [fx for fx in dream_data["fixes"] if fx["kind"] == "impossible_date" and fx["file"] == "receivables.csv"]
    assert len(imp) == 1
    _, files = _sample("distributor")
    rec_lines = next(f["text"] for f in files if f["name"] == "receivables.csv").splitlines()
    assert rec_lines[imp[0]["line"] - 1].startswith("INV-90313,")


@pytest.mark.parametrize("sid", ["vendor", "repair", "distributor"])
def test_dream_deterministic_and_backtest_has_winner(client: TestClient, sid: str):
    d1 = client.post("/dream", json={"sample": sid}).json()
    d2 = client.post("/dream", json={"sample": sid}).json()
    assert d1 == d2
    assert d1["backtest"]
    for entry in d1["backtest"]:
        assert entry["winner"] in {"dream", "simple guess", "tie"}
