# Jarvis

A floating Windows assistant for checking your PC, keeping track of tasks, and talking to a local model. Type a command or hold the microphone to speak. Jarvis understands Hinglish by default, and you can set the reply language in Settings.

<p align="center">
  <img src="docs/jarvis.png" width="390" alt="Jarvis home panel with microphone, shortcuts for system status, tasks, reminders and web search">
</p>

## Get started

Use Windows 10 or 11 with 64-bit Python 3.11 or newer on PATH. From PowerShell in this folder, run

```powershell
.\setup.bat
.\run_jarvis.bat
```

The installer creates a local virtual environment. For a smaller install without microphone input, use `.\setup.bat --light`. The panel and task lists work without a model. For a terminal session, run `.\run_text.bat`.

**Try it first.** Click **My tasks** and add an item, or type `Remind me to stretch in 20 minutes`. Close the panel with Esc. The floating waveform brings it back. Right-click the tray icon to quit.

### Add local AI

Install [Ollama for Windows](https://ollama.com/download/windows), start it and download a model.

```powershell
ollama pull qwen2.5
```

If you already have a model, enter its exact name in **Settings → Ollama model**. Jarvis talks to the local service at `127.0.0.1:11434`. The optional fallback defaults to `llama3.2` and must also be installed if you want to use it. Choose local models for offline use.

### Talk and listen

Hold the mic button or **Win+J** while speaking. Release to send. The first transcription downloads the configured faster-whisper model. Later transcriptions use the cached model. Recording stops at 60 seconds. For systems where Windows intercepts the shortcut, choose **Ctrl+Space** or **Off** in Settings.

The speaker button reads replies using an installed Windows voice. Speech output starts muted on a new installation. Press Esc while Jarvis is speaking to stop playback.

## Commands

| Try typing | What happens |
| --- | --- |
| `System status` | Show time, CPU, memory, disk and battery readings |
| `Add task prepare slides` | Save a task to this PC |
| `My tasks` · `Complete task 1` | List or complete tasks by ID |
| `Remind me to call home tomorrow at 9am` | Schedule a local reminder |
| `My reminders` · `Delete reminder 1` | Review reminders or request removal |
| `Search web for Python tutorials` | Send the query to web search |
| `Take a screenshot` | Review the request before capturing your screen |
| `Pending actions` | List unexpired approvals |
| `Help` | Show local command examples |

All of these commands bypass Ollama. Web search requires internet access. Free-form chat, PC controls, file operations and code requests use the model. Reminders use local time. Keep the desktop app running for timed notifications. Overdue reminders appear on the next launch. The console checks reminders between prompts.

| Shortcut | Action |
| --- | --- |
| Enter / Shift+Enter | Send / insert a line break |
| Ctrl+, | Open settings |
| Ctrl+N | Clear the visible conversation |
| Esc | Stop speech, go back, or hide |
| Ctrl+Q | Quit Jarvis |

Drag the waveform or the panel header to move it.

## Review actions before running them

Jarvis displays the requested tool and its arguments before running code, accessing files, controlling the desktop, opening web links or clearing memory. Check every argument before selecting **Confirm**. Approvals expire after five minutes, work once, and disappear when the app exits. Deleting a directory requires two approvals. In the console, type `confirm action ABC123` or `cancel action ABC123` with the ID shown. Voice and model output cannot approve actions.

**Approved Python and PowerShell run with your account's permissions.** They can change files and access the internet. The approval prompt does not isolate them. Closing an app may discard unsaved work.

## Local data

- Settings are saved in `config.yaml` when you change them. [config.example.yaml](config.example.yaml) shows the defaults and advanced options.
- Tasks, reminders, preferences and remembered chats live in `data/jarvis.db`. Disable memory to pause chat history and recall. **Clear saved memory** erases conversations and preferences after confirmation, keeping tasks and reminders.
- Audio is processed in memory. Web queries, links, weather and other online tools contact external services. Screenshots are saved under `screenshots/`.
- Optional semantic recall uses the existing `data/chroma` archive. Install `requirements-memory.txt` into the same virtual environment and set `memory.semantic` to `true`. The embedding model may download on first use. The same optional package is needed to clear an existing Chroma archive.
- Folder tracking is off by default. Add selected folder paths under `memory.watch` to include recently edited filenames in model context.
- Earlier configurations with Edge TTS voices still load. Select a Windows voice in Settings. Old audio files and Chroma archives stay on disk and are excluded from Git.

## Development

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe -m pip install ruff==0.17.8
.\venv\Scripts\ruff.exe check .
.\venv\Scripts\ruff.exe format --check .
```

Tests run Qt offscreen, create isolated databases and use simulated model replies. To see startup errors from the desktop app, run `.\venv\Scripts\python.exe main.py` in PowerShell.

Two optional checks run only when launched directly. Run `.\venv\Scripts\python.exe test_keys.py` to check the shortcut without recording. Run `.\venv\Scripts\python.exe test_llm.py` to see how the installed model handles an app-launch request without executing it.
