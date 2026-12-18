"""Run explicit steps in order. A failure ends the sequence."""

import re


def failed(value):
    # Older tools return status strings. Empty lists are successful queries.
    text = str(value).casefold()
    return text.startswith(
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
            "attach a document first",
        )
    ) or bool(re.match(r"exit code -?[1-9]", text))


def run_plan(parts, execute):
    results = []
    for index, part in enumerate(parts, 1):
        try:
            value = execute(part)
        except Exception as exc:
            results.append(f"Stopped at step {index}. {exc}")
            break
        results.append(f"{index}. {value}")
        if failed(value):
            if index < len(parts):
                results.append(f"Stopped at step {index}.")
            break
    return "\n".join(results)
