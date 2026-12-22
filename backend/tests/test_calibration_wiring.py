from fastapi.testclient import TestClient

from mycelium.api.app import create_app
from mycelium.world.calibration import CalibratedWorld


def test_calibrate_endpoint_persists_across_restart(tmp_path):
    db = tmp_path / "c.db"
    with TestClient(create_app(db)) as c:
        assert c.get("/api/world/calibration").json() == {"calibrated": False}
        r = c.post("/api/demo/calibrate").json()
        assert r["calibrated"] and r["synthetic_sales_ledger"]
    with TestClient(create_app(db)) as c:  # restart: calibration restored from kv, no ground truth needed
        j = c.get("/api/world/calibration").json()
        assert j["calibrated"] and j["summary"]
        f = c.post("/api/tasks", json={"kind": "prep.forecast",
                                       "payload": {"outlet_id": "hyd-banjara", "day": "2026-12-22"}})
        assert f.status_code == 200
        assert c.get("/api/forecast").status_code == 200
