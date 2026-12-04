"""Wake word: openWakeWord 'hey_jarvis' (ONNX, CPU, inakuja na package)."""
import numpy as np
import openwakeword
from openwakeword.model import Model


class WakeWord:
    def __init__(self, threshold: float = 0.5, name: str = "hey_jarvis"):
        self.threshold = threshold
        self.model = Model(wakeword_model_paths=[openwakeword.models[name]["model_path"]])

    def score(self, chunk: np.ndarray) -> float:
        """chunk: int16, 1280 samples (80 ms) kwa 16 kHz."""
        return float(max(self.model.predict(chunk).values()))

    def reset(self) -> None:
        self.model.reset()
