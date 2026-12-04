import threading
import time

import config
from memory import Memory
from router import Router
from tools import Toolbox


def confirm(name: str, args: dict) -> bool:
    ans = input(f"  ⚠  JARVIS anataka {name} {args}. Ruhusu? [y/N] ")
    return ans.strip().lower() in ("y", "yes", "ndio", "ndiyo")


YES = ("y", "yes", "ndio", "ndiyo", "sawa")


def show_request(req: dict) -> None:
    args = req["args"]
    body = args.get("diff") if "diff" in args else args
    print(f"\n  ⚠  JARVIS anataka {req['tool']}:\n{body}\n  Ruhusu? [y/N] (au kwenye dashboard) ", end="", flush=True)


class Repl:
    """REPL ya maandishi. Ruhusa zinaweza kutoka terminal AU dashboard, yoyote inayowahi."""

    def __init__(self, dashboard: bool = True):
        import queue

        from approvals import ApprovalBroker

        self.memory = Memory(config.DB_PATH)
        self.broker = ApprovalBroker(timeout=config.APPROVAL_TIMEOUT)
        self.broker.prompters.append(show_request)
        self.router = Router(Toolbox(self.memory, self.broker.request))
        self.state, self.last_timings = "idle", {}
        self.lines: "queue.Queue[str | None]" = queue.Queue()
        threading.Thread(target=self._read_stdin, daemon=True).start()
        if dashboard:
            try:
                import dashboard as dash

                dash.start_in_thread(self)
            except ImportError:
                print("(dashboard imezimwa: fastapi/uvicorn hazijasakinishwa)")

    def _read_stdin(self) -> None:
        while True:
            try:
                line = input()
            except (EOFError, KeyboardInterrupt):
                self.lines.put(None)
                return
            pending = self.broker.pending()
            if pending:  # jibu la ombi la ruhusa, si amri mpya
                self.broker.decide(pending[0]["id"], line.strip().lower() in YES, by="terminal")
                continue
            self.lines.put(line)

    def run(self) -> None:
        threading.Thread(target=self.router.warmup, daemon=True).start()
        warning = config.env_file_warning()
        if warning:
            print(warning)
        cloud = "ON" if self.router.claude else f"OFF (weka ANTHROPIC_API_KEY kwenye {config.ENV_FILE})"
        print(f"JARVIS | local: {config.LOCAL_MODEL} | cloud: {cloud}")
        print("Andika amri. 'toka' au Ctrl+C kuondoka.\n")
        while True:
            print("Wewe> ", end="", flush=True)
            line = self.lines.get()
            if line is None:
                print("\nKwaheri.")
                break
            text = line.strip()
            if not text:
                continue
            if text.lower() in ("toka", "exit", "quit"):
                print("Kwaheri.")
                break
            self.state = "thinking"
            t0 = time.perf_counter()
            reply, tier = self.router.handle(text)
            ms = int((time.perf_counter() - t0) * 1000)
            self.state = "idle"
            print(f"JARVIS [{tier} · {ms}ms]> {reply}\n")
            self.memory.log(text, reply, tier, ms)


def main(dashboard: bool = True) -> None:
    Repl(dashboard=dashboard).run()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="JARVIS")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--text", action="store_true", help="REPL ya maandishi")
    mode.add_argument("--daemon", action="store_true", help="daemon ya sauti + socket (default)")
    mode.add_argument("--diagnostics", action="store_true", help="ukaguzi wa mfumo -> arifa (+ sauti)")
    mode.add_argument("--workflow", metavar="JINA", help="endesha workflow kutoka workflows/")
    ap.add_argument("--scheduled", action="store_true", help="ratiba: hakuna wa kuidhinisha, hatua hatari zinarukwa")
    ap.add_argument("--arg", default="", help="hoja ya workflow, mf. jina la project")
    ap.add_argument("--no-voice", action="store_true", help="daemon bila mic (socket tu)")
    ap.add_argument("--no-dashboard", action="store_true", help="usianzishe dashboard")
    a = ap.parse_args()
    if a.workflow:
        import subprocess

        import workflows

        flows = workflows.load_all()
        if a.workflow not in flows:
            raise SystemExit(f"Workflow '{a.workflow}' haipo. Zilizopo: {', '.join(flows)}")
        tb = Toolbox(Memory(config.DB_PATH), confirm if not a.scheduled else (lambda n, args: False))
        report = workflows.run(flows[a.workflow], tb, a.arg, interactive=not a.scheduled)
        print(report)
        if a.scheduled:
            subprocess.run(["notify-send", "--app-name=JARVIS", f"JARVIS: {a.workflow}", report], check=False)
    elif a.diagnostics:
        import diagnostics

        print(diagnostics.report(speak=not a.no_voice))
    elif a.text:
        main(dashboard=not a.no_dashboard)
    else:
        from daemon import Daemon

        Daemon(voice=not a.no_voice, dashboard=not a.no_dashboard).run()
