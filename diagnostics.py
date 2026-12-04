"""Phase 4: ukaguzi wa kuanza (login): disk, RAM, systemd user units, Ollama -> muhtasari mmoja."""
import shutil
import subprocess
from pathlib import Path

import psutil
import requests

import config

DISK_MIN_FREE_PCT = 10
RAM_MIN_AVAIL_PCT = 10
PSI_SOME_AVG10 = 20.0  # % ya muda kazi zilisubiri RAM (sekunde 10 zilizopita)


def check_disk(paths=("/", str(Path.home()))) -> list[str]:
    out, seen = [], set()
    for p in paths:
        du = psutil.disk_usage(p)
        key = (du.total, du.used)
        if key in seen:
            continue
        seen.add(key)
        free_pct = 100 * du.free / du.total
        if free_pct < DISK_MIN_FREE_PCT:
            out.append(f"Disk {p} imebaki {free_pct:.0f}% tu ({du.free / 1e9:.0f} GB)")
    return out


def memory_psi() -> float | None:
    try:
        line = Path("/proc/pressure/memory").read_text().splitlines()[0]  # some avg10=0.00 ...
        return float(line.split()[1].split("=")[1])
    except (OSError, IndexError, ValueError):
        return None


def check_ram() -> list[str]:
    vm = psutil.virtual_memory()
    avail_pct = 100 * vm.available / vm.total
    out = []
    if avail_pct < RAM_MIN_AVAIL_PCT:
        out.append(f"RAM imebaki {avail_pct:.0f}% ({vm.available / 1e9:.1f} GB)")
    psi = memory_psi()
    if psi is not None and psi > PSI_SOME_AVG10:
        out.append(f"RAM ina msongo (PSI {psi:.0f}%)")
    sw = psutil.swap_memory()
    if sw.total and sw.percent > 80:
        out.append(f"Swap imejaa {sw.percent:.0f}%")
    return out


def check_failed_units() -> list[str]:
    r = subprocess.run(["systemctl", "--user", "--failed", "--no-legend", "--plain"],
                       capture_output=True, text=True, timeout=10)
    units = [line.split()[0] for line in r.stdout.splitlines() if line.strip()]
    return [f"Services zilizofeli: {', '.join(units)}"] if units else []


def check_ollama() -> list[str]:
    try:
        requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=3).raise_for_status()
        return []
    except Exception:
        return ["Ollama haijibu (tier 2 imezimwa)"]


def run_checks() -> list[str]:
    issues = []
    for name in ("check_disk", "check_ram", "check_failed_units", "check_ollama"):
        try:
            issues += globals()[name]()
        except Exception as e:
            issues.append(f"{name} imeshindwa: {e}")
    return issues


def summary(issues: list[str]) -> str:
    if not issues:
        return "Mfumo uko sawa: disk, RAM, services na Ollama."
    return "Tahadhari: " + "; ".join(issues) + "."


def report(speak: bool = True) -> str:
    """Muhtasari mmoja: arifa ya desktop, na sauti ikiwa Piper ipo."""
    text = summary(run_checks())
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=JARVIS", "JARVIS: ukaguzi wa mfumo", text], timeout=5)
    if speak:
        try:
            from voice.tts import TTS

            TTS().speak(text)
        except Exception:
            pass  # sauti si lazima: arifa imeshatumwa
    return text
