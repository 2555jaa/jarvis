"""Rekodi sauti yako kwa amri 20 za benchmark (zinahifadhiwa ~/.jarvis/stt-recordings, si git).

    .venv/bin/python bench/record_commands.py          # zote 20
    .venv/bin/python bench/record_commands.py sw       # Kiswahili tu
Baada ya mlio, sema amri; kurekodi kunasimama ukinyamaza.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from bench.stt_commands import EN, SW  # noqa: E402
from voice.audio import RATE, MicStream, beep, write_wav  # noqa: E402
from voice.vad import SpeechEnd  # noqa: E402

OUT = config.DATA_DIR / "stt-recordings"


def main(which: str = "all") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    items = [("sw", i, t) for i, t in enumerate(SW)] * (which in ("all", "sw")) + \
            [("en", i, t) for i, t in enumerate(EN)] * (which in ("all", "en"))
    vad = SpeechEnd(RATE, silence_ms=900)
    with MicStream() as mic:
        for lang, i, text in items:
            input(f"\n[{lang} {i + 1}/10] Sema: «{text}»  (Enter, kisha subiri mlio) ")
            beep()
            for _ in range(3):
                mic.read()  # ruka mlio wenyewe
            audio = vad.record(mic)
            if audio is None:
                print("  Sikusikia kitu; ruka.")
                continue
            f = write_wav(OUT / f"{lang}_{i:02d}.wav", audio, RATE)
            print(f"  Imehifadhiwa {f.name} ({len(audio) / RATE:.1f}s)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
