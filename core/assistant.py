"""Shared text, voice and command routing for the desktop and console."""

import re
from datetime import date

from core import commands, research, vision
from core.documents import Document
from core.llm import LLMBrain
from core.ollama_service import LocalModelError
from core.plans import run_plan
from core.shortcuts import match_shortcut
from memory import injector
from memory.conversation import ConversationMemory
from tools import ToolRouter, file_manager, pc_control, reminders, word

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
        "My reminders, or Take a screenshot.\n\n"
        "Try 'Open Chrome and search YouTube for guitar lessons'. "
        "Connect up to five commands with 'then' or 'phir'. Use 'Screen: What is this error?' "
        "to analyze your screen immediately. Use the paperclip or /attach in the console for documents. "
        "Try ‘Search web for’ followed by a public topic, even with a document attached."
    ),
}


class Assistant:
    def __init__(self, config, *, status=None):
        self.status = status
        self.document = None
        self.capture = vision.capture
        self.memory = ConversationMemory(config["memory"]["semantic"])
        self.router = ToolRouter(self.memory)
        self.configure(config)

    def configure(self, config):
        self.config = config
        self.llm = LLMBrain(config["llm"]["model"], config["llm"]["fallback_model"])
        if self.status:
            self.llm.status = self.status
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
        if re.fullmatch(
            r"(?:confirm|approve|proceed with|cancel|abort) action [0-9a-f]{6}", command
        ):
            return "That old action ID is inactive."
        if command in {"pending actions", "list pending actions", "what is pending"}:
            return "There are no pending actions."
        if question := vision.question_for_screen(text):
            return vision.analyze(self.llm, question, self.capture)
        if command.startswith("document:"):
            if not self.document:
                return "Attach a document first."
            return self.document.answer(
                text.partition(":")[2].strip() or "Summarize this document.",
                self.llm,
                self.config["memory"]["semantic"],
            )
        if command in {"what are your abilities", "what can you do", "what are your capabilities"}:
            return (
                "I can open apps, search the web, manage files and Word documents, "
                "control media, schedule reminders and track tasks. I can explain a screenshot "
                "or answer questions about an attached document with sources.\n\n"
                "Try ‘Create a Word document listing REST API courses’ or ‘What's on my screen?’"
            )
        if (topic := word.course_topic(text)) and not research.LOCAL_ONLY.search(text):
            self.llm.status("searching")
            try:
                return file_manager.course_document(topic)
            finally:
                self.llm.status("thinking")
        if not research.LOCAL_ONLY.search(text) and (shortcut := match_shortcut(text)):
            return shortcut()
        if parts := commands.steps(text):
            return run_plan(parts, lambda part: self.reply(part, typed=typed))
        return self._single(text)

    def _single(self, text):
        if direct := commands.literal_action(text):
            return self.router.route(*direct)
        normalized = commands.normalize(text)
        command = commands.ALIASES.get(normalized.casefold(), normalized.casefold())
        if name := commands.app_to_open(normalized):
            return self.router.route("open_app", {"name": name})
        if command in {"screenshot", "take a screenshot", "take screenshot"}:
            return self.router.route("take_screenshot", {})
        if command in LOCAL:
            return LOCAL[command]()
        if command in {
            "date",
            "today's date",
            "what is today's date",
            "what is the date today",
            "what year is it",
        }:
            return f"Today is {date.today():%A, %d %B %Y}."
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
        offline = research.LOCAL_ONLY.search(text)
        if not offline and (research.WEB.search(text) or research.CURRENT.search(text)):
            return research.answer(text, self.llm, text)
        remember = self.config["memory"]["enabled"]
        context = injector.build_memory_context(self.memory, text) if remember else ""
        model_tools = {} if offline else self.router.tools
        try:
            answer = self.llm.generate_response(text, model_tools, context, self.config["user"])
        except LocalModelError as exc:
            return f"Could not run the local model. {exc}"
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
            if name not in model_tools:
                raise ValueError("Unknown model action. No action taken.")
            if not remember and name == "update_preference":
                return "Memory is off. Enable it in Settings to save preferences."
            return self.router.route(name, args)
        if remember:
            self.memory.add_interaction(text, answer)
        return answer
