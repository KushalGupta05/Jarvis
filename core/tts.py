"""Interruptible on-device Piper speech, with Windows voices as a fallback."""

import queue
import re
from threading import Event

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtTextToSpeech import QTextToSpeech

from core.config import ROOT
from core.replies import spoken_reply

VOICES = {"en": "en_US-ryan-medium", "hi": "hi_IN-rohan-medium"}


def load_voice(language):
    from piper_tts import PiperVoice

    path = ROOT / "data" / "speech" / (VOICES[language] + ".onnx")
    if not path.is_file():
        raise FileNotFoundError("Run setup_models.py to install Piper.")
    return PiperVoice.load(path)


class SpeechThread(QThread):
    changed = pyqtSignal(int, bool)
    failed = pyqtSignal(int, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.queue = queue.Queue()
        self.cancelled = Event()

    def say(self, serial, text, choice):
        self.cancelled.set()
        self.cancelled = Event()
        self.queue.put((serial, text, choice, self.cancelled))
        if not self.isRunning():
            self.start()

    def run(self):
        voices = {}
        while item := self.queue.get():
            serial, text, choice, cancelled = item
            if cancelled.is_set():
                continue
            self.changed.emit(serial, True)
            try:
                import sounddevice as sd

                language = choice.split(":")[-1]
                if language == "auto":
                    language = "hi" if re.search(r"[\u0900-\u097f]", text) else "en"
                if language not in voices:
                    voices[language] = load_voice(language)
                voice = voices[language]
                if cancelled.is_set():
                    continue
                # Keep one audio stream for the whole reply. Reopening the device on
                # every sentence introduced gaps and clipped the start of words.
                with sd.OutputStream(
                    samplerate=voice.config.sample_rate, channels=1, dtype="float32"
                ) as stream:
                    for chunk in voice.synthesize(text):
                        if cancelled.is_set():
                            stream.abort()
                            break
                        for start in range(0, len(chunk.audio_float_array), 1024):
                            if cancelled.is_set():
                                stream.abort()
                                break
                            stream.write(chunk.audio_float_array[start : start + 1024])
                        if cancelled.is_set():
                            break
            except Exception as exc:
                if not cancelled.is_set():
                    self.failed.emit(serial, str(exc))
            finally:
                self.changed.emit(serial, False)

    def shutdown(self):
        self.cancelled.set()
        self.queue.put(None)


class TextToSpeech(QObject):
    speaking = pyqtSignal(bool)
    notice = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.engine = (
            QTextToSpeech("sapi", self) if "sapi" in QTextToSpeech.availableEngines() else None
        )
        self.default = self.engine.voice() if self.engine else None
        self.serial = 0
        self.last_text = ""
        self.neural = SpeechThread(self)
        self.neural.changed.connect(self.changed)
        self.neural.failed.connect(self.fallback)
        if self.engine:
            self.engine.stateChanged.connect(
                lambda s: self.speaking.emit(s == QTextToSpeech.State.Speaking)
            )

    def changed(self, serial, active):
        if self.serial == serial:
            self.speaking.emit(active)

    def fallback(self, serial, message):
        if serial == self.serial:
            self.notice.emit("Piper unavailable. Trying Windows speech.\n" + message)
            self.speak(self.last_text, "")

    def voices(self):
        return {v.name(): v for v in self.engine.availableVoices()} if self.engine else {}

    def speak(self, text, voice):
        self.stop()
        self.last_text = spoken_reply(text)
        if not self.last_text:
            return
        if voice in {"piper:auto", "piper:en", "piper:hi"}:
            self.speaking.emit(True)
            self.neural.say(self.serial, self.last_text, voice)
        elif self.engine:
            self.engine.setVoice(self.voices().get(voice, self.default))
            self.engine.say(self.last_text)

    def stop(self):
        self.serial += 1
        self.neural.cancelled.set()
        if self.engine:
            self.engine.stop()
        self.speaking.emit(False)
