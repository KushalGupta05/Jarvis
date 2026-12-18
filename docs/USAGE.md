# Jarvis user guide

[Project overview](../README.md) · [Commands](#try-these-commands) · [Voice controls](#speak-and-listen) · [Documents and screen](#ask-about-a-document-or-the-screen) · [Troubleshooting](#troubleshooting)

## Start and stop

Follow [Quick start](../README.md#quick-start) for a new installation. Double-click `run_jarvis.bat` to open the desktop panel or `run_text.bat` for a terminal session.

- **Quit completely** by pressing **Ctrl+Q** with the desktop panel focused. If it is hidden, right-click the Jarvis icon in the Windows system tray and choose **Quit Jarvis**. Look under **Show hidden icons** if necessary. In the terminal, type `exit` or `quit`.
- **Hide temporarily** with the **×** button. Click the floating waveform to bring Jarvis back. The reminder timer and optional wake detector keep running while hidden.
- **Prevent automatic launch** by opening **Settings** with **Ctrl+,**, clearing **Start in the tray when I sign in to Windows** and selecting **Save settings**. This affects the next sign-in. Use **Ctrl+Q** to end the current session.
- **Disable hands-free listening** by clearing **Listen for “Hey Jarvis”** in Settings and saving. The speaker icon only changes reply playback.

An active model request may finish while Jarvis shuts down. Ollama is a separate service. Quitting Jarvis leaves saved tasks, reminders and memory on disk. The visible conversation and current attachment are cleared.

## Updating an installation

Quit Jarvis before updating. Rerun `setup.bat` after pulling dependency changes. Check both model tags with `ollama list` and confirm **Settings → Ollama model**. Saved settings override defaults. Allow microphone access for desktop apps if you use voice input.

## Try these commands

| Try typing or saying | What Jarvis does |
| --- | --- |
| `System status` | Reports CPU, memory, disk and battery usage |
| `Add task prepare slides` · `My tasks` · `Complete task 1` | Keeps a local task list |
| `Remind me to stretch in 20 minutes` | Schedules a reminder using local time |
| `Kal subah 9 baje meeting yaad dilana` | Schedules a meeting reminder for tomorrow at 9 AM |
| `Mere reminders dikhao` · `Delete reminder 1` | Lists reminders or removes the selected reminder |
| `Chrome kholo` · `Agla gaana chalao` | Opens Chrome or skips a track immediately |
| `Open Chrome and search YouTube` | Opens YouTube directly in Chrome |
| `Open Chrome and search YouTube for guitar lessons` | Opens the YouTube results page in one step |
| `Chrome kholo aur YouTube pe Arijit Singh search karo` | Opens the requested search in Chrome |
| `Open Chrome and search for YouTube` | Shows Google results for YouTube in Chrome |
| `Add task revise phir my tasks` | Adds the task, then shows the updated list |
| `Search web for Python tutorials` | Sends a search query online and reads back results |
| `Create a Word document listing REST API courses` | Collects public course links and writes a new Word file under `outputs/` |
| `Screen: What does this error mean?` | Analyzes one image of the primary screen locally without a confirmation prompt |
| `Analyze whats going on in my screen` | Recognizes a screen question without needing the prefix |
| `Take a screenshot` | Saves a PNG under `screenshots/` |
| `Help` | Lists command examples |

Keep Jarvis running for timely reminder notifications. Overdue reminders appear on the next launch. The console checks between prompts. In Settings, **Start in the tray when I sign in to Windows** controls the current account's startup entry. At sign-in the waveform appears and the chat panel stays closed when the tray is available. A second launch normally opens the existing panel.

## Speak and listen

- Hold the microphone button or **Win+J**, then release to send. Manual recording stops at 60 seconds. If Windows intercepts the shortcut, choose **Ctrl+Space** or **Off**.
- For hands-free use, enable **Settings → Listen for “Hey Jarvis”** and save. This is off by default. When you see **Wake mic on**, say “Hey Jarvis”, pause until **Listening** appears, then speak. A brief silence sends the command. Jarvis stops after five seconds without speech or 20 seconds total. Detection pauses during replies and requests. Check transcribed names and times before relying on them.
- The speaker button toggles spoken replies. **Piper · Auto** uses Rohan for Devanagari text and Ryan for Latin text, including Romanized Hindi. Select a fixed voice or a Windows voice in Settings. Press **Esc** to stop playback.
- Use the small speaker beside any Jarvis response to read just that reply. Speech skips Markdown markers, divider lines, URLs and fenced code. Table rows include their column labels. Copy preserves the original Markdown.

## Ask about a document or the screen

- **Ctrl+O** or the paperclip opens a local PDF, DOCX, TXT or Markdown file. While the filename is visible, typed and spoken questions go to the document reader. Click the filename to detach. In the console, use `/attach "C:\Notes\report.pdf"`, then `Document: When is the deadline?` and `/detach`.
- The reader extracts text and Word tables, selects up to six excerpts and lists their labels. Summaries sample long documents. Check the cited passages for important details. Use text-based PDFs up to 250 pages or run OCR first. Limits are 20 MB and 250,000 extracted characters.
- Hide sensitive windows before asking “What's going on in my screen?” or “Meri screen pe kya chal raha hai?” You can also click the monitor or press **Ctrl+Shift+S**. Each screen question, typed or spoken, starts analysis without a confirmation prompt. Jarvis checks the local vision model, hides its panel and waveform, takes one primary-screen snapshot, and asks Qwen3.5 for an explanation. It skips capture if the model check fails. Install the model with `ollama pull qwen3.5:4b`.
- Ask “Search the web for Java release dates” while reading a file. The globe button keeps the document attached. Questions about current facts and the value of recognized training certificates can also look up public sources automatically. Use “document only” for local reading. The footer lists document excerpts and links to the web sources returned. Copy preserves full URLs.
- Jarvis uses the PC clock for date comparisons. A past course end date does not establish expiry. Public program information cannot authenticate an individual certificate. Automatic credential lookups use known public program names and issuer domains. For an unfamiliar subject, include a public topic after “Search web for”. Search providers receive the query, so keep personal details out of it.
- Both readers answer in a separate mode with no action tools. Their inputs and answers stay out of saved chat history. The screen reader keeps the image in memory only. Answers remain visible until you clear the chat or exit.

## Actions and privacy

Word exports use Word paragraphs, lists, headings, hyperlinks and tables. Jarvis reopens each generated package before saving it. A course list uses live search titles and excerpts, which can include catalogs. Check availability and costs with the providers. The text writer rejects unsupported formats such as PDF and PowerPoint.

Typed and spoken commands run immediately. A plan can contain two to five steps joined by `then` or `phir`. A reported error stops later steps. Earlier changes remain. Speech recognition errors can trigger an unintended action, especially with hands-free listening enabled.

An explicit Chrome request uses Chrome. Standalone YouTube and Google shortcuts use the default browser. Searches and live questions contact external services. Jarvis keeps the screen and attached document out of the action router.

Jarvis accepts these instructions directly from you. The model cannot supply the code, replacement text, keystrokes or deletion targets for them.

| Example | What happens |
| --- | --- |
| `Run Python: print(42)` · `Run PowerShell: Get-Date` | Executes the supplied code with your Windows permissions |
| `Type text hello` · `Press key ctrl+s` | Sends input to the active window |
| `Delete file "C:\Notes\old.txt"` · `Delete folder "C:\Notes\old"` | Requests removal through the Windows Recycle Bin |
| `Overwrite file "C:\Notes\draft.txt" with hello` | Replaces the file contents immediately |
| `Clear saved memory` | Erases conversations and preferences |

Only run code you trust. Commands can change files and use the internet. Closing an app can discard unsaved work. Creating a new file fails if the path already exists.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Enter / Shift+Enter | Send / insert a line break |
| Ctrl+, | Open settings |
| Ctrl+N | Clear the visible conversation and detach the document |
| Esc | Stop speech, go back or hide the panel |
| Ctrl+Q | Quit Jarvis |

## Local data and model selection

- Qwen3 4B Instruct handles ordinary chat, actions and document questions. Qwen3.5 4B handles images and serves as a fallback for chat on Ollama response errors. See the [hardware comparison](BENCHMARK.md) and [recorded responses](benchmark.json).
- `config.yaml` contains personal settings. See [config.example.yaml](../config.example.yaml) for defaults and optional folder tracking under `memory.watch`.
- `data/jarvis.db` holds tasks, reminders, preferences and remembered chats. **Remember conversations and preferences** controls saving and recall. **Find related conversations and passages** enables local MiniLM matching across up to 250 recent turns and attached documents. Keyword matching is available when the model is missing.
- **Clear saved memory** immediately removes conversations and preferences. It keeps reminders and tasks. Earlier Chroma archives stay on disk outside active recall. To include an old archive in clearing, install `requirements-memory.txt` first.
- Audio stays in memory. Transcribed chat follows the same memory setting as typed chat. Web searches, weather, media links and other online tools contact external services. Use local Ollama models only.
- Model weights are excluded from Git. Setup verifies downloaded assets against SHA-256 hashes. Review the [openWakeWord pretrained model terms](https://github.com/dscripka/openWakeWord#license) for the noncommercial wake detector and the [Piper voice model cards](https://huggingface.co/rhasspy/piper-voices/tree/main) before redistribution.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Jarvis reappears at sign-in | Disable startup and save in Settings. Closing the panel only hides it. |
| The panel will not open | Run `.\venv\Scripts\python.exe main.py` from the project folder to see startup errors. |
| Ollama is online but chat fails | Run `ollama list` and compare the tags with the selected model. A responding server can still lack the requested model. |
| The screen reader reports a missing model | Install it with `ollama pull qwen3.5:4b`. A model check happens before capture. |
| An attached PDF has no readable text | Run OCR on a scanned copy, then attach the resulting text-based PDF. |
| A desktop command answers as a document question | Click the attached filename to detach it and resend the command. |
| A search yields no sources | Check connectivity and try a specific public topic. Course catalogs and search results change over time. |
| Word reports unreadable content in an older export | Preserve the original. Regenerate the document with the current exporter using a new filename. Changing the extension alone cannot convert Markdown to Word. |

### Ollama connection

The header checks the local service at launch, after requests and every 20 seconds. **Ollama online** means the service responded. When it is offline, the next model request tries to start the installed Windows `ollama.exe serve` on loopback with cloud features disabled and retries once. This applies to chat, screen questions and documents. The service can remain available after Jarvis exits. If Ollama is installed outside the usual Windows folders, start it manually. Jarvis never downloads missing Ollama models on its own. The default endpoint is `127.0.0.1:11434`. The first response after loading or switching models can take longer.

### Developer checks

Run the [automated checks](../README.md#development) first. They use temporary databases, simulated model replies and an offscreen Qt panel.

- For a local chat check, run `.\venv\Scripts\python.exe test_llm.py`.
- To check the hotkey without recording audio, run `.\venv\Scripts\python.exe test_keys.py`.
- For a live vision check, run `.\venv\Scripts\python.exe check_vision.py`. It launches an isolated Jarvis session and a sample window with a random build number. It captures only that generated window, checks for one capture and verifies that the model identifies the number and build failure. This check requires Pillow support for the Windows `window` parameter.
