"""Tier-1 (pattern) tests. `_spawn` imefanywa mock ili apps zisifunguke."""
import pytest

import tools
from memory import Memory
from router import Router
from tools import Toolbox


@pytest.fixture
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "projects" / "X").mkdir(parents=True)
    (home / "projects" / "vuka-pay").mkdir()
    (home / "projects" / "notes.txt").write_text("hi")
    monkeypatch.setenv("HOME", str(home))
    spawned: list[list[str]] = []
    monkeypatch.setattr(tools, "_spawn", lambda cmd: spawned.append(cmd))
    monkeypatch.setattr(tools, "_resolve_app", lambda app: {
        "code": "code", "browser": "google-chrome", "terminal": "ptyxis", "files": "nautilus"}[app])
    calls: list[tuple[str, dict]] = []
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False)
    real_execute = tb.execute
    tb.execute = lambda name, args=None: (calls.append((name, args or {})), real_execute(name, args))[1]
    router = Router(tb)
    router.claude = None
    return router, spawned, calls, home


def t1(env, text):
    router, spawned, calls, home = env
    return router.tier1(text), spawned, calls, home


@pytest.mark.parametrize("text", [
    "fungua vs code ~/projects/X",
    "Fungua VS Code ~/projects/X",
    "open vscode in ~/projects/X",
])
def test_open_code_with_path(env, text):
    reply, spawned, calls, home = t1(env, text)
    assert reply is not None
    assert calls == [("open_app", {"app": "code", "path": "~/projects/X"})]
    assert spawned == [["code", str(home / "projects" / "X")]]


def test_nifungulie_code(env):
    reply, spawned, calls, _ = t1(env, "nifungulie code")
    assert calls[0] == ("open_app", {"app": "code", "path": None})
    assert spawned == [["code"]]


def test_fungua_folder_ya_projects(env):
    reply, spawned, calls, home = t1(env, "fungua folder ya projects")
    assert calls[0] == ("open_app", {"app": "files", "path": "~/projects"})
    assert spawned == [["nautilus", str(home / "projects")]]


def test_open_terminal_in_projects(env):
    reply, spawned, calls, home = t1(env, "open terminal in ~/projects")
    assert calls[0] == ("open_app", {"app": "terminal", "path": "~/projects"})
    assert spawned == [["ptyxis", "--new-window", "-d", str(home / "projects")]]


def test_open_browser_url(env):
    reply, spawned, calls, _ = t1(env, "fungua browser https://github.com")
    assert calls[0] == ("open_app", {"app": "browser", "path": "https://github.com"})
    assert spawned == [["google-chrome", "https://github.com"]]


def test_open_missing_path_does_not_spawn(env):
    reply, spawned, calls, _ = t1(env, "fungua vs code ~/projects/haipo")
    assert "haipo" in reply
    assert spawned == []


@pytest.mark.parametrize("text", [
    "ram ikoje", "RAM ikoje?", "hali ya pc", "hali ya kompyuta", "cpu usage", "battery", "betri iko aje",
])
def test_status(env, text):
    reply, spawned, calls, _ = t1(env, text)
    assert calls == [("system_status", {})]
    assert "RAM" in reply and "CPU" in reply


@pytest.mark.parametrize("text,fact", [
    ("kumbuka napenda dark mode", "napenda dark mode"),
    ("kumbuka kwamba mke wangu anaitwa Amina", "mke wangu anaitwa Amina"),
    ("remember that I use pnpm", "I use pnpm"),
])
def test_remember(env, text, fact):
    router = env[0]
    reply, spawned, calls, _ = t1(env, text)
    assert calls[0][0] == "remember"
    assert calls[0][1]["value"] == fact
    assert router.tools.memory.recall(fact.split()[-1])


@pytest.mark.parametrize("text,name", [
    ("tafuta faili notes", "notes"),
    ("tafuta faili la invoice", "invoice"),
    ("find file named notes", "notes"),
    ("tafuta folder vuka-pay", "vuka-pay"),
])
def test_search(env, text, name):
    reply, spawned, calls, _ = t1(env, text)
    assert calls[0] == ("search_files", {"name": name})


def test_search_finds_real_file(env):
    reply, *_ = t1(env, "tafuta faili notes")
    assert reply.endswith("notes.txt")


@pytest.mark.parametrize("text", [
    "eleza closures",
    "eleza closures kwenye javascript",
    "explain how git rebase works",
    "andika email kwa mteja",
    "habari ya vukapay ikoje",    # si salamu tupu
    "saa ngapi sasa hivi",
    "nikumbushe kesho",           # si 'kumbuka' mwanzoni
    "punguza bei ya bidhaa zangu",  # "punguza" bila sauti/mwanga
])
def test_negatives_fall_through(env, text):
    reply, spawned, calls, _ = t1(env, text)
    assert reply is None, f"{text!r} ilinaswa na tier 1: {calls}"
    assert spawned == [] and calls == []


def test_tier1_under_100ms(env):
    import time
    router = env[0]
    for text in ["fungua vs code ~/projects/X", "ram ikoje", "kumbuka napenda chai", "eleza closures"]:
        t0 = time.perf_counter()
        router.tier1(text)
        assert (time.perf_counter() - t0) < 0.1, text


def test_open_by_project_name(env):
    reply, spawned, calls, home = t1(env, "fungua vs code vuka-pay")
    assert calls[0] == ("open_app", {"app": "code", "path": "~/projects/vuka-pay"})


def test_project_roots_documents_layout(env):
    """Layout ya PC hii: ~/Documents/projects/Projects/<jina>."""
    _, _, calls, home = env
    (home / "Documents" / "projects" / "Projects" / "vukapay").mkdir(parents=True)
    reply, spawned, calls, home = t1(env, "fungua terminal kwenye vukapay")
    assert calls[0] == ("open_app", {"app": "terminal", "path": "~/Documents/projects/Projects/vukapay"})


def test_app_words_are_not_paths(env):
    _, _, _, home = env
    (home / "code").mkdir()  # hata folder ~/code likiwepo, "nifungulie code" haifungui folder hilo
    reply, spawned, calls, _ = t1(env, "nifungulie code")
    assert calls[0] == ("open_app", {"app": "code", "path": None})
