# Jarvis for Windows

A desktop assistant for English and Hinglish. Ask a question by voice or text, set a reminder, look up a public source, or get help with the document or error in front of you.

[Quick start](#quick-start) · [How to quit](#quitting-jarvis) · [User guide](docs/USAGE.md) · [Model benchmarks](docs/BENCHMARK.md) · [Changelog](CHANGELOG.md) · [Windows CI](https://github.com/KushalGupta05/Jarvis/actions/workflows/test.yml)

<p align="center">
  <img src="docs/jarvis.png" width="42%" alt="Jarvis home panel with voice input, tasks, reminders and web search">
  &nbsp;&nbsp;
  <img src="docs/commands.png" width="42%" alt="Jarvis adds a task, lists it and schedules a Hinglish reminder for tomorrow at 9 AM">
</p>

Jarvis runs speech recognition and language models on your PC. Common commands such as `My tasks` work even when Ollama is offline. Web searches, weather and online destinations use an internet connection.

## Quick start

Use **Windows 10 or 11** with **64-bit Python 3.11+** on your PATH. Install [Ollama for Windows](https://ollama.com/download/windows) for AI features. Run the commands below in PowerShell. If you already have the repository, open its folder and start with `.\setup.bat`.

```powershell
git clone https://github.com/KushalGupta05/Jarvis.git
Set-Location Jarvis
.\setup.bat
ollama pull qwen3:4b-instruct
ollama pull qwen3.5:4b
.\run_jarvis.bat
```

Setup creates a virtual environment and downloads the wake detector, voices and MiniLM. The first dictation may download Whisper. For a smaller installation without dictation or neural speech, use `.\setup.bat --light` instead of the full setup.

Type `System status` to test local commands. Then try `Open Chrome and search YouTube for guitar lessons` or attach a text-based PDF with **Ctrl+O** and ask a question.

## Quitting Jarvis

| Goal | How |
| --- | --- |
| Open the desktop app | Double-click `run_jarvis.bat`. Click the floating waveform to reopen a hidden panel. |
| Hide the panel | Click **×**. Reminders and any enabled wake listening continue in the background. |
| Quit Jarvis | Focus the panel and press **Ctrl+Q**, or right-click the Jarvis tray icon near the Windows clock and select **Quit Jarvis**. |
| Disable automatic startup | Open **Settings** with **Ctrl+,**, clear **Start in the tray when I sign in to Windows**, then select **Save settings**. |
| Use the terminal | Run `.\run_text.bat`. Type `exit` or `quit` to close the console session. |

Quitting stops reminder checks until the next launch. An in-progress model call may take a moment to finish. Ollama runs separately and may stay active after Jarvis exits.

## What you can do

| Try this | What happens |
| --- | --- |
| `Add task review the API tests then my tasks` | Runs two steps in order and shows the updated task list. |
| `Kal subah 9 baje project demo yaad dilana` | Schedules a reminder for tomorrow at 9 AM, using local time. |
| `Chrome kholo aur YouTube pe Arijit Singh search karo` | Opens the requested YouTube results in Chrome with one launch. |
| `Screen: What does this error mean?` | Uses Qwen3.5 to interpret one temporary snapshot of the primary display. |
| `Search web for Java release dates` | Looks up public sources and keeps any attached document open. |
| `Create a Word document listing REST API courses` | Saves a validated `.docx` with live search links under `outputs/`. |

Hold **Win+J** or the microphone button and release to send. Enable **Listen for “Hey Jarvis”** in Settings for hands-free use. The speaker button controls spoken replies. Press **Esc** to stop playback.

Attach a PDF, DOCX, TXT or Markdown file. Ask for a summary or a specific detail, then check the excerpt references. Include `document only` to keep the question local. Click the filename to detach before sending desktop commands.

> [!IMPORTANT]
> Typed and spoken actions run immediately. Explicit Python and PowerShell commands run with your Windows permissions. Only run trusted code and check what is visible before requesting screen analysis. See [actions and privacy](docs/USAGE.md#actions-and-privacy) for details.

## How it works

The [desktop worker](ui/workers.py) transcribes speech or accepts text, then sends both through the [same assistant](core/assistant.py). Python handles common commands directly. For other requests, Ollama can propose a structured tool call. The [router](tools/__init__.py) checks the tool name and arguments before execution. Document and screen answers use a separate read-only path.

| Component | Implementation |
| --- | --- |
| Desktop and voice | PyQt6, faster-whisper, openWakeWord, Piper and Windows speech |
| Chat and vision | Local Ollama service, Qwen3 4B Instruct for text and Qwen3.5 4B for images |
| Memory and retrieval | SQLite, MiniLM via ONNX Runtime, keyword fallback |
| Documents and research | pypdf, python-docx, DDGS, Requests and Beautiful Soup |

### Why two models

On a Ryzen 7 7840HS laptop with 16 GB RAM and an RTX 3050 with 6 GB VRAM, Qwen3 4B Instruct matched **36 of 40** expected responses with a **0.578 s** median warm response time. Qwen3.5 4B matched **32 of 40** with a **0.637 s** median and supports images.

The [recorded comparison](docs/BENCHMARK.md) used 20 short prompts twice per model and an earlier tool set. The scores apply to those responses only. End-to-end actions, document accuracy and screen reading need separate tests.

## Development

Run these checks after setup. [GitHub Actions](.github/workflows/test.yml) runs them on Windows with Python 3.11 and 3.14.

```powershell
.\venv\Scripts\python.exe -m pip install ruff==0.17.8
.\venv\Scripts\ruff.exe check .
.\venv\Scripts\ruff.exe format --check .
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

See the [user guide](docs/USAGE.md) for configuration, voice controls, data storage and troubleshooting. [Recent changes](CHANGELOG.md) link to the implementation commits.
