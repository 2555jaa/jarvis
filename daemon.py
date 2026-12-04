"""JARVIS daemon: wake word / hotkey -> rekodi mpaka kimya -> STT -> Router -> TTS.

Inasikiliza pia Unix socket ~/.jarvis/jarvis.sock:
    listen          anza kusikiliza (hotkey)
    status          hali (JSON)
    text <amri>     endesha amri ya maandishi, jibu linarudishwa (na kusemwa ikiwa 'say' imewekwa)
"""
import json
import os
import warnings
import socketserver
import threading
import time
from pathlib import Path

import config
from approvals import ApprovalBroker
from memory import Memory
from router import Router
from tools import Toolbox
from voice.audio import MicStream, beep, now_ms


warnings.filterwarnings("ignore", message=".*CUDAExecutionProvider.*")


class Daemon:
    def __init__(self, voice: bool = True, dashboard: bool = True):
        self.memory = Memory(config.DB_PATH)
        self.broker = ApprovalBroker(timeout=config.APPROVAL_TIMEOUT)
        self.toolbox = Toolbox(self.memory, confirm=self.broker.request)
        self.router = Router(self.toolbox)
        self.state = "starting"
        self.listen_now = threading.Event()
        self.lock = threading.Lock()  # amri moja kwa wakati
        self.voice = voice
        self.dashboard = dashboard
        self.last_timings: dict = {}
        if voice:
            from voice.stt import STT
            from voice.tts import TTS
            from voice.vad import SpeechEnd
            from voice.wake import WakeWord

            t0 = time.perf_counter()
            self.wake = WakeWord(threshold=config.WAKE_THRESHOLD)
            self.vad_factory = SpeechEnd
            self.stt = STT(config.STT_MODEL)
            self.tts = TTS()
            print(f"[jarvis] voice models loaded in {time.perf_counter() - t0:.1f}s", flush=True)

    # ---------- socket ----------
    def serve_socket(self) -> None:
        sock = config.SOCKET_PATH
        sock.parent.mkdir(parents=True, exist_ok=True)
        if sock.exists():
            sock.unlink()
        daemon = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                line = self.rfile.readline().decode().strip()
                self.wfile.write((daemon.on_socket(line) + "\n").encode())

        server = socketserver.ThreadingUnixStreamServer(str(sock), Handler)
        os.chmod(sock, 0o600)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"[jarvis] socket {sock}", flush=True)

    def on_socket(self, line: str) -> str:
        cmd, _, rest = line.partition(" ")
        if cmd == "listen":
            if not self.voice:
                return "voice imezimwa"
            self.listen_now.set()
            return "ok"
        if cmd == "status":
            return json.dumps({"state": self.state, "last_timings": self.last_timings})
        if cmd == "text" and rest:
            reply, tier, ms = self.run_text(rest, source="socket")
            return f"[{tier} · {ms}ms] {reply}"
        return f"amri haijulikani: {line!r}"

    def run_text(self, text: str, source: str) -> tuple[str, str, int]:
        with self.lock:
            prev, self.state = self.state, "thinking"
            t0 = time.perf_counter()
            reply, tier = self.router.handle(text)
            ms = int((time.perf_counter() - t0) * 1000)
            self.memory.log(text, reply, tier, ms)
            self.state = prev
        return reply, tier, ms

    # ---------- voice loop ----------
    def run(self) -> None:
        self.serve_socket()
        if self.dashboard:
            try:
                import dashboard as dash

                dash.start_in_thread(self)
            except ImportError:
                print("[jarvis] dashboard off: fastapi/uvicorn missing", flush=True)
        threading.Thread(target=self.router.warmup, daemon=True).start()
        if not self.voice:
            self.state = "idle"
            threading.Event().wait()
        with MicStream() as mic:
            self.state = "idle"
            print("[jarvis] listening for wake word", flush=True)
            for chunk in mic:
                woke_by = None
                if self.listen_now.is_set():
                    woke_by = "hotkey"
                else:
                    score = self.wake.score(chunk)
                    if score >= self.wake.threshold:
                        woke_by = f"wake({score:.2f})"
                if woke_by:
                    self.listen_now.clear()
                    try:
                        self.voice_command(mic, woke_by)
                    except Exception as e:  # daemon isife kwa kosa la amri moja
                        print(f"[jarvis] error: {e!r}", flush=True)
                    self.wake.reset()
                    mic_drain(mic)
                    self.state = "idle"

    def voice_command(self, mic: MicStream, woke_by: str) -> None:
        t_wake = now_ms()
        self.state = "listening"
        beep()
        audio = self.vad_factory(mic.rate).record(mic)
        t_eos = now_ms()
        if audio is None:
            print(f"[jarvis] {woke_by}: no speech heard", flush=True)
            return
        self.state = "thinking"
        text, lang = self.stt.transcribe(audio)
        t_stt = now_ms()
        if not text.strip():
            print(f"[jarvis] {woke_by}: empty transcript", flush=True)
            return
        reply, tier, router_ms = self.run_text(text, source="voice")
        t_router = now_ms()
        self.state = "speaking"
        tts_ms = self.tts.speak(reply)
        t_tts = now_ms()
        self.last_timings = {
            "woke_by": woke_by, "text": text, "lang": lang, "tier": tier,
            "audio_s": round(len(audio) / mic.rate, 2),
            "wake_to_eos_ms": int(t_eos - t_wake), "stt_ms": int(t_stt - t_eos),
            "router_ms": int(t_router - t_stt), "tts_ms": int(t_tts - t_router),
            "tts_first_audio_ms": tts_ms, "total_ms": int(t_tts - t_wake),
        }
        self.memory.log_timing(self.last_timings)
        print("[jarvis] " + json.dumps(self.last_timings, ensure_ascii=False), flush=True)


def mic_drain(mic: MicStream, secs: float = 0.3) -> None:
    """Tupa sauti iliyokusanyika wakati JARVIS anaongea (asijisikie mwenyewe)."""
    for _ in range(int(secs * mic.rate / mic.chunk)):
        mic.read()
