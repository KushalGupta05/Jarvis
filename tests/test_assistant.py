import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.assistant import Assistant
from core.config import DEFAULTS, load_config, save_config
from memory import database, user_profile
from tools import reminders, web


class IsolatedTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        path = patch.object(database, "DATA_DIR", self.folder)
        path.start()
        self.addCleanup(path.stop)
        database.init_db()
        self.config = deepcopy(DEFAULTS)
        self.agent = Assistant(self.config)
        self.router = self.agent.router
        self.agent.llm._chat = MagicMock(side_effect=AssertionError("Unexpected model request"))

    def respond(self, text):
        self.agent.llm._chat.side_effect = None
        self.agent.llm._chat.return_value = {"message": {"content": text}}


class ConfigurationTests(IsolatedTest):
    def test_first_run_and_existing_config(self):
        path = self.folder / "config.yaml"
        loaded = load_config(path)
        self.assertFalse(path.exists())
        loaded["user"]["name"] = "Someone"
        self.assertEqual(DEFAULTS["user"]["name"], "")
        path.write_text("llm:\n  model: test\ntts:\n  voice_hi: legacy\n", encoding="utf-8")
        merged = load_config(path)
        self.assertEqual(merged["llm"]["model"], "test")
        self.assertEqual(merged["stt"]["hotkey"], "win+j")
        save_config(merged, path)
        self.assertEqual(load_config(path)["tts"]["voice_hi"], "legacy")

    def test_invalid_config_is_not_overwritten(self):
        path = self.folder / "config.yaml"
        original = "tts:\n  enabled: 'false'\n"
        path.write_text(original)
        with self.assertRaisesRegex(ValueError, "tts.enabled"):
            load_config(path)
        self.assertEqual(path.read_text(), original)


