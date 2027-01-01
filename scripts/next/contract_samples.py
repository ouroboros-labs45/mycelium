"""Write trimmed sample responses for docs/ui-contract.md. Run: cd backend && PYTHONPATH=. ../.venv/bin/python ../scripts/next/contract_samples.py"""
import json, pathlib
from fastapi.testclient import TestClient
from mycelium.next.api import create_next_app

OUT = pathlib.Path(__file__).resolve().parents[2] / "docs" / "ui-contract-samples"
c = TestClient(create_next_app())


def trim(x, n=2):
    if isinstance(x, list):
        return [trim(v, n) for v in x[:n]] + ([f"... {len(x) - n} more"] if len(x) > n else [])
    if isinstance(x, dict):
        return {k: trim(v, n) for k, v in x.items()}
    return x


for sid in ("vendor", "repair", "distributor"):
    s = {"files": [], "sample": sid, "answers": {}, "corrections": [], "splits": [], "refused": [], "promotions": [], "owner": "Sam"}
    out = {"status": c.get("/status").json(), "sample_meta": c.get(f"/samples/{sid}").json()["meta"]}
    out["rewind"] = c.post("/rewind", json=s).json()
    w = c.post("/work", json=s).json()
    d0 = w["drafts"][0]
    s2 = {**s, "corrections": [{"job_id": d0["job"]["id"], "kind": d0["job"]["kind"], "helper": d0["job"]["helper"],
                                "who": d0["job"]["who"], "branch": d0["job"]["branch"], "verdict": "edit", "draft": d0["text"],
                                "final": d0["text"].replace("Hi ", "Salaam "), "reason": ""}]}
    out["work"] = w
    out["work_after_one_correction"] = {"last_correction": c.post("/work", json=s2).json()["last_correction"]}
    out["grow"] = c.post("/grow", json=s2).json()
    out["dream"] = c.post("/dream", json=s).json()
    out["inbox"] = c.post("/inbox", json=s).json()
    out["item_finding"] = c.post("/item", json={**s, "uid": out["rewind"]["top"][0]}).json()
    out["reword_no_key"] = c.post("/reword", json={**s, "job_id": d0["job"]["id"]}).json()
    out["prepared"] = c.get(f"/prepared/{sid}").json()
    (OUT / f"{sid}.json").write_text(json.dumps(trim(out), indent=1, ensure_ascii=False, default=str))
    print(sid, (OUT / f"{sid}.json").stat().st_size)
