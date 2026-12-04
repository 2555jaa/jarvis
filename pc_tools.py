"""Phase 3: udhibiti wa PC, salama kwa Wayland (hakuna X11).

volume: wpctl · mwanga: logind D-Bus (SetBrightness, bila root) · media: playerctl
arifa: notify-send · clipboard: wl-clipboard · funga app: psutil (dangerous)
lock: loginctl lock-session · mtandao: nmcli · betri/joto: psutil
"""
import re
import shutil
import subprocess
from pathlib import Path

import psutil

SINK = "@DEFAULT_AUDIO_SINK@"
BACKLIGHT = Path("/sys/class/backlight")
STEP = 10  # asilimia kwa "ongeza/punguza"


def _run(cmd: list[str], timeout: float = 5, input: str | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", f"{cmd[0]} timed out")


def _missing(exe: str) -> str | None:
    return None if shutil.which(exe) else f"'{exe}' haijasakinishwa kwenye PC hii."


def _clamp(v: int) -> int:
    return max(0, min(100, int(v)))


# ---------- sauti ----------
def get_volume() -> tuple[int, bool]:
    out = _run(["wpctl", "get-volume", SINK]).stdout  # "Volume: 0.78 [MUTED]"
    m = re.search(r"([\d.]+)", out)
    return round(float(m.group(1)) * 100) if m else 0, "MUTED" in out


def volume(action: str, level: int | None = None) -> str:
    if err := _missing("wpctl"):
        return err
    cur, muted = get_volume()
    if action == "get":
        return f"Sauti {cur}%" + (" (imezimwa)" if muted else "") + "."
    if action in ("mute", "unmute"):
        _run(["wpctl", "set-mute", SINK, "1" if action == "mute" else "0"])
        return "Sauti imezimwa." if action == "mute" else f"Sauti imewashwa ({cur}%)."
    new = {"up": cur + STEP, "down": cur - STEP, "set": level if level is not None else cur}.get(action)
    if new is None:
        return f"Sielewi action ya sauti: {action}"
    new = _clamp(new)
    _run(["wpctl", "set-volume", "-l", "1.0", SINK, f"{new}%"])
    if muted and action in ("up", "set"):
        _run(["wpctl", "set-mute", SINK, "0"])
    return f"Sauti sasa {new}%."


# ---------- mwanga ----------
def _backlight() -> Path | None:
    devs = sorted(BACKLIGHT.iterdir()) if BACKLIGHT.exists() else []
    return devs[0] if devs else None


def _graphical_session() -> str | None:
    out = _run(["loginctl", "list-sessions", "--no-legend"]).stdout
    for line in out.splitlines():
        sid = line.split()[0]
        t = _run(["loginctl", "show-session", sid, "-p", "Type", "--value"]).stdout.strip()
        if t in ("wayland", "x11"):
            return sid
    return None


def _session_path(sid: str) -> str:
    # D-Bus inaficha herufi zisizo za kawaida: "1" -> "_31"
    return "/org/freedesktop/login1/session/" + "".join(c if c.isalpha() else f"_{ord(c):x}" for c in sid)


def brightness(action: str, level: int | None = None) -> str:
    dev = _backlight()
    if not dev:
        return "Sijapata backlight kwenye PC hii."
    mx = int((dev / "max_brightness").read_text())
    cur = round(int((dev / "brightness").read_text()) * 100 / mx)
    if action == "get":
        return f"Mwanga {cur}%."
    new = {"up": cur + STEP, "down": cur - STEP, "set": level if level is not None else cur}.get(action)
    if new is None:
        return f"Sielewi action ya mwanga: {action}"
    new = max(1, _clamp(new))  # 0% ni skrini nyeusi: usiruhusu
    sid = _graphical_session()
    if not sid:
        return "Sijapata session ya desktop ya kubadilisha mwanga."
    r = _run(["busctl", "call", "org.freedesktop.login1", _session_path(sid), "org.freedesktop.login1.Session",
              "SetBrightness", "ssu", "backlight", dev.name, str(round(new * mx / 100))])
    if r.returncode:
        return f"Imeshindwa kubadilisha mwanga: {r.stderr.strip()}"
    return f"Mwanga sasa {new}%."


# ---------- media ----------
MEDIA_ACTIONS = {"play_pause": "play-pause", "play": "play", "pause": "pause", "next": "next",
                 "previous": "previous", "stop": "stop", "status": "status"}


def media(action: str) -> str:
    if err := _missing("playerctl"):
        return err
    sub = MEDIA_ACTIONS.get(action)
    if not sub:
        return f"Sielewi action ya media: {action}"
    r = _run(["playerctl", sub])
    msg = (r.stdout + r.stderr).strip()
    if "No players found" in msg:
        return "Hakuna player inayocheza sasa hivi."
    if action == "status":
        meta = _run(["playerctl", "metadata", "--format", "{{artist}} - {{title}}"]).stdout.strip()
        return f"{msg}: {meta}" if meta and meta != "-" else msg
    return {"play_pause": "Sawa.", "play": "Inacheza.", "pause": "Imesimama.", "next": "Wimbo unaofuata.",
            "previous": "Wimbo uliopita.", "stop": "Imesimama."}[action]


# ---------- arifa & clipboard ----------
def notify(title: str, body: str = "") -> str:
    if err := _missing("notify-send"):
        return err
    _run(["notify-send", "--app-name=JARVIS", title, body])
    return "Arifa imetumwa."


def clipboard_read(limit: int = 2000) -> str:
    if err := _missing("wl-paste"):
        return err
    r = _run(["wl-paste", "--no-newline"])
    if r.returncode:
        return "Clipboard iko tupu."
    text = r.stdout
    return text[:limit] + (f"\n… (imekatwa, herufi {len(text)})" if len(text) > limit else "")


def clipboard_write(text: str) -> str:
    if err := _missing("wl-copy"):
        return err
    # wl-copy inabaki hai kumiliki clipboard: isisubiriwe
    p = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    p.stdin.write(text.encode())
    p.stdin.close()
    return f"Nimeweka kwenye clipboard (herufi {len(text)})."


# ---------- funga app (hatari) ----------
PROTECTED = {"systemd", "gnome-shell", "pipewire", "wireplumber", "Xwayland", "gdm", "dbus-daemon",
             "ollama", "python", "python3", "bash", "zsh", "sshd", "login"}


def find_processes(name: str) -> list[psutil.Process]:
    name = name.lower().strip()
    hits = []
    for p in psutil.process_iter(["name", "exe", "username"]):
        try:
            if p.info["username"] != psutil.Process().username():
                continue
            pname = (p.info["name"] or "").lower()
            exe = Path(p.info["exe"] or "").name.lower()
            if name in (pname, exe):
                hits.append(p)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return hits


def close_app(name: str) -> str:
    if name in PROTECTED or name.lower() in {x.lower() for x in PROTECTED}:
        return f"Sitafunga '{name}': ni sehemu ya mfumo au ya JARVIS mwenyewe."
    procs = find_processes(name)
    if not procs:
        return f"Sijapata app inayoitwa '{name}'."
    for p in procs:
        try:
            p.terminate()
        except psutil.NoSuchProcess:
            pass
    gone, alive = psutil.wait_procs(procs, timeout=3)
    return f"Nimefunga {name} (processes {len(gone)})." + (f" {len(alive)} bado hai." if alive else "")


# ---------- lock ----------
def lock_screen() -> str:
    sid = _graphical_session()
    if not sid:
        return "Sijapata session ya desktop."
    r = _run(["loginctl", "lock-session", sid])
    return "Skrini imefungwa." if r.returncode == 0 else f"Imeshindwa: {r.stderr.strip()}"


# ---------- mtandao, betri, joto ----------
def network_status() -> str:
    if err := _missing("nmcli"):
        return err
    conn = _run(["nmcli", "-t", "-f", "CONNECTIVITY", "general"]).stdout.strip()
    wifi = [line.split(":") for line in _run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"]).stdout.splitlines()]
    active = next((w for w in wifi if w and w[0] == "yes"), None)
    words = {"full": "mtandao upo", "limited": "mtandao una kikomo", "portal": "inahitaji login ya mtandao",
             "none": "hakuna mtandao"}
    parts = [words.get(conn, conn or "haijulikani")]
    if active and len(active) >= 3:
        parts.append(f"WiFi '{active[1]}' nguvu {active[2]}%")
    s = ", ".join(parts)
    return s[:1].upper() + s[1:] + "."


def hardware_status() -> str:
    parts = []
    bat = psutil.sensors_battery()
    if bat:
        s = f"Betri {bat.percent:.0f}%"
        if bat.power_plugged:
            s += " (inachaji)"
        elif bat.secsleft not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN):
            s += f", imebaki ~{bat.secsleft // 3600}h {bat.secsleft % 3600 // 60}m"
        parts.append(s)
    temps = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
    cpu = temps.get("coretemp") or temps.get("k10temp") or []
    if cpu:
        parts.append(f"CPU joto {max(t.current for t in cpu):.0f}°C")
    if "nvme" in temps:
        parts.append(f"SSD {max(t.current for t in temps['nvme']):.0f}°C")
    return ", ".join(parts) + "." if parts else "Sina data ya betri wala joto."


def registry() -> dict:
    """Inaongezwa kwenye Toolbox.registry."""
    ud = {"type": "string", "enum": ["up", "down", "set", "get"]}
    return {
        "volume": {"fn": volume, "dangerous": False, "description": "Change or read speaker volume.",
                   "params": {"action": {"type": "string", "enum": ["up", "down", "set", "get", "mute", "unmute"]},
                              "level": {"type": "integer", "description": "0-100, for set"}},
                   "required": ["action"]},
        "brightness": {"fn": brightness, "dangerous": False, "description": "Change or read screen brightness.",
                       "params": {"action": ud, "level": {"type": "integer", "description": "1-100, for set"}},
                       "required": ["action"]},
        "media": {"fn": media, "dangerous": False, "description": "Control music/video playback.",
                  "params": {"action": {"type": "string", "enum": list(MEDIA_ACTIONS)}}, "required": ["action"]},
        "notify": {"fn": notify, "dangerous": False, "description": "Show a desktop notification.",
                   "params": {"title": {"type": "string"}, "body": {"type": "string"}}, "required": ["title"]},
        "clipboard_read": {"fn": clipboard_read, "dangerous": False, "local_only": True,
                           "description": "Read the clipboard text.", "params": {}, "required": []},
        "clipboard_write": {"fn": clipboard_write, "dangerous": False, "description": "Put text on the clipboard.",
                            "params": {"text": {"type": "string"}}, "required": ["text"]},
        "close_app": {"fn": close_app, "dangerous": True,
                      "description": "Close (terminate) an application by process name. Requires approval.",
                      "params": {"name": {"type": "string", "description": "process name, e.g. firefox"}},
                      "required": ["name"]},
        "lock_screen": {"fn": lock_screen, "dangerous": False, "description": "Lock the screen.",
                        "params": {}, "required": []},
        "network_status": {"fn": network_status, "dangerous": False, "description": "Internet and WiFi status.",
                           "params": {}, "required": []},
        "hardware_status": {"fn": hardware_status, "dangerous": False,
                            "description": "Battery details and CPU/SSD temperature.", "params": {}, "required": []},
    }
