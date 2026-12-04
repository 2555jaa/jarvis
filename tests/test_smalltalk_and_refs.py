"""Small-talk ya tier 1 na amri zinazorejelea mazungumzo ("hilo", "that")."""
import pytest

from memory import Memory
from router import Router
from tools import Toolbox


@pytest.fixture
def router(tmp_path, monkeypatch):
    r = Router(Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False))
    r.claude = None
    monkeypatch.setattr(r, "tier2", lambda text: pytest.fail(f"tier 2 isiitwe kwa {text!r}"))
    return r


@pytest.mark.parametrize("text,reply", [
    ("habari za asubuhi", "Nzuri! Nikusaidie nini?"),
    ("Habari za asubuhi, Jarvis!", "Nzuri! Nikusaidie nini?"),
    ("habari za asubuhi jarvis", "Nzuri! Nikusaidie nini?"),
    ("habari yako", "Nzuri! Nikusaidie nini?"),
    ("mambo vipi", "Poa! Nikusaidie nini?"),
    ("shikamoo", "Marahaba! Nikusaidie nini?"),
    ("good morning", "Hello! How can I help?"),
    ("asante", "Karibu!"),
    ("asante sana", "Karibu!"),
    ("thank you very much", "You're welcome!"),
    ("uko?", "Niko hapa."),
    ("Jarvis, upo?", "Niko hapa."),
    ("are you there?", "I'm here."),
])
def test_smalltalk_is_tier1(router, text, reply):
    assert router.handle(text) == (reply, "pattern")


@pytest.mark.parametrize("text", [
    "habari ya disk",            # inaenda status, si salamu
    "hey jarvis fungua code",
    "asante, sasa fungua code",
    "uko na habari za vukapay?",
])
def test_not_smalltalk(router, text):
    assert Router.smalltalk(text) is None


def test_greeting_then_command_still_runs_command(router):
    assert "RAM" in router.handle("habari ya disk")[0]


@pytest.mark.parametrize("text,lang", [
    ("usisahau hilo", "sw"),
    ("rudia hiyo tena", "sw"),
    ("do that again", "en"),
    ("open it", "en"),
])
def test_reference_without_claude_says_cannot(router, text, lang):
    reply, tier = router.handle(text)
    assert tier == "none"
    assert ("Siwezi" in reply) if lang == "sw" else ("I can't" in reply)


def test_reference_goes_to_tier3_when_available(router, monkeypatch):
    router.claude = object()
    monkeypatch.setattr(router, "tier3", lambda text: f"claude:{text}")
    assert router.handle("napenda kahawa, usisahau hilo") == ("claude:napenda kahawa, usisahau hilo", "claude")


def test_reference_claude_failure_does_not_fall_to_tier2(router, monkeypatch):
    router.claude = object()
    monkeypatch.setattr(router, "tier3", lambda text: (_ for _ in ()).throw(RuntimeError("offline")))
    reply, tier = router.handle("rudia hiyo")
    assert tier == "none" and "Siwezi" in reply


def test_no_reference_word_still_uses_tier2(tmp_path):
    r = Router(Toolbox(Memory(tmp_path / "m.db"), confirm=lambda n, a: False))
    r.claude = None
    r.tier2 = lambda text: "local-ok"
    assert r.handle("nionyeshe picha zangu") == ("local-ok", "local")
