from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget

from ui.art import MINT, draw_badge, glow

COLORS = {
    "listening": "#65dfff",
    "handsfree": "#65dfff",
    "thinking": "#b39aff",
    "speaking": MINT,
    "loading": "#ffc080",
    "transcribing": "#93aeff",
    "error": "#ff8b99",
}


def fit_on_screen(widget, origin, screen):
    bounds = screen.availableGeometry()
    return type(origin)(
        max(bounds.x(), min(origin.x(), bounds.right() + 1 - widget.width())),
        max(bounds.y(), min(origin.y(), bounds.bottom() + 1 - widget.height())),
    )


class OrbWidget(QWidget):
    clicked = pyqtSignal()
    moved = pyqtSignal()

    def __init__(self):
        super().__init__(
            flags=Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(66, 66)
        self.setToolTip("Open Jarvis  •  Drag to reposition")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.state = "idle"
        self.angle = 0
        self.start = None
        self.timer = QTimer(self, interval=38)
        self.timer.timeout.connect(self.advance)

    def advance(self):
        self.angle = (self.angle + 7) % 360
        self.update()

    def set_state(self, state):
        self.state = state
        if state == "idle":
            self.timer.stop()
        else:
            self.timer.start()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = COLORS.get(self.state, MINT)
        glow(p, 33, 33, 33, "#99" + color[1:])
        if self.timer.isActive() or self.underMouse():
            p.setPen(QPen(QColor(color), 2, cap=Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(5, 5, 56, 56), -self.angle * 16, 105 * 16)
        p.translate(9, 9)
        draw_badge(p, 48, color)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.start = event.globalPosition().toPoint()
            self.offset = self.start - self.pos()
            self.dragging = False

    def mouseMoveEvent(self, event):
        if self.start is None:
            return
        point = event.globalPosition().toPoint()
        if (point - self.start).manhattanLength() >= QApplication.startDragDistance():
            self.dragging = True
        if self.dragging:
            screen = QApplication.screenAt(point) or self.screen()
            self.move(fit_on_screen(self, point - self.offset, screen))
            self.moved.emit()

    def mouseReleaseEvent(self, event):
        if self.start is not None and not self.dragging:
            self.clicked.emit()
        self.start = None
