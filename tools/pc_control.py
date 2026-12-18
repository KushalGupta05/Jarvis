import ctypes
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil

from core.config import ROOT

# Prefer known installation paths before using Start menu search.
PROGRAMS = {
    "chrome": [
        (root, "Google/Chrome/Application/chrome.exe")
        for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
    ],
    "calculator": [("SystemRoot", "System32/calc.exe")],
    "notepad": [("SystemRoot", "System32/notepad.exe")],
    "Visual Studio Code": [
        ("LOCALAPPDATA", "Programs/Microsoft VS Code/Code.exe"),
        ("ProgramFiles", "Microsoft VS Code/Code.exe"),
    ],
    "Spotify": [("APPDATA", "Spotify/Spotify.exe")],
}


def installed_app(name):
    for root, relative in PROGRAMS.get(name, ()):
        if base := os.environ.get(root):
            path = Path(base) / relative
            if path.is_absolute() and path.is_file():
                return path
    return None


def launch_installed(path, url=None):
    """Supply at most one generated web destination as a single argument."""
    args = [str(path)]
    if url:
        args.append(url)
    subprocess.Popen(args, shell=False)


def open_app(name):
    if path := installed_app(name):
        launch_installed(path)
        return f"Opened {name}."
    if not re.fullmatch(r"[\w][\w .+-]{0,79}", name) or " -" in name:
        raise ValueError("Use an app name without commands or launch arguments.")
    import pyautogui

    pyautogui.press("win")
    time.sleep(0.5)
    pyautogui.write(name)
    time.sleep(0.5)
    pyautogui.press("enter")
    return f"Opened {name}"


def close_app(name):
    closed = 0
    name_lower = name.strip().casefold().removesuffix(".exe")
    if not name_lower:
        raise ValueError("Enter an exact process name.")
    for proc in psutil.process_iter(["name"]):
        try:
            if (
                proc.info["name"]
                and name_lower == proc.info["name"].casefold().removesuffix(".exe")
                and proc.pid != os.getpid()
            ):
                proc.kill()
                closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return f"Closed {closed} instances matching {name}"


def type_text(text):
    import pyautogui

    pyautogui.write(text, interval=0.01)
    return "Typed text"


def press_key(key):
    import pyautogui

    # split by +, e.g., 'ctrl+c'
    keys = key.split("+")
    pyautogui.hotkey(*[k.strip() for k in keys])
    return f"Pressed {key}"


def take_screenshot():
    import pyautogui

    folder = ROOT / "screenshots"
    folder.mkdir(exist_ok=True)
    filename = str(folder / f"screenshot_{time.time_ns()}.png")
    pyautogui.screenshot(filename)
    return f"Screenshot saved to {os.path.abspath(filename)}"


def get_running_apps(limit=20):
    apps = []
    seen = set()
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info.get("name")
            if not name or name in seen:
                continue
            seen.add(name)
            apps.append(name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    apps = sorted(apps)[: int(limit)]
    return "Running apps/processes:\n" + "\n".join(apps)


def get_system_status():
    cpu = psutil.cpu_percent(interval=0.5)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(os.getcwd())
    battery = psutil.sensors_battery()
    battery_text = "Battery: unavailable"
    if battery:
        plugged = "plugged in" if battery.power_plugged else "on battery"
        battery_text = f"Battery: {battery.percent:.0f}% ({plugged})"
    return (
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"CPU: {cpu:.0f}%\n"
        f"Memory: {memory.percent:.0f}% used\n"
        f"Disk: {disk.percent:.0f}% used\n"
        f"{battery_text}"
    )


def get_time():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def lock_screen():
    ctypes.windll.user32.LockWorkStation()
    return "Locked the screen."


def pause_media():
    import pyautogui

    pyautogui.press("playpause")
    return "Toggled media playback."


def next_track():
    import pyautogui

    pyautogui.press("nexttrack")
    return "Skipped to the next track."


def previous_track():
    import pyautogui

    pyautogui.press("prevtrack")
    return "Went back to the previous track."
