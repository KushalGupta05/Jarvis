import hashlib
import json
import sys
from pathlib import Path

from PyQt6.QtCore import QPoint, QTimer, QUrl
from PyQt6.QtNetwork import (
    QLocalServer,
    QLocalSocket,
    QNetworkAccessManager,
    QNetworkProxy,
    QNetworkRequest,
)
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from core.config import ROOT, load_config
from core.ollama_service import ENDPOINT
from core.tts import TextToSpeech
from memory import database, file_index
from tools import reminders
from ui.art import app_icon
from ui.capture import ScreenCapture
from ui.chat_panel import ChatPanel
from ui.orb import OrbWidget, fit_on_screen
from ui.workers import JarvisWorker


def claim_desktop(parent, on_launch, *, name=None):
    """On a second launch, bring the existing panel forward. Never pass commands."""
    if name is None:
        scope = f"{Path.home()}|{ROOT}".casefold().encode("utf-8")
        name = "Jarvis-" + hashlib.sha256(scope).hexdigest()[:24]
    other = QLocalSocket()
    other.connectToServer(name)
    if other.waitForConnected(250):
        other.disconnectFromServer()
        return None
    server = QLocalServer(parent)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def activate():
        while server.hasPendingConnections():
            server.nextPendingConnection().deleteLater()
        on_launch()

    server.newConnection.connect(activate)
    # Restricted accounts may disallow named pipes. Keep manual launch usable.
    server.listen(name)
    return server


