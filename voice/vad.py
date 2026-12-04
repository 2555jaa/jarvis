"""Mwisho wa sauti: Silero VAD (ONNX iliyokuja na openWakeWord).

Inaanza kurekodi mara moja; inasimama baada ya ~700 ms ya kimya baada ya kusema, au sekunde 15.
Hakuna maneno ndani ya sekunde 5 -> None.
"""
import numpy as np
from openwakeword.vad import VAD

CHUNK_MS = 80


class SpeechEnd:
    def __init__(self, rate: int = 16000, silence_ms: int = 700, max_s: float = 15.0,
                 no_speech_s: float = 5.0, threshold: float = 0.5):
        self.rate, self.threshold = rate, threshold
        self.silence_chunks = silence_ms // CHUNK_MS
        self.max_chunks = int(max_s * 1000 / CHUNK_MS)
        self.no_speech_chunks = int(no_speech_s * 1000 / CHUNK_MS)
        self.vad = VAD()

    def prob(self, chunk: np.ndarray) -> float:
        return float(self.vad.predict(chunk, frame_size=640))

    def record(self, mic) -> np.ndarray | None:
        self.vad.reset_states()
        frames, speech, silent, started = [], 0, 0, False
        for i in range(self.max_chunks):
            chunk = mic.read()
            frames.append(chunk)
            if self.prob(chunk) >= self.threshold:
                speech += 1
                silent = 0
                if speech >= 2:
                    started = True
            else:
                speech = 0
                silent += 1
                if started and silent >= self.silence_chunks:
                    break
            if not started and i >= self.no_speech_chunks:
                return None
        if not started:
            return None
        return np.concatenate(frames)

    def trim(self, audio: np.ndarray) -> np.ndarray:
        """Kata kimya mwanzoni/mwishoni (kwa benchmark ya faili)."""
        n = 1280
        probs = [self.prob(audio[i:i + n]) for i in range(0, len(audio) - n + 1, n)]
        idx = [i for i, p in enumerate(probs) if p >= self.threshold]
        if not idx:
            return audio
        return audio[max(0, (idx[0] - 3) * n):(idx[-1] + 4) * n]
