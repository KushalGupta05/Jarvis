from copy import deepcopy
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QSizePolicy,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from core.config import save_config
from core.replies import formatted_reply
from tools.pending_actions import APPROVAL_SECONDS, parse_decision
from ui.art import MINT, MUTED, Sphere, icon
from ui.orb import COLORS
from ui.pages import Planner, Settings
from ui.widgets import (
    STYLE,
    Composer,
    action,
    button,
    clear_layout,
    label,
    scroll_area,
    tool,
)


class MessageText(QTextBrowser):
    """Only assistant replies get formatting. Reviews always show literal arguments."""

    def __init__(self, text, *, answer=False):
        super().__init__()
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        if answer and (html := formatted_reply(text)):
            self.document().setDefaultStyleSheet("""
                h1, h2, h3, h4, h5, h6 {font-size: 16px; color: #a6f1e2; margin: 6px 0;}
                p, ul, ol {margin: 4px 0;}
                li {margin-bottom: 4px;}
                pre, code {font-family: Consolas; color: #cbdcff; background-color: #101824; white-space: pre-wrap;}
                th, td {padding: 3px; text-align: left;}
                th {color: #a6f1e2;}
            """)
            self.setHtml(html)
        else:
            self.setPlainText(text)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self.resize_to_text)
        self.resize_to_text()

    def resize_to_text(self):
        self.setFixedHeight(int(self.document().size().height()) + 3)


