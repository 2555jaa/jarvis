"""Phase 5: workflows za YAML, ratiba bila mtu, backup, audit."""
import json
import sqlite3
import subprocess

import pytest

yaml = pytest.importorskip("yaml")

import config  # noqa: E402
import tools  # noqa: E402
import workflows  # noqa: E402
from memory import Memory  # noqa: E402
from router import Router  # noqa: E402
from tools import Toolbox  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "Projects"
    p = root / "vuka-pay"
    p.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=p, check=True)
    (p / "requirements.txt").write_text("")
    monkeypatch.setattr(config, "PROJECT_ROOTS", [str(root)])
    spawned = []
    monkeypatch.setattr(tools, "_spawn", spawned.append)
    monkeypatch.setattr(tools, "_resolve_app", lambda app: {"code": "code", "terminal": "ptyxis"}[app])
    asked = []
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: (asked.append(n), False)[1])
    tb.code.register_project("vuka-pay")
    return tb, Router(tb), spawned, asked, p


def test_repo_workflows_load():
    flows = workflows.load_all()
    assert {"anza-kazi", "backup", "tests-usiku"} <= set(flows)
    for wf in flows.values():
        assert wf.triggers and wf.steps


def test_anza_kazi(env):
    tb, router, spawned, _, p = env
    reply, tier = router.handle("anza kazi vuka-pay")
    assert tier == "pattern"
    assert spawned == [["code", str(p)], ["ptyxis", "--new-window", "-d", str(p)]]
    assert "3. ✓ git_info" in reply


def test_anza_kazi_default_project_fact(env):
    tb, router, spawned, _, p = env
    tb.memory.remember("default project", "vuka-pay")
    router.handle("anza kazi")
    assert spawned[0] == ["code", str(p)]


def test_anza_kazi_unknown_project(env):
    _, router, spawned, _, _ = env
    assert "haijasajiliwa" in router.handle("anza kazi haipo")[0] and spawned == []


def test_dangerous_step_asks_when_interactive(env):
    tb, _, _, asked, _ = env
    flows = workflows.load_all()
    out = workflows.run(flows["tests-usiku"], tb, "vuka-pay", interactive=True)
    assert asked == ["run_tests"] and "2. ✗ run_tests: Umekataa" in out


def test_dangerous_step_skipped_when_scheduled(env):
    tb, _, _, asked, _ = env
    flows = workflows.load_all()
    out = workflows.run(flows["tests-usiku"], tb, "vuka-pay", interactive=False)
    assert asked == []  # hakuna aliyeulizwa, hakuna kilichoendeshwa
    assert "1. ✓ git_info" in out and "2. ⏭ run_tests: imerukwa" in out and "zimerukwa" in out
    last = json.loads(tb.audit_path.read_text().splitlines()[-1])
    assert last["tool"] == "run_tests" and last["decision"] == "skipped"


def test_backup_keeps_last_n(tmp_path):
    db = tmp_path / "memory.db"
    Memory(db).remember("a", "b")
    for i in range(4):
        workflows.backup_memory(db, keep=2)
        import time
        time.sleep(1.05)
    backups = sorted((tmp_path / "backups").glob("memory-*.db"))
    assert len(backups) == 2
    assert sqlite3.connect(backups[-1]).execute("SELECT value FROM facts").fetchone() == ("b",)
    assert oct(backups[-1].stat().st_mode)[-3:] == "600"


def test_bad_workflow_rejected(tmp_path):
    (tmp_path / "x.yaml").write_text("name: x\nsteps:\n  - args: {}\n")
    with pytest.raises(ValueError):
        workflows.load_all(tmp_path)
