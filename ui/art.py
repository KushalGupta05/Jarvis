"""Resolution-independent artwork and small line icons for the panel and tray."""

from functools import lru_cache
from math import cos, pi, sin

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QWidget

MINT = "#6af1d3"
TEXT = "#eaf2fb"
MUTED = "#a2aec0"
PATHS = {
    "monitor": "M4 3H20Q22 3 22 5V15Q22 17 20 17H4Q2 17 2 15V5Q2 3 4 3Z M12 17V21M7 21H17",
    "paperclip": "M21 10L11 20A6 6 0 0 1 2.5 11.5L12 2A4 4 0 0 1 17.7 7.7L8 17.4A2 2 0 0 1 5.2 14.6L14 5.8",
    "down": "M6 9L12 15L18 9",
    "close": "M6 6L18 18M18 6L6 18",
    "new": "M14 4H5Q3 4 3 6V19Q3 21 5 21H18Q20 21 20 19V11 M17 3Q18 2 19 3L21 5Q22 6 21 7L12 16L8 17L9 12Z M16 5L19 8",
    "settings": "M10 2H14L14.8 4.5L17 5.5L19.5 4.7L21.5 8.2L19.8 10.2V13.8L21.5 15.8L19.5 19.3L17 18.5L14.8 19.5L14 22H10L9.2 19.5L7 18.5L4.5 19.3L2.5 15.8L4.2 13.8V10.2L2.5 8.2L4.5 4.7L7 5.5L9.2 4.5Z M15.5 12A3.5 3.5 0 1 1 8.5 12A3.5 3.5 0 1 1 15.5 12",
    "sound": "M3 9H7L12 5V19L7 15H3Z M16 8Q20 12 16 16 M19 5Q26 12 19 19",
    "mute": "M3 9H7L12 5V19L7 15H3Z M16 10L21 15M21 10L16 15",
    "mic": "M9 6A3 3 0 0 1 15 6V12A3 3 0 0 1 9 12Z M5 11V12A7 7 0 0 0 19 12V11M12 19V22",
    "up": "M12 20V4M5 11L12 4L19 11",
    "arrow": "M6 18L18 6M7 6H18V17",
    "back": "M20 12H4M11 5L4 12L11 19",
    "activity": "M2 12H7L10 4L14 20L17 12H22",
    "tasks": "M21 12V19Q21 21 19 21H5Q3 21 3 19V5Q3 3 5 3H16 M8 11L12 15L21 5",
    "bell": "M5 10Q5 3 12 3Q19 3 19 10V13L21 17H3L5 13Z M10 20Q12 23 14 20M12 3V2",
    "globe": "M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12 M2 12H22 M12 2C6 7 6 17 12 22C18 17 18 7 12 2",
    "copy": "M10 8H19Q21 8 21 10V19Q21 21 19 21H10Q8 21 8 19V10Q8 8 10 8 M15 5V4Q15 2 13 2H5Q3 2 3 4V13Q3 15 5 15H5",
    "check": "M4 12L10 18L21 6",
    "plus": "M4 12H20M12 4V20",
    "circle": "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12",
    "wave": "M3 11V14M7.5 7V17M12 3V21M16.5 6V18M21 10V14",
}


@lru_cache(maxsize=80)
def icon(name, color=MUTED):
    width = {"wave": 2.9, "up": 2.3}.get(name, 1.8)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
    <path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="{width}"
    stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pixmap)


def gradient(start, end, *colors):
    brush = QLinearGradient(QPointF(*start), QPointF(*end))
    for index, color in enumerate(colors):
        brush.setColorAt(index / (len(colors) - 1), QColor(color))
    return brush


