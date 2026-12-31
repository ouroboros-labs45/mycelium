"""Tests for Bring-Your-Company onboarding: runtime creation, parser, grow.v1, owner controls, restore, isolation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from mycelium.api.multi import create_multi_app
from mycelium.onboard import parse_document


def _client(tmp_path, monkeypatch) -> tuple[TestClient, object]:
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "cached")
    monkeypatch.setenv("MYCELIUM_DB", str(tmp_path / "site.db"))
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(tmp_path / "llm_cache.json"))
    monkeypatch.setenv("MYCELIUM_EPHEMERAL_SQLITE", "1")
    monkeypatch.setenv("MYCELIUM_LAZY_STORY", "1")
    monkeypatch.setenv("MYCELIUM_AUTO_STORY", "0")
    monkeypatch.setenv("MYCELIUM_IDLE_RESET_S", "0")
    multi = create_multi_app(["biryani", "umrah"], base_db=tmp_path / "site.db")
    return TestClient(multi), multi


def test_parse_document_extracts_structured_rows_and_notes():
    doc = """
    type, name, value
    invoice, Anwar Textiles, 42000, 2026-11-10
    invoice, Tariq Uncle, 15000, 2026-11-05, family
    quote, Deccan Mills, cotton_rolls, 155, 80, standard
    review, 2, Delivery was very late and packaging leaked
    We also run a small warehouse in Dubai with UAE VAT filings.
    """
    p = parse_document(doc)
    assert len(p.invoices) == 2
    assert p.invoices[0]["client_name"] == "Anwar Textiles"
    assert p.invoices[1]["tags"] == ["family_client"]
    assert len(p.quotes) == 1
    assert p.quotes[0]["item"] == "cotton_rolls"
    assert len(p.reviews) == 1
    assert p.reviews[0]["stars"] == 2
    assert "UAE" in p.detected_regions
    assert "tax_uae" in p.detected_helpers
    assert len(p.notes) == 1


def test_onboard_restaurant_grow_owner_controls_and_split_undo(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        cat = client.get("/api/custom/catalog")
        assert cat.status_code == 200
        assert len(cat.json()["helpers"]) >= 6

        resp = client.post("/api/custom/create", json={
            "company_name": "Deccan Spice Kitchen",
            "business_kind": "restaurant",
            "cities": ["Hyderabad", "Pune"],
            "regions": ["IN"],
            "helpers": ["credit", "buying", "reviews"],
            "guardrails": {"approval_threshold_inr": 15000, "forbid_family_chase": True, "human_only_filing": True},
            "document_text": (
                "invoice, Metro Catering Hub, 54000, 2026-11-10\n"
                "invoice, Salim Uncle, 18000, 2026-11-01, family\n"
                "review, 2, Food arrived very late and cold\n"
                "review, 1, Order was delayed over an hour and lukewarm\n"
                "We serve corporate lunches in Hyderabad and Pune."
            ),
        })
        assert resp.status_code == 200, resp.text
        data = resp.json()
        cid = data["id"]

        # grow.v1: started from 1 cell (Coordinator), grew the 3 requested helpers, left unselected payouts dormant
        growth = data["fitted"]["growth"]
        assert growth["mode"] == "start_from_one"
        grown_ids = [e["helper_id"] for e in growth["events"] if e["kind"] == "grew"]
        assert set(grown_ids) == {"cell_udhaar", "cell_procurement_haggler", "cell_ratings_sleuth"}
        assert "Delivery-app payouts" in data["fitted"]["dormant_not_needed"]
        assert data["fitted"]["parsed_counts"]["invoices"] == 2
        assert data["fitted"]["parsed_counts"]["reviews"] == 2

        # Owner API works under /api/c/{cid}/...
        org = client.get(f"/api/c/{cid}/org").json()
        assert "Deccan Spice Kitchen" in org["company"]["name"]
        part_ids = {p["id"] for p in org["partitions"]}
        assert "branch:hyderabad" in part_ids
        assert "branch:pune" in part_ids

        decs = client.get(f"/api/c/{cid}/decisions").json()
        # PolicyGuard enforced the family_client forbid rule on Salim Uncle!
        denied = [d for d in decs if d["approval_status"] == "denied"]
        assert any(d["proposed_action"]["params"].get("client_name") == "Salim Uncle" for d in denied)

        # Drafts use the user's company name, not Dum & Co.
        reminders = [d for d in decs if d["decision_type"] == "udhaar.reminder"]
        assert reminders and all("Deccan Spice Kitchen" in (d["proposed_action"].get("draft") or "") for d in reminders)
        assert all("Dum & Co." not in (d["proposed_action"].get("draft") or "") for d in reminders)

        pending = [d for d in decs if d["approval_status"] == "pending"]
        assert len(pending) >= 2

        # Approve one, reject another with reason
        ap = client.post(f"/api/c/{cid}/decisions/{pending[0]['id']}/approve")
        assert ap.status_code == 200
        assert ap.json()["approval_status"] in ("approved", "executed")

        rj = client.post(f"/api/c/{cid}/decisions/{pending[1]['id']}/reject", json={"reason": "Will call them first"})
        assert rj.status_code == 200
        assert rj.json()["approval_status"] == "rejected"

        # Why markdown export works
        why = client.get(f"/api/c/{cid}/decisions/{pending[0]['id']}/why")
        assert why.status_code == 200

        # Autonomy dial works
        dial = client.post(
            f"/api/c/{cid}/cells/cell_udhaar/dial",
            json={"capability": "udhaar.send_reminder", "level": "SUGGEST", "reason": "Keep reminders manual"},
        )
        assert dial.status_code == 200
        assert dial.json()["autonomy"]["udhaar.send_reminder"] == 0

        # Simulate a week -> real split.v1 fires -> owner can Undo (revert)
        sim = client.post(f"/api/custom/{cid}/simulate-week")
        assert sim.status_code == 200
        assert sim.json()["changed"] is True
        split_id = sim.json()["record_id"]

        rev = client.post(f"/api/c/{cid}/evolution/{split_id}/revert", json={"reason": "Testing undo"})
        assert rev.status_code == 200
        assert rev.json()["kind"] == "cell.merged"

        # Shared notes endpoint works
        assert client.get(f"/api/c/{cid}/memory-reads").status_code == 200


def test_onboard_travel_and_cold_start_restore(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        bp = {
            "company_name": "Al-Safa Umrah Services",
            "business_kind": "travel",
            "cities": ["Lucknow"],
            "regions": ["IN", "SA"],
            "helpers": ["visas", "hotels", "sales"],
            "guardrails": {"approval_threshold_inr": 25000, "forbid_family_chase": True, "human_only_filing": True},
            "document_text": "visa, Family Group A, 5\nhotel, Nabawi Court, madinah, A, 600, 8, 5",
        }
        r = client.post("/api/custom/create", json=bp)
        assert r.status_code == 200, r.text
        cid = r.json()["id"]
        grown = {e["helper_id"] for e in r.json()["fitted"]["growth"]["events"] if e["kind"] == "grew"}
        assert grown == {"cell_visa_desk", "cell_hotels_desk", "cell_seasonal_sales"}

        # Approve a pending decision and change a dial
        decs = client.get(f"/api/c/{cid}/decisions").json()
        pend = next(d for d in decs if d["approval_status"] == "pending")
        client.post(f"/api/c/{cid}/decisions/{pend['id']}/approve")
        client.post(f"/api/c/{cid}/cells/cell_seasonal_sales/dial",
                    json={"capability": "sales.send_quote", "level": "SUGGEST", "reason": "Review every quote"})

        # Simulate a Vercel cold start: wipe the session from memory + /tmp
        multi.custom.state.manager._drop(cid)
        assert client.get(f"/api/c/{cid}/org").status_code == 410

        # Auto-restore from client-held blueprint + action log
        restored = client.post(f"/api/custom/{cid}/restore", json={
            "blueprint": bp,
            "actions": [
                {"kind": "approve", "target_id": pend["id"], "cell_id": pend["cell_id"],
                 "decision_type": pend["decision_type"], "capability": pend["capability"]},
                {"kind": "dial", "target_id": "cell_seasonal_sales", "capability": "sales.send_quote",
                 "level": "SUGGEST", "reason": "Review every quote"},
            ],
        })
        assert restored.status_code == 200, restored.text
        org_after = client.get(f"/api/c/{cid}/org").json()
        sales = next(c for c in org_after["cells"] if c["id"] == "cell_seasonal_sales")
        assert sales["autonomy"]["sales.send_quote"] == 0
        decs_after = client.get(f"/api/c/{cid}/decisions").json()
        assert any(d["cell_id"] == pend["cell_id"] and d["decision_type"] == pend["decision_type"]
                   and d["approval_status"] in ("approved", "executed") for d in decs_after)


def test_onboard_isolation_and_brand_scrubbing(tmp_path, monkeypatch):
    client, _ = _client(tmp_path, monkeypatch)
    with client:
        r1 = client.post("/api/custom/create", json={
            "company_name": "Kiran Wholesale",
            "business_kind": "shop",
            "cities": ["Jaipur"],
            "regions": ["IN"],
            "helpers": ["credit"],
            "document_text": "invoice, Swiggy Mart, 22000, 2026-11-12\nWe compare Zomato deliveries too.",
        })
        r2 = client.post("/api/custom/create", json={
            "company_name": "Banyan Fabrics",
            "business_kind": "shop",
            "cities": ["Surat"],
            "regions": ["IN"],
            "helpers": ["credit"],
        })
        assert r1.status_code == 200 and r2.status_code == 200
        # No delivery-app brand names leak in responses
        raw = r1.text.lower()
        assert "swiggy" not in raw and "zomato" not in raw

        # Complete isolation between custom companies and built-in businesses
        cid1, cid2 = r1.json()["id"], r2.json()["id"]
        o1 = client.get(f"/api/c/{cid1}/org").json()
        o2 = client.get(f"/api/c/{cid2}/org").json()
        assert "Kiran Wholesale" in o1["company"]["name"]
        assert "Banyan Fabrics" in o2["company"]["name"]
        assert "Kiran Wholesale" not in client.get("/api/b/biryani/org").text
        assert client.delete(f"/api/custom/{cid1}").status_code == 200
        assert client.get(f"/api/c/{cid1}/org").status_code == 410
        assert client.get(f"/api/c/{cid2}/org").status_code == 200


def test_onboard_payouts_and_uae_residency(tmp_path, monkeypatch):
    client, _ = _client(tmp_path, monkeypatch)
    with client:
        r = client.post("/api/custom/create", json={
            "company_name": "Spice Route Kitchen",
            "business_kind": "restaurant",
            "cities": ["Bengaluru"],
            "regions": ["IN", "UAE"],
            "helpers": ["payouts", "tax_uae"],
            "guardrails": {"approval_threshold_inr": 2000, "forbid_family_chase": True, "human_only_filing": True},
        })
        assert r.status_code == 200, r.text
        cid = r.json()["id"]
        grown = {e["helper_id"] for e in r.json()["fitted"]["growth"]["events"] if e["kind"] == "grew"}
        assert grown == {"cell_payout_reconciler", "cell_dubai_compliance"}
        decs = client.get(f"/api/c/{cid}/decisions").json()
        assert any(d["decision_type"] == "payout.dispute" and d["approval_status"] == "pending" for d in decs)
        assert any(d["decision_type"] == "compliance.prepare_vat_return" and d["approval_status"] == "pending" for d in decs)
        # Ensure scrubbed output has no real delivery app names
        raw = client.get(f"/api/c/{cid}/decisions").text.lower()
        assert "swiggy" not in raw and "zomato" not in raw


def test_onboard_update_refit_pause_resume_undo_and_stats(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        bp1 = {
            "company_name": "Nizam Kitchens",
            "business_kind": "restaurant",
            "cities": ["Hyderabad"],
            "regions": ["IN"],
            "helpers": ["credit", "reviews"],
            "guardrails": {"approval_threshold_inr": 10000, "forbid_family_chase": True, "human_only_filing": True},
        }
        r = client.post("/api/custom/create", json=bp1)
        assert r.status_code == 200, r.text
        d1 = r.json()
        cid = d1["id"]
        assert d1["stats"]["helpers_active"] == 2
        assert d1["stats"]["helpers_paused"] == 0
        assert d1["stats"]["pending"] >= 1
        assert d1["stats"]["money_at_stake_inr"] > 0

        # Update: rename, add city Mumbai, drop 'reviews' (goes dormant/paused), add 'buying' (grows via grow.v1),
        # tighten approval threshold, and append new invoice paperwork
        bp2 = {
            "company_name": "Nizam Royal Kitchens",
            "business_kind": "restaurant",
            "cities": ["Hyderabad", "Mumbai"],
            "regions": ["IN"],
            "helpers": ["credit", "buying"],
            "guardrails": {"approval_threshold_inr": 5000, "forbid_family_chase": True, "human_only_filing": True},
        }
        upd = client.patch(f"/api/custom/{cid}", json={
            "blueprint": bp2,
            "extra_document_text": "invoice, Colaba Banquets, 67000, 2026-11-05\nExpanded to Mumbai catering.",
        })
        assert upd.status_code == 200, upd.text
        u = upd.json()
        assert u["company"]["name"] == "Nizam Royal Kitchens"
        assert "Buying & supplier quotes" in u["refit"]["grown"]
        assert "Reviews & complaints" in u["refit"]["paused"]
        assert u["refit"]["paperwork_added"]["invoices"] == 1
        assert u["stats"]["helpers_active"] == 2
        assert u["stats"]["helpers_paused"] == 1

        # New city partition is live & new invoice was scored
        org = client.get(f"/api/c/{cid}/org").json()
        assert any(p["id"] == "branch:mumbai" for p in org["partitions"])
        decs = client.get(f"/api/c/{cid}/decisions").json()
        assert any(d["proposed_action"]["params"].get("client_name") == "Colaba Banquets" for d in decs)

        # Evolution log recorded the pause, and Undo (revert) wakes the paused helper back up!
        evos = client.get(f"/api/c/{cid}/evolution").json()
        hib = next(e for e in evos if e["kind"] == "cell.hibernated" and e["status"] == "applied")
        rev = client.post(f"/api/c/{cid}/evolution/{hib['id']}/revert", json={"reason": "Bring reviews helper back"})
        assert rev.status_code == 200
        assert rev.json()["kind"] == "cell.woken"

        # Direct Pause and Resume endpoints on a worker cell (+ Coordinator cannot be paused)
        assert client.post(f"/api/c/{cid}/cells/cell_orchestrator/pause", json={"reason": "nope"}).status_code == 409
        p = client.post(f"/api/c/{cid}/cells/cell_udhaar/pause", json={"reason": "Holiday pause"})
        assert p.status_code == 200
        assert p.json()["cell"]["status"] == "hibernating"

        # Verify cold-start restore replays update + pause faithfully
        multi.custom.state.manager._drop(cid)
        assert client.get(f"/api/c/{cid}/org").status_code == 410
        rest = client.post(f"/api/custom/{cid}/restore", json={
            "blueprint": bp1,
            "actions": [
                {"kind": "update", "blueprint": bp2, "extra_document_text": "invoice, Colaba Banquets, 67000, 2026-11-05"},
                {"kind": "pause", "target_id": "cell_udhaar", "reason": "Holiday pause"},
            ],
        })
        assert rest.status_code == 200, rest.text
        assert rest.json()["company"]["name"] == "Nizam Royal Kitchens"
        org_after = client.get(f"/api/c/{cid}/org").json()
        udhaar = next(c for c in org_after["cells"] if c["id"] == "cell_udhaar")
        assert udhaar["status"] == "hibernating"

        # Resume brings it back active
        res = client.post(f"/api/c/{cid}/cells/cell_udhaar/resume")
        assert res.status_code == 200
        assert res.json()["cell"]["status"] == "active"


def _spec_header(bp: dict, actions: list[dict], *, compress: bool = True) -> dict[str, str]:
    import base64
    import json
    import zlib

    raw = json.dumps({"blueprint": bp, "actions": actions}).encode("utf-8")
    if compress:
        data = zlib.compress(raw, level=6, wbits=16 + zlib.MAX_WBITS)
        b64 = base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")
        return {"X-Mycelium-Spec": f"gz:{b64}"}
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return {"X-Mycelium-Spec": f"raw:{b64}"}


def test_two_instances_stateless_sync_no_410_and_rate_limit_safe(tmp_path, monkeypatch):
    """Simulate two separate Vercel instances (A and B) with separate /tmp dirs:
    create on A -> approve on B -> pause on A -> undo on B -> summary & dashboard on A and B all agree with zero 410s."""
    monkeypatch.setenv("MYCELIUM_PUBLIC", "1")
    monkeypatch.setenv("MYCELIUM_LLM", "cached")
    monkeypatch.setenv("MYCELIUM_EPHEMERAL_SQLITE", "1")
    monkeypatch.setenv("MYCELIUM_LAZY_STORY", "1")
    monkeypatch.setenv("MYCELIUM_AUTO_STORY", "0")
    monkeypatch.setenv("MYCELIUM_IDLE_RESET_S", "0")

    dir_a = tmp_path / "inst_a"
    dir_b = tmp_path / "inst_b"
    dir_a.mkdir()
    dir_b.mkdir()
    monkeypatch.setenv("MYCELIUM_LLM_CACHE", str(tmp_path / "llm_cache.json"))

    monkeypatch.setenv("MYCELIUM_DB", str(dir_a / "site.db"))
    app_a = create_multi_app(["biryani", "umrah"], base_db=dir_a / "site.db")
    monkeypatch.setenv("MYCELIUM_DB", str(dir_b / "site.db"))
    app_b = create_multi_app(["biryani", "umrah"], base_db=dir_b / "site.db")

    bp = {
        "company_name": "Two-Instance Spice Co",
        "business_kind": "restaurant",
        "cities": ["Hyderabad", "Pune"],
        "regions": ["IN"],
        "helpers": ["credit", "buying", "reviews"],
        "guardrails": {"approval_threshold_inr": 10000, "forbid_family_chase": True, "human_only_filing": True},
        "document_text": "invoice, Metro Hub, 48000, 2026-11-10\nreview, 2, Order arrived late and cold",
    }
    actions: list[dict] = []

    with TestClient(app_a) as client_a, TestClient(app_b) as client_b:
        # 1. Create on Instance A
        cr = client_a.post("/api/custom/create", json=bp)
        assert cr.status_code == 200, cr.text
        cid = cr.json()["id"]
        created_bp = cr.json()["blueprint"]

        # 2. Dashboard GET on Instance B (cold for this company!) -> 200 OK, NO 410
        dash_a = client_a.get(f"/api/c/{cid}/dashboard", headers=_spec_header(created_bp, actions))
        dash_b = client_b.get(f"/api/c/{cid}/dashboard", headers=_spec_header(created_bp, actions))
        assert dash_a.status_code == 200 and dash_b.status_code == 200
        # Deterministic IDs match 1:1 across instances
        ids_a = [d["id"] for d in dash_a.json()["decisions"]]
        ids_b = [d["id"] for d in dash_b.json()["decisions"]]
        assert ids_a == ids_b

        pend = next(d for d in dash_a.json()["decisions"] if d["approval_status"] == "pending")

        # 3. Approve on Instance B (which did NOT create the company) -> 200 OK
        ap = client_b.post(f"/api/c/{cid}/decisions/{pend['id']}/approve", headers=_spec_header(created_bp, actions))
        assert ap.status_code == 200, ap.text
        assert ap.json()["approval_status"] in ("approved", "executed")
        actions.append({
            "kind": "approve", "target_id": pend["id"], "cell_id": pend["cell_id"],
            "decision_type": pend["decision_type"], "capability": pend["capability"],
        })

        # 4. Pause cell_udhaar on Instance A (must catch up the approval from B first!) -> 200 OK
        pa = client_a.post(
            f"/api/c/{cid}/cells/cell_udhaar/pause",
            json={"reason": "Pause on A"},
            headers=_spec_header(created_bp, actions),
        )
        assert pa.status_code == 200, pa.text
        pause_evo_id = pa.json()["evolution"]["id"]
        assert pa.json()["cell"]["status"] == "hibernating"
        actions.append({"kind": "pause", "target_id": "cell_udhaar", "cell_id": "cell_udhaar", "reason": "Pause on A"})

        # 5. Undo pause (revert) on Instance B (must catch up pause from A with identical evo_id!) -> 200 OK
        rv = client_b.post(
            f"/api/c/{cid}/evolution/{pause_evo_id}/revert",
            json={"reason": "Undo on B"},
            headers=_spec_header(created_bp, actions),
        )
        assert rv.status_code == 200, rv.text
        assert rv.json()["kind"] == "cell.woken"
        actions.append({"kind": "revert", "target_id": pause_evo_id, "reason": "Undo on B"})

        # 6. Summary and Dashboard reads on BOTH B and A agree completely, zero 410s
        sum_b = client_b.get(f"/api/custom/{cid}/summary", headers=_spec_header(created_bp, actions))
        sum_a = client_a.get(f"/api/custom/{cid}/summary", headers=_spec_header(created_bp, actions))
        assert sum_b.status_code == 200 and sum_a.status_code == 200
        assert sum_b.json()["stats"]["pending"] == sum_a.json()["stats"]["pending"]
        assert sum_b.json()["stats"]["approved"] == sum_a.json()["stats"]["approved"]
        assert sum_b.json()["stats"]["helpers_active"] == sum_a.json()["stats"]["helpers_active"]
        assert sum_b.json()["stats"]["helpers_paused"] == 0 and sum_a.json()["stats"]["helpers_paused"] == 0

        final_a = client_a.get(f"/api/c/{cid}/dashboard", headers=_spec_header(created_bp, actions)).json()
        final_b = client_b.get(f"/api/c/{cid}/dashboard", headers=_spec_header(created_bp, actions)).json()
        dec_a = next(d for d in final_a["decisions"] if d["id"] == pend["id"])
        dec_b = next(d for d in final_b["decisions"] if d["id"] == pend["id"])
        assert dec_a["approval_status"] in ("approved", "executed")
        assert dec_b["approval_status"] == dec_a["approval_status"]
        assert len(final_a["evolution"]) == len(final_b["evolution"])

        # 7. Rate-limit check: 35 cold-instance GET /dashboard rebuilds never hit 429 (mutating limit is 30/60s)
        for _ in range(35):
            app_b.custom.state.manager._drop(cid)
            r = client_b.get(f"/api/c/{cid}/dashboard", headers=_spec_header(created_bp, actions))
            assert r.status_code == 200

        # 8. Invalid spec header returns 400 cleanly
        bad = client_b.get(f"/api/c/{cid}/dashboard", headers={"X-Mycelium-Spec": "gz:not_valid_base64!!!"})
        assert bad.status_code == 400





def test_missing_replay_target_never_substitutes_another_approval(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        body = {"company_name": "Pilot Co", "business_kind": "restaurant", "helpers": ["credit"],
                "document_text": "invoice, A, 42000, 2026-11-01"}
        created = client.post("/api/custom/create", json=body).json()
        cid = created["id"]
        original = multi.custom.state.manager.get(cid).org.pending()
        assert original
        action = {"kind": "approve", "target_id": "missing", "cell_id": original[0].cell_id}
        result = client.post(f"/api/custom/{cid}/restore", json={"blueprint": created["blueprint"], "actions": [action]})
        assert result.status_code == 409
        assert [d.id for d in multi.custom.state.manager.get(cid).org.pending()] == [d.id for d in original]


def test_work_driven_queues_compose_with_builtins_and_restore(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        body = {"company_name": "North", "business_kind": "Industrial design",
                "document_text": 'work, Proofs, "Verify ink, finish", 2026-12-23\nwork, Logistics, Confirm pickup\n'
                                 'work, proofs, Confirm colour\ninvoice, Atlas, 2400, 2026-12-01'}
        response = client.post("/api/custom/create", json=body)
        assert response.status_code == 200, response.text
        created = response.json()
        cid = created["id"]
        assert created["fitted"]["starter_examples"] == []
        assert created["fitted"]["parsed_counts"]["work"] == 3
        org = multi.custom.state.manager.get(cid).org
        desks = [c for c in org.cells.values() if "work.review" in c.capabilities]
        assert {c.name for c in desks} == {"Proofs desk", "Logistics desk"}
        work = [r for r in org.pending() if r.capability == "work.review"]
        assert len(work) == 3
        assert all(r.evidence_memory_ids and r.policy.executor.value == "human" for r in work)
        assert "cell_udhaar" in org.cells
        assert "cell_payout_reconciler" not in org.cells
        extra = "work, Quality, Inspect batch 122"
        added = client.post(f"/api/custom/{cid}/update", json={"blueprint": created["blueprint"], "extra_document_text": extra})
        assert added.status_code == 200, added.text
        assert "Quality desk" in added.json()["stats"]["helper_names"]
        assert "Quality desk" in added.json()["refit"]["grown"]
        assert org.cells["cell_udhaar"].status.value == "active"
        multi.custom.state.manager._drop(cid)
        restored = client.post(f"/api/custom/{cid}/restore", json={"blueprint": created["blueprint"], "actions": [
            {"kind": "update", "blueprint": added.json()["blueprint"], "extra_document_text": extra}]})
        assert restored.status_code == 200
        assert sorted(restored.json()["stats"]["helper_names"]) == sorted(added.json()["stats"]["helper_names"])


def test_open_company_has_no_industry_work_by_default(tmp_path, monkeypatch):
    client, _ = _client(tmp_path, monkeypatch)
    with client:
        created = client.post("/api/custom/create", json={"company_name": "Any Co"}).json()
        assert created["stats"]["helpers_active"] == 0
        assert not created["fitted"]["starter_examples"]
        assert parse_document("work, Legal, Renew contract, 2026-02-30").errors


def test_owner_brief_is_opt_in_and_replays_once(tmp_path, monkeypatch):
    client, multi = _client(tmp_path, monkeypatch)
    with client:
        text = "We teach music. No-shows and unpaid invoices are common."
        for bad in (" ", "a" * 2401):
            assert client.post("/api/custom/understand", json={"description": bad}).status_code == 422
        suggestions = client.post("/api/custom/understand", json={"description": text}).json()["suggestions"]
        assert len(suggestions) == 2
        body = {"company_name": "Lyric", "business_description": text}
        assert client.post("/api/custom/create", json=body).json()["stats"]["pending"] == 0
        choice = next(s for s in suggestions if s["queue"] == "Scheduling")
        choice.pop("question")
        choice.update(queue="Attendance", context="Use the lesson register", action="Check last week")
        body["initial_requests"] = [dict(choice, evidence="fiction")]
        assert client.post("/api/custom/create", json=body).status_code == 422
        body.update(initial_requests=[choice], document_text="work, Attendance, Check last week")
        created = client.post("/api/custom/create", json=body).json()
        assert created["fitted"]["starter_examples"] == []
        cid = created["id"]
        manager = multi.custom.state.manager
        manager._drop(cid)
        assert client.post(f"/api/custom/{cid}/restore", json={"blueprint": created["blueprint"], "actions": []}).status_code == 200
        record, = manager.get(cid).org.pending()
        assert record.policy.executor.value == "human"
        assert choice["context"] in record.rationale and choice["evidence"] in record.rationale
        assert record.proposed_action.draft == "Check last week"
