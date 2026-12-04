"""Phase 4: project registry + tools za code.

Kusoma ni salama (read_file, git, TODOs). Kuendesha tests na kuandika faili ni dangerous=True.
Kila tool inafanya kazi ndani ya project iliyosajiliwa tu; path haiwezi kutoka nje (../).
"""
import difflib
import os
import shutil
import subprocess
from pathlib import Path

import config
from memory import Memory

MAX_FILE = 20_000  # herufi za faili moja kwa read_file
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", "target", ".cache"}
STACK_FILES = [
    ("manage.py", "django"), ("pyproject.toml", "python"), ("requirements.txt", "python"),
    ("next.config.js", "nextjs"), ("next.config.mjs", "nextjs"), ("next.config.ts", "nextjs"),
    ("package.json", "node"), ("Cargo.toml", "rust"), ("go.mod", "go"), ("composer.json", "php"),
    ("pom.xml", "java"), ("build.gradle", "java"), ("pubspec.yaml", "flutter"), ("Gemfile", "ruby"),
]


def norm(s: str) -> str:
    return "".join(c for c in s.lower() if c.isalnum())


def find_dir(name: str) -> Path | None:
    """Folder lenye jina hili ndani ya PROJECT_ROOTS (bila kujali herufi kubwa au '-')."""
    for root in (Path(r).expanduser() for r in config.PROJECT_ROOTS):
        if not root.is_dir() or root == Path.home():
            continue
        for child in root.iterdir():
            if child.is_dir() and norm(child.name) == norm(name):
                return child
    return None


def detect_stack(path: Path) -> str:
    """Majina ya faili za juu tu; hakuna faili inayosomwa."""
    names = {p.name for p in path.iterdir()} if path.is_dir() else set()
    found = []
    for fname, stack in STACK_FILES:
        if fname in names and stack not in found:
            found.append(stack)
    if "nextjs" in found and "node" in found:
        found.remove("node")
    return ", ".join(found)


def _run(cmd: list[str], cwd: Path, timeout: float = 20) -> str:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return f"(imechukua zaidi ya {timeout:.0f}s, nimesimamisha)"
    return (r.stdout + r.stderr).strip()


def test_command(path: Path) -> list[str] | None:
    names = {p.name for p in path.iterdir()}
    venv_py = next((path / v / "bin" / "python" for v in (".venv", "venv") if (path / v / "bin" / "python").exists()), None)
    if "manage.py" in names:
        return [str(venv_py or "python3"), "manage.py", "test"]
    if names & {"pytest.ini", "pyproject.toml", "setup.cfg", "tests", "conftest.py"} and venv_py:
        return [str(venv_py), "-m", "pytest", "-q"]
    if "package.json" in names:
        return ["npm", "test", "--silent"]
    if "Cargo.toml" in names:
        return ["cargo", "test"]
    if "go.mod" in names:
        return ["go", "test", "./..."]
    return None


