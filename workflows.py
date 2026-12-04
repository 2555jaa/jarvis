"""Phase 5: workflows za YAML (hatua = tool calls), kwa sauti/maandishi au kwa systemd timer.

Hatua yenye dangerous=True bado inaomba ruhusa. Kwenye ratiba (hakuna mtu) inarukwa na kuripotiwa.
"""
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

WORKFLOW_DIR = Path(__file__).resolve().parent / "workflows"
KEEP_BACKUPS = 14


@dataclass
class Workflow:
    name: str
    steps: list[dict]
    triggers: list[str] = field(default_factory=list)
    params: dict = field(default_factory=dict)
    description: str = ""
    schedule: str | None = None


def load_all(folder: Path = WORKFLOW_DIR) -> dict[str, Workflow]:
    import yaml

    out = {}
    for f in sorted(folder.glob("*.y*ml")):
        d = yaml.safe_load(f.read_text()) or {}
        steps = d.get("steps") or []
        if not d.get("name") or not all(isinstance(s, dict) and "tool" in s for s in steps):
            raise ValueError(f"{f.name}: inahitaji 'name' na 'steps' zenye 'tool'")
        out[d["name"]] = Workflow(d["name"], steps, [t.lower() for t in d.get("triggers", [])],
                                  d.get("params") or {}, d.get("description", ""), d.get("schedule"))
    return out


def match(text: str, flows: dict[str, Workflow]) -> tuple[Workflow, str] | None:
    """Trigger mwanzoni mwa sentensi; kinachobaki ni hoja (mf. jina la project)."""
    t = " ".join(re.sub(r"[?!.,]+", " ", text.lower()).split())
    t = re.sub(r"^(hey |ok )?jarvis ", "", t)
    for wf in flows.values():
        for trig in sorted(wf.triggers, key=len, reverse=True):
            if t == trig or t.startswith(trig + " "):
                rest = t[len(trig):].strip()
                rest = re.sub(r"^(ya|kwenye|on|for|ya project|project)\s+", "", rest)
                return wf, rest
    return None


def _fill(value, ctx: dict):
    if isinstance(value, str):
        return re.sub(r"\{(\w+)\.(\w+)\}", lambda m: str(ctx[m.group(1)][m.group(2)]), value)
    if isinstance(value, dict):
        return {k: _fill(v, ctx) for k, v in value.items()}
    return value


def resolve_params(wf: Workflow, rest: str, memory) -> tuple[dict, str | None]:
    ctx = {}
    for pname, spec in wf.params.items():
        name = rest if spec.get("from") == "text" and rest else None
        if not name and spec.get("default_fact"):
            hit = memory.recall(spec["default_fact"], limit=1)
            if hit:
                name = hit[0][1].split()[-1]
        if not name:
            return {}, f"Workflow {wf.name}: project gani? Mfano: '{wf.triggers[0]} vuka-pay'"
        proj = memory.get_project(name)
        if not proj:
            return {}, f"Project '{name}' haijasajiliwa. Sema: sajili project {name}"
        ctx[pname] = proj
    return ctx, None


def run(wf: Workflow, toolbox, rest: str = "", interactive: bool = True) -> str:
    ctx, err = resolve_params(wf, rest, toolbox.memory)
    if err:
        return err
    lines = [f"Workflow '{wf.name}':"]
    skipped = 0
    for i, step in enumerate(wf.steps, 1):
        tool = step["tool"]
        spec = toolbox.registry.get(tool)
        args = _fill(step.get("args") or {}, ctx)
        if spec and spec["dangerous"] and not interactive:
            toolbox.audit(tool, args, "skipped", "ratiba: hakuna mtu wa kuidhinisha")
            lines.append(f"{i}. ⏭ {tool}: imerukwa (inahitaji ruhusa, hakuna mtu wa kuidhinisha)")
            skipped += 1
            continue
        result = toolbox.execute(tool, args)
        mark = "✗" if result.startswith(("Umekataa", "Kosa", "Tool '")) else "✓"
        lines.append(f"{i}. {mark} {tool}: {result.strip()[:400]}")
    if skipped:
        lines.append(f"Hatua {skipped} zimerukwa; ziendeshe ukiwa kwenye PC.")
    return "\n".join(lines)


def backup_memory(db_path: Path, keep: int = KEEP_BACKUPS) -> str:
    """Nakala salama ya SQLite (backup API, hata ikiwa daemon inaandika), inabaki `keep` za mwisho."""
    dest_dir = db_path.parent / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"memory-{time.strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(db_path)
    try:
        with sqlite3.connect(dest) as out:
            src.backup(out)
    finally:
        src.close()
    dest.chmod(0o600)
    old = sorted(dest_dir.glob("memory-*.db"))[:-keep]
    for f in old:
        f.unlink()
    left = len(list(dest_dir.glob("memory-*.db")))
    free = shutil.disk_usage(dest_dir).free / 1e9
    return f"Backup: {dest.name} ({dest.stat().st_size // 1024} KB). Nakala {left} zipo, {free:.0f} GB free."
