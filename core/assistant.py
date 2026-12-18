"""Shared text, voice and command routing for the desktop and console."""

import re

from core.llm import LLMBrain
from memory import injector
from memory.conversation import ConversationMemory
from tools import ToolRouter, pc_control, reminders, web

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
        "Remind me to stretch in 20 minutes, My reminders, or Pending actions."
    ),
}


class Assistant:
    def __init__(self, config):
        self.memory = ConversationMemory(config["memory"]["semantic"])
        self.router = ToolRouter(self.memory)
        self.configure(config)

    def configure(self, config):
        self.config = config
        self.llm = LLMBrain(config["llm"]["model"], config["llm"]["fallback_model"])
        self.memory.semantic = config["memory"]["semantic"]

    def reply(self, text, *, typed=True):
        text = text.strip()
        if not text:
            raise ValueError("Enter a message.")
        command = text.casefold().rstrip("?.!")
        match = re.fullmatch(
            r"(confirm|approve|proceed with|cancel|abort) action ([0-9a-f]{6})", command
        )
        if match:
            if not typed:
                return "Please use the buttons or type the action ID to review this request."
            return self.router.pending.resolve(match[2], match[1] not in {"cancel", "abort"})
        if command in {"pending actions", "list pending actions", "what is pending"}:
            return self.router.pending.list()
        if command == "clear memory":
            return self.router.route("clear_memory", {})
        if command in {"screenshot", "take a screenshot", "take screenshot"}:
            return self.router.route("take_screenshot", {})
        if command in LOCAL:
            return LOCAL[command]()
        if match := re.fullmatch(r"add (?:todo|task)\s+(.+)", text, re.IGNORECASE | re.DOTALL):
            return reminders.add_todo(match[1])
        if match := re.fullmatch(r"complete (?:todo|task)\s+#?(\d+)", text, re.IGNORECASE):
            return reminders.complete_todo(match[1])
        if match := re.fullmatch(r"delete reminder\s+#?(\d+)", text, re.IGNORECASE):
            return self.router.route("delete_reminder", {"reminder_id": match[1]})
        if match := re.fullmatch(
            r"(?:remind me to|set a reminder to)\s+(.+?)\s+"
            r"(in \d+\s*\w+|(?:today|tomorrow)(?: at)? .+|at .+)",
            text.rstrip("."),
            re.IGNORECASE,
        ):
            when = re.sub(r"\bat\s+", "", match[2], flags=re.IGNORECASE)
            return reminders.set_reminder(match[1], when)
        if match := re.fullmatch(r"search (?:the )?web(?: for)?\s+(.+)", text, re.IGNORECASE):
            return web.web_search(match[1])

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