class ChatPanel(QWidget):
    message_submitted = pyqtSignal(str)
    document_selected = pyqtSignal(str)
    config_changed = pyqtSignal(object)
    stop_speech = pyqtSignal()
    read_requested = pyqtSignal(str)
    quit_requested = pyqtSignal()

    def __init__(self, config, voices=()):
        super().__init__(
            flags=Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Jarvis")
        self.setStyleSheet(STYLE)
        self.setFixedSize(464, 652)
        self.config = config
        self.state = "idle"
        self.monitoring = False
        self.ollama_online = None
        self.document = ""
        self.attaching = False
        self.drag_offset = None
        self.reviews = {}

        window = QVBoxLayout(self)
        window.setContentsMargins(0, 0, 0, 0)
        shell = QFrame()
        shell.setObjectName("shell")
        window.addWidget(shell)
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(19, 13, 13, 13)
        header.setSpacing(4)
        self.back = tool("back", "Back to chat", self.go_back, size=30, glyph=20, color=MINT)
        self.mark = label("")
        self.mark.setPixmap(icon("wave", MINT).pixmap(28, 28))
        header.addWidget(self.back)
        header.addWidget(self.mark)
        header.addSpacing(4)
        header.addWidget(label("Jarvis", "title"))
        header.addSpacing(6)
        self.status = label("")
        header.addWidget(self.status)
        header.addStretch()
        self.new_button = tool("new", "Clear visible chat (Ctrl+N)", self.new_chat)
        self.tts_button = tool("mute", "Read replies aloud", self.toggle_tts)
        self.settings_button = tool("settings", "Settings (Ctrl+,)", self.open_settings, glyph=19)
        self.close_button = tool("close", "Hide Jarvis (Esc)", self.hide, glyph=20)
        for control in (self.new_button, self.tts_button, self.settings_button, self.close_button):
            header.addWidget(control)
        layout.addLayout(header)
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        layout.addWidget(rule)

        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.chat = QWidget()
        chat = QVBoxLayout(self.chat)
        chat.setContentsMargins(21, 0, 21, 20)
        chat.setSpacing(20)
        self.thread = QStackedWidget()
        self.welcome = self.make_welcome()
        self.thread.addWidget(self.welcome)
        feed = QWidget()
        feed_layout = QVBoxLayout(feed)
        feed_layout.setContentsMargins(0, 16, 0, 0)
        self.scroll, self.entries = scroll_area()
        # Wrapped text can resize a card after the next event loop tick.
        self.scroll.verticalScrollBar().rangeChanged.connect(self.scroll_down)
        feed_layout.addWidget(self.scroll)
        self.thread.addWidget(feed)
        chat.addWidget(self.thread, 1)
        self.composer = Composer()
        self.input_box = self.composer.editor
        self.composer.attach.clicked.connect(self.choose_document)
        self.composer.source.clicked.connect(self.detach_document)
        self.composer.screen.clicked.connect(self.screen_question)
        self.input_box.submitted.connect(self.submit_current_text)
        chat.addWidget(self.composer)
        self.pages.addWidget(self.chat)
        self.settings = Settings(voices)
        self.tasks = Planner()
        self.reminders = Planner(timed=True)
        for page in (self.settings, self.tasks, self.reminders):
            page.layout().setContentsMargins(22, 18, 22, 22)
            self.pages.addWidget(page)
        self.settings.saved.connect(self.apply_config)
        self.settings.clear_requested.connect(lambda: self.submit("Clear memory"))
        self.reminders.remove_requested.connect(self.submit)
        self.pages.currentChanged.connect(self.update_header)
        self.thread.currentChanged.connect(self.update_header)
        self.update_header()
        self.update_preferences()
        self.set_status("idle")
        for sequence, callback in [
            ("Ctrl+N", self.new_chat),
            ("Ctrl+O", self.choose_document),
            ("Ctrl+Shift+S", self.screen_question),
            ("Ctrl+,", self.open_settings),
            ("Ctrl+Q", self.quit_requested.emit),
            ("Esc", self.escape),
        ]:
            QShortcut(QKeySequence(sequence), self, activated=callback)

    def make_welcome(self):
        view = QWidget()
        body = QVBoxLayout(view)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addSpacing(8)
        body.addWidget(Sphere(), 9)
        self.greeting = label("", "heading")
        self.greeting.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.greeting)
        body.addSpacing(5)
        subtitle = label("What can I help you with?", "muted")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(subtitle)
        body.addStretch(2)
        grid = QGridLayout()
        grid.setVerticalSpacing(10)
        grid.setHorizontalSpacing(10)
        self.quick = {}
        for i, (name, color, title, callback) in enumerate(
            [
                ("activity", MINT, "System status", lambda: self.submit("System status")),
                ("tasks", "#b099ff", "My tasks", lambda: self.open_planner(self.tasks)),
                ("bell", "#ffbf79", "Reminders", lambda: self.open_planner(self.reminders)),
                ("globe", "#77baff", "Web search", self.start_search),
            ]
        ):
            self.quick[name] = action(name, color, title, callback)
            grid.addWidget(self.quick[name], i // 2, i % 2)
        body.addLayout(grid)
        return view

    def update_header(self):
        chatting = self.pages.currentWidget() == self.chat
        self.back.setVisible(not chatting)
        self.mark.setVisible(chatting)
        self.new_button.setVisible(chatting and self.thread.currentIndex() == 1)
        self.tts_button.setVisible(chatting)
        self.settings_button.setVisible(self.pages.currentWidget() != self.settings)

    def update_preferences(self):
        hour = datetime.now().hour
        part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
        name = self.config["user"]["name"].strip().split()
        title = f"Good {part}" + (f", {name[0]}" if name else "")
        self.greeting.setText(
            self.greeting.fontMetrics().elidedText(
                title, Qt.TextElideMode.ElideRight, self.width() - 52
            )
        )
        enabled = self.config["tts"]["enabled"]
        self.tts_button.setIcon(icon("sound" if enabled else "mute", MINT if enabled else MUTED))
        hint = "Mute voice" if enabled else "Read replies aloud"
        self.tts_button.setToolTip(hint)
        self.tts_button.setAccessibleName(hint)
        key = self.config["stt"]["hotkey"].lower()
        self.composer.shortcut.setText(
            {"ctrl+space": "Ctrl + Space", "win+j": "Win + J"}.get(key, "")
        )
        self.composer.shortcut.setVisible(key != "off")

    def showEvent(self, event):
        super().showEvent(event)
        self.update_preferences()

    def hideEvent(self, event):
        self.composer.mic_changed.emit(False)
        super().hideEvent(event)

    def open_planner(self, page):
        page.refresh()
        self.pages.setCurrentWidget(page)
        page.text.setFocus()

    def open_settings(self):
        self.settings.load(self.config)
        self.pages.setCurrentWidget(self.settings)

    def go_back(self):
        self.pages.setCurrentWidget(self.chat)
        self.input_box.setFocus()

    def escape(self):
        if self.state == "speaking":
            self.stop_speech.emit()
        elif self.pages.currentWidget() != self.chat:
            self.go_back()
        else:
            self.hide()

    def new_chat(self):
        self.go_back()
        self.detach_document()
        self.stop_speech.emit()
        clear_layout(self.entries)
        self.reviews.clear()
        self.thread.setCurrentIndex(0)
        self.update_preferences()

    def start_search(self):
        self.detach_document()
        self.input_box.setPlainText("Search web for " + self.input_box.toPlainText())
        cursor = self.input_box.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input_box.setTextCursor(cursor)
        self.input_box.setFocus()

    def toggle_tts(self):
        config = deepcopy(self.config)
        config["tts"]["enabled"] = not config["tts"]["enabled"]
        try:
            save_config(config)
        except OSError as exc:
            self.append_message("System", str(exc))
            return
        self.apply_config(config)

    def apply_config(self, config):
        self.config = config
        self.config_changed.emit(config)
        self.update_preferences()
        self.go_back()

    def choose_document(self):
        self.go_back()
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a local document", "", "Documents (*.pdf *.docx *.txt *.md)"
        )
        if path:
            self.attaching = True
            self.composer.attach.setEnabled(False)
            self.input_box.setPlaceholderText("Reading document…")
            self.document_selected.emit(path)

    def document_changed(self, name):
        self.attaching = False
        self.composer.attach.setEnabled(True)
        self.document = name
        self.composer.source.setVisible(bool(name))
        if name:
            short = self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 296)
            self.composer.source.setText(f"Document   ·   {short}    ×")
        self.input_box.setPlaceholderText(
            "Ask about this document…" if name else "Ask Jarvis anything…"
        )
        self.input_box.setFocus()

    def detach_document(self):
        if self.document:
            self.document_changed("")
            self.document_selected.emit("")

    def screen_question(self):
        self.go_back()
        question = self.input_box.toPlainText().strip() or "Explain what is on my screen."
        self.input_box.clear()
        self.submit("Screen: " + question)

    def submit_current_text(self):
        if self.attaching:
            return
        text = self.input_box.toPlainText().strip()
        if text:
            self.input_box.clear()
            if self.document and not parse_decision(text):
                text = "Document: " + text
            self.submit(text)

    def submit(self, text):
        self.go_back()
        self.stop_speech.emit()
        if decision := parse_decision(text):
            self.disable_review(decision[0])
        self.append_message("You", text)
        self.message_submitted.emit(text)

    def set_status(self, status):
        self.state = status
        pretty = {
            "idle": {True: "Ollama online", False: "AI offline", None: "Idle"}[self.ollama_online],
            "loading": "Loading voice",
            "handsfree": "Listening",
            "starting": "Starting AI",
            "checking": "Checking AI",
            "analyzing": "Reading screen",
        }.get(status, status.capitalize())
        if status == "idle" and self.monitoring:
            pretty = "Wake mic on"
        color = COLORS.get(status, MINT)
        if status == "idle" and self.ollama_online is False and not self.monitoring:
            color = "#ffc080"
        self.status.setText("●  " + pretty)
        self.status.setStyleSheet(f"color:{color};font-size:12px;font-weight:500;")
        self.composer.hint.setText(
            {
                "listening": "Release to send",
                "handsfree": "Speak now · pause to send",
                "reading": "Reading document…",
                "loading": "Loading speech model…",
                "transcribing": "Transcribing…",
                "thinking": "Thinking…",
                "starting": "Starting Ollama…",
                "checking": "Checking vision…",
                "analyzing": "Analyzing image…",
                "speaking": "Esc to stop",
            }.get(status, "Hold to talk")
        )
        self.composer.mic.setEnabled(status in {"idle", "listening", "speaking"})

    def wake_changed(self, active):
        self.monitoring = active
        self.set_status(self.state)

    def service_changed(self, online):
        self.ollama_online = online
        self.status.setToolTip(
            "The local Ollama service is reachable."
            if online
            else "Ollama is offline. Jarvis will try to start it on the next AI request."
        )
        self.set_status(self.state)

    def review(self, description, key):
        self.go_back()
        self.append_message(
            "Review action", f"{description}\n\nID {key}  ·  Expires in 5 minutes", key
        )

    def disable_review(self, key):
        row = self.reviews.pop(key, None)
        if row:
            row.setEnabled(False)

    def resolve(self, key, approve):
        self.submit(f"{'Confirm' if approve else 'Cancel'} action {key}")

    def append_message(self, sender, text, key=None):
        self.thread.setCurrentIndex(1)
        mine = sender == "You"
        outer = QWidget()
        outer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        row = QHBoxLayout(outer)
        row.setContentsMargins(46 if mine else 0, 0, 0 if mine else 24, 0)
        card = QFrame()
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        card.setObjectName("question" if mine else "answer" if sender == "Jarvis" else "notice")
        row.addWidget(card)
        column = QVBoxLayout(card)
        column.setContentsMargins(14, 8, 12, 13)
        column.setSpacing(4)
        heading = QHBoxLayout()
        title = label(sender, "section")
        title.setStyleSheet(
            "color:" + (MINT if mine else "#bdcfff" if sender == "Jarvis" else "#ffcf95")
        )
        heading.addWidget(title)
        heading.addStretch()
        heading.addWidget(label(datetime.now().strftime("%H:%M"), "small"))
        if sender == "Jarvis":
            read = tool("sound", "Read this reply aloud", size=26, glyph=15)
            read.clicked.connect(lambda: self.read_requested.emit(text))
            heading.addWidget(read)
        copy = tool("copy", "Copy message", size=26, glyph=14)

        def copy_message():
            QApplication.clipboard().setText(text)
            copy.setIcon(icon("check", MINT))
            timer.start(1400)

        timer = QTimer(copy, singleShot=True)
        timer.timeout.connect(lambda: copy.setIcon(icon("copy")))
        copy.clicked.connect(copy_message)
        heading.addWidget(copy)
        column.addLayout(heading)
        column.addWidget(MessageText(text, answer=sender == "Jarvis"))
        if key:
            actions = QWidget()
            controls = QHBoxLayout(actions)
            controls.setContentsMargins(0, 6, 0, 0)
            controls.addWidget(button("Cancel", lambda: self.resolve(key, False)))
            controls.addWidget(button("Confirm", lambda: self.resolve(key, True), "primary"))
            column.addWidget(actions)
            self.reviews[key] = actions
            expiry = QTimer(actions, singleShot=True)
            expiry.timeout.connect(lambda: self.disable_review(key))
            expiry.start(APPROVAL_SECONDS * 1000)
        self.entries.addWidget(outer)
        if self.entries.count() > 60:
            old = self.entries.takeAt(0).widget()
            self.reviews = {
                k: value for k, value in self.reviews.items() if not old.isAncestorOf(value)
            }
            old.deleteLater()
        QTimer.singleShot(0, self.scroll_down)

    def scroll_down(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 58:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None
