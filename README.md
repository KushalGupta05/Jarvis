# Jarvis

Jarvis is a floating Windows assistant that understands English and Hinglish. Talk to it, manage a to-do list, set reminders, or ask about a document or your screen. It runs the language, speech and search models on your PC.

<p align="center">
  <img src="docs/jarvis.png" width="390" alt="Jarvis home panel with voice, document and screen controls">
</p>

## Start Jarvis

**Already installed?** Double-click **run_jarvis.bat**. Click the floating waveform to reopen the panel. Right-click the tray icon to quit. For the terminal version, run **run_text.bat**.

**First install** needs Windows 10 or 11, 64-bit Python 3.11 or newer on PATH and [Ollama for Windows](https://ollama.com/download/windows). Start Ollama and run these commands in PowerShell from the project folder.

```powershell
.\setup.bat
ollama pull qwen3:4b-instruct
ollama pull qwen3.5:4b
.\run_jarvis.bat
```

Setup creates a virtual environment and downloads the wake detector, two voices and MiniLM. The first dictation also downloads Whisper small if needed. Allow microphone access for desktop apps in Windows. For a smaller installation without speech input and neural speech, run `.\setup.bat --light`. The task list, reminders and system status work without Ollama.

For an existing installation, rerun setup, pull both models and check **Settings → Ollama model**. Your saved configuration overrides new defaults. Jarvis connects to `127.0.0.1:11434`. Use `ollama list` to check the exact tags. The first request or a switch between models may take longer.

The header checks the local service at launch, after requests and every 20 seconds. **Ollama online** means the service responded. When it is offline, the next model request tries to start the installed Windows `ollama.exe serve` on loopback with cloud features disabled and retries once. This applies to chat, screen questions and documents. The service can remain available after Jarvis exits. If Ollama is installed outside the usual Windows folders, start it manually. Jarvis never downloads missing Ollama models on its own.

## Try these commands

| Try typing or saying | What Jarvis does |
| --- | --- |
| `System status` | Reports CPU, memory, disk and battery usage |
| `Add task prepare slides` · `My tasks` · `Complete task 1` | Keeps a local task list |
| `Remind me to stretch in 20 minutes` | Schedules a reminder using local time |
| `Kal subah 9 baje meeting yaad dilana` | Schedules a meeting reminder for tomorrow at 9 AM |
| `Mere reminders dikhao` · `Delete reminder 1` | Lists reminders or asks before removing one |
| `Chrome kholo` · `Agla gaana chalao` | Opens Chrome or skips a track immediately |
| `Open Chrome and search YouTube` | Opens YouTube directly in Chrome |
| `Open Chrome and search YouTube for guitar lessons` | Opens the YouTube results page in one step |
| `Chrome kholo aur YouTube pe Arijit Singh search karo` | Opens the requested search in Chrome |
| `Open Chrome and search for YouTube` | Shows Google results for YouTube in Chrome |
| `Add task revise phir my tasks` | Shows both steps and waits for your approval |
| `Search web for Python tutorials` | Sends a search query online and reads back results |
| `Screen: What does this error mean?` | Analyzes one image of the primary screen locally without a confirmation prompt |
| `Analyze whats going on in my screen` | Recognizes a screen question without needing the prefix |
| `Take a screenshot` | Asks to **save** a PNG under `screenshots/` |
| `Pending actions` · `Help` | Lists outstanding reviews or command examples |

Keep Jarvis running for timely reminder notifications. Overdue reminders appear on the next launch. The console checks between prompts. In Settings, **Start in the tray when I sign in to Windows** controls the current account's startup entry. At sign-in the waveform appears and the chat panel stays closed when the tray is available. A second launch normally opens the existing panel.

### Speak and listen

- Hold the microphone button or **Win+J**, then release to send. Manual recording stops at 60 seconds. If Windows intercepts the shortcut, choose **Ctrl+Space** or **Off**.
- For hands-free use, enable **Settings → Listen for “Hey Jarvis”** and save. This is off by default. When you see **Wake mic on**, say “Hey Jarvis”, pause until **Listening** appears, then speak. A brief silence sends the command. Jarvis stops after five seconds without speech or 20 seconds total. Detection pauses during replies and requests. Check transcribed names and times before relying on them.
- The speaker button toggles spoken replies. **Piper · Auto** uses Rohan for Devanagari text and Ryan for Latin text, including Romanized Hindi. Select a fixed voice or a Windows voice in Settings. Press **Esc** to stop playback.
- Use the small speaker beside any Jarvis response to read just that reply. Speech skips Markdown markers, divider lines, URLs and fenced code. Table rows include their column labels. Copy preserves the original Markdown.

### Ask about a document or the screen

- **Ctrl+O** or the paperclip opens a local PDF, DOCX, TXT or Markdown file. While the filename is visible, typed and spoken questions go to the document reader. Click the filename to detach. In the console, use `/attach "C:\Notes\report.pdf"`, then `Document: When is the deadline?` and `/detach`.
- The reader extracts text and Word tables, selects up to six excerpts and lists their labels. Summaries sample long documents. Check the cited passages for important details. Use text-based PDFs up to 250 pages or run OCR first. Limits are 20 MB and 250,000 extracted characters.
- Hide sensitive windows before asking “What's going on in my screen?” or “Meri screen pe kya chal raha hai?” You can also click the monitor or press **Ctrl+Shift+S**. Each screen question, typed or spoken, starts analysis without a confirmation prompt. Jarvis checks the local vision model, hides its panel and waveform, takes one primary-screen snapshot, and asks Qwen3.5 for an explanation. It skips capture if the model check fails. Install the model with `ollama pull qwen3.5:4b`.
- Both readers answer in a separate mode with no action tools. Their inputs and answers stay out of saved chat history. The screen reader keeps the image in memory only. Answers remain visible until you clear the chat or exit.

### Review actions

Explicit app, media and search shortcuts run without confirmation for both typing and speech. Internet searches send the requested terms to the search provider. Enable **Settings → Ask before app, search and media shortcuts** to review them first. A combined Chrome search uses one browser launch and at most one prompt.

Instant launches use known install locations for Chrome, Notepad, Calculator, VS Code and Spotify. An explicit Chrome request uses Chrome. Standalone YouTube and Google shortcuts use the default browser. Model-selected app launches, arbitrary URLs, file tools, saving screenshots and code still require approval.

Join two to five commands using `then` or `phir`. Review the plan first. Jarvis asks again before sensitive steps such as app control, file operations, web tools, code execution and memory clearing. Check the arguments before selecting **Confirm**. Approvals expire after five minutes, work once and disappear on exit. Cancelling stops subsequent steps. Earlier changes remain. Removing a directory requires two approvals.

Use the buttons or type `confirm action ABC123` or `cancel action ABC123` with the displayed ID. Voice input and model output cannot approve actions. **Approved Python and PowerShell run with your Windows permissions.** They can change files and access the internet. Closing an app may discard unsaved work.

| Shortcut | Action |
| --- | --- |
| Enter / Shift+Enter | Send / insert a line break |
| Ctrl+, | Open settings |
| Ctrl+N | Clear the visible conversation and detach the document |
| Esc | Stop speech, go back or hide the panel |
| Ctrl+Q | Quit Jarvis |

## Local data and model selection

- Qwen3 4B Instruct handles ordinary chat, actions and document questions. Qwen3.5 4B handles images and serves as a fallback for chat on Ollama response errors. See the [hardware comparison](docs/BENCHMARK.md) and [recorded responses](docs/benchmark.json).
- `config.yaml` contains personal settings. See [config.example.yaml](config.example.yaml) for defaults and optional folder tracking under `memory.watch`.
- `data/jarvis.db` holds tasks, reminders, preferences and remembered chats. **Remember conversations and preferences** controls saving and recall. **Find related conversations and passages** enables local MiniLM matching across up to 250 recent turns and attached documents. Keyword matching is available when the model is missing.
- **Clear saved memory** removes conversations and preferences after review. It keeps reminders and tasks. Earlier Chroma archives stay on disk outside active recall. To include an old archive in clearing, install `requirements-memory.txt` first.
- Audio stays in memory. Transcribed chat follows the same memory setting as typed chat. Web searches, weather, media links and other online tools contact external services. Use local Ollama models only.
- Model weights are excluded from Git. Setup verifies downloaded assets against SHA-256 hashes. Review the [openWakeWord pretrained model terms](https://github.com/dscripka/openWakeWord#license) for the noncommercial wake detector and the [Piper voice model cards](https://huggingface.co/rhasspy/piper-voices/tree/main) before redistribution.

## Development

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe -m pip install ruff==0.17.8
.\venv\Scripts\ruff.exe check .
.\venv\Scripts\ruff.exe format --check .
```

Tests run Qt offscreen using temporary databases and simulated model replies. Run `.\venv\Scripts\python.exe main.py` to see startup errors. For a local model check, run `.\venv\Scripts\python.exe test_llm.py`. To verify the hotkey without recording audio, run `.\venv\Scripts\python.exe test_keys.py`.

For an end-to-end Windows vision check with the actual local model, run `.\venv\Scripts\python.exe check_vision.py`. This opens a temporary Jarvis session and a generated window with a random build number. The test clicks the monitor button, verifies a single capture without a prompt, restricts Windows capture to the generated window and checks the model's answer for the number and failure. Use a recent Pillow with the Windows `window` parameter.
