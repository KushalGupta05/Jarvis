"""Route blocking work and microphone activity outside the Qt event loop."""

import queue
from threading import Event

from PyQt6.QtCore import QThread, pyqtSignal

from core.assistant import Assistant
from core.input_handler import hotkey_down, record_audio
from core.stt import SpeechToText
from core.wake import WakeListener, command_audio
from tools.pending_actions import Approval


class JarvisWorker(QThread):
    state_changed = pyqtSignal(str)
    message_generated = pyqtSignal(str, str)
    review_requested = pyqtSignal(str, str)
    finished_request = pyqtSignal()
    attachment_changed = pyqtSignal(str)
    wake_changed = pyqtSignal(bool)

    def __init__(self, config):
        super().__init__()
        self.assistant = Assistant(config, status=self.state_changed.emit)
        self.inbox = queue.Queue()
        self.mic = Event()
        self.speaking = Event()
        self.wake_enabled = Event()
        self.wake = WakeListener()
        self.monitoring = False
        self.stt = None
        if config["stt"]["wake_word"]:
            self.wake_enabled.set()

    def enqueue_text(self, text):
        self.inbox.put(("text", text))

    def configure(self, config):
        if config["stt"]["wake_word"]:
            self.wake_enabled.set()
        else:
            self.wake_enabled.clear()
        self.inbox.put(("settings", config))

    def attach(self, path):
        self.inbox.put(("document", path))

    def held(self):
        shortcut = self.assistant.config["stt"]["hotkey"].lower()
        return not self.isInterruptionRequested() and (self.mic.is_set() or hotkey_down(shortcut))

    def monitoring_allowed(self):
        return (
            self.wake_enabled.is_set()
            and not self.speaking.is_set()
            and not self.isInterruptionRequested()
            and self.inbox.empty()
        )

    def pause_wake(self):
        self.wake.close()
        if self.monitoring:
            self.wake_changed.emit(False)
            self.monitoring = False

    def next_request(self):
        if not self.monitoring_allowed():
            self.pause_wake()
        try:
            return self.inbox.get(timeout=0 if self.monitoring_allowed() else 0.05)
        except queue.Empty:
            if self.held():
                return "audio", None
            if self.monitoring_allowed():
                try:
                    triggered = self.wake.triggered()
                    if not self.monitoring:
                        self.monitoring = True
                        self.wake_changed.emit(True)
                    if triggered and self.monitoring_allowed():
                        self.state_changed.emit("handsfree")
                        return "wake", command_audio(self.wake.read, self.monitoring_allowed)
                except Exception as exc:
                    self.wake_enabled.clear()
                    self.pause_wake()
                    self.state_changed.emit("idle")
                    self.message_generated.emit(
                        "System", f"Wake word paused. Check the microphone and voice setup.\n{exc}"
                    )
        return None

    def run(self):
        try:
            while not self.isInterruptionRequested():
                request = self.next_request()
                if request is None:
                    continue
                self.pause_wake()
                kind, value = request
                if kind == "settings":
                    self.assistant.configure(value)
                    continue
                try:
                    if kind == "document":
                        self.state_changed.emit("reading")
                        self.attachment_changed.emit(self.assistant.attach(value))
                        continue
                    if kind in ("audio", "wake"):
                        value = self.listen(value, kind == "audio")
                        if not value or self.isInterruptionRequested():
                            continue
                        self.message_generated.emit("You", value)
                        if self.assistant.document:
                            value = "Document: " + value
                    self.state_changed.emit("thinking")
                    reply = self.assistant.reply(value, typed=kind == "text")
                    if isinstance(reply, Approval):
                        self.review_requested.emit(reply.description, reply.action_id)
                    else:
                        self.message_generated.emit("Jarvis", str(reply))
                except Exception as exc:
                    if kind == "document":
                        self.attachment_changed.emit("")
                    self.message_generated.emit(
                        "System", str(exc) or "The request could not be completed."
                    )
                finally:
                    if kind == "audio":
                        while self.held():
                            self.msleep(40)
                    self.state_changed.emit("idle")
                    self.finished_request.emit()
        finally:
            self.pause_wake()

    def listen(self, audio, manual):
        if manual:
            self.state_changed.emit("listening")
            try:
                audio = record_audio(self.held)
            except Exception as exc:
                raise RuntimeError(
                    f"Microphone unavailable. Check the input device.\n{exc}"
                ) from exc
        if audio is None or self.isInterruptionRequested():
            return None
        if self.stt is None:
            self.state_changed.emit("loading")
            self.stt = SpeechToText(self.assistant.config["stt"]["model"])
        self.state_changed.emit("transcribing")
        text = self.stt.transcribe(audio)
        if not text:
            self.message_generated.emit("System", "I didn't hear a phrase. Please try again.")
        return text

    def stop(self):
        self.requestInterruption()
        self.mic.clear()
        self.wake_enabled.clear()
