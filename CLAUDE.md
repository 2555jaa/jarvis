# JARVIS — Build Instructions for Claude Code

You are building JARVIS, a local voice assistant that lives on Jafar's Ubuntu PC.
Phase 1 (text brain) already exists in this folder. Your job is to harden it and build Phases 2–5,
**one phase at a time, stopping at every checkpoint.**

## Hard rules (never break these)

1. **Work only inside `~/Documents/projects/Projects/jarvis`** (the real repo path; there is no `~/jarvis`).
   Do not read, modify or delete anything outside it, except:
   `~/.jarvis/` (runtime data), `~/.config/systemd/user/` (Phase 2 service), and reading folder *names*
   in `~/Documents/projects/Projects` for tests and path resolution (there is no `~/projects`).
   Jafar's other projects (vuka-pay, school SaaS, etc.) are off-limits.
2. **No `sudo` and no `apt install` without asking first.** List the exact packages and why, then wait.
   `pip install` inside `.venv` is fine.
3. **Never put secrets in the repo.** `ANTHROPIC_API_KEY` lives in `~/.jarvis/.env` (chmod 600). `.gitignore` must cover `.env`, `.venv/`, `*.db`, model files.
4. **`git init` if missing. Commit at the end of every step** with a clear message. Never force-push or rewrite history.
5. **Stop at every 🛑 CHECKPOINT.** Report what you built, the measured numbers, and what failed. Do not start the next phase until Jafar says go.
6. **Measure, don't assume.** Every latency claim must come from a real run on this machine, printed in your report.
7. Dangerous tools (anything that deletes, kills processes, runs arbitrary shell, sends data off the PC) must go through `Toolbox.execute` with `dangerous=True` → user approval. Default answer is **no**.

## Machine facts (verified)

- CPU: Intel i5-1035G1 (4 cores / 8 threads, 15W laptop chip), **no usable GPU**. RAM: 16 GB.
- OS: Ubuntu 26.04, **Wayland** → PyAutoGUI, xdotool, wmctrl do NOT work. Use direct commands, D-Bus, portals.
- Ollama installed. Measured `qwen2.5:7b`: prompt eval ~18 tok/s, generation ~7 tok/s, one tool call ≈ 11 s.
  Tool-calling accuracy on Swahili commands: correct.
- Powerprofiles "performance" mode made no measurable difference.
- User speaks **Swahili and English**, often mixed.
- `python3-venv` is not installed; the `.venv` is made with `uv` (`~/.local/bin/uv`).
- Ollama has no user unit on purpose: Jafar enables the system service directly. Do not create an Ollama systemd unit.

## Architecture (keep it)

```
input (text / voice) → Router.handle(text)
   tier 1 "pattern": regex, no LLM, < 100 ms   ← most daily commands must land here
   tier 2 "local":   Ollama + tools            ← fallback, offline
   tier 3 "claude":  Claude API + tools        ← complex / long requests, when online
```

Files: `config.py`, `memory.py` (SQLite facts + history), `tools.py` (Toolbox registry), `router.py`, `main.py` (text REPL).
New tools are added to `Toolbox.registry` only; both LLM schemas are generated from it.

---

## Phase 1.5 — Verify & harden

1. Create `.venv`, install requirements, run `python main.py`. Fix anything that breaks.
2. Verify each `open_app` target really opens on this desktop: `code`, browser, terminal (check whether Ptyxis accepts `--working-directory=`; if not, find the right flag via `ptyxis --help`), `nautilus`.
3. Add `tests/test_router.py` (pytest) covering tier-1 phrases in Swahili and English, including:
   `fungua vs code ~/projects/X`, `nifungulie code`, `fungua folder ya projects`, `open terminal in ~/projects`,
   `ram ikoje`, `hali ya pc`, `kumbuka ...`, `tafuta faili ...`, and negatives that must NOT match tier 1 (`eleza closures`).
   Mock `_spawn` so tests don't launch apps.
4. Benchmark tier 2: script `bench/local_bench.py` runs 10 realistic non-pattern commands against `qwen2.5:3b` and `qwen2.5:7b`
   (model kept loaded), recording per-command latency and whether the tool call was correct. Output a table.
5. Add short conversation context for tier 3 only: last 4 exchanges from `history`.
6. Load `~/.jarvis/.env` at startup (python-dotenv).

🛑 **CHECKPOINT 1** — report: test results, the 3b vs 7b table, recommended `LOCAL_MODEL`, anything that didn't open.

---

## Phase 2 — Voice

