"""Tools za JARVIS. Hakuna PyAutoGUI: Ubuntu 26.04 ni Wayland, tunatumia amri za moja kwa moja."""
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable

import psutil

import json
import time

import diagnostics
import pc_tools
import workflows
from code_tools import CodeTools
from memory import Memory

# Kila app ina orodha ya amri; ya kwanza iliyopo kwenye PC ndiyo inatumika.
APPS = {
    "code": ["code", "codium"],
    "browser": ["firefox", "google-chrome", "chromium", "brave-browser"],
    "terminal": ["ptyxis", "gnome-terminal", "kgx", "x-terminal-emulator"],
    "files": ["nautilus", "nemo", "thunar"],
}
TERMINALS = {"ptyxis", "gnome-terminal", "kgx"}
SKIP_DIRS = {".git", "node_modules", ".cache", "venv", ".venv", "__pycache__", "snap"}


def _default_browser() -> str | None:
    """Browser chaguo-msingi la mtumiaji (xdg-settings), mfano google-chrome.desktop -> google-chrome."""
    try:
        out = subprocess.run(
            ["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True, timeout=2
        ).stdout.strip()
    except Exception:
        return None
    exe = out.removesuffix(".desktop")
    return exe if exe and shutil.which(exe) else None


def _first_available(cands: list[str]) -> str | None:
    return next((c for c in cands if shutil.which(c)), None)


def _resolve_app(app: str) -> str | None:
    if app == "browser":
        return _default_browser() or _first_available(APPS["browser"])
    return _first_available(APPS.get(app, []))


def _terminal_cmd(exe: str, target: str | None) -> list[str]:
    """Ptyxis: -d inafanya kazi tu pamoja na --new-window/--tab/-x (imethibitishwa na `ptyxis --help`)."""
    if exe == "ptyxis":
        return ["ptyxis", "--new-window"] + (["-d", target] if target else [])
    if exe in ("gnome-terminal", "kgx"):
        return [exe] + ([f"--working-directory={target}"] if target else [])
    return [exe]


def _spawn(cmd: list[str]) -> None:
    subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,  # app inaendelea hata JARVIS akifungwa
    )


