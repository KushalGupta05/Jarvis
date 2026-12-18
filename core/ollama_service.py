"""Recover a stopped local Ollama service without modifying Windows startup settings."""

import json
import os
import subprocess
import threading
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

HOST = "127.0.0.1"
PORT = 11434
ENDPOINT = f"http://{HOST}:{PORT}"
_LOCK = threading.Lock()
_process = None


class LocalModelError(RuntimeError):
    """A local AI request could not run. Show the remedy to the user."""


def installation():
    # Never search the working directory or execute an arbitrary command from PATH.
    for key, folder in (("LOCALAPPDATA", "Programs/Ollama"), ("ProgramFiles", "Ollama")):
        if root := os.environ.get(key):
            path = Path(root) / folder / "ollama.exe"
            if path.is_absolute() and path.is_file():
                return path
    return None


def ready():
    connection = HTTPConnection(HOST, PORT, timeout=0.5)
    try:
        connection.request("GET", "/api/version")
        response = connection.getresponse()
        info = json.loads(response.read(4096))
        return response.status == 200 and isinstance(info, dict) and bool(info.get("version"))
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        connection.close()


def start_local():
    global _process
    with _LOCK:
        if ready():
            return
        path = installation()
        if path is None:
            raise LocalModelError(
                "I couldn't find Ollama in its Windows installation folders. "
                "Install Ollama or start it manually, then retry."
            )
        if _process is None or _process.poll() is not None:
            try:
                _process = subprocess.Popen(
                    [str(path), "serve"],
                    cwd=path.parent,
                    env={**os.environ, "OLLAMA_HOST": f"{HOST}:{PORT}", "OLLAMA_NO_CLOUD": "1"},
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError as exc:
                raise LocalModelError(f"Windows couldn't start Ollama. {exc}") from exc
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if ready():
                return
            if _process.poll() is not None:
                break
            time.sleep(0.25)
        raise LocalModelError(
            f"Ollama did not respond at {ENDPOINT} after startup. Open Ollama and run "
            "‘ollama list’ to check the service, then retry."
        )
