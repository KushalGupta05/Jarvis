"""Opt-in Windows sign-in launch. Only manage this installation's own entry."""

import os
import subprocess
import sys
from pathlib import Path

from core.config import ROOT

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "JarvisDesktopAssistant"


def command():
    python = Path(sys.executable).with_name("pythonw.exe")
    return subprocess.list2cmdline([str(python), str(ROOT / "main.py"), "--startup"])


def current():
    if os.name != "nt":
        return ""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            return winreg.QueryValueEx(key, NAME)[0]
    except FileNotFoundError:
        return ""


def enabled():
    return current() == command()


def set_enabled(enable):
    import winreg

    old = current()
    if old and old != command():
        raise OSError("A different Jarvis installation already uses this startup entry.")
    if enable == bool(old):
        return
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        else:
            winreg.DeleteValue(key, NAME)
