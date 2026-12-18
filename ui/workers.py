"""All blocking requests are serialized here, away from the Qt event loop."""

import queue
from threading import Event

from PyQt6.QtCore import QThread, pyqtSignal

from core.assistant import Assistant
from core.input_handler import hotkey_down, record_audio
from core.stt import SpeechToText
from tools.pending_actions import Approval


class JarvisWorker(QThread):
    state_changed = pyqtSignal(str)
    message_generated = pyqtSignal(str, str)
    review_requested = pyqtSignal(str, str)
    finished_request = pyqtSignal()

    def __init__(self, config):
        super().__init__()
        self.assistant = Assistant(config)
        self.inbox = queue.Queue()
        self.mic = Event()
        self.stt = None

    def enqueue_text(self, text):
        self.inbox.put(("text", text))

    def configure(self, config):
        self.inbox.put(("settings", config))

    def held(self):
        shortcut = self.assistant.config["stt"]["hotkey"].lower()
        return not self.isInterruptionRequested() and (self.mic.is_set() or hotkey_down(shortcut))

    def run(self):
        while not self.isInterruptionRequested():
            try:
                kind, value = self.inbox.get(timeout=0.05)
            except queue.Empty:
                if not self.held():
                    continue
                kind, value = "audio", None
            if kind == "settings":
                self.assistant.configure(value)
                continue
            try:
                if kind == "audio":
                    value = self.listen()
                    if not value or self.isInterruptionRequested():
                        continue
                    self.message_generated.emit("You", value)
                self.state_changed.emit("thinking")
                reply = self.assistant.reply(value, typed=kind == "text")
                if isinstance(reply, Approval):
                    self.review_requested.emit(reply.description, reply.action_id)
                else:
                    self.message_generated.emit("Jarvis", str(reply))
            except Exception as exc:
                self.message_generated.emit(
                    "System", str(exc) or "The request could not be completed."
                )
            finally:
                if kind == "audio":
                    while self.held():
                        self.msleep(40)
                self.state_changed.emit("idle")
                self.finished_request.emit()

    def listen(self):
        self.state_changed.emit("listening")
        try:
            audio = record_audio(self.held)
        except Exception as exc:
            raise RuntimeError(
                f"Microphone unavailable. Check your input device and voice installation.\n{exc}"
            ) from exc
        if audio is None or self.isInterruptionRequested():
            return None
        if self.stt is None:
            self.state_changed.emit("loading")
            self.stt = SpeechToText(self.assistant.config["stt"]["model"])
        self.state_changed.emit("transcribing")
        text = self.stt.transcribe(audio)
        if not text:
            self.message_generated.emit(
                "System", "I didn't hear a phrase. Try holding the mic a little longer."
            )
        return text

    def stop(self):
        self.requestInterruption()
        self.mic.clear()
