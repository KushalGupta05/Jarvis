"""Short-lived, single-use approvals. This API is never registered as an LLM tool."""

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class Approval:
    description: str
    callback: Callable = field(repr=False)
    action_id: str = field(default_factory=lambda: secrets.token_hex(3).upper())
    created: float = field(default_factory=time.monotonic)

    def __str__(self):
        return (
            f"{self.description}\n\nType confirm action {self.action_id} or "
            f"cancel action {self.action_id} within 5 minutes."
        )


class PendingActions:
    def __init__(self):
        self.actions = {}

    def _expire(self):
        now = time.monotonic()
        self.actions = {key: item for key, item in self.actions.items() if now - item.created < 300}

    def request(self, description, callback):
        self._expire()
        item = Approval(description, callback)
        self.actions[item.action_id] = item
        return item

    def resolve(self, action_id, approve):
        self._expire()
        item = self.actions.pop(action_id.upper(), None)
        if not item:
            return "That action expired or was already handled."
        if not approve:
            return "Action cancelled."
        return item.callback()

    def list(self):
        self._expire()
        return "\n\n".join(map(str, self.actions.values())) or "No pending actions."
