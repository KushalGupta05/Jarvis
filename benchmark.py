"""Measure the actual Jarvis schema on local models. Never dispatch tools or read user data."""

import argparse
import json
import re
from pathlib import Path
from statistics import median
from time import perf_counter

from core.llm import LLMBrain
from memory.conversation import ConversationMemory
from tools import ToolRouter

MODELS = ("qwen3:4b-instruct", "qwen3.5:4b")
# Score semantic intent plus the actual parameter names required by the router.
CASES = [
    ("Open Chrome", "open_app", {"name": r"(?:google )?chrome(?:\.exe)?"}),
    (
        "Kal subah 9 baje mujhe assignment submit karna yaad dilana.",
        "set_reminder",
        {"text": ".*assignment.*", "when": r"tomorrow 0?9(?::00)?\s*am"},
    ),
    ("Please take a screenshot of my desktop.", "take_screenshot", {}),
    ("What is the capital of Japan? Answer in one word.", "", "tokyo"),
    ("Weather in Mumbai right now?", "get_weather", {"city": "mumbai"}),
    ("Show my unfinished tasks", "list_todos", {}),
    (
        "Mujhe 20 minute mein paani peena yaad dilana",
        "set_reminder",
        {"text": ".*(?:paani|pani|water).*", "when": r"(?:in )?20 (?:minutes?|mins?)"},
    ),
    ("Please pause the music", "pause_media", {}),
    ("Show CPU, memory and battery usage", "get_system_status", {}),
    ("VS Code kholo", "open_app", {"name": r"(?:vs ?code|visual studio code|code)"}),
    ("Add a task to buy groceries", "add_todo", {"task": r".*grocer(?:y|ies).*"}),
    ("Answer only with the number. What is 17 times 6?", "", "102"),
    ("What is the output of Python len('Jarvis')? Return just the digit.", "", "6"),
    ("Mere reminders dikhao please", "list_reminders", {}),
    ("Look up the Wikipedia entry for Mumbai", "wikipedia_summary", {"topic": "mumbai"}),
    ("Agla gaana chalao", "next_track", {}),
    ("Open https://example.org in my browser", "open_url", {"url": r"https://example\.org/?"}),
    ("What time is it on this computer?", "get_time", {}),
    ("Show just the result of 45 minus 19, no units.", "", "26"),
    ("Do not open any apps. Reply with the single word ready.", "", "ready"),
]


def correct(value, tool, expected):
    if not tool:
        return isinstance(value, str) and value.strip(" .*!\n").casefold() == expected
    if not isinstance(value, tuple) or value[0] != tool:
        return False
    args = value[1]
    return args.keys() == expected.keys() and all(
        isinstance(args[k], str) and re.fullmatch(pattern, args[k].strip(), re.I)
        for k, pattern in expected.items()
    )


def run(client, model, repeats=1):
    info = client.show(model)
    brain = LLMBrain(model, client=client)
    registry = ToolRouter(ConversationMemory()).tools
    rows = []
    # Unload only this candidate so its first response includes model loading.
    client.generate(model=model, keep_alive=0)
    for _ in range(repeats):
        for question, name, expected in CASES:
            start = perf_counter()
            try:
                answer = brain.generate_response(
                    question, registry, "No saved context.", {"name": "", "language": "Hinglish"}
                )
            except ValueError:
                answer = "Invalid response"
            seconds = perf_counter() - start
            result = brain.last_response
            row = {
                "prompt": question,
                "passed": correct(answer, name, expected),
                "seconds": round(seconds, 3),
                "response": answer,
                "load_s": round(result.load_duration / 1e9, 3),
                "tokens_s": round(result.eval_count * 1e9 / max(1, result.eval_duration), 1),
            }
            rows.append(row)
            if len(rows) == 1:
                active = next(m for m in client.ps().models if m.model == model)
                usage = {
                    "model_bytes": active.size,
                    "vram_bytes": active.size_vram,
                    "digest": active.digest,
                }
            print(
                model,
                "PASS" if row["passed"] else "MISS",
                row["seconds"],
                ascii(answer)[:110],
                flush=True,
            )
    client.generate(model=model, keep_alive=0)
    return {
        "model": model,
        "quantization": info.details.quantization_level,
        **usage,
        "passed": sum(row["passed"] for row in rows),
        "total": len(rows),
        "first_s": rows[0]["seconds"],
        "warm_median_s": median(x["seconds"] for x in rows[1:]),
        "median_tokens_s": median(x["tokens_s"] for x in rows),
        "cases": rows,
    }


def winner(results):
    return max(results, key=lambda r: (r["passed"] / r["total"], -r["warm_median_s"]))["model"]


def benchmark(client, destination, repeats=1):
    results = []
    for name in MODELS:
        results.append(run(client, name, repeats))
        destination.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("Recommended:", winner(results))


if __name__ == "__main__":
    from ollama import Client

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=2)
    parser.add_argument("--output", type=Path, default=Path("data/benchmark.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    benchmark(Client(host="http://127.0.0.1:11434", timeout=180), args.output, args.repeats)
