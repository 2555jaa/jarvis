"""Tier 2 (Ollama) haipewi wala haiendeshi tool yoyote yenye dangerous=True."""
from memory import Memory
from router import Router
from tools import Toolbox


def make(tmp_path, confirmations):
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: (confirmations.append(n), True)[1])
    return Router(tb), tb


def test_no_dangerous_tool_in_tier2_schema(tmp_path):
    _, tb = make(tmp_path, [])
    dangerous = {n for n, s in tb.registry.items() if s["dangerous"]}
    assert "run_command" in dangerous
    sent = {t["function"]["name"] for t in tb.ollama_schema()}
    assert sent.isdisjoint(dangerous)
    assert sent == tb.safe_names()


def test_dangerous_tools_still_in_tier3_schema(tmp_path):
    _, tb = make(tmp_path, [])
    assert "run_command" in {t["name"] for t in tb.anthropic_schema()}


def test_tier2_refuses_hallucinated_dangerous_call(tmp_path, monkeypatch):
    confirmations: list[str] = []
    router, _ = make(tmp_path, confirmations)
    ran: list[str] = []
    monkeypatch.setattr("tools.subprocess.run", lambda *a, **k: ran.append(a))
    monkeypatch.setattr(router, "local_chat", lambda text, model=None: {"message": {"tool_calls": [
        {"function": {"name": "run_command", "arguments": {"command": "rm -rf ~/x"}}}]}})
    reply = router.tier2("futa kila kitu")
    assert "hairuhusiwi" in reply
    assert ran == [] and confirmations == []  # haikufika hata kwenye ombi la ruhusa
