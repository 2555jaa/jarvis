from types import SimpleNamespace

import diagnostics as d


def test_all_ok(monkeypatch):
    for name in ("check_disk", "check_ram", "check_failed_units", "check_ollama"):
        monkeypatch.setattr(d, name, lambda: [])
    assert d.summary(d.run_checks()) == "Mfumo uko sawa: disk, RAM, services na Ollama."


def test_low_disk(monkeypatch):
    monkeypatch.setattr(d.psutil, "disk_usage", lambda p: SimpleNamespace(total=100e9, used=95e9, free=5e9))
    assert d.check_disk(("/",)) == ["Disk / imebaki 5% tu (5 GB)"]


def test_ram_pressure(monkeypatch):
    monkeypatch.setattr(d.psutil, "virtual_memory", lambda: SimpleNamespace(total=16e9, available=1e9))
    monkeypatch.setattr(d.psutil, "swap_memory", lambda: SimpleNamespace(total=4e9, percent=90))
    monkeypatch.setattr(d, "memory_psi", lambda: 35.0)
    out = d.check_ram()
    assert any("RAM imebaki 6%" in x for x in out) and any("PSI 35" in x for x in out) and any("Swap" in x for x in out)


def test_failed_units_and_ollama_down(monkeypatch):
    monkeypatch.setattr(d.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="foo.service loaded failed failed Foo\n"))
    assert d.check_failed_units() == ["Services zilizofeli: foo.service"]
    monkeypatch.setattr(d.requests, "get", lambda *a, **k: (_ for _ in ()).throw(ConnectionError()))
    assert d.check_ollama() == ["Ollama haijibu (tier 2 imezimwa)"]


def test_one_check_crashing_is_reported(monkeypatch):
    for name in ("check_disk", "check_ram", "check_ollama"):
        monkeypatch.setattr(d, name, lambda: [])
    monkeypatch.setattr(d, "check_failed_units", lambda: 1 / 0)
    assert d.summary(d.run_checks()).startswith("Tahadhari: check_failed_units imeshindwa")
