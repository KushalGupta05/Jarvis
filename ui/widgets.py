from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.art import MINT, MUTED, icon

STYLE = """
QWidget {background: transparent; color:#eaf1fa; font-family:'Segoe UI'; font-size:14px; border:0;}
QFrame#shell {
    background:qlineargradient(x1:0, y1:0, x2:0.65, y2:1,stop:0 #111b26,stop:0.45 #0c131e,stop:1 #0e1420);
    border:1px solid #2c3b4a; border-radius:24px;
}
QFrame#rule {background:#202d3a;}
QFrame#composer {background:#161f2d; border:1px solid #34475b; border-radius:18px;}
QFrame#composer[active="true"] {border-color:#498778;}
QFrame#card, QFrame#answer {background:#171f2d; border:1px solid #273343; border-radius:15px;}
QFrame#question {background:#143635; border:1px solid #25524f; border-radius:15px;}
QFrame#notice {background:#272333; border:1px solid #4d4152; border-radius:15px;}
QLabel#small {font-size:12px; color:#9cabbf;}
QLabel#muted {font-size:14px; color:#a1aec0;}
QLabel#heading {font-size:24px; font-weight:600;}
QLabel#title {font-size:19px; font-weight:600;}
QLabel#actionName {font-size:14px; font-weight:500;}
QLabel#section {font-size:13px; font-weight:600; color:#bac7d6;}
QLabel#key {font-size:11px; color:#aebdce; background:#202c3b; padding:1px 5px 2px; border:1px solid #384658; border-radius:5px;}
QPlainTextEdit {font-size:15px; selection-background-color:#285f64;}
QPushButton {font-weight:600; font-size:13px; padding:8px 12px; border:1px solid transparent; border-radius:10px; background:#212d3e;}
QPushButton:hover {background:#2a3a50;}
QPushButton:pressed {background:#152232;}
QPushButton#icon {background:transparent; padding:0;}
QPushButton#icon:hover {background:#233142;}
QPushButton#icon:pressed {background:#2e4354;}
QPushButton#action {background:#161f2c; border:1px solid #263242; border-radius:14px; padding:0;}
QPushButton#action:hover {background:#1d2c3e; border-color:#41576d;}
QPushButton#action:pressed {background:#142e36;}
QPushButton#primary, QPushButton#send {background:#70eed1; color:#0c2325; font-weight:600;}
QPushButton#send {border-radius:18px; padding:0;}
QPushButton#primary:hover, QPushButton#send:hover {background:#9cffe5;}
QPushButton#primary:pressed, QPushButton#send:pressed {background:#53d4b9;}
QPushButton#mic {background:#253446; padding:0; border-radius:17px;}
QPushButton#mic:pressed {background:#366963;}
QPushButton#danger {background:#35232e; color:#ffa5ad;}
QPushButton#danger:hover {background:#502c3b;}
QPushButton:disabled {color:#869aae; background:#1a2634;}
QPushButton:focus, QPushButton#icon:focus, QPushButton#action:focus, QPushButton#mic:focus,
QPushButton#send:focus {border:1px solid #68daca;}
QLineEdit, QComboBox {background:#182331; padding:8px 10px; border:1px solid #314054; border-radius:9px; selection-background-color:#285f64;}
QLineEdit:focus, QComboBox:focus {border-color:#54bbab;}
QComboBox::drop-down {width:27px; border:0;}
QComboBox QAbstractItemView {background:#1b2638; color:#f2f6ff; selection-background-color:#305165; outline:none;}
QCheckBox {spacing:10px;}
QCheckBox::indicator {width:17px; height:17px; border-radius:5px; border:1px solid #456;}
QCheckBox::indicator:checked {background:#6af1d3; border:4px solid #29534f; width:11px; height:11px;}
QCheckBox:focus {color:#6af1d3;}
QScrollBar:vertical {background:transparent; width:5px;}
QScrollBar::handle:vertical {background:#3a4d61; border-radius:2px; min-height:24px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent;}
QToolTip {background:#203041; color:#e4edf6; padding:5px; border:1px solid #405064;}
"""


