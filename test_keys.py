"""Check the selected shortcut without opening the microphone."""

import time

from core.config import load_config
from core.input_handler import hotkey_down


def main():
    key = load_config()["stt"]["hotkey"].lower()
    if key == "off":
        print("Voice shortcut is disabled in Settings.")
        return
    print(f"Hold {key} within 15 seconds.")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if hotkey_down(key):
            print("Shortcut detected.")
            return
        time.sleep(0.05)
    print("No shortcut detected.")


if __name__ == "__main__":
    main()