class JarvisApp(QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.setApplicationName("Jarvis")
        self.setStyle("Fusion")
        self.setQuitOnLastWindowClosed(False)
        self.setWindowIcon(app_icon())
        self.closing = False
        self.worker_state = "idle"
        self.speaking = False
        self.reminder_error = False
        try:
            self.launcher = claim_desktop(self, self.show_chat)
            if self.launcher is None:
                sys.exit(0)
            self.config = load_config()
            database.init_db()
        except Exception as exc:
            QMessageBox.critical(None, "Jarvis could not start", str(exc))
            sys.exit(1)

        self.voice = TextToSpeech(self)
        self.orb = OrbWidget()
        self.chat_panel = ChatPanel(self.config, self.voice.voices())
        if not self.launcher.isListening():
            self.chat_panel.append_message(
                "System",
                "Windows blocked duplicate launch detection. Open Jarvis from the tray to avoid a second copy.",
            )
        self.worker = JarvisWorker(self.config)
        self.capture = ScreenCapture(self)
        self.worker.assistant.capture = self.capture.take
        self.worker.wake_changed.connect(self.chat_panel.wake_changed)
        self.chat_panel.document_selected.connect(self.worker.attach)
        self.worker.attachment_changed.connect(self.chat_panel.document_changed)
        self.observer = None
        try:
            self.observer = file_index.start_watchdog(self.config["memory"]["watch"])
        except Exception as exc:
            self.chat_panel.append_message("System", f"Folder tracking unavailable. {exc}")

        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("Jarvis")
        self.menu = QMenu()
        self.menu.addAction("Show or hide Jarvis", self.toggle_chat)
        self.menu.addAction("Settings", self.show_settings)
        self.menu.addSeparator()
        self.menu.addAction("Quit Jarvis", self.quit_app)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.tray_clicked)
        self.tray.messageClicked.connect(self.show_chat)
        if self.tray.isSystemTrayAvailable():
            self.tray.show()

        self.orb.clicked.connect(self.toggle_chat)
        self.orb.moved.connect(self.position_chat)
        self.chat_panel.quit_requested.connect(self.quit_app)
        self.chat_panel.message_submitted.connect(self.worker.enqueue_text)
        self.chat_panel.config_changed.connect(self.configure)
        self.chat_panel.composer.mic_changed.connect(self.mic_changed)
        self.chat_panel.stop_speech.connect(self.voice.stop)
        self.chat_panel.read_requested.connect(self.read_reply)
        self.voice.speaking.connect(self.speech_changed)
        self.voice.notice.connect(lambda msg: self.chat_panel.append_message("System", msg))
        self.worker.state_changed.connect(self.state_changed)
        self.worker.message_generated.connect(self.display)
        self.worker.review_requested.connect(self.chat_panel.review)
        self.worker.finished_request.connect(self.refresh_planner)
        self.health = QNetworkAccessManager(self)
        self.health.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.health.finished.connect(self.health_result)
        self.checking_service = False
        self.health_timer = QTimer(self, interval=20000)
        self.health_timer.timeout.connect(self.check_service)
        self.health_timer.start()
        self.worker.finished_request.connect(self.check_service)
        self.check_service()
        self.worker.finished.connect(self.finish_shutdown)
        self.voice.neural.finished.connect(self.finish_shutdown)
        self.reminder_timer = QTimer(self, interval=5000)
        self.reminder_timer.timeout.connect(self.check_reminders)
        self.reminder_timer.start()
        self.screenRemoved.connect(self.position_orb)
        self.position_orb()
        self.orb.show()
        if "--startup" not in argv or not self.tray.isVisible():
            self.show_chat()
        self.worker.start()
        QTimer.singleShot(250, self.check_reminders)

    def check_service(self):
        if self.closing or self.checking_service:
            return
        request = QNetworkRequest(QUrl(ENDPOINT + "/api/version"))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        request.setTransferTimeout(3000)
        self.checking_service = True
        self.health.get(request)

    def health_result(self, reply):
        self.checking_service = False
        online = False
        try:
            if reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) == 200:
                info = json.loads(bytes(reply.read(4096)))
                online = isinstance(info, dict) and bool(info.get("version"))
        except ValueError:
            pass
        reply.deleteLater()
        if not self.closing:
            self.chat_panel.service_changed(online)

    def configure(self, config):
        self.config = config
        self.worker.configure(config)
        if not config["tts"]["enabled"]:
            self.voice.stop()

    def refresh_planner(self):
        panel = self.chat_panel
        current = panel.pages.currentWidget()
        if current in (panel.tasks, panel.reminders):
            current.refresh()

    def check_reminders(self):
        if self.closing:
            return
        try:
            due = reminders.pop_due_reminders()
            self.reminder_error = False
        except Exception as exc:
            if not self.reminder_error:
                self.chat_panel.append_message("System", f"Could not check reminders. {exc}")
            self.reminder_error = True
            return
        for item in due:
            self.display("Jarvis", f"Reminder: {item['text']}")
            if self.tray.isVisible() and self.tray.supportsMessages():
                self.tray.showMessage("Jarvis reminder", item["text"])
            else:
                self.show_chat()
        if due:
            self.refresh_planner()

    def display(self, sender, text):
        if self.closing:
            return
        self.chat_panel.append_message(sender, text)
        if sender == "Jarvis" and self.config["tts"]["enabled"]:
            self.read_reply(text)

    def read_reply(self, text):
        if not self.closing:
            self.voice.speak(text, self.config["tts"]["voice"])

    def mic_changed(self, pressed):
        if pressed and self.worker_state == "idle":
            self.voice.stop()
            self.worker.mic.set()
        elif not pressed:
            self.worker.mic.clear()

    def speech_changed(self, active):
        self.speaking = active
        if active:
            self.worker.speaking.set()
        else:
            self.worker.speaking.clear()
        self.update_status()

    def state_changed(self, state):
        self.worker_state = state
        if state in ("listening", "handsfree"):
            self.voice.stop()
            if not self.chat_panel.isVisible():
                self.show_chat()
        self.update_status()

    def update_status(self):
        status = "speaking" if self.worker_state == "idle" and self.speaking else self.worker_state
        self.orb.set_state(status)
        self.chat_panel.set_status(status)

    def position_orb(self):
        screen = self.primaryScreen().availableGeometry()
        self.orb.move(
            screen.right() - self.orb.width() - 12, screen.bottom() - self.orb.height() - 12
        )
        self.position_chat()

    def position_chat(self):
        panel = self.chat_panel
        screen = self.screenAt(self.orb.geometry().center()) or self.primaryScreen()
        bounds = screen.availableGeometry()
        panel.setFixedSize(min(464, bounds.width()), min(652, bounds.height() - 12))
        x = self.orb.x() - panel.width() - 6
        if x < bounds.left():
            x = self.orb.geometry().right() + 6
        origin = QPoint(x, self.orb.y() + self.orb.height() - panel.height())
        panel.move(fit_on_screen(panel, origin, screen))

    def tray_clicked(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_chat()

    def toggle_chat(self):
        if self.chat_panel.isVisible():
            self.chat_panel.hide()
        else:
            self.show_chat()

    def show_chat(self):
        if self.closing:
            return
        self.position_chat()
        self.chat_panel.show()
        self.chat_panel.raise_()
        self.chat_panel.activateWindow()
        self.chat_panel.go_back()

    def show_settings(self):
        self.show_chat()
        self.chat_panel.open_settings()

    def quit_app(self):
        if self.closing:
            return
        self.closing = True
        self.launcher.close()
        self.reminder_timer.stop()
        self.health_timer.stop()
        self.voice.stop()
        self.voice.neural.shutdown()
        self.tray.hide()
        self.orb.hide()
        self.chat_panel.hide()
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=2)
        # Keep the event loop alive until an in-flight model request returns.
        self.worker.stop()

    def finish_shutdown(self):
        if self.closing and not self.worker.isRunning() and not self.voice.neural.isRunning():
            self.quit()
