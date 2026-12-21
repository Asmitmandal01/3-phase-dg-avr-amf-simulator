"""FastAPI endpoint integration tests for DG Simulator API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health_and_presets() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    p = client.get("/api/presets")
    assert p.status_code == 200
    presets = p.json()["presets"]
    assert len(presets) >= 5


def test_sizing_endpoint_roundtrip() -> None:
    preset = client.get("/api/presets").json()["presets"][0]
    r = client.post("/api/sizing", json={"site": preset["site"], "loads": preset["loads"]})
    assert r.status_code == 200
    data = r.json()
    assert data["recommended_dg"]["model"].startswith("Cat®")
    assert data["dg_cable"]["designation"]
    assert data["dg_breaker"]["frame_rating_a"] > 0


def test_transient_endpoint() -> None:
    r = client.post("/api/transient", json={"scenario": "multi_step_start", "dg_kva": 500})
    assert r.status_code == 200
    data = r.json()
    assert len(data["t"]) > 100
    assert len(data["t"]) == len(data["freq_hz"]) == len(data["volt_pu"])


def test_amf_scenarios_endpoint_all_12_pass() -> None:
    r = client.get("/api/amf/scenarios")
    assert r.status_code == 200
    data = r.json()
    assert data["total_scenarios"] == 12
    assert data["passed_scenarios"] == 12
    assert data["total_interlock_violations"] == 0


def test_live_amf_session_blocks_dual_close() -> None:
    client.post("/api/amf/live/reset-session")
    r = client.post("/api/amf/live/command", json={"action": "DUAL_CLOSE"})
    assert r.status_code == 200
    snap = r.json()
    assert snap["interlock_violations"] == 0
    assert snap["blocked_unsafe_commands"] >= 1
    assert not (snap["mains_breaker_closed"] and snap["dg_breaker_closed"])
