"""Validate arguments once, then return the result of the requested tool."""

import inspect
from pathlib import Path

from . import file_manager, memory, pc_control, reminders, terminal, web

# Direct commands are parsed from the user's words. The language model cannot
# supply terminal input, keystrokes, deletion targets or replacement content.
DIRECT = (
    terminal.run_terminal,
    terminal.run_python,
    pc_control.type_text,
    pc_control.press_key,
    file_manager.delete_file,
    file_manager.overwrite_file,
)
TOOLS = (
    pc_control.get_system_status,
    pc_control.get_time,
    pc_control.get_running_apps,
    reminders.list_reminders,
    reminders.list_todos,
    reminders.set_reminder,
    reminders.add_todo,
    file_manager.list_files,
    file_manager.search_files,
    pc_control.open_app,
    pc_control.close_app,
    pc_control.take_screenshot,
    pc_control.lock_screen,
    pc_control.pause_media,
    pc_control.next_track,
    pc_control.previous_track,
    file_manager.read_file,
    file_manager.create_file,
    file_manager.create_folder,
    file_manager.move_file,
    file_manager.open_file,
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
        self.tools = {f.__name__: f for f in TOOLS}
        self.direct = {f.__name__: f for f in (*DIRECT, conversations.clear_memory)}

    def route(self, name, args):
        function = self.tools.get(name) or self.direct.get(name)
        if not function:
            raise ValueError(f"Unknown tool: {name}. No action taken.")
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
        if name in {"open_url", "scrape_page"}:
            web.validate_url(params["url"])
        return function(**params)
