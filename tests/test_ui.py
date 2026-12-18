import os
import unittest
from concurrent.futures import Future
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QObject, Qt, QUrl
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtWidgets import QApplication, QPushButton

from core.config import DEFAULTS
from memory import database
from tools import reminders
from ui.app import claim_desktop
from ui.capture import ScreenCapture
from ui.chat_panel import ChatPanel, MessageText
from ui.workers import JarvisWorker


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        for name in ("segoeui", "seguisb", "segoeuib", "seguisym"):
            QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name + ".ttf")

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = patch.object(database, "DATA_DIR", Path(temp.name))
        path.start()
        self.addCleanup(path.stop)
        database.init_db()
        self.config = deepcopy(DEFAULTS)
        self.config["stt"]["hotkey"] = "off"
        self.panel = ChatPanel(self.config)
        self.panel.show()
        self.app.processEvents()
        self.addCleanup(self.panel.deleteLater)
        self.addCleanup(self.panel.close)

    def test_shift_enter_and_send(self):
        spy = QSignalSpy(self.panel.message_submitted)
        editor = self.panel.input_box
        QTest.keyClicks(editor, "First")
        QTest.keyClick(editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClicks(editor, "Second")
        self.assertEqual(len(spy), 0)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        self.assertEqual(spy[0][0], "First\nSecond")
        self.assertEqual(editor.toPlainText(), "")
        self.assertEqual(self.panel.thread.currentIndex(), 1)
        self.panel.new_button.click()
        self.assertEqual(self.panel.thread.currentIndex(), 0)

    def test_second_launch_reopens_first_panel(self):
        name = "JarvisTest-" + uuid4().hex
        self.panel.hide()
        server = claim_desktop(self.app, self.panel.show, name=name)
        self.addCleanup(server.deleteLater)
        self.addCleanup(server.close)
        if not server.isListening():
            self.skipTest(server.errorString())
        connected = QSignalSpy(server.newConnection)
        self.assertIsNone(claim_desktop(self.app, self.panel.show, name=name))
        self.assertTrue(len(connected) or connected.wait(2000))
        self.assertTrue(self.panel.isVisible())

    def test_search_while_reading_keeps_attachment(self):
        submitted = QSignalSpy(self.panel.message_submitted)
        detached = QSignalSpy(self.panel.document_selected)
        self.panel.document_changed("exam.txt")
        self.panel.input_box.setPlainText("Java release schedule")
        self.panel.quick["globe"].click()
        self.panel.submit_current_text()
        self.assertEqual(submitted[0][0], "Document: Search web for Java release schedule")
        self.assertEqual(len(detached), 0)
        self.assertEqual(self.panel.document, "exam.txt")

    def test_web_prefill_and_escaped_output(self):
        self.panel.quick["globe"].click()
        self.assertEqual(self.panel.input_box.toPlainText(), "Search web for ")
        text = "<b>Text only</b>" + "a" * 300
        self.panel.append_message("Jarvis", text)
        self.app.processEvents()
        message = self.panel.findChild(MessageText)
        self.assertEqual(message.toPlainText(), text)
        self.assertGreater(message.height(), 40)

    def test_web_references_show_destinations_and_open_only_on_click(self):
        url = "https://example.com/path?q=one&b=2"
        text = f"Summary [Web 1]\n\nWeb sources\n[Web 1] Research <b>title</b>\n{url}"
        with patch("ui.chat_panel.QDesktopServices.openUrl") as open_url:
            message = MessageText(text, answer=True)
            self.assertIn("example.com", message.toPlainText())
            self.assertIn("<b>title</b>", message.toPlainText())
            self.assertIn("href=", message.toHtml())
            message.anchorClicked.emit(QUrl("file:///C:/private.txt"))
            open_url.assert_not_called()
            message.anchorClicked.emit(QUrl(url))
            open_url.assert_called_once_with(QUrl(url))

    def test_screen_capture_temporarily_hides_panel_and_orb(self):
        host = QObject()
        host.closing = False
        host.chat_panel = self.panel
        host.orb = QPushButton()
        host.orb.show()
        self.addCleanup(host.orb.close)
        visible = []

        def fake_grab():
            visible.append([self.panel.isVisible(), host.orb.isVisible()])
            return b"sample"

        capture = ScreenCapture(host)
        future = Future()
        with patch("ui.capture.capture", side_effect=fake_grab):
            capture.hide_windows(future)
            for _ in range(100):
                if future.done():
                    break
                QTest.qWait(10)
            self.assertEqual(future.result(timeout=0), b"sample")
        self.assertEqual(visible, [[False, False]])
        self.assertTrue(self.panel.isVisible() and host.orb.isVisible())

    def test_wake_read_error_restores_idle_status(self):
        worker = JarvisWorker(self.config)
        worker.wake_enabled.set()
        states = QSignalSpy(worker.state_changed)
        with (
            patch.object(worker.wake, "triggered", return_value=True),
            patch("ui.workers.command_audio", side_effect=OSError("disconnected")),
        ):
            worker.next_request()
        self.assertEqual([state[0] for state in states], ["handsfree", "idle"])
        self.assertFalse(worker.monitoring)

    def test_tasks_and_reminders(self):
        self.panel.quick["tasks"].click()
        self.panel.tasks.text.setText("Write tests")
        self.panel.tasks.create.click()
        self.assertEqual(reminders.open_todos()[0]["task"], "Write tests")
        self.panel.tasks.items.itemAt(0).widget().findChild(QPushButton).click()
        self.assertFalse(reminders.open_todos())
        self.panel.back.click()
        self.panel.quick["bell"].click()
        self.panel.reminders.text.setText("Walk")
        self.panel.reminders.when.setText("tomorrow 8am")
        self.panel.reminders.create.click()
        self.assertEqual(reminders.active_reminders()[0]["text"], "Walk")

    @patch("ui.pages.save_config")
    def test_settings(self, save):
        self.panel.settings_button.click()
        self.panel.settings.model.setText("")
        self.panel.settings.apply.click()
        save.assert_not_called()
        self.panel.settings.model.setText("my-model")
        self.panel.settings.apply.click()
        self.assertNotIn("actions", self.panel.config)
        self.assertEqual(self.panel.config["llm"]["model"], "my-model")
        self.assertIs(self.panel.pages.currentWidget(), self.panel.chat)
        save.assert_called_once()

    def test_reminder_removal_refreshes_without_leaving_planner(self):
        reminders.set_reminder("Meeting", "in 20 minutes")
        self.panel.quick["bell"].click()
        page = self.panel.reminders
        page.items.itemAt(0).widget().findChild(QPushButton).click()
        self.assertIs(self.panel.pages.currentWidget(), page)
        self.assertFalse(reminders.active_reminders())
        self.assertEqual(page.items.count(), 0)

    def test_answer_formatting_replay_and_literal_input(self):
        source = "## Plan\n\nOpen **YouTube**."
        replay = QSignalSpy(self.panel.read_requested)
        self.panel.append_message("Jarvis", source)
        self.app.processEvents()
        shown = self.panel.findChild(MessageText).toPlainText()
        self.assertIn("Open YouTube.", shown)
        self.assertNotIn("**", shown)
        read = next(
            button
            for button in self.panel.findChildren(QPushButton)
            if button.accessibleName() == "Read this reply aloud"
        )
        read.click()
        self.assertEqual(replay[0][0], source)
        self.panel.append_message("You", source)
        self.assertTrue(
            any(
                msg.toPlainText().startswith(source) for msg in self.panel.findChildren(MessageText)
            )
        )

    def test_compact_panel_shows_latest_result_after_wrapping(self):
        self.panel.setFixedSize(464, 542)
        self.panel.append_message("Jarvis", "A long response. " * 120)
        self.panel.append_message("Jarvis", "Task added.")
        for _ in range(5):
            self.app.processEvents()
        bar = self.panel.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        self.assertEqual(bar.value(), bar.maximum())

    def test_worker_handles_offline_command_then_stops(self):
        worker = JarvisWorker(self.config)
        replies = QSignalSpy(worker.message_generated)
        worker.start()
        try:
            worker.enqueue_text("My tasks")
            self.assertTrue(replies.wait(3000))
            self.assertEqual(replies[0], ["Jarvis", "No open todos."])
            self.assertIsNone(worker.stt)
        finally:
            worker.stop()
            self.assertTrue(worker.wait(3000))

    def test_composer_keeps_attached_questions_out_of_command_mode(self):
        submitted = QSignalSpy(self.panel.message_submitted)
        detached = QSignalSpy(self.panel.document_selected)
        self.panel.document_changed("exam.txt")
        self.panel.input_box.setPlainText("Open Chrome")
        self.panel.submit_current_text()
        self.assertEqual(submitted[0][0], "Document: Open Chrome")
        self.panel.composer.source.click()
        self.assertEqual(detached[0][0], "")
        self.assertFalse(self.panel.composer.source.isVisible())

    def test_screen_button_submits_question_directly(self):
        submitted = QSignalSpy(self.panel.message_submitted)
        self.panel.input_box.setPlainText("Find the warning")
        self.panel.composer.screen.click()
        self.assertEqual(submitted[0][0], "Screen: Find the warning")
        self.panel.composer.screen.click()
        self.assertEqual(submitted[1][0], "Screen: Explain what is on my screen.")

    @patch("ui.pages.startup.enabled", side_effect=PermissionError("disabled"))
    @patch("ui.pages.save_config")
    def test_settings_work_when_startup_is_unavailable(self, save, _enabled):
        self.panel.open_settings()
        self.assertFalse(self.panel.settings.autorun.isEnabled())
        self.panel.settings.wake.setChecked(True)
        self.panel.settings.semantic.setChecked(True)
        self.panel.settings.apply.click()
        config = save.call_args.args[0]
        self.assertTrue(config["stt"]["wake_word"])
        self.assertTrue(config["memory"]["semantic"])

    def test_worker_suspends_wake_during_playback_or_requests(self):
        worker = JarvisWorker(self.config)
        self.assertFalse(worker.monitoring_allowed())
        worker.wake_enabled.set()
        self.assertTrue(worker.monitoring_allowed())
        worker.speaking.set()
        self.assertFalse(worker.monitoring_allowed())
        worker.speaking.clear()
        worker.enqueue_text("time")
        self.assertFalse(worker.monitoring_allowed())

    def test_wake_status_and_instructions(self):
        self.panel.wake_changed(True)
        self.assertIn("Wake mic on", self.panel.status.text())
        self.panel.set_status("handsfree")
        self.assertIn("pause to send", self.panel.composer.hint.text())
        self.panel.set_status("listening")
        self.assertIn("Release", self.panel.composer.hint.text())

    def test_header_distinguishes_an_idle_ui_from_local_model_availability(self):
        self.panel.service_changed(False)
        self.assertIn("AI offline", self.panel.status.text())
        self.panel.set_status("starting")
        self.assertIn("Starting Ollama", self.panel.composer.hint.text())
        self.panel.service_changed(True)
        self.assertIn("Starting AI", self.panel.status.text())
        self.panel.set_status("analyzing")
        self.assertIn("Reading screen", self.panel.status.text())
        self.panel.set_status("idle")
        self.assertIn("Ollama online", self.panel.status.text())

    def test_wake_failure_does_not_break_keyboard_commands(self):
        worker = JarvisWorker(self.config)
        worker.wake_enabled.set()
        spy = QSignalSpy(worker.message_generated)
        with patch.object(worker.wake, "triggered", side_effect=RuntimeError("missing mic")):
            self.assertIsNone(worker.next_request())
        self.assertFalse(worker.wake_enabled.is_set())
        self.assertIn("missing mic", spy[0][1])
        worker.enqueue_text("time")
        self.assertEqual(worker.next_request(), ("text", "time"))

    def test_document_worker_round_trip(self):
        path = database.DATA_DIR / "example.txt"
        path.write_text("The exam is Tuesday.")
        worker = JarvisWorker(self.config)
        spy = QSignalSpy(worker.attachment_changed)
        worker.start()
        try:
            worker.attach(str(path))
            self.assertTrue(spy.wait(3000))
            self.assertEqual(spy[0][0], "example.txt")
            worker.attach("")
            self.assertTrue(spy.wait(3000))
            self.assertEqual(spy[1][0], "")
        finally:
            worker.stop()
            self.assertTrue(worker.wait(3000))
