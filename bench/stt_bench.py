"""Benchmark ya STT: faster-whisper base/small (CPU int8), lugha auto vs ya kulazimisha, na/bila prompt.

Sauti: rekodi zako (~/.jarvis/stt-recordings, kutoka bench/record_commands.py) zikiwepo;
vinginevyo sauti BANDIA ya Piper (sw_CD-lanfrica, en_US-lessac). Bandia si sawa na sauti yako:
ni kipimo cha mfumo, si cha usahihi halisi kwa Jafar.

Kipimo "amri" = maandishi yaliyotoka yanaangukia tool ileile ya tier 1 kama maandishi sahihi.
"""
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

import config  # noqa: E402

PROMPT = config.STT_PROMPT
from bench.stt_commands import EN, SW  # noqa: E402
from memory import Memory  # noqa: E402
from router import Router  # noqa: E402
from tools import Toolbox  # noqa: E402
from voice.audio import read_wav  # noqa: E402

REC = config.DATA_DIR / "stt-recordings"


def norm_words(s: str) -> list[str]:
    s = s.lower().replace("vscode", "vs code").replace("v.s.", "vs")
    return re.sub(r"[^\w\s]", " ", s).split()


def wer(ref: str, hyp: str) -> float:
    r, h = norm_words(ref), norm_words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r))


def resample(a: np.ndarray, sr: int) -> np.ndarray:
    if sr == 16000:
        return a
    return np.interp(np.arange(0, len(a), sr / 16000), np.arange(len(a)), a).astype(np.int16)


def load_audio() -> tuple[list[tuple[str, str, np.ndarray]], str]:
    items, source = [], "recorded"
    for lang, texts in (("sw", SW), ("en", EN)):
        for i, text in enumerate(texts):
            f = REC / f"{lang}_{i:02d}.wav"
            if f.exists():
                a, sr = read_wav(f)
                items.append((lang, text, resample(a, sr)))
    if len(items) == len(SW) + len(EN):
        return items, source
    from voice.tts import TTS

    tts, items, source = TTS(), [], "synthetic (Piper)"
    for lang, texts in (("sw", SW), ("en", EN)):
        for text in texts:
            p, _ = tts.synth(text, lang)
            a, sr = read_wav(p)
            items.append((lang, text, resample(a, sr)))
    return items, source


def tool_of(router: Router, text: str) -> str | None:
    calls = []
    router.tools.execute = lambda n, a=None: (calls.append(n), "x")[1]
    router.tier1(text)
    return calls[0] if calls else None


def main(models: list[str]) -> None:
    from voice.stt import STT

    items, source = load_audio()
    router = Router(Toolbox(Memory(Path(tempfile.mkdtemp()) / "b.db"), lambda n, a: False))
    router.tools.memory.add_project("jarvis", str(Path(__file__).resolve().parent.parent))
    expected = [tool_of(router, text) for _, text, _ in items]
    print(f"Audio: {source}, {len(items)} clips\n", flush=True)
    rows = []
    for m in models:
        t0 = time.perf_counter()
        stt = STT(m)
        load_s = time.perf_counter() - t0
        stt.transcribe(items[0][2], language="sw")  # warmup
        for mode in ("auto", "forced", "forced+prompt", "sw|en+prompt"):
            for lang in ("sw", "en"):
                sel = [(i, it) for i, it in enumerate(items) if it[0] == lang]
                lat, wers, ok, detected, samples = [], [], 0, [], []
                for i, (_, ref, audio) in sel:
                    t0 = time.perf_counter()
                    chosen = None if mode == "auto" else "swen" if mode.startswith("sw|en") else lang
                    hyp, det = stt.transcribe(audio, language=chosen,
                                              prompt=PROMPT if mode.endswith("prompt") else "")
                    lat.append((time.perf_counter() - t0) * 1000)
                    wers.append(wer(ref, hyp))
                    ok += tool_of(router, hyp) == expected[i] and expected[i] is not None
                    detected.append(det)
                    samples.append((ref, hyp))
                row = {"model": m, "mode": mode, "lang": lang, "load_s": round(load_s, 1),
                       "median_ms": int(np.median(lat)), "max_ms": int(max(lat)), "wer": round(float(np.mean(wers)) * 100),
                       "cmd_ok": ok, "n": len(sel), "lang_right": sum(d == lang for d in detected), "samples": samples}
                rows.append(row)
                print(f"{m:5} {mode:14} {lang}  median {row['median_ms']:5} ms  max {row['max_ms']:5}  "
                      f"WER {row['wer']:3}%  tier-1 tool right {ok}/{len(sel)}  lang detected right {row['lang_right']}/{len(sel)}",
                      flush=True)
    out = Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
    (out / f"stt_{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps({"source": source, "rows": rows}, indent=1, ensure_ascii=False))
    print(f"\nAudio: {source}\n")
    print("| Model | Mode | Lang | Median ms | Max ms | WER | Tool right | Lang detected |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['model']} | {r['mode']} | {r['lang']} | {r['median_ms']} | {r['max_ms']} | {r['wer']}% | {r['cmd_ok']}/{r['n']} | {r['lang_right']}/{r['n']} |")
    print(f"\nExamples ({models[-1]}, sw|en+prompt):")
    for r in rows:
        if r["model"] == models[-1] and r["mode"] == "sw|en+prompt":
            for ref, hyp in r["samples"][:4]:
                print(f"  {ref!r} -> {hyp!r}")


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    main(sys.argv[1:] or ["base", "small"])
