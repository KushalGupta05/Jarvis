# Changelog

[Project overview](README.md) · [User guide](docs/USAGE.md) · [Commit history](https://github.com/KushalGupta05/Jarvis/commits/main/)

## 18 December 2026

### Documentation

- Added side-by-side desktop screenshots using sample data, a quick start and instructions for quitting Jarvis or disabling automatic startup.
- Moved the detailed command reference, privacy notes and troubleshooting steps to the [user guide](docs/USAGE.md).

### Word documents

- Fixed unreadable Word exports caused by saving Markdown with a `.docx` extension. The writer now builds an Office Open XML package, checks ZIP integrity and reopens the document before saving. [`a0cf0ef`](https://github.com/KushalGupta05/Jarvis/commit/a0cf0ef7453b4cd1175b404e1bc3f0a826e6575b)
- Added formatted headings, lists, links and tables. Course-list requests use live search results and save a new file under `outputs/`. Existing exports are preserved. [`a0cf0ef`](https://github.com/KushalGupta05/Jarvis/commit/a0cf0ef7453b4cd1175b404e1bc3f0a826e6575b)

### Document research and screen reading

- Added local date context, calendar comparisons for course dates, public web lookup with attached documents and clickable source links. The globe button keeps the attachment open. [`390af34`](https://github.com/KushalGupta05/Jarvis/commit/390af34eb1fd0a4d5408dcb50fadb0bfa8eda57e)
- Separated course completion from expiry and individual verification. Recognized program lookups use public search terms. The phrase `document only` keeps a reading request local. [`390af34`](https://github.com/KushalGupta05/Jarvis/commit/390af34eb1fd0a4d5408dcb50fadb0bfa8eda57e)
- Changed screen questions to take one temporary snapshot immediately. The dedicated screenshot command still saves a PNG. [`3b5842b`](https://github.com/KushalGupta05/Jarvis/commit/3b5842ba94ac19d66bf0c0d11ef15ef4fec3effc)
- Added natural English and Hinglish screen requests, model availability checks, and a retry when the local Ollama service is offline. [`98df23b`](https://github.com/KushalGupta05/Jarvis/commit/98df23b04e9eca243b0aef55b397005705364872)

### Commands and voice

- Removed the Review action queue, confirmation cards and shortcut approval setting. Typed and spoken requests run immediately. Multi-step commands stop after a reported failure. [`390af34`](https://github.com/KushalGupta05/Jarvis/commit/390af34eb1fd0a4d5408dcb50fadb0bfa8eda57e)
- Moved code execution, keystrokes, file deletion, overwrites and memory clearing to direct user commands. File deletion uses the Windows Recycle Bin. [`390af34`](https://github.com/KushalGupta05/Jarvis/commit/390af34eb1fd0a4d5408dcb50fadb0bfa8eda57e)
- Fixed combined Chrome and YouTube searches losing their destination. Updated speech playback to skip Markdown syntax, links, source footers and fenced code. [`7429099`](https://github.com/KushalGupta05/Jarvis/commit/7429099e58eca6fb5f19f4b05c57e4201a8e622b)

### Models and desktop features

- Added a [local model comparison](docs/BENCHMARK.md), selected Qwen3 4B Instruct for text, and added Qwen3.5 4B for screen reading. Introduced hands-free activation, local voices, semantic retrieval and document questions. [`3b9326a`](https://github.com/KushalGupta05/Jarvis/commit/3b9326ae0556ff3c9e8dac7155f843f996c75a11)
- Improved file target checks and compact-screen layouts for the original review workflow. The later command update removed that workflow. [`61cd7a9`](https://github.com/KushalGupta05/Jarvis/commit/61cd7a935f050aac08889150fb8a924c020d2102)
- Introduced the floating Windows panel, console, local voice interface, tasks, reminders, memory and desktop tools. [`8d767f0`](https://github.com/KushalGupta05/Jarvis/commit/8d767f0dc4a2ad9b92b60a4c02e8756657dcb8f2)

### Verification

At [`a0cf0ef`](https://github.com/KushalGupta05/Jarvis/commit/a0cf0ef7453b4cd1175b404e1bc3f0a826e6575b), 117 local tests passed. The [Windows CI run](https://github.com/KushalGupta05/Jarvis/actions/runs/50287261224) passed on Python 3.11 and 3.14. Separate integration checks covered a generated PDF with live web lookup, one test-window capture, and a generated course document opened in Microsoft Word.
