"""Opt-in Windows check using an isolated Qt session and only a generated window as input."""

import os
import secrets
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import ImageGrab
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtWidgets import QLabel, QPushButton

from core.config import DEFAULTS
from memory import database
from ui import app


def main():
    if os.name != "nt":
        raise SystemExit("Run this window-only test on Windows.")
    config = deepcopy(DEFAULTS)
    config["stt"]["hotkey"] = "off"
    with (
        TemporaryDirectory() as temporary,
        patch.object(database, "DATA_DIR", Path(temporary)),
        patch.object(app, "ROOT", Path(temporary)),
        patch.object(app, "load_config", return_value=config),
    ):
        test = app.JarvisApp(["check_vision"])
        test.tray.hide()
        panel = test.chat_panel
        worker = test.worker
        number = str(1000 + secrets.randbelow(9000))
        fixture = QLabel(f"Build {number} failed\nMissing project file")
        fixture.setWindowTitle("Jarvis test window")
        fixture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fixture.setStyleSheet("background: #162231; color: white; font: bold 32px 'Segoe UI'")
        fixture.resize(560, 220)
        fixture.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        fixture.show()
        QTest.qWait(350)
        handle = int(fixture.winId())
        grab = ImageGrab.grab
        states = QSignalSpy(worker.state_changed)
        requests = QSignalSpy(worker.review_requested)
        messages = QSignalSpy(worker.message_generated)
        finished = QSignalSpy(worker.finished_request)

        def only_test_window():
            if not handle or not fixture.isVisible() or panel.isVisible() or test.orb.isVisible():
                raise RuntimeError("Test window was not isolated.")
            # Never fall back to a full desktop capture, even on older Pillow versions.
            try:
                return grab(window=handle)
            finally:
                fixture.hide()

        try:
            with patch.object(ImageGrab, "grab", side_effect=only_test_window) as capture:
                QTest.keyClicks(panel.input_box, "analyze whats going on in my screen")
                QTest.keyClick(panel.input_box, Qt.Key.Key_Return)
                if not finished:
                    finished.wait(5000)
                if len(requests) != 1 or messages or capture.called:
                    raise RuntimeError("Expected a review before any screen access.")
                row = panel.reviews[requests[0][1]]
                confirm = next(b for b in row.findChildren(QPushButton) if b.text() == "Confirm")
                QTest.mouseClick(confirm, Qt.MouseButton.LeftButton)
                if len(finished) < 2:
                    finished.wait(200000)
                QTest.qWait(150)
                print("Worker states", [item[0] for item in states])
                print("Expected build", number, "captures", capture.call_count)
                print("Model reply", ascii(list(messages)))
                if (
                    capture.call_count != 1
                    or len(messages) != 1
                    or messages[0][0] != "Jarvis"
                    or number not in messages[0][1]
                    or "fail" not in messages[0][1].lower()
                    or not panel.isVisible()
                    or not test.orb.isVisible()
                ):
                    raise RuntimeError("Could not verify the window, answer and restored panel.")
                print("Passed. Jarvis read the generated build number from the test window.")
        finally:
            fixture.close()
            test.quit_app()
            while worker.isRunning():
                QTest.qWait(50)
            test.processEvents()


if __name__ == "__main__":
    main()
