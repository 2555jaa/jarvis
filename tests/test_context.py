"""Ngazi 3 inapata mazungumzo 4 ya mwisho; .env inapakiwa kutoka JARVIS_HOME."""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from memory import Memory
from router import Router
from tools import Toolbox

ROOT = Path(__file__).resolve().parent.parent


class FakeClaude:
    def __init__(self):
        self.calls = []
        self.messages = self

    def create(self, **kw):
        self.calls.append([dict(m) for m in kw["messages"]])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="sawa")])


def make_router(tmp_path):
    mem = Memory(tmp_path / "m.db")
    router = Router(Toolbox(mem, confirm=lambda n, a: False))
    router.claude = FakeClaude()
    return router, mem


def test_tier3_gets_last_4_exchanges(tmp_path):
    router, mem = make_router(tmp_path)
    for i in range(6):
        mem.log(f"swali {i}", f"jibu {i}", "local", 10)
    mem.log("hii ilivunjika", "Local model imeshindwa", "error", 5)
    router.tier3("na sasa?")
    sent = router.claude.calls[0]
    assert [m["content"] for m in sent] == [
        "swali 2", "jibu 2", "swali 3", "jibu 3", "swali 4", "jibu 4", "swali 5", "jibu 5", "na sasa?",
    ]
    assert [m["role"] for m in sent] == ["user", "assistant"] * 4 + ["user"]


def test_tier3_empty_history(tmp_path):
    router, _ = make_router(tmp_path)
    router.tier3("habari")
    assert router.claude.calls[0] == [{"role": "user", "content": "habari"}]


def test_tier2_has_no_history(tmp_path, monkeypatch):
    router, mem = make_router(tmp_path)
    mem.log("swali la zamani", "jibu la zamani", "local", 10)
    sent = {}

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "sawa"}}

    monkeypatch.setattr("router.requests.post", lambda url, json, timeout: (sent.update(json), R())[1])
    router.tier2("habari")
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]


def _config_value(home: Path, extra_env: dict | None = None) -> str:
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env.update({"JARVIS_HOME": str(home), **(extra_env or {})})
    out = subprocess.run(
        [sys.executable, "-c", "import config; print(config.ANTHROPIC_API_KEY); print(config.env_file_warning())"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def test_env_file_loaded(tmp_path):
    (tmp_path / ".env").write_text("ANTHROPIC_API_KEY=dummy-from-file\n")
    (tmp_path / ".env").chmod(0o600)
    assert _config_value(tmp_path) == "dummy-from-file\nNone"


def test_shell_env_wins_and_loose_perms_warn(tmp_path):
    (tmp_path / ".env").write_text("ANTHROPIC_API_KEY=dummy-from-file\n")
    (tmp_path / ".env").chmod(0o644)
    key, warning = _config_value(tmp_path, {"ANTHROPIC_API_KEY": "dummy-from-shell"}).split("\n")
    assert key == "dummy-from-shell"
    assert "chmod 600" in warning
