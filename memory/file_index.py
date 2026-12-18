"""Watch only folders explicitly configured by the user."""

from collections import deque
from pathlib import Path
from threading import Lock

_recent = deque(maxlen=20)
_lock = Lock()


def start_watchdog(directories):
    paths = [Path(name).expanduser() for name in directories if name.strip()]
    if not paths:
        return None
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    class RecentFiles(FileSystemEventHandler):
        def on_modified(self, event):
            if not event.is_directory:
                with _lock:
                    if event.src_path in _recent:
                        _recent.remove(event.src_path)
                    _recent.appendleft(event.src_path)

    observer = Observer()
    for path in paths:
        if path.is_dir():
            observer.schedule(RecentFiles(), str(path), recursive=True)
    observer.start()
    return observer


def get_recent_files():
    with _lock:
        return "\n".join(list(_recent)[:10]) or "No recently modified files."
