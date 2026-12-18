"""Called only by approved requests in the tool router."""

import subprocess
import sys


def _run(argv):
    result = subprocess.run(
        argv,
        check=False,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    output = "\n".join(filter(None, [result.stdout.strip(), result.stderr.strip()]))
    return f"Exit code {result.returncode}\n{output[:2000]}".strip()


def run_terminal(command):
    return _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command])


def run_python(code):
    return _run([sys.executable, "-c", code])
