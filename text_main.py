from core.assistant import Assistant
from core.config import load_config
from memory import database, file_index
from tools.reminders import pop_due_reminders


def main():
    config = load_config()
    database.init_db()
    assistant = Assistant(config)
    observer = file_index.start_watchdog(config["memory"]["watch"])
    print("Jarvis  /  Type help for local commands or exit to quit.")
    try:
        while True:
            for row in pop_due_reminders():
                print(f"Reminder: {row['text']}")
            text = input(f"\n{config['user']['name'] or 'You'} > ").strip()
            if text.lower() in {"exit", "quit"}:
                break
            if text:
                try:
                    print(f"\nJarvis > {assistant.reply(text)}")
                except Exception as exc:
                    print(f"Could not finish the request. {exc}")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        if observer:
            observer.stop()
            observer.join(timeout=2)


if __name__ == "__main__":
    main()
