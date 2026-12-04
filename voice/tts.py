"""TTS: Piper, sauti ya Kiswahili au Kiingereza kulingana na lugha ya jibu. Models: ~/.jarvis/models/piper."""
import re
import tempfile
import time
import wave
from pathlib import Path

import config
from voice.audio import play_wav

SW_WORDS = set("""ni na ya wa za kwa la cha vya sana nini hakuna sijapata nimefungua nimekumbuka sauti mwanga
mtandao upo iko imezimwa imewashwa sasa nzuri karibu niko hapa sawa siwezi umekataa sijafanya kitu tafadhali
project imesajiliwa nimesajili mfumo uko betri inachaji joto haipo kosa habari poa salama asante wimbo""".split())
EN_WORDS = set("""the is and you to of a in it that i for are what how can with this be your on not here help
hello welcome sorry can't please""".split())
MAX_SPOKEN = 280  # majibu marefu (git log, n.k.) yanasomwa kwa sehemu tu


def detect_lang(text: str) -> str:
    words = re.findall(r"[a-zA-Z']+", text.lower())
    sw = sum(w in SW_WORDS or w.startswith(("nime", "ime", "ina", "hai", "ku", "wa")) for w in words)
    en = sum(w in EN_WORDS for w in words)
    return "en" if en > sw else "sw"


def speakable(text: str) -> str:
    t = re.sub(r"https?://\S+|~?/[\w./-]+", "", text)        # njia na URL hazisomwi
    t = re.sub(r"[`$#*_>|{}\[\]]", " ", t)
    t = " ".join(t.split())
    if len(t) > MAX_SPOKEN:
        cut = t[:MAX_SPOKEN].rsplit(" ", 1)[0]
        t = cut + (". Maelezo zaidi yako kwenye skrini." if detect_lang(text) == "sw" else ". More on screen.")
    return t


class TTS:
    VOICES = {"sw": "sw_CD-lanfrica-medium", "en": "en_US-lessac-medium"}

    def __init__(self):
        from piper_tts import PiperVoice

        self.voices = {}
        for lang, name in self.VOICES.items():
            path = config.MODELS_DIR / "piper" / f"{name}.onnx"
            if path.exists():
                self.voices[lang] = PiperVoice.load(str(path))
        if not self.voices:
            raise FileNotFoundError(f"Hakuna sauti ya Piper kwenye {config.MODELS_DIR / 'piper'}")

    def synth(self, text: str, lang: str | None = None) -> tuple[Path, str]:
        lang = lang or detect_lang(text)
        voice = self.voices.get(lang) or next(iter(self.voices.values()))
        out = Path(tempfile.gettempdir()) / f"jarvis-tts-{lang}.wav"
        with wave.open(str(out), "wb") as w:
            voice.synthesize_wav(speakable(text), w)
        return out, lang

    def speak(self, text: str) -> int:
        """Inarudisha ms hadi sauti kuanza (muda wa kutengeneza wav)."""
        t0 = time.perf_counter()
        path, _ = self.synth(text)
        ms = int((time.perf_counter() - t0) * 1000)
        play_wav(path)
        return ms
