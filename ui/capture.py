"""Coordinate one capture between the request worker and Qt's UI thread."""

from concurrent.futures import Future

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from core.vision import capture


class ScreenCapture(QObject):
    requested = pyqtSignal(object)

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.requested.connect(self.hide_windows)

    def take(self):
        future = Future()
        self.requested.emit(future)
        try:
            return future.result(timeout=8)
        finally:
            future.cancel()

    def hide_windows(self, future):
        if self.app.closing or future.cancelled():
            future.cancel()
            return
        visible = [w for w in (self.app.chat_panel, self.app.orb) if w.isVisible()]
        for widget in visible:
            widget.hide()

        def grab():
            try:
                if not future.set_running_or_notify_cancel():
                    return
                if self.app.closing:
                    raise RuntimeError("Capture cancelled.")
                future.set_result(capture())
            except Exception as exc:
                future.set_exception(exc)
            finally:
                if not self.app.closing:
                    for widget in visible:
                        widget.show()
                    if self.app.chat_panel in visible:
                        self.app.chat_panel.activateWindow()
                        self.app.chat_panel.input_box.setFocus()

        QTimer.singleShot(230, grab)