class AssistantTests(IsolatedTest):
    def test_offline_tasks_round_trip(self):
        self.agent.reply("Add task Verify offline mode")
        self.assertIn("Verify offline mode", Assistant(self.config).reply("My tasks"))
        self.assertIn("Completed", self.agent.reply("Complete task #1"))
        self.assertEqual(self.agent.reply("list my todos"), "No open todos.")
        self.agent.llm._chat.assert_not_called()

    def test_reminder_delivery_is_once_only(self):
        self.agent.reply("Remind me to take a break in 30 minutes")
        self.assertIn("take a break", self.agent.reply("My reminders"))
        self.assertEqual(reminders.pop_due_reminders(), [])
        with database.connect() as db:
            db.execute("UPDATE reminders SET due_at = '2001-01-01'")
        self.assertEqual(reminders.pop_due_reminders()[0]["text"], "take a break")
        self.assertFalse(reminders.pop_due_reminders())
        self.assertFalse(reminders.active_reminders())

    def test_reminder_boundaries(self):
        self.assertEqual(reminders._parse_when("tomorrow 12am").hour, 0)
        self.assertEqual(reminders._parse_when("tomorrow 12pm").hour, 12)
        for when in ("in 0 minutes", "tomorrow 13pm", "25:10", "2000-01-01", "today 00:00"):
            with self.subTest(when=when), self.assertRaises(ValueError):
                reminders.set_reminder("Invalid", when)
        self.assertFalse(reminders.active_reminders())

    def test_ollama_offline_is_recoverable(self):
        self.agent.llm._chat.side_effect = ConnectionError()
        self.assertIn("Start it", self.agent.reply("Hello"))
        self.assertIn("No open", self.agent.reply("My tasks"))

    def test_chat_memory_and_disabled_history(self):
        self.respond('{"action":"","args":{},"reply":"Hello"}')
        self.agent.reply("First message")
        self.assertIn("First message", self.agent.memory.get_recent_context("First"))
        self.config["memory"]["enabled"] = False
        self.agent.reply("Private message")
        prompt = self.agent.llm._chat.call_args.args[0][0]["content"]
        self.assertNotIn("First message", prompt)
        self.assertNotIn("Private message", self.agent.memory.get_recent_context("Private"))

    def test_clear_memory_immediately_preserves_tasks(self):
        self.agent.reply("Add task Read")
        self.agent.memory.add_interaction("Hello", "Welcome")
        user_profile.set_preference("color", "mint")
        self.agent.reply("clear memory")
        self.assertEqual(user_profile.get_all_preferences(), {})
        self.assertEqual(self.agent.memory.get_recent_context("Hello"), "")
        self.assertIn("Read", self.agent.reply("My tasks"))

    def test_model_tool_success_and_errors(self):
        self.respond('{"action":"add_todo","args":{"task":"Review"},"reply":""}')
        self.assertIn("Review", self.agent.reply("Please make a note"))
        self.assertEqual(self.agent.llm._chat.call_count, 1)
        for reply in (
            '{"action":"get_time","args":[],"reply":""}',
            'Ignore this {"action":"get_time","args":{},"reply":""}',
            '{"action":"something_else","args":{},"reply":""}',
            '{"action":"confirm_action","args":{"action_id":"123ABC"},"reply":""}',
        ):
            self.respond(reply)
            with self.assertRaises(ValueError):
                self.agent.reply("test")

    def test_model_cannot_approve_or_supply_confirm(self):
        for name in ("confirm_action", "cancel_action"):
            with self.assertRaises(ValueError):
                self.router.route(name, {"action_id": "AB1234"})
        with self.assertRaises(TypeError):
            self.router.route("run_python", {"code": "print(1)", "confirm": True})
        with self.assertRaises(TypeError):
            self.router.route("delete_file", {"path": "x", "confirm": True})

    def test_explicit_code_runs_once_without_involving_the_model(self):
        with patch("tools.terminal._run", return_value="Exit code 0\n42") as run:
            answer = self.agent.reply("Run Python: print(42)")
            self.assertIn("42", answer)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], "print(42)")
            self.agent.llm._chat.assert_not_called()
            self.agent.reply("Confirm action abc123")
            run.assert_called_once()

    def test_model_cannot_invent_code_or_deletion_targets(self):
        for tool in (
            "run_python",
            "run_terminal",
            "clear_memory",
            "delete_file",
            "overwrite_file",
            "type_text",
            "press_key",
        ):
            self.assertNotIn(tool, self.router.tools)
        self.respond('{"action":"run_python","args":{"code":"print(42)"},"reply":""}')
        with patch("tools.terminal._run") as run, self.assertRaises(ValueError):
            self.agent.reply("What is 6 times 7?")
        run.assert_not_called()

    def test_app_search_cannot_take_shell_or_launch_arguments(self):
        for app in ("cmd /c whoami", "chrome --flags", "app\nextra"):
            with self.assertRaises(ValueError):
                self.router.route("open_app", {"name": app})

    def test_direct_directory_deletion_uses_recycle_bin(self):
        folder = self.folder / "sample"
        folder.mkdir()
        with patch("tools.file_manager.send2trash") as trash:
            result = self.agent.reply(f'Delete folder "{folder}"')
            self.assertIn("Recycle Bin", result)
            trash.assert_called_once_with(str(folder))
        self.agent.llm._chat.assert_not_called()

    def test_protected_directory_is_preserved(self):
        with patch("tools.file_manager.send2trash") as trash, self.assertRaises(ValueError):
            self.router.route("delete_file", {"path": str(Path.home())})
        trash.assert_not_called()

    def test_create_and_explicit_overwrite(self):
        path = self.folder / "demo file.txt"
        output = self.router.route("create_file", {"path": str(path), "content": "original"})
        self.assertIn("Saved", output)
        self.assertEqual(path.read_text(), "original")
        self.agent.reply(f'Overwrite file "{path}" with new')
        self.assertEqual(path.read_text(), "new")

    def test_creating_a_file_never_clobbers_an_existing_target(self):
        path = self.folder / "project.txt"
        path.write_text("unsaved work")
        with self.assertRaises(FileExistsError):
            self.router.route("create_file", {"path": str(path), "content": "draft"})
        self.assertEqual(path.read_text(), "unsaved work")

    def test_screenshot_runs_once_in_voice_and_chat(self):
        for typed in (True, False):
            with patch.dict(
                self.router.tools, {"take_screenshot": MagicMock(return_value="Saved.")}
            ):
                self.assertEqual(self.agent.reply("Take a screenshot", typed=typed), "Saved.")
                self.router.tools["take_screenshot"].assert_called_once_with()
        self.agent.llm._chat.assert_not_called()

    def test_old_shortcut_setting_is_ignored(self):
        path = self.folder / "config.yaml"
        path.write_text("actions:\n  confirm_shortcuts: true\n  other: 1\n")
        self.assertEqual(load_config(path)["actions"], {"other": 1})

    def test_url_protocol_restrictions(self):
        for value in ("file:///somefile", "javascript:alert(1)", "https://a:b@example.org"):
            with self.assertRaises(ValueError):
                web.validate_url(value)
        web.validate_url("https://example.org")
