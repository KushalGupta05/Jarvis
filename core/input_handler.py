"""Hold-to-talk input. Audio stays in memory and expires after transcription."""

import ctypes
import sys
import time


def hotkey_down(shortcut):
    if sys.platform != "win32" or shortcut == "off":
        return False
    pressed = ctypes.windll.user32.GetAsyncKeyState
    if shortcut == "ctrl+space":
        return bool(pressed(0x11) & pressed(0x20) & 0x8000)
    return bool((pressed(0x5B) | pressed(0x5C)) & pressed(0x4A) & 0x8000)


def record_audio(held):
    import numpy as np
    import sounddevice as sd

    blocks = []

    def receive(indata, frames, timing, status):
        blocks.append(indata[:, 0].copy())

    with sd.InputStream(samplerate=16000, channels=1, dtype="float32", callback=receive):
        deadline = time.monotonic() + 60
        while held() and time.monotonic() < deadline:
            time.sleep(0.03)
    if not blocks or sum(map(len, blocks)) < 4000:
        return None
    return np.concatenate(blocks)
