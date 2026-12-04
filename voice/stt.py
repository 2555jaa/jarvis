"""STT: faster-whisper kwenye CPU, int8. Models: ~/.jarvis/models/whisper (si git)."""
import os

import numpy as np
from faster_whisper import WhisperModel

import config


class STT:
    def __init__(self, model: str = "small", language: str | None = None, threads: int | None = None):
        self.language = language or (config.STT_LANGUAGE or None)
        self.model = WhisperModel(
            model, device="cpu", compute_type="int8", cpu_threads=threads or min(4, os.cpu_count() or 4),
            download_root=str(config.MODELS_DIR / "whisper"),
        )

    def pick_language(self, audio_f32: np.ndarray, allowed: tuple[str, ...] = ("sw", "en")) -> str:
        """Whisper auto ilichagua Kiarabu kwa Kiswahili; hapa tunachagua kati ya sw/en tu."""
        _, _, probs = self.model.detect_language(audio_f32)
        p = dict(probs)
        return max(allowed, key=lambda lang: p.get(lang, 0.0))

    def transcribe(self, audio: np.ndarray, language: str | None = "default", prompt: str | None = None) -> tuple[str, str]:
        """audio: int16 16 kHz. language: None=auto ya Whisper, "swen"=chagua sw/en, au "sw"/"en".
        Inarudisha (maandishi, lugha)."""
        lang = self.language if language == "default" else language
        x = audio.astype(np.float32) / 32768.0
        if lang == "swen":
            lang = self.pick_language(x)
        segments, info = self.model.transcribe(
            x, language=lang, beam_size=1, vad_filter=False, without_timestamps=True,
            max_new_tokens=48,  # amri ni fupi; inazuia mzunguko wa kujirudia (bench: hadi 10 s)
            condition_on_previous_text=False, initial_prompt=(prompt if prompt is not None else config.STT_PROMPT) or None,
        )
        return " ".join(s.text.strip() for s in segments).strip(), info.language