class Toolbox:
    def __init__(self, memory: Memory, confirm: Callable[[str, dict], bool], audit_path: Path | None = None):
        self.memory = memory
        self.confirm = confirm
        # Kumbukumbu ya kila tool (append-only). Default: kando ya memory.db (~/.jarvis/audit.log).
        self.audit_path = audit_path or memory.path.parent / "audit.log"
        self.code = CodeTools(memory)
        psutil.cpu_percent(interval=None)  # anzisha kipimo ili system_status isisubiri 0.5s
        self.registry = {
            "open_app": {
                "fn": self.open_app,
                "dangerous": False,
                "description": "Open an application on the PC, optionally at a folder path or URL.",
                "params": {
                    "app": {"type": "string", "enum": list(APPS)},
                    "path": {"type": "string", "description": "Folder path or URL (optional)"},
                },
                "required": ["app"],
            },
            "system_status": {
                "fn": self.system_status,
                "dangerous": False,
                "description": "Get CPU, RAM, disk and battery status.",
                "params": {},
                "required": [],
            },
            "search_files": {
                "fn": self.search_files,
                "dangerous": False,
                "description": "Find files or folders whose name contains the given text.",
                "params": {
                    "name": {"type": "string"},
                    "root": {"type": "string", "description": "Where to search, default ~"},
                },
                "required": ["name"],
            },
            "remember": {
                "fn": self.remember,
                "dangerous": False,
                "description": "Save a fact or preference about the user for later.",
                "params": {"key": {"type": "string"}, "value": {"type": "string"}},
                "required": ["key", "value"],
            },
            "recall": {
                "fn": self.recall,
                "dangerous": False,
                "description": "Look up saved facts about the user.",
                "params": {"query": {"type": "string"}},
                "required": ["query"],
            },
            "run_command": {
                "fn": self.run_command,
                "dangerous": True,  # inahitaji ruhusa yako kila mara
                "description": "Run a shell command. Requires user approval.",
                "params": {"command": {"type": "string"}},
                "required": ["command"],
            },
        }
        self.registry.update(pc_tools.registry())
        self.registry.update(self.code.registry())
        self.registry["backup_memory"] = {
            "fn": lambda: workflows.backup_memory(self.memory.path), "dangerous": False,
            "description": "Back up JARVIS memory database (keeps the last 14).", "params": {}, "required": []}
        self.registry["diagnostics"] = {
            "fn": lambda: diagnostics.summary(diagnostics.run_checks()), "dangerous": False,
            "description": "Check disk space, RAM pressure, failed services and Ollama.", "params": {}, "required": []}

    # ---------- tools ----------
    def open_app(self, app: str, path: str | None = None) -> str:
        exe = _resolve_app(app)
        if not exe:
            return f"Sijapata '{app}' kwenye PC hii."
        target = None
        if path:
            is_url = path.startswith(("http://", "https://"))
            target = path if is_url else str(Path(path).expanduser())
            if not is_url and not Path(target).exists():
                return f"Path haipo: {target}"
        if exe in TERMINALS:
            cmd = _terminal_cmd(exe, target)
        else:
            cmd = [exe] + ([target] if target else [])
        _spawn(cmd)
        return f"Nimefungua {app}" + (f" kwenye {path}" if path else "") + "."

    def system_status(self) -> str:
        cpu = psutil.cpu_percent(interval=None)  # tangu wito uliopita; haizuii
        vm = psutil.virtual_memory()
        du = psutil.disk_usage("/")
        used_gb = (vm.total - vm.available) / 1e9
        parts = [
            f"CPU {cpu:.0f}%",
            f"RAM {used_gb:.1f}/{vm.total / 1e9:.1f} GB",
            f"Disk {du.percent:.0f}% imetumika ({du.free / 1e9:.0f} GB zimebaki)",
        ]
        bat = psutil.sensors_battery()
        if bat:
            parts.append(f"Betri {bat.percent:.0f}%" + (" (inachaji)" if bat.power_plugged else ""))
        return ", ".join(parts) + "."

    def search_files(self, name: str, root: str = "~", limit: int = 15) -> str:
        base = Path(root).expanduser()
        needle = name.lower()
        found: list[str] = []
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for entry in dirnames + [f for f in filenames if not f.startswith(".")]:
                if needle in entry.lower():
                    found.append(os.path.join(dirpath, entry))
                    if len(found) >= limit:
                        return "\n".join(found)
        return "\n".join(found) or f"Sijapata kitu chenye '{name}'."

    def remember(self, key: str, value: str) -> str:
        return self.memory.remember(key, value)

    def recall(self, query: str) -> str:
        rows = self.memory.recall(query)
        return "\n".join(f"{k}: {v}" for k, v in rows) or "Sina kumbukumbu kuhusu hilo."

    def run_command(self, command: str) -> str:
        r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        out = (r.stdout + r.stderr).strip()
        return out[-2000:] or f"(imeisha, exit code {r.returncode})"

    # ---------- dispatch ----------
    def execute(self, name: str, args: dict | None) -> str:
        spec = self.registry.get(name)
        if not spec:
            return f"Tool '{name}' haipo."
        args = args or {}
        decision = "auto"
        if spec["dangerous"]:
            try:
                shown = spec["preview"](**args) if spec.get("preview") else args
            except Exception as e:
                self.audit(name, args, "error", f"preview: {e}")
                return f"Kosa kwenye {name}: {e}"
            decision = "approved" if self.confirm(name, shown) else "denied"
            if decision == "denied":
                self.audit(name, args, decision, "")
                return "Umekataa. Sijafanya kitu."
        try:
            result = spec["fn"](**args)
        except Exception as e:  # tool ikivunjika, JARVIS asife
            result = f"Kosa kwenye {name}: {e}"
        self.audit(name, args, decision, result)
        return result

    def audit(self, tool: str, args: dict, decision: str, result: str) -> None:
        """Mstari mmoja wa JSON kwa kila tool. Hufunguliwa kwa 'a' tu: hakuna kinachofutwa wala kuandikwa upya."""
        shown = {k: (v if not isinstance(v, str) or len(v) <= 300 else f"<{len(v)} herufi>") for k, v in args.items()}
        line = json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "tool": tool, "args": shown,
                           "decision": decision, "result": str(result)[:200]}, ensure_ascii=False)
        try:
            fd = os.open(self.audit_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a") as f:
                f.write(line + "\n")
        except OSError:
            pass

    def safe_names(self) -> set[str]:
        return {n for n, s in self.registry.items() if not s["dangerous"]}

    def ollama_schema(self) -> list[dict]:
        """Tier 2 (local) haipewi tools hatari kabisa: model ndogo ilichagua run_command kwa salamu."""
        return [
            {
                "type": "function",
                "function": {
                    "name": n,
                    "description": s["description"],
                    "parameters": {"type": "object", "properties": s["params"], "required": s["required"]},
                },
            }
            for n, s in self.registry.items()
            if not s["dangerous"]
        ]

    def anthropic_schema(self) -> list[dict]:
        """Tier 3 (Claude, nje ya PC). Tools zenye local_only (mf. clipboard) haziendi huko."""
        return [
            {
                "name": n,
                "description": s["description"],
                "input_schema": {"type": "object", "properties": s["params"], "required": s["required"]},
            }
            for n, s in self.registry.items()
            if not s.get("local_only")
        ]
