"""Phase 3: tools za PC (amri za mfumo zimefanywa mock) na tier-1 patterns zake."""
import subprocess

import pytest

import pc_tools
from memory import Memory
from router import Router
from tools import Toolbox


@pytest.fixture
def router(tmp_path):
    calls = []
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False)
    tb.execute = lambda n, a=None: (calls.append((n, a or {})), "ok")[1]
    r = Router(tb)
    r.claude = None
    return r, calls


@pytest.mark.parametrize("text,tool,args", [
    ("ongeza sauti", "volume", {"action": "up"}),
    ("pandisha sauti", "volume", {"action": "up"}),
    ("volume up", "volume", {"action": "up"}),
    ("punguza sauti", "volume", {"action": "down"}),
    ("zima sauti", "volume", {"action": "mute"}),
    ("washa sauti", "volume", {"action": "unmute"}),
    ("sauti 50", "volume", {"action": "set", "level": 50}),
    ("weka sauti kwa 30%", "volume", {"action": "set", "level": 30}),
    ("ongeza mwanga", "brightness", {"action": "up"}),
    ("punguza mwanga", "brightness", {"action": "down"}),
    ("brightness to 40", "brightness", {"action": "set", "level": 40}),
    ("cheza muziki", "media", {"action": "play"}),
    ("pause", "media", {"action": "pause"}),
    ("wimbo unaofuata", "media", {"action": "next"}),
    ("wimbo uliopita", "media", {"action": "previous"}),
    ("funga skrini", "lock_screen", {}),
    ("lock screen", "lock_screen", {}),
    ("soma clipboard", "clipboard_read", {}),
    ("mtandao uko?", "network_status", {}),
    ("wifi", "network_status", {}),
    ("joto la pc", "hardware_status", {}),
    ("funga firefox", "close_app", {"name": "firefox"}),
    ("close chrome", "close_app", {"name": "chrome"}),
    ("funga vs code", "close_app", {"name": "code"}),
    ("Jarvis, ongeza sauti!", "volume", {"action": "up"}),
])
def test_pc_patterns(router, text, tool, args):
    r, calls = router
    assert r.tier1(text) == "ok"
    assert calls == [(tool, args)]


@pytest.mark.parametrize("text", ["zima kompyuta", "punguza bei ya bidhaa zangu", "funga mlango wa nyumba",
                                  "sauti yako ni nzuri sana"])
def test_pc_negatives(router, text):
    r, calls = router
    assert r.tier1(text) is None and calls == []


def test_close_app_is_dangerous_and_not_in_tier2(tmp_path):
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False)
    assert tb.registry["close_app"]["dangerous"] is True
    assert "close_app" not in {t["function"]["name"] for t in tb.ollama_schema()}
    assert tb.execute("close_app", {"name": "firefox"}) == "Umekataa. Sijafanya kitu."


def test_clipboard_read_never_sent_to_cloud(tmp_path):
    tb = Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False)
    assert "clipboard_read" not in {t["name"] for t in tb.anthropic_schema()}
    assert "clipboard_read" in {t["function"]["name"] for t in tb.ollama_schema()}


def fake_run(outputs):
    seen = []

    def run(cmd, timeout=5, input=None):
        seen.append(cmd)
        for key, out in outputs.items():
            if key in " ".join(cmd):
                return subprocess.CompletedProcess(cmd, 0, out, "")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return run, seen


def test_volume_up_clamped(monkeypatch):
    run, seen = fake_run({"get-volume": "Volume: 0.95\n"})
    monkeypatch.setattr(pc_tools, "_run", run)
    assert pc_tools.volume("up") == "Sauti sasa 100%."
    assert ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "100%"] in seen


def test_volume_muted_get(monkeypatch):
    monkeypatch.setattr(pc_tools, "_run", fake_run({"get-volume": "Volume: 0.40 [MUTED]\n"})[0])
    assert pc_tools.volume("get") == "Sauti 40% (imezimwa)."


def test_brightness_via_logind(tmp_path, monkeypatch):
    dev = tmp_path / "intel_backlight"
    dev.mkdir()
    (dev / "max_brightness").write_text("1000")
    (dev / "brightness").write_text("300")
    monkeypatch.setattr(pc_tools, "BACKLIGHT", tmp_path)
    run, seen = fake_run({"list-sessions": "1 1000 u seat0 5 user tty2 no -\n", "show-session": "wayland\n"})
    monkeypatch.setattr(pc_tools, "_run", run)
    assert pc_tools.brightness("get") == "Mwanga 30%."
    assert pc_tools.brightness("down") == "Mwanga sasa 20%."
    assert seen[-1][-4:] == ["ssu", "backlight", "intel_backlight", "200"]
    assert "/org/freedesktop/login1/session/_31" in seen[-1]
    pc_tools.brightness("set", 0)
    assert seen[-1][-1] == "10"  # 1% ya chini kabisa, si skrini nyeusi


def test_close_app_refuses_protected():
    assert "Sitafunga" in pc_tools.close_app("gnome-shell")
    assert "Sitafunga" in pc_tools.close_app("ollama")


def test_close_app_terminates_matches(monkeypatch):
    class P:
        terminated = []

        def terminate(self):
            P.terminated.append(self)
    procs = [P(), P()]
    monkeypatch.setattr(pc_tools, "find_processes", lambda name: procs)
    monkeypatch.setattr(pc_tools.psutil, "wait_procs", lambda ps, timeout: (ps, []))
    assert pc_tools.close_app("firefox") == "Nimefunga firefox (processes 2)."
    assert P.terminated == procs


def test_network_status_parsing(monkeypatch):
    monkeypatch.setattr(pc_tools, "_run", fake_run({
        "CONNECTIVITY": "full\n", "dev wifi": "no:Other:40\nyes:Home WiFi:71\n"})[0])
    assert pc_tools.network_status() == "Mtandao upo, WiFi 'Home WiFi' nguvu 71%."


def test_media_no_player(monkeypatch):
    monkeypatch.setattr(pc_tools, "_run", lambda cmd, timeout=5, input=None:
                        subprocess.CompletedProcess(cmd, 1, "", "No players found"))
    assert pc_tools.media("next") == "Hakuna player inayocheza sasa hivi."


@pytest.mark.parametrize("text", ["fanya ukaguzi wa mfumo", "diagnostics", "kagua pc"])
def test_diagnostics_pattern(router, text):
    r, calls = router
    assert r.tier1(text) == "ok" and calls == [("diagnostics", {})]


@pytest.mark.parametrize("text,tool,args", [
    ("turn up the volume", "volume", {"action": "up"}),
    ("turn down the volume", "volume", {"action": "down"}),
    ("brightness to forty", "brightness", {"action": "set", "level": 40}),
    ("sauti hamsini", "volume", {"action": "set", "level": 50}),
    ("brightness to 40.", "brightness", {"action": "set", "level": 40}),
])
def test_stt_style_phrases(router, text, tool, args):
    r, calls = router
    assert r.tier1(text) == "ok" and calls == [(tool, args)]
