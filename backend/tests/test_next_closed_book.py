"""Closed-book checker and the AI adapter: nothing the records don't say gets through, and the key never leaks."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from mycelium.next import closed_book as cb
from mycelium.next import model
from mycelium.next.api import create_next_app


def rec():
    r = cb.Record(ids={"invoices.csv:94", "invoices.csv:156"}, names={"Marina Gate Estates", "Rashid"},
                  refs={"INV-7093"}, numbers={"14083", "12"})
    return r


def test_sentence_without_source_is_dropped():
    out = cb.check([{"text": "Marina Gate Estates paid late.", "sources": []}], rec())
    assert not out.kept and out.dropped[0].reason == "no source id"


def test_sentence_with_unknown_source_is_dropped():
    out = cb.check([{"text": "Marina Gate Estates paid late.", "sources": ["invoices.csv:999"]}], rec())
    assert out.dropped[0].reason.startswith("no valid source")


def test_invented_name_is_dropped():
    out = cb.check([{"text": "Bob from Marina Gate Estates will call.", "sources": ["invoices.csv:94"]}], rec())
    assert out.dropped[0].reason == "invented name: Bob"


def test_invented_number_is_dropped():
    out = cb.check([{"text": "About AED 99,999 is at stake.", "sources": ["invoices.csv:94"]}], rec())
    assert out.dropped[0].reason == "invented number: 99,999"


def test_invented_reference_is_dropped():
    out = cb.check([{"text": "Please settle INV-8000.", "sources": ["invoices.csv:94"]}], rec())
    assert out.dropped[0].reason == "invented reference: INV-8000"


def test_true_sentence_is_kept():
    out = cb.check([{"text": "Hi Marina Gate Estates, INV-7093 is 12 days late, about AED 14,083.",
                     "sources": ["invoices.csv:94"]}], rec())
    assert len(out.kept) == 1 and not out.dropped


def test_mixed_block_keeps_good_drops_bad():
    text = "Hi Marina Gate Estates,\nINV-7093 is 12 days late.\nWe'll give you 20% off."
    out = cb.check_text(text, ["invoices.csv:94"], rec())
    assert [s.text for s in out.kept] == ["Hi Marina Gate Estates,", "INV-7093 is 12 days late."]
    assert out.dropped[0].reason == "invented number: 20"


def session(sample="repair", **kw):
    return {"files": [], "sample": sample, "answers": {}, "corrections": [], "splits": [], "refused": [],
            "promotions": [], "owner": "Rashid", "job_id": "paid_late|Marina Gate Estates", **kw}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("MYCELIUM_MODEL_PROVIDER", raising=False)
    model.reset_limits()
    return TestClient(create_next_app())


def test_dream_brief_passes_checker_on_every_sample(client):
    for sid in ("vendor", "repair", "distributor"):
        d = client.post("/dream", json=session(sid)).json()
        assert d["brief"], sid
        assert d["brief_dropped"] == [], (sid, d["brief_dropped"])
        for item in d["brief"]:
            assert item["sources"]


def test_off_without_key_gives_rule_based_draft(client):
    assert client.get("/status").json()["model"]["status"] == "off"
    r = client.post("/reword", json=session()).json()
    assert r["ok"] is False and r["writer"] == "template" and "rule-based" in r["reason"]


def test_payload_sends_only_allowed_fields(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    seen = {}

    def fake(payload):
        seen["payload"] = payload
        data = json.loads(payload["contents"][0]["parts"][0]["text"])
        return data["draft"].replace("Thank you for settling", "Thanks for clearing"), None

    monkeypatch.setattr(model, "_call_gemini", fake)
    r = client.post("/reword", json=session()).json()
    assert r["ok"] and r["writer"].startswith("gemini")
    sent = json.loads(seen["payload"]["contents"][0]["parts"][0]["text"])
    assert set(sent) <= set(model.ALLOWED_FIELDS)
    assert len(sent.get("refs", [])) <= 3
    assert "sk-secret" not in json.dumps(seen["payload"])


def test_model_output_with_invented_facts_falls_back(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    monkeypatch.setattr(model, "_call_gemini",
                        lambda p: ("Hi Marina Gate Estates,\nPay AED 99,999 by Friday or Bob will call.", None))
    r = client.post("/reword", json=session()).json()
    assert r["ok"] is False and "checker" in r["reason"] and r["dropped"]
    assert "99,999" not in r["text"]


@pytest.mark.parametrize("why,word", [("google", "busy or used up"), ("timeout", "too long"), ("error", "didn't answer")])
def test_quota_timeout_error_fall_back_honestly(client, monkeypatch, why, word):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    monkeypatch.setattr(model, "_call_gemini", lambda p: (None, why))
    r = client.post("/reword", json=session()).json()
    assert r["ok"] is False and word in r["reason"] and r["text"].startswith("Hi ")


def test_per_visitor_limit(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    monkeypatch.setattr(model, "_call_gemini", lambda p: (json.loads(p["contents"][0]["parts"][0]["text"])["draft"], None))
    oks = [client.post("/reword", json=session()).json()["ok"] for _ in range(model.PER_VISITOR + 2)]
    assert oks[:model.PER_VISITOR] == [True] * model.PER_VISITOR
    last = client.post("/reword", json=session()).json()
    assert last["ok"] is False and "AI rewrites" in last["reason"]


def test_daily_cap(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    monkeypatch.setattr(model, "DAILY_CAP", 2)
    monkeypatch.setattr(model, "_call_gemini", lambda p: (json.loads(p["contents"][0]["parts"][0]["text"])["draft"], None))
    for i in range(2):
        assert model.reword({"draft": "Hi Rashid,"}, cb.Record(ids={"a:1"}, names={"Rashid"}), ["a:1"], f"v{i}")["ok"]
    r = model.reword({"draft": "Hi Rashid,"}, cb.Record(ids={"a:1"}, names={"Rashid"}), ["a:1"], "v9")
    assert r["ok"] is False and "today" in r["reason"]


def test_key_never_in_status_or_logs(client, monkeypatch, caplog):
    monkeypatch.setenv("GEMINI_API_KEY", "sk-secret-do-not-leak")
    caplog.set_level(logging.DEBUG)

    def boom(url, *a, **k):
        raise OSError(f"failed talking to {url.full_url} with key sk-secret-do-not-leak")

    monkeypatch.setattr(model.urllib.request, "urlopen", boom)
    s = client.get("/status").json()
    r = client.post("/reword", json=session()).json()
    blob = json.dumps(s) + json.dumps(r) + caplog.text
    assert "sk-secret" not in blob
    assert s["model"]["status"] == "live" and "improve its products" in s["model"]["data_use"]
    assert r["ok"] is False
