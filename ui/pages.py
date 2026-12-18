from copy import deepcopy
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core import startup
from core.config import save_config, validate_model
from tools import reminders
from ui.art import MINT, icon
from ui.widgets import button, clear_layout, label, scroll_area, tool


class Choice(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        icon("down").paint(painter, self.width() - 26, (self.height() - 18) // 2, 18, 18)
        painter.end()


class Settings(QWidget):
    saved = pyqtSignal(object)
    clear_requested = pyqtSignal()

    def __init__(self, voices):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        outer.addWidget(label("Settings", "heading"))
        scroll, body = scroll_area()
        outer.addWidget(scroll)
        self.name = QLineEdit()
        self.name.setMaxLength(40)
        self.name.setPlaceholderText("Optional")
        self.model = QLineEdit()
        self.language = QLineEdit()
        self.voice = Choice()
        self.voice.addItem("Piper · Auto (EN / HI)", "piper:auto")
        self.voice.addItem("Piper · Ryan (EN)", "piper:en")
        self.voice.addItem("Piper · Rohan (HI)", "piper:hi")
        self.voice.addItem("Windows default", "")
        for name in voices:
            self.voice.addItem(name, name)
        self.hotkey = Choice()
        for name in ("Win+J", "Ctrl+Space", "Off"):
            self.hotkey.addItem(name, name.lower())
        for title, control in (
            ("Your name", self.name),
            ("Ollama model", self.model),
            ("Reply language", self.language),
            ("Hold to talk", self.hotkey),
            ("Voice", self.voice),
        ):
            row = QHBoxLayout()
            caption = label(title, "section")
            caption.setFixedWidth(112)
            control.setAccessibleName(title)
            row.addWidget(caption)
            row.addWidget(control, 1)
            body.addLayout(row)
        self.speech = QCheckBox("Read replies aloud")
        self.memory = QCheckBox("Remember conversations and preferences")
        self.wake = QCheckBox("Listen for “Hey Jarvis”")
        self.semantic = QCheckBox("Find related conversations and passages")
        self.autorun = QCheckBox("Start in the tray when I sign in to Windows")
        self.confirm_shortcuts = QCheckBox("Ask before app, search and media shortcuts")
        body.addWidget(self.speech)
        body.addWidget(self.wake)
        privacy = label(
            "While ready, the microphone checks for the wake phrase locally. Pause briefly after saying it.",
            "small",
        )
        privacy.setWordWrap(True)
        body.addWidget(privacy)
        body.addWidget(self.autorun)
        body.addWidget(self.confirm_shortcuts)
        shortcuts_hint = label(
            "When off, explicit shortcuts run immediately, including spoken searches. "
            "File changes, code and saving screenshots still require review.",
            "small",
        )
        shortcuts_hint.setWordWrap(True)
        body.addWidget(shortcuts_hint)
        body.addWidget(self.memory)
        body.addWidget(self.semantic)
        hint = label(
            "Turning memory off keeps saved history on this PC. Clearing it requires confirmation.",
            "small",
        )
        hint.setWordWrap(True)
        body.addWidget(hint)
        self.clear = button("Clear saved memory", self.clear_requested.emit, "danger")
        body.addWidget(self.clear)
        self.warning = label("", "small")
        self.warning.setWordWrap(True)
        self.warning.setVisible(False)
        outer.addWidget(self.warning)
        self.apply = button("Save settings", self.save, "primary")
        outer.addWidget(self.apply)

    def load(self, config):
        self.config = deepcopy(config)
        self.name.setText(config["user"]["name"])
        self.model.setText(config["llm"]["model"])
        self.language.setText(config["user"]["language"])
        self.hotkey.setCurrentIndex(self.hotkey.findData(config["stt"]["hotkey"].lower()))
        index = self.voice.findData(config["tts"]["voice"])
        self.voice.setCurrentIndex(index if index >= 0 else self.voice.findData(""))
        self.wake.setChecked(config["stt"]["wake_word"])
        self.semantic.setChecked(config["memory"]["semantic"])
        self.confirm_shortcuts.setChecked(config["actions"]["confirm_shortcuts"])
        try:
            self.autorun.setChecked(startup.enabled())
            self.autorun.setEnabled(True)
        except OSError:
            self.autorun.setEnabled(False)
            self.autorun.setToolTip("Windows denied access to startup preferences.")
        self.speech.setChecked(config["tts"]["enabled"])
        self.memory.setChecked(config["memory"]["enabled"])
        self.warning.clear()
        self.warning.hide()

    def save(self):
        model, language = self.model.text().strip(), self.language.text().strip()
        if not model or not language:
            self.warning.setText("Enter a model and a reply language to continue.")
            self.warning.show()
            return
        config = self.config
        config["user"].update(name=self.name.text().strip(), language=language)
        config["llm"]["model"] = model
        config["stt"]["hotkey"] = self.hotkey.currentData()
        config["stt"]["wake_word"] = self.wake.isChecked()
        config["tts"].update(enabled=self.speech.isChecked(), voice=self.voice.currentData())
        config["memory"]["enabled"] = self.memory.isChecked()
        config["memory"]["semantic"] = self.semantic.isChecked()
        config["actions"]["confirm_shortcuts"] = self.confirm_shortcuts.isChecked()
        try:
            validate_model(model)
            before = self.autorun.isEnabled() and startup.enabled()
            change = self.autorun.isEnabled() and before != self.autorun.isChecked()
            if change:
                startup.set_enabled(not before)
            try:
                save_config(config)
            except OSError:
                if change:
                    startup.set_enabled(before)
                raise
        except (OSError, ValueError) as exc:
            self.warning.setText(str(exc))
            self.warning.show()
            return
        self.saved.emit(config)


class Planner(QWidget):
    remove_requested = pyqtSignal(str)

    def __init__(self, timed=False):
        super().__init__()
        self.timed = timed
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addWidget(label("Reminders" if timed else "My tasks", "heading"))
        self.text = QLineEdit()
        self.text.setPlaceholderText("What should I remind you about?" if timed else "Add a task…")
        self.text.setMaxLength(500)
        self.text.returnPressed.connect(self.add)
        row = QHBoxLayout()
        if timed:
            outer.addWidget(self.text)
            self.when = QLineEdit()
            self.when.setPlaceholderText("In 20 minutes or tomorrow 9am")
            self.when.returnPressed.connect(self.add)
            row.addWidget(self.when, 1)
        else:
            row.addWidget(self.text, 1)
        self.create = button("Set reminder" if timed else "Add task", self.add, "primary")
        row.addWidget(self.create)
        outer.addLayout(row)
        self.info = label("", "muted")
        self.info.setWordWrap(True)
        outer.addWidget(self.info)
        scroll, self.items = scroll_area()
        outer.addWidget(scroll)

    def add(self):
        text = self.text.text().strip()
        try:
            if self.timed:
                reminders.set_reminder(text, self.when.text())
                self.when.clear()
            else:
                reminders.add_todo(text)
        except Exception as exc:
            self.info.setText(str(exc))
            return
        self.text.clear()
        self.refresh()
        self.text.setFocus()

    def finish(self, key):
        if self.timed:
            self.remove_requested.emit(f"Delete reminder #{key}")
        else:
            try:
                reminders.complete_todo(key)
                self.refresh()
            except Exception as exc:
                self.info.setText(str(exc))

    def refresh(self):
        clear_layout(self.items)
        try:
            rows = reminders.active_reminders() if self.timed else reminders.open_todos()
        except Exception as exc:
            self.info.setText(str(exc))
            return
        if not rows:
            self.info.setText("No reminders scheduled." if self.timed else "You're all caught up.")
            return
        self.info.setText(f"{len(rows)} scheduled" if self.timed else f"{len(rows)} open")
        for record in rows:
            card = QFrame()
            card.setObjectName("card")
            row = QHBoxLayout(card)
            row.setContentsMargins(10, 10, 12, 10)
            message = record["text" if self.timed else "task"]
            control = tool(
                "close" if self.timed else "circle",
                ("Remove " if self.timed else "Complete ") + message,
                lambda _, key=record["id"]: self.finish(key),
                color=MINT,
            )
            if not self.timed:
                row.addWidget(control)
            details = QVBoxLayout()
            description = label(message)
            description.setWordWrap(True)
            description.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            description.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details.addWidget(description)
            if self.timed:
                due = datetime.fromisoformat(record["due_at"])
                details.addWidget(label(due.strftime("%a, %d %b %Y  ·  %H:%M"), "small"))
            row.addLayout(details, 1)
            if self.timed:
                row.addWidget(control)
            self.items.addWidget(card)
