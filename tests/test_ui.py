import os
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtWidgets import QApplication, QPushButton

from core.config import DEFAULTS
from memory import database
from tools import reminders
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

    def test_web_prefill_and_escaped_output(self):
        self.panel.quick["globe"].click()
        self.assertEqual(self.panel.input_box.toPlainText(), "Search web for ")
        text = "<b>Text only</b>" + "a" * 300
        self.panel.append_message("Jarvis", text)
        self.app.processEvents()
        message = self.panel.findChild(MessageText)
        self.assertEqual(message.toPlainText(), text)
        self.assertGreater(message.height(), 40)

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
        self.assertEqual(self.panel.config["llm"]["model"], "my-model")
        self.assertIs(self.panel.pages.currentWidget(), self.panel.chat)
        save.assert_called_once()

    def test_review_controls_only_emit_once(self):
        spy = QSignalSpy(self.panel.message_submitted)
        self.panel.review("Test action", "ABC234")
        approve = self.panel.reviews["ABC234"].findChildren(QPushButton)[1]
        approve.click()
        approve.click()
        self.assertEqual(len(spy), 1)
        self.assertEqual(spy[0][0], "Confirm action ABC234")

    def test_compact_panel_shows_latest_review_after_wrapping(self):
        self.panel.setFixedSize(464, 542)
        self.panel.append_message("Jarvis", "A long response. " * 120)
        self.panel.review("Review this action", "ABC234")
        for _ in range(5):
            self.app.processEvents()
        bar = self.panel.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        self.assertEqual(bar.value(), bar.maximum())
        row = self.panel.reviews["ABC234"]
        self.panel.submit("cancel action abc234")
        self.assertFalse(row.isEnabled())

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
