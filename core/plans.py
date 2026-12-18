"""Advance explicit user steps. Only a human can resume an approval."""

import re

from tools.pending_actions import Approval


def failed(value):
    # Older tools return status strings. Empty lists are successful queries.
    text = str(value).casefold()
    return (
        text.startswith(
            (
                "error",
                "could not",
                "failed",
                "i couldn't",
                "ollama couldn't",
                "no open todo found",
                "no active reminder found",
                "install the ollama",
                "memory is off",
            )
        )
        or "changed during review" in text
        or bool(re.match(r"exit code -?[1-9]", text))
    )


def request_plan(pending, parts, execute):
    results = []

    def run(index, callback=None):
        try:
            value = callback() if callback else execute(parts[index])
        except Exception as exc:
            return "\n".join([*results, f"Stopped at step {index + 1}. {exc}"])
        if isinstance(value, Approval):
            # Reuse the actual action ID and callback, including any second confirmation.
            action = value.callback
            value.description = (
                f"Step {index + 1} of {len(parts)} · {parts[index]}\n{value.description}"
            )
            value.callback = lambda: run(index, action)
            return value
        results.append(f"{index + 1}. {value}")
        if failed(value) and index + 1 < len(parts):
            results.append(f"Stopped at step {index + 1}.")
        elif index + 1 < len(parts):
            return run(index + 1)
        return "\n".join(results)

    summary = "\n".join(f"{i}. {part}" for i, part in enumerate(parts, 1))
    return pending.request(
        f"Run these {len(parts)} steps in order?\n{summary}\n\nSensitive steps ask again. "
        "Cancelling stops remaining steps. Completed steps stay applied.",
        lambda: run(0),
    )
