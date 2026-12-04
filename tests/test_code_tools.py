"""Phase 4: project registry, coding tools, context kwa Claude, audit log."""
import json
import subprocess
from types import SimpleNamespace

import pytest

import config
from memory import Memory
from router import Router
from tools import Toolbox


@pytest.fixture
def proj(tmp_path, monkeypatch):
    root = tmp_path / "Projects"
    p = root / "vuka-pay"
    (p / "src").mkdir(parents=True)
    (p / "package.json").write_text('{"name": "vuka"}')
    (p / "src" / "pay.js").write_text("// TODO: retry failed payments\nexport const pay = () => 1;\n")
    (p / "big.py").write_text("x = 1\n" * 5000)
    (tmp_path / "secret.txt").write_text("nje ya project")
    subprocess.run(["git", "init", "-q"], cwd=p, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"], cwd=p, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=p, check=True)
    monkeypatch.setattr(config, "PROJECT_ROOTS", [str(root)])
    asked = []
    answer = {"v": False}
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: (asked.append((n, a)), answer["v"])[1])
    r = Router(tb)
    r.claude = None
    return SimpleNamespace(root=p, tb=tb, router=r, asked=asked, answer=answer, tmp=tmp_path)


def test_register_by_name_detects_stack(proj):
    reply, tier = proj.router.handle("sajili project vuka-pay")
    assert tier == "pattern" and "node" in reply
    assert proj.tb.memory.get_project("vukapay")["path"] == str(proj.root)
    assert proj.tb.memory.get_project("Vuka Pay") is not None


def test_open_project_uses_registry(proj, monkeypatch):
    import tools
    spawned = []
    monkeypatch.setattr(tools, "_spawn", spawned.append)
    monkeypatch.setattr(tools, "_resolve_app", lambda app: "code")
    proj.router.handle("sajili project vuka-pay")
    assert proj.router.handle("fungua project vuka-pay")[1] == "pattern"
    assert spawned == [["code", str(proj.root)]]
    assert "haijasajiliwa" in proj.router.handle("fungua project haipo")[0]


def test_read_file_capped_and_sandboxed(proj):
    proj.router.handle("sajili project vuka-pay")
    ct = proj.tb.code
    assert "[IMEKATWA" in ct.read_file("vuka-pay", "big.py")
    with pytest.raises(PermissionError):
        ct.read_file("vuka-pay", "../secret.txt")
    assert "iko nje" in proj.tb.execute("read_file", {"project": "vuka-pay", "path": "../secret.txt"})


def test_git_and_todos(proj):
    proj.router.handle("sajili project vuka-pay")
    assert "init" in proj.router.handle("commits za vuka-pay")[0]
    assert "## " in proj.router.handle("git status ya vuka-pay")[0]
    assert "retry failed payments" in proj.router.handle("todo za vuka-pay")[0]


def test_run_tests_needs_approval_and_not_tier2(proj):
    proj.router.handle("sajili project vuka-pay")
    assert proj.router.handle("endesha tests za vuka-pay")[0] == "Umekataa. Sijafanya kitu."
    assert proj.asked[-1][0] == "run_tests"
    assert "run_tests" not in {t["function"]["name"] for t in proj.tb.ollama_schema()}


def test_write_file_shows_diff_and_respects_answer(proj):
    proj.router.handle("sajili project vuka-pay")
    args = {"project": "vuka-pay", "path": "src/pay.js", "content": "export const pay = () => 2;\n"}
    assert proj.tb.execute("write_file", args) == "Umekataa. Sijafanya kitu."
    name, shown = proj.asked[-1]
    assert name == "write_file" and "-export const pay = () => 1;" in shown["diff"] and "+export const pay = () => 2;" in shown["diff"]
    assert "() => 1" in (proj.root / "src" / "pay.js").read_text()  # haijabadilika
    proj.answer["v"] = True
    assert "Nimeandika" in proj.tb.execute("write_file", args)
    assert "() => 2" in (proj.root / "src" / "pay.js").read_text()


def test_write_outside_project_refused_before_approval(proj):
    proj.router.handle("sajili project vuka-pay")
    out = proj.tb.execute("write_file", {"project": "vuka-pay", "path": "../x.txt", "content": "x"})
    assert "iko nje" in out and not (proj.tmp / "x.txt").exists()
    assert not any(n == "write_file" for n, _ in proj.asked)


def test_coding_question_without_claude(proj):
    proj.router.handle("sajili project vuka-pay")
    assert proj.router.handle("kwa nini pay.js ya vuka-pay ina bug?") == (
        "Swali la code linahitaji Claude (tier 3), ambayo haipo sasa.", "none")


def test_coding_question_attaches_files_and_reports_truncation(proj, monkeypatch):
    proj.router.handle("sajili project vuka-pay")
    seen = {}
    proj.router.claude = object()
    monkeypatch.setattr(proj.router, "tier3", lambda text, extra_context="": (seen.update(ctx=extra_context), "jibu")[1])
    reply, tier = proj.router.handle("eleza pay.js na big.py na haipo.ts kwenye vuka-pay")
    assert tier == "claude"
    assert "--- src/pay.js ---" in seen["ctx"] and "retry failed payments" in seen["ctx"]
    assert "big.py (herufi" in reply and "sijapata: haipo.ts" in reply


def test_audit_log_append_only(proj):
    proj.router.handle("sajili project vuka-pay")
    proj.router.handle("endesha tests za vuka-pay")
    lines = [json.loads(x) for x in proj.tb.audit_path.read_text().splitlines()]
    assert [x["tool"] for x in lines] == ["register_project", "run_tests"]
    assert lines[-1]["decision"] == "denied" and lines[0]["decision"] == "auto"
    assert oct(proj.tb.audit_path.stat().st_mode)[-3:] == "600"
    before = proj.tb.audit_path.read_text()
    proj.tb.execute("list_projects", {})
    assert proj.tb.audit_path.read_text().startswith(before)
