"""Shared text, voice and command routing for the desktop and console."""

import re

from core import commands, vision
from core.documents import Document
from core.llm import LLMBrain
from core.plans import request_plan
from core.shortcuts import match_shortcut
from memory import injector
from memory.conversation import ConversationMemory
from tools import ToolRouter, pc_control, reminders
from tools.pending_actions import parse_decision

LOCAL = {
    "system status": pc_control.get_system_status,
    "what's my system status": pc_control.get_system_status,
    "what time is it": pc_control.get_time,
    "time": pc_control.get_time,
    "list my todos": reminders.list_todos,
    "list todos": reminders.list_todos,
    "my tasks": reminders.list_todos,
    "list reminders": reminders.list_reminders,
    "my reminders": reminders.list_reminders,
    "help": lambda: (
        "Try System status, Add task buy coffee, My tasks, Complete task 1, "
        "Remind me to stretch in 20 minutes, Kal subah 9 baje meeting yaad dilana, "
        "My reminders, or Pending actions.\n\n"
        "Try 'Open Chrome and search YouTube for guitar lessons'. "
        "Connect up to five commands with 'then' or 'phir'. Use 'Screen: What is this error?' "
        "to review a screen capture. Use the paperclip or /attach in the console for documents."
    ),
}


class Assistant:
    def __init__(self, config):
        self.document = None
        self.capture = vision.capture
        self.memory = ConversationMemory(config["memory"]["semantic"])
        self.router = ToolRouter(self.memory)
        self.configure(config)

    def configure(self, config):
        self.config = config
        self.llm = LLMBrain(config["llm"]["model"], config["llm"]["fallback_model"])
        self.memory.semantic = config["memory"]["semantic"]

    def attach(self, path):
        self.document = None
        if path:
            self.document = Document(path)
        return self.document.name if self.document else ""

    def reply(self, text, *, typed=True):
        text = text.strip()
        if not text:
            raise ValueError("Enter a message.")
        command = text.casefold().rstrip("?.!")
        if decision := parse_decision(text):
            if not typed:
                return "Please use the buttons or type the action ID to review this request."
            return self.router.pending.resolve(*decision)
        if command in {"pending actions", "list pending actions", "what is pending"}:
            return self.router.pending.list()
        if command == "clear memory":
            return self.router.route("clear_memory", {})
        if command.startswith("screen:") or command in {
            "what's on my screen",
            "explain my screen",
            "screen samjhao",
        }:
            question = (
                text.partition(":")[2].strip()
                or "Describe the visible screen and suggest the next step."
            )
            return vision.review(self.router.pending, self.llm, question, self.capture)
        if command.startswith("document:"):
            if not self.document:
                return "Attach a document first."
            return self.document.answer(
                text.partition(":")[2].strip() or "Summarize this document.",
                self.llm,
                self.config["memory"]["semantic"],
            )
        if shortcut := match_shortcut(text):
            if self.config["actions"]["confirm_shortcuts"]:
                return self.router.pending.request(shortcut.summary, shortcut.run)
            return shortcut.run()
        if parts := commands.steps(text):

            def execute(part):
                if action := match_shortcut(part):
                    return action.run()
                return self._single(part)

            return request_plan(self.router.pending, parts, execute)
        return self._single(text)

    def _single(self, text):
        normalized = commands.normalize(text)
        command = commands.ALIASES.get(normalized.casefold(), normalized.casefold())
        if name := commands.app_to_open(normalized):
            return self.router.route("open_app", {"name": name})
        if command in {"screenshot", "take a screenshot", "take screenshot"}:
            return self.router.route("take_screenshot", {})
        if command in LOCAL:
            return LOCAL[command]()
        if match := re.fullmatch(
            r"(?:add (?:todo|task)|task add karo|task jodo)\s+(.+)",
            normalized,
            re.IGNORECASE | re.DOTALL,
        ):
            return reminders.add_todo(match[1])
        if match := re.fullmatch(r"complete (?:todo|task)\s+#?(\d+)", text, re.IGNORECASE):
            return reminders.complete_todo(match[1])
        if match := re.fullmatch(r"delete reminder\s+#?(\d+)", text, re.IGNORECASE):
            return self.router.route("delete_reminder", {"reminder_id": match[1]})
        if reminder := commands.reminder(text):
            return reminders.set_reminder(*reminder)
        remember = self.config["memory"]["enabled"]
        context = injector.build_memory_context(self.memory, text) if remember else ""
        try:
            answer = self.llm.generate_response(
                text, self.router.tools, context, self.config["user"]
            )
        except ConnectionError:
            return (
                "I couldn't reach Ollama. Start it on this PC to use chat. "
                "Tasks, reminders and system status still work."
            )
        except ImportError:
            return "Install the Ollama Python client with pip install -r requirements.txt."
        except ValueError:
            raise
        except Exception as exc:
            return f"Ollama couldn't answer. Check the model in Settings.\n{exc}"

        if isinstance(answer, tuple):
            name, args = answer
            if not remember and name == "update_preference":
                return "Memory is off. Enable it in Settings to save preferences."
            return self.router.route(name, args)
        if remember:
            self.memory.add_interaction(text, answer)
        return answer