Target pipeline: wake word → record until silence → STT → `Router.handle` → TTS.

1. **Audio in:** `sounddevice`, 16 kHz mono. Check PipeWire mic works first (`arecord -l` / `pw-record`).
2. **Wake word:** `openWakeWord`, built-in `hey_jarvis` model. Tune threshold; log false positives during 10 min of normal use.
3. **End of speech:** Silero VAD (or webrtcvad). Stop after ~700 ms of silence, max 15 s.
4. **STT:** `faster-whisper` on CPU, `int8`. Benchmark `base`, `small` on 10 recorded Swahili + 10 English commands:
   record latency and word error (manual check is fine). Swahili accuracy is the main risk — report honestly.
   Pass `language=None` (auto) vs forced `sw`/`en` and compare.
5. **TTS:** Piper. English voice + Swahili voice (`sw_CD-lanfrica-medium` if available). Pick voice by detected reply language.
   Models go in `~/.jarvis/models/`, never in git.
6. **Hotkey activation:** JARVIS runs as a daemon listening on a Unix socket `~/.jarvis/jarvis.sock`.
   `jarvis-trigger` script sends "listen" to it. Give Jafar the exact GNOME custom-shortcut steps (Settings → Keyboard → Custom Shortcuts); do not edit dconf yourself without asking.
7. **Daemon:** `systemd --user` unit `jarvis.service`, auto-restart, logs to journal. Text REPL must still work (`python main.py --text`).
8. Short audio cue (beep) when wake word triggers, so Jafar knows it's listening.
9. Log per-stage timings for every voice command: wake→end-of-speech, STT, router, TTS.

🛑 **CHECKPOINT 2** — report: stage timings for "fungua vs code" end-to-end (target < 3 s via tier 1), STT benchmark table, false-wake count, RAM used by the daemon at idle.

---

## Phase 3 — PC control + dashboard

1. New tools (Wayland-safe), each with tests where possible:
   - volume: `wpctl` · brightness: `brightnessctl` (ask before installing) · media: `playerctl`
   - notifications: `notify-send` · clipboard read/write: `wl-clipboard` (ask before installing)
   - close app: by process name, **dangerous=True**
   - lock screen: `loginctl lock-session`
   - network status: `nmcli`, battery/thermal via psutil
2. Add tier-1 patterns for the most common of these (e.g. `ongeza sauti`, `punguza mwanga`, `funga firefox`).
3. **Dashboard:** FastAPI + WebSocket on `127.0.0.1` only (never 0.0.0.0). Single page, no build step:
   live CPU/RAM/disk/battery, listening state, last 20 commands with tier + latency, pending approvals with Approve/Deny buttons
   (approvals from dashboard must work alongside terminal approvals).
4. Weekly-style stats: % of commands per tier. Tier-2 commands that repeat often are candidates for new tier-1 patterns — list them.

🛑 **CHECKPOINT 3** — report: tools added, screenshots of the dashboard, tier distribution from real use.

---

## Phase 4 — Intelligence

1. **Project registry:** `memory` table `projects(name, path, stack, notes)`. Command: `sajili project ...`. `fungua project vuka-pay` resolves name → path.
2. **Coding tools** (read-only by default): read file (size-capped), `git status`/`git log -5`/`git diff --stat` in a registered project,
   list TODOs (ripgrep), run project tests (**dangerous=True**).
3. Coding questions route to tier 3 with the relevant file contents attached (cap total context; say what was truncated).
4. Writing files: only into a registered project, only after showing a diff and getting approval.
5. Startup diagnostics on login: disk < 10%, RAM pressure, failed systemd user units, Ollama down → one spoken/notified summary.

🛑 **CHECKPOINT 4**

---

## Phase 5 — Workflows

1. Workflows as YAML in `~/Documents/projects/Projects/jarvis/workflows/` (steps = tool calls). Example: `anza kazi` → open VS Code at project, open terminal there, show git status.
2. Scheduled workflows via `systemd --user` timers (e.g. daily backup of `~/.jarvis/memory.db`).
3. Every step that is `dangerous=True` still requires approval, even inside a workflow or schedule. A scheduled run with no one to approve skips that step and reports it.
4. Append-only audit log `~/.jarvis/audit.log`: timestamp, tool, args, approved/denied, result summary.

🛑 **CHECKPOINT 5**

---

## Reporting format at each checkpoint

- What was built (files)
- Measured numbers (tables)
- What failed or was skipped, and why
- Open decisions for Jafar (max 3)