def label(text, name=""):
    view = QLabel()
    view.setObjectName(name)
    view.setTextFormat(Qt.TextFormat.PlainText)
    view.setText(str(text))
    return view


def button(title, callback=None, style=""):
    widget = QPushButton(title)
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if callback:
        widget.clicked.connect(callback)
    return widget


def tool(name, title, callback=None, size=32, glyph=18, color=MUTED, style="icon"):
    widget = button("", callback, style)
    widget.setFixedSize(size, size)
    widget.setIcon(icon(name, color))
    widget.setIconSize(QSize(glyph, glyph))
    widget.setAccessibleName(title)
    widget.setToolTip(title)
    return widget


def action(name, color, title, callback):
    widget = button("", callback, "action")
    widget.setAccessibleName(title)
    widget.setFixedHeight(56)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    row = QHBoxLayout(widget)
    row.setContentsMargins(15, 0, 13, 0)
    row.setSpacing(10)
    mark = label("")
    mark.setPixmap(icon(name, color).pixmap(21, 21))
    row.addWidget(mark)
    row.addWidget(label(title, "actionName"), 1)
    arrow = label("")
    arrow.setPixmap(icon("arrow", "#798ba1").pixmap(14, 14))
    row.addWidget(arrow)
    for child in widget.findChildren(QLabel):
        child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return widget


def scroll_area():
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    content = QWidget()
    body = QVBoxLayout(content)
    body.setContentsMargins(0, 0, 6, 0)
    body.setSpacing(12)
    body.setAlignment(Qt.AlignmentFlag.AlignTop)
    scroll.setWidget(content)
    return scroll, body


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


class Editor(QPlainTextEdit):
    submitted = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setPlaceholderText("Ask Jarvis anything…")
        self.setAccessibleName("Message Jarvis")
        self.setTabChangesFocus(True)
        self.document().setDocumentMargin(0)
        self.textChanged.connect(self.adjust_height)
        self.setFixedHeight(32)

    def adjust_height(self):
        lines = self.document().documentLayout().documentSize().height()
        self.setFixedHeight(max(32, min(90, int(lines * self.fontMetrics().lineSpacing()) + 8)))

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.highlight(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.highlight(False)

    def highlight(self, active):
        parent = self.parentWidget()
        if parent:
            parent.setProperty("active", active)
            parent.style().polish(parent)

    def keyPressEvent(self, event):
        if (
            event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return)
            and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.submitted.emit()
        else:
            super().keyPressEvent(event)


class Composer(QFrame):
    mic_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("composer")
        body = QVBoxLayout(self)
        body.setContentsMargins(14, 12, 12, 11)
        body.setSpacing(6)
        self.editor = Editor()
        self.source = button("", style="source")
        self.source.hide()
        self.source.setToolTip("Detach the document")
        self.source.setStyleSheet("color:#72edda; background:#17383b; text-align:left;")
        body.addWidget(self.source)
        body.addWidget(self.editor)
        row = QHBoxLayout()
        row.setSpacing(7)
        self.mic = tool("mic", "Hold to talk", size=34, glyph=19, color=MINT, style="mic")
        self.mic.pressed.connect(lambda: self.mic_changed.emit(True))
        self.mic.released.connect(lambda: self.mic_changed.emit(False))
        row.addWidget(self.mic)
        self.hint = label("Hold to talk", "small")
        row.addWidget(self.hint)
        self.shortcut = label("", "key")
        row.addWidget(self.shortcut, alignment=Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        self.attach = tool("paperclip", "Attach a document (Ctrl+O)", glyph=20)
        self.screen = tool("monitor", "Analyze the primary screen now (Ctrl+Shift+S)", glyph=20)
        row.addWidget(self.attach)
        row.addWidget(self.screen)
        self.send = tool(
            "up",
            "Send message (Enter)",
            self.editor.submitted.emit,
            size=36,
            glyph=20,
            color="#0e2b29",
            style="send",
        )
        row.addWidget(self.send)
        body.addLayout(row)
