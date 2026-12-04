"""ApprovalBroker: terminal na dashboard pamoja; jibu la kwanza linashinda; muda ukiisha = hapana."""
import threading
import time

import pytest

from approvals import ApprovalBroker


def ask_async(broker, name="run_tests"):
    out = {}
    t = threading.Thread(target=lambda: out.update(ok=broker.request(name, {"project": "x"})))
    t.start()
    for _ in range(100):
        if broker.pending():
            break
        time.sleep(0.01)
    return t, out


@pytest.mark.parametrize("source", ["terminal", "dashboard"])
def test_either_source_can_approve(source):
    b = ApprovalBroker(timeout=5)
    t, out = ask_async(b)
    rid = b.pending()[0]["id"]
    assert b.decide(rid, True, by=source)
    t.join()
    assert out["ok"] is True and b.pending() == []


def test_first_answer_wins():
    b = ApprovalBroker(timeout=5)
    t, out = ask_async(b)
    rid = b.pending()[0]["id"]
    assert b.decide(rid, False, by="terminal")
    assert not b.decide(rid, True, by="dashboard")
    t.join()
    assert out["ok"] is False


def test_timeout_is_no():
    b = ApprovalBroker(timeout=0.2)
    assert b.request("close_app", {"name": "firefox"}) is False and b.pending() == []


def test_non_interactive_refuses_without_asking():
    b = ApprovalBroker(timeout=5)
    b.interactive = False
    shown = []
    b.prompters.append(shown.append)
    assert b.request("run_tests", {}) is False and shown == []


def test_dashboard_api_security(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    import config
    import dashboard
    from memory import Memory
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)

    class Host:
        memory = Memory(tmp_path / "m.db")
        broker = ApprovalBroker(timeout=5)
        state = "idle"
        last_timings = {}

    client = TestClient(dashboard.create_app(Host, 8765))
    token = (tmp_path / "dashboard.token").read_text()
    assert oct((tmp_path / "dashboard.token").stat().st_mode)[-3:] == "600"
    assert token in client.get("/").text
    t, out = ask_async(Host.broker)
    rid = client.get("/api/snapshot").json()["approvals"][0]["id"]
    good = {"origin": "http://127.0.0.1:8765", "x-jarvis-token": token}
    assert client.post(f"/api/approvals/{rid}", json={"approve": True}, headers={**good, "x-jarvis-token": "x"}).status_code == 403
    assert client.post(f"/api/approvals/{rid}", json={"approve": True}, headers={**good, "origin": "https://evil.example"}).status_code == 403
    assert client.post(f"/api/approvals/{rid}", json={"approve": True}, headers=good).status_code == 200
    t.join()
    assert out["ok"] is True
    assert client.post(f"/api/approvals/{rid}", json={"approve": True}, headers=good).status_code == 409