def glow(p, x, y, radius, color):
    light = QRadialGradient(x, y, radius)
    light.setColorAt(0, QColor(color))
    light.setColorAt(1, QColor("transparent"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(light)
    p.drawEllipse(QPointF(x, y), radius, radius)


def draw_badge(p, size, color=MINT):
    p.save()
    p.scale(size / 48, size / 48)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 1.3))
    p.setBrush(gradient((2, 0), (48, 48), "#183638", "#101729", "#222945"))
    p.drawEllipse(QRectF(1, 1, 46, 46))
    p.setPen(
        QPen(
            QBrush(gradient((12, 16), (35, 30), color, "#92bbff")),
            3,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
    )
    for i, height in enumerate((5, 14, 23, 12, 6)):
        x = 12 + i * 6
        p.drawLine(QPointF(x, 24 - height / 2), QPointF(x, 24 + height / 2))
    p.restore()


def app_icon():
    picture = QPixmap(128, 128)
    picture.fill(Qt.GlobalColor.transparent)
    p = QPainter(picture)
    draw_badge(p, 128)
    p.end()
    return QIcon(picture)


def draw_sphere(p):
    """A tilted mesh of projected waves, with a bright edge and a soft core."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    glow(p, -33, -16, 93, "#5530e8ca")
    glow(p, 40, 14, 92, "#663976fb")
    glow(p, 0, 0, 95, "#494577cb")
    p.setBrush(Qt.BrushStyle.NoBrush)
    for index in range(-46, 47):
        x = index * 4.7
        amplitude = (4 + 16 * (0.5 + 0.5 * sin(index * 0.53))) * (1 - abs(index) / 47)
        color = QColor("#59e8ce" if index < 0 else "#81aafa")
        color.setAlpha(max(0, int(130 - abs(index) * 2.8)))
        p.setPen(QPen(color, 1.6, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, -amplitude), QPointF(x, amplitude))
    for x in range(-20, 21):
        for y in range(-7, 8):
            strength = max(0, 1 - (x / 21) ** 2 - (y / 8) ** 2)
            p.setPen(QPen(QColor(121, 178, 217, int(70 * strength)), 1.3))
            p.drawPoint(QPointF(x * 11, y * 11))
    p.setPen(Qt.PenStyle.NoPen)
    sphere = QRadialGradient(-25, -32, 115)
    for stop, color in ((0, "#1e717c"), (0.48, "#113951"), (0.77, "#172453"), (1, "#354b8a")):
        sphere.setColorAt(stop, QColor(color))
    p.setBrush(sphere)
    p.drawEllipse(QPointF(0, 0), 74, 74)
    glow(p, -44, -40, 52, "#6039ffda")
    glow(p, 35, 42, 63, "#64565eff")
    p.setBrush(Qt.BrushStyle.NoBrush)
    # Separate longitude sweeps form a luminous, woven ribbon.
    for layer in range(2):
        for index in range(66):
            u = index / 65
            line = QPainterPath()
            for step in range(181):
                a = step * 2 * pi / 180
                bend = sin(pi * u) * (0.56 + 0.42 * sin(2 * a + u * 4.4 + layer * 2.3))
                r = 74 + 5 * sin(3 * a + u * 3.5 + layer * 3) - 57 * bend
                t = a + 0.19 * sin(2 * a + 3 * u)
                x, y = r * cos(t), r * sin(t)
                if step == 0:
                    line.moveTo(x, y)
                else:
                    line.lineTo(x, y)
            ink = gradient(
                (-48, -60), (44, 64), "#b4fff2", "#35fadd", "#39ccff", "#778cff", "#c1a6ff"
            )
            p.setOpacity((0.38 if layer == 0 else 0.21) + 0.38 * abs(2 * u - 1) ** 5)
            p.setPen(QPen(QBrush(ink), 0.7))
            p.drawPath(line)
    p.setOpacity(1)
    glow(p, -47, -52, 24, "#664bffdb")
    glow(p, 33, 56, 34, "#606c8eff")


class Sphere(QWidget):
    """Cache the mesh at the screen's native resolution."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(116)
        self.setMaximumHeight(236)
        self.cache = None

    def paintEvent(self, event):
        scale = self.devicePixelRatioF()
        if not self.cache or self.cache.size() != self.size() * scale:
            self.cache = QPixmap(self.size() * scale)
            self.cache.setDevicePixelRatio(scale)
            self.cache.fill(Qt.GlobalColor.transparent)
            p = QPainter(self.cache)
            p.translate(self.width() / 2, self.height() / 2)
            factor = min(1, self.height() / 198, self.width() / 410)
            p.scale(factor, factor)
            draw_sphere(p)
            p.end()
        p = QPainter(self)
        p.drawPixmap(0, 0, self.cache)
        p.end()
