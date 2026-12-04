"""Hesabu false wakes: sikiliza mic kwa dakika N bila kusema "hey jarvis".

    .venv/bin/python bench/wake_test.py 10
Kila score >= 0.3 inaandikwa; >= threshold ni "wake". Sekunde 2 za sauti ya kila wake zinahifadhiwa
~/.jarvis/wake-log/ ili uzisikilize. Pia inapima CPU na RAM ya kusikiliza.
"""
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import psutil  # noqa: E402

import config  # noqa: E402
from voice.audio import RATE, MicStream, write_wav  # noqa: E402
from voice.wake import WakeWord  # noqa: E402


def main(minutes: float) -> None:
    out = config.DATA_DIR / "wake-log"
    out.mkdir(parents=True, exist_ok=True)
    wake = WakeWord(threshold=config.WAKE_THRESHOLD)
    proc = psutil.Process()
    proc.cpu_percent()
    ring = deque(maxlen=25)  # sekunde 2
    near, wakes, cooldown = [], [], 0
    levels = []
    end = time.time() + minutes * 60
    t_infer = []
    with MicStream() as mic:
        while time.time() < end:
            chunk = mic.read()
            ring.append(chunk)
            levels.append(float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2))))
            t0 = time.perf_counter()
            s = wake.score(chunk)
            t_infer.append((time.perf_counter() - t0) * 1000)
            if cooldown:
                cooldown -= 1
                continue
            if s >= 0.3:
                stamp = time.strftime("%H:%M:%S")
                near.append((stamp, round(s, 2)))
                if s >= wake.threshold:
                    f = write_wav(out / f"wake-{time.strftime('%Y%m%d-%H%M%S')}.wav", np.concatenate(ring), RATE)
                    wakes.append((stamp, round(s, 2), f.name))
                    print(f"WAKE {stamp} score {s:.2f} -> {f.name}", flush=True)
                    wake.reset()
                    cooldown = 25
    cpu = proc.cpu_percent() / psutil.cpu_count()
    rss = proc.memory_info().rss / 1e6
    print(f"\nminutes {minutes}  false wakes (>= {wake.threshold}): {len(wakes)}  near misses (>= 0.3): {len(near)}")
    print(f"near: {near[:20]}")
    print(f"wake inference per 80 ms chunk: median {np.median(t_infer):.1f} ms, p95 {np.percentile(t_infer, 95):.1f} ms")
    print(f"listener CPU {cpu:.1f}% of whole machine, RSS {rss:.0f} MB")
    print(f"mic RMS median {np.median(levels):.0f}, p95 {np.percentile(levels, 95):.0f} (speech/noise in the room)")


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 10)