class CodeTools:
    def __init__(self, memory: Memory):
        self.memory = memory

    def _project(self, name: str) -> dict:
        p = self.memory.get_project(name)
        if not p:
            raise LookupError(f"Project '{name}' haijasajiliwa. Sema: sajili project {name}")
        return p

    @staticmethod
    def _inside(project: dict, rel: str) -> Path:
        root = Path(project["path"]).resolve()
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            raise PermissionError(f"'{rel}' iko nje ya project {project['name']}.")
        return target

    # ---------- registry ----------
    def register_project(self, name: str, path: str | None = None, notes: str = "") -> str:
        p = Path(path).expanduser() if path else find_dir(name)
        if not p or not p.is_dir():
            return f"Sijapata folder ya '{name}'. Taja path: sajili project {name} ~/njia/ya/project"
        stack = detect_stack(p)
        self.memory.add_project(name, str(p), stack, notes)
        return f"Nimesajili project {name.lower()}: {p}" + (f" ({stack})" if stack else "") + "."

    def list_projects(self) -> str:
        rows = self.memory.list_projects()
        if not rows:
            return "Hakuna project iliyosajiliwa bado. Sema: sajili project <jina>"
        return "\n".join(f"{r['name']}: {r['path']}" + (f" [{r['stack']}]" if r["stack"] else "") for r in rows)

    def project_path(self, name: str) -> str:
        return self._project(name)["path"]

    # ---------- kusoma ----------
    def read_file(self, project: str, path: str, limit: int = MAX_FILE) -> str:
        f = self._inside(self._project(project), path)
        if not f.is_file():
            return f"Faili haipo: {path}"
        text = f.read_text(errors="replace")
        if len(text) > limit:
            return text[:limit] + f"\n… [IMEKATWA: herufi {limit} kati ya {len(text)}]"
        return text

    def git_info(self, project: str, what: str = "all") -> str:
        root = Path(self._project(project)["path"])
        if not (root / ".git").exists():
            return f"{project} si git repo."
        parts = []
        if what in ("status", "all"):
            parts.append("$ git status\n" + _run(["git", "status", "--short", "--branch"], root))
        if what in ("log", "all"):
            parts.append("$ git log -5\n" + _run(["git", "log", "-5", "--oneline", "--decorate"], root))
        if what in ("diff", "all"):
            parts.append("$ git diff --stat\n" + (_run(["git", "diff", "--stat"], root) or "(hakuna mabadiliko)"))
        return "\n\n".join(parts)

    def list_todos(self, project: str, limit: int = 40) -> str:
        root = Path(self._project(project)["path"])
        if shutil.which("rg"):
            out = _run(["rg", "-n", "--no-heading", "-g", "!node_modules", "-g", "!.venv", r"\b(TODO|FIXME|HACK)\b"], root)
        else:
            out = _run(["grep", "-rnE", "--exclude-dir=node_modules", "--exclude-dir=.git", "--exclude-dir=.venv",
                        r"\b(TODO|FIXME|HACK)\b", "."], root)
        lines = [line for line in out.splitlines() if line.strip()]
        if not lines:
            return f"Hakuna TODO kwenye {project}."
        more = f"\n… na {len(lines) - limit} zaidi" if len(lines) > limit else ""
        return f"TODO {len(lines)} kwenye {project}:\n" + "\n".join(lines[:limit]) + more

    def find_files(self, project: str, names: list[str], limit: int = 5) -> list[Path]:
        root = Path(self._project(project)["path"])
        wanted = {n.lower() for n in names}
        hits: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith(".")]
            for f in filenames:
                rel = os.path.relpath(os.path.join(dirpath, f), root)
                if f.lower() in wanted or rel.lower() in wanted:
                    hits.append(Path(rel))
                    if len(hits) >= limit:
                        return hits
        return hits

    # ---------- hatari ----------
    def run_tests(self, project: str) -> str:
        root = Path(self._project(project)["path"])
        cmd = test_command(root)
        if not cmd:
            return f"Sijui jinsi ya kuendesha tests za {project}."
        out = _run(cmd, root, timeout=300)
        return f"$ {' '.join(cmd)}\n" + out[-3000:]

    def write_preview(self, project: str, path: str, content: str) -> dict:
        """Kinachoonyeshwa kwa anayeidhinisha: diff, si faili zima."""
        proj = self._project(project)
        f = self._inside(proj, path)
        old = f.read_text(errors="replace").splitlines(keepends=True) if f.is_file() else []
        diff = "".join(difflib.unified_diff(old, content.splitlines(keepends=True), f"a/{path}", f"b/{path}"))
        return {"project": proj["name"], "path": path, "new_file": not f.exists(),
                "diff": diff[:8000] + ("\n… [diff imekatwa]" if len(diff) > 8000 else "")}

    def write_file(self, project: str, path: str, content: str) -> str:
        f = self._inside(self._project(project), path)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
        return f"Nimeandika {path} ({len(content)} herufi) kwenye {project}."

    def registry(self) -> dict:
        proj = {"type": "string", "description": "registered project name"}
        return {
            "register_project": {"fn": self.register_project, "dangerous": False,
                                 "description": "Register a project folder by name (path optional).",
                                 "params": {"name": {"type": "string"}, "path": {"type": "string"},
                                            "notes": {"type": "string"}}, "required": ["name"]},
            "list_projects": {"fn": self.list_projects, "dangerous": False,
                              "description": "List registered projects.", "params": {}, "required": []},
            "read_file": {"fn": self.read_file, "dangerous": False,
                          "description": "Read a text file inside a registered project (size-capped).",
                          "params": {"project": proj, "path": {"type": "string"}}, "required": ["project", "path"]},
            "git_info": {"fn": self.git_info, "dangerous": False,
                         "description": "git status / log -5 / diff --stat of a registered project.",
                         "params": {"project": proj, "what": {"type": "string", "enum": ["status", "log", "diff", "all"]}},
                         "required": ["project"]},
            "list_todos": {"fn": self.list_todos, "dangerous": False,
                           "description": "List TODO/FIXME comments in a registered project.",
                           "params": {"project": proj}, "required": ["project"]},
            "run_tests": {"fn": self.run_tests, "dangerous": True,
                          "description": "Run the test suite of a registered project. Requires approval.",
                          "params": {"project": proj}, "required": ["project"]},
            "write_file": {"fn": self.write_file, "dangerous": True, "preview": self.write_preview,
                           "description": "Write a file inside a registered project. The user sees a diff and must approve.",
                           "params": {"project": proj, "path": {"type": "string"}, "content": {"type": "string"}},
                           "required": ["project", "path", "content"]},
        }
