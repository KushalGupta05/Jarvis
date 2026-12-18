"""Validate model requests and require a human decision before side effects."""

import inspect
import json
from pathlib import Path

from . import file_manager, memory, pc_control, reminders, terminal, web
from .pending_actions import PendingActions

# Only local, read-only queries and reversible additions may run immediately.
IMMEDIATE = (
    pc_control.get_system_status,
    pc_control.get_time,
    pc_control.get_running_apps,
    reminders.list_reminders,
    reminders.list_todos,
    reminders.set_reminder,
    reminders.add_todo,
)
REVIEW = (
    file_manager.list_files,
    file_manager.search_files,
    pc_control.open_app,
    pc_control.close_app,
    pc_control.type_text,
    pc_control.press_key,
    pc_control.take_screenshot,
    pc_control.lock_screen,
    pc_control.pause_media,
    pc_control.next_track,
    pc_control.previous_track,
    file_manager.read_file,
    file_manager.create_file,
    file_manager.create_folder,
    file_manager.move_file,
    file_manager.delete_file,
    file_manager.open_file,
    terminal.run_terminal,
    terminal.run_python,
    web.web_search,
    web.open_url,
    web.scrape_page,
    web.youtube_search,
    web.play_youtube,
    web.get_weather,
    web.wikipedia_summary,
    web.open_netflix,
    web.play_spotify,
    reminders.delete_reminder,
    reminders.complete_todo,
    memory.update_preference,
)


class ToolRouter:
    def __init__(self, conversations):
        self.pending = PendingActions()
        self.tools = {f.__name__: f for f in (*IMMEDIATE, *REVIEW, conversations.clear_memory)}

    def route(self, name, args):
        if name not in self.tools:
            raise ValueError(f"Unknown tool: {name}. No action taken.")
        function = self.tools[name]
        if not isinstance(args, dict):
            raise ValueError("Expected an object of tool arguments.")
        inspect.signature(function).bind(**args)
        params = {}
        for key, value in args.items():
            if key in {"todo_id", "limit", "reminder_id"}:
                value = int(value)
            elif not isinstance(value, str) or (key != "content" and not value.strip()):
                raise ValueError(f"Enter a value for {key}.")
            if key in {"path", "src", "dst", "start_path"}:
                target = Path(value).expanduser().absolute()
                if target.drive.startswith("\\\\"):
                    raise ValueError("Choose a local path for file operations.")
                value = str(target)
            params[key] = value

        if function in IMMEDIATE:
            return function(**params)
        if name in {"open_url", "scrape_page"}:
            web.validate_url(params["url"])

        title = name.replace("_", " ").capitalize()
        if name == "clear_memory":
            title = "Permanently delete saved preferences and conversations, including the Chroma archive?"
        if name == "create_file" and Path(params["path"]).exists():
            title = "Overwrite this file with the following content?"
        details = "\n".join(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in params.items())
        description = f"{title}\n{details}".rstrip()
        snapshots = {}
        if name in {"create_file", "move_file", "delete_file"}:
            snapshots = {
                path: file_manager.file_state(path)
                for key, path in params.items()
                if key in {"path", "src", "dst"}
            }

        def perform():
            for path, original in snapshots.items():
                if file_manager.file_state(path) != original:
                    return f"{path} changed during review. Request the action again."
            return function(**params)

        if name == "delete_file" and Path(params["path"]).is_dir():
            return self.pending.request(
                description,
                lambda: self.pending.request(
                    "Final check. Permanently delete this folder and everything inside?\n"
                    + details,
                    perform,
                ),
            )
        return self.pending.request(description, perform)
