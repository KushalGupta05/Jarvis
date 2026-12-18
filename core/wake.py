"""Offline activation and end-of-speech detection. Audio never leaves process memory."""

from core.config import ROOT

FOLDER = ROOT / "data" / "speech"
SAMPLES = 1280  # 80 ms at 16 kHz


def detector():
    from openwakeword.model import Model

    paths = [
        FOLDER / name
        for name in ("hey_jarvis_v0.1.onnx", "melspectrogram.onnx", "embedding_model.onnx")
    ]
    if not all(path.is_file() for path in paths):
        raise FileNotFoundError("Run setup_models.py to install Hey Jarvis.")
    return Model(
        wakeword_models=[str(paths[0])],
        inference_framework="onnx",
        melspec_model_path=str(paths[1]),
        embedding_model_path=str(paths[2]),
    )


def command_audio(read, keep_listening):
    """Stop after 0.88 s of quiet, 5 s with no speech, or 20 s total."""
    import numpy as np

    chunks = []
    heard = False
    quiet = 0
    while keep_listening() and len(chunks) < 250:
        block = read().astype(np.float32) / 32768
        chunks.append(block)
        if float(np.sqrt(np.mean(block**2))) > 0.009:
            heard = True
            quiet = 0
        else:
            quiet += 1
        if not heard and quiet >= 62:
            return None
        if heard and quiet >= 11:
            break
    return np.concatenate(chunks) if heard and keep_listening() else None


class WakeListener:
    def __init__(self):
        self.model = None
        self.stream = None

    def read(self):
        data, _ = self.stream.read(SAMPLES)
        return data[:, 0].copy()

    def triggered(self):
        if self.model is None:
            self.model = detector()
        if self.stream is None:
            import sounddevice as sd

            self.model.reset()
            self.stream = sd.InputStream(
                samplerate=16000, channels=1, blocksize=SAMPLES, dtype="int16"
            )
            self.stream.start()
        return max(self.model.predict(self.read()).values(), default=0) >= 0.55

    def close(self):
        if self.stream is not None:
            stream, self.stream = self.stream, None
            stream.close(ignore_errors=True)
