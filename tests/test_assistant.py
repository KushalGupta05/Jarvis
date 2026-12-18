import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.assistant import Assistant
from core.config import DEFAULTS, load_config, save_config
from memory import database, user_profile
from tools import reminders, web
from tools.pending_actions import Approval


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

    def test_clear_memory_requires_confirmation_and_preserves_tasks(self):
        self.agent.reply("Add task Read")
        self.agent.memory.add_interaction("Hello", "Welcome")
        user_profile.set_preference("color", "mint")
        action = self.agent.reply("clear memory")
        self.assertIn("color", user_profile.get_all_preferences())
        self.agent.reply(f"confirm action {action.action_id}")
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

    def test_one_time_typed_approval(self):
        with patch("tools.terminal.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "42"
            run.return_value.stderr = ""
            proposal = self.router.route("run_python", {"code": "print(42)"})
            self.assertIsInstance(proposal, Approval)
            self.assertIn("print(42)", self.agent.reply("pending actions"))
            phrase = f"confirm action {proposal.action_id}"
            self.agent.reply(phrase, typed=False)
            run.assert_not_called()
            self.assertIn("42", self.agent.reply(phrase))
            self.agent.reply(phrase)
            run.assert_called_once()

    def test_cancel_and_expiry(self):
        for expired in (True, False):
            action = self.router.route("run_terminal", {"command": "Get-Date"})
            if expired:
                action.created -= 301
            else:
                self.agent.reply(f"cancel action {action.action_id}")
            with patch("tools.terminal.subprocess.run") as run:
                self.assertIn("expired", self.agent.reply(f"confirm action {action.action_id}"))
                run.assert_not_called()

    def test_directory_requires_two_distinct_approvals(self):
        folder = self.folder / "sample"
        folder.mkdir()
        action = self.router.route("delete_file", {"path": str(folder)})
        second = self.agent.reply(f"confirm action {action.action_id}")
        self.assertIsInstance(second, Approval)
        self.assertNotEqual(second.action_id, action.action_id)
        self.assertTrue(folder.exists())
        self.agent.reply(f"cancel action {second.action_id}")
        self.assertTrue(folder.exists())

    def test_overwrite_requires_consent(self):
        path = self.folder / "test.txt"
        path.write_text("old")
        action = self.router.route("create_file", {"path": str(path), "content": "new"})
        self.assertIn("Overwrite", action.description)
        self.assertEqual(path.read_text(), "old")
        self.agent.reply(f"confirm action {action.action_id}")
        self.assertEqual(path.read_text(), "new")

    def test_does_not_overwrite_a_newly_created_target(self):
        path = self.folder / "project.txt"
        action = self.router.route("create_file", {"path": str(path), "content": "draft"})
        path.write_text("unsaved work")
        reply = self.agent.reply(f"confirm action {action.action_id}")
        self.assertIn("changed during review", reply)
        self.assertEqual(path.read_text(), "unsaved work")

    def test_local_screenshot_shortcut_requires_approval(self):
        action = self.agent.reply("Take a screenshot")
        self.assertIsInstance(action, Approval)
        self.agent.llm._chat.assert_not_called()

    def test_url_protocol_restrictions(self):
        for value in ("file:///somefile", "javascript:alert(1)", "https://a:b@example.org"):
            with self.assertRaises(ValueError):
                web.validate_url(value)
        web.validate_url("https://example.org")
