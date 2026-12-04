"""Sauti kupitia PipeWire (pw-record / pw-play): hakuna PortAudio wala X11.

sounddevice ingehitaji libportaudio2 (apt); pw-record ipo tayari na inafanya kazi kwenye Wayland.
"""
import math
import struct
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

RATE = 16000
CHUNK = 1280  # 80 ms, ukubwa ambao openWakeWord unataka


class MicStream:
    """Mic 16 kHz mono int16, vipande vya CHUNK samples."""

    def __init__(self, rate: int = RATE, chunk: int = CHUNK):
        self.rate, self.chunk = rate, chunk
        self.proc = None

    def __enter__(self):
        self.proc = subprocess.Popen(
            ["pw-record", "--rate", str(self.rate), "--channels", "1", "--format", "s16",
             "--media-role", "Communication", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
        )
        return self

    def __exit__(self, *exc):
        if self.proc:
            self.proc.terminate()
            self.proc.wait(timeout=2)

    def read(self) -> np.ndarray:
        need = self.chunk * 2
        buf = b""
        while len(buf) < need:
            part = self.proc.stdout.read(need - len(buf))
            if not part:
                raise RuntimeError("pw-record imesimama (mic haipatikani?)")
            buf += part
        return np.frombuffer(buf, dtype=np.int16)

    def __iter__(self):
        while True:
            yield self.read()


def write_wav(path: Path, pcm: np.ndarray | bytes, rate: int) -> Path:
    data = pcm.tobytes() if isinstance(pcm, np.ndarray) else pcm
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    return path


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, "wav lazima iwe mono s16"
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()


def play_wav(path: Path, role: str = "Assistant") -> None:
    subprocess.run(["pw-play", "--media-role", role, str(path)], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_BEEP = Path(tempfile.gettempdir()) / "jarvis-beep.wav"


def beep(freq: float = 880, secs: float = 0.12) -> None:
    """Mlio mfupi: JARVIS ameamka na anasikiliza."""
    if not _BEEP.exists():
        sr, n = 22050, int(22050 * secs)
        frames = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / sr) * min(1, i / 200, (n - i) / 200)))
            for i in range(n)
        )
        write_wav(_BEEP, frames, sr)
    play_wav(_BEEP, role="Notification")


def now_ms() -> float:
    return time.perf_counter() * 1000
