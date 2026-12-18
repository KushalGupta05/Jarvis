"""Exercise the actual command router without launching applications or sending searches."""

from pathlib import Path
from unittest.mock import patch

from core.shortcuts import match_shortcut
from tests.test_assistant import IsolatedTest


class ShortcutTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.exe = Path("Browser With Spaces/chrome.exe")
        self.locate = self.enterContext(
            patch("tools.pc_control.installed_app", return_value=self.exe)
        )
        self.launch = self.enterContext(patch("tools.pc_control.subprocess.Popen"))
        self.browser = self.enterContext(patch("core.shortcuts.webbrowser.open", return_value=True))

    def test_chrome_and_youtube_are_one_action(self):
        for request in (
            "Open Chrome and search YouTube.",
            "Open Google Chrome, then go to YouTube.",
            "Hey Jarvis, please open Chrome and then open You Tube",
            "Can you open YouTube in Chrome?",
            "Chrome kholo aur YouTube kholo",
            "क्रोम खोलो और यूट्यूब खोलो",
            "Open Chrome. Search YouTube.",
        ):
            for typed in (True, False):
                with self.subTest(request=request, typed=typed):
                    self.launch.reset_mock()
                    result = self.agent.reply(request, typed=typed)
                    self.assertEqual(result, "Opened YouTube.")
                    self.launch.assert_called_once_with(
                        [str(self.exe), "https://www.youtube.com/"], shell=False
                    )
        self.browser.assert_not_called()
        self.agent.llm._chat.assert_not_called()

    def test_chrome_search_routing(self):
        for request, expected in (
            ("Open Chrome and search for YouTube", "google.com/search?q=YouTube"),
            (
                "Open Chrome and search YouTube for C++ & C#",
                "youtube.com/results?search_query=C%2B%2B+%26+C%23",
            ),
            (
                "Open Chrome and search for guitar lessons on YouTube.",
                "youtube.com/results?search_query=guitar+lessons",
            ),
            (
                "Open Chrome and search on YouTube for music",
                "youtube.com/results?search_query=music",
            ),
            (
                "Open Chrome and open YouTube and search for DIY",
                "youtube.com/results?search_query=DIY",
            ),
            (
                "Chrome kholo aur YouTube pe Arijit Singh search karo",
                "youtube.com/results?search_query=Arijit+Singh",
            ),
            ("Open Chrome and search for music and art", "google.com/search?q=music+and+art"),
            (
                "Open Chrome and search YouTube for --foo=3",
                "youtube.com/results?search_query=--foo%3D3",
            ),
        ):
            with self.subTest(request=request):
                self.launch.reset_mock()
                self.agent.reply(request, typed=False)
                self.launch.assert_called_once_with(
                    [str(self.exe), "https://www." + expected], shell=False
                )
        self.browser.assert_not_called()
        self.agent.llm._chat.assert_not_called()

    def test_default_browser_and_direct_shortcuts(self):
        self.agent.reply("Search YouTube for some music")
        self.browser.assert_called_once_with(
            "https://www.youtube.com/results?search_query=some+music"
        )
        self.agent.reply("Launch Chrome")
        self.launch.assert_called_once_with([str(self.exe)], shell=False)
        with patch("tools.pc_control.next_track", return_value="Next") as next_track:
            self.assertEqual(self.agent.reply("Agla gaana chalao", typed=False), "Next")
            next_track.assert_called_once()
        with patch("tools.web.web_search", return_value="Results") as search:
            self.assertEqual(self.agent.reply("Search web for local music", typed=False), "Results")
            search.assert_called_once_with("local music")

    def test_old_setting_cannot_reintroduce_prompts(self):
        self.config["actions"] = {"confirm_shortcuts": True}
        self.assertEqual(
            self.agent.reply("Chrome kholo phir YouTube kholo", typed=False), "Opened YouTube."
        )
        self.launch.assert_called_once()

    def test_mixed_sequence_runs_both_steps(self):
        with patch.dict(self.router.tools, {"take_screenshot": lambda: "Screenshot saved."}):
            result = self.agent.reply("Open Chrome then take a screenshot")
        self.launch.assert_called_once()
        self.assertEqual(result, "1. Opened Chrome.\n2. Screenshot saved.")

    def test_model_app_requests_launch_directly(self):
        self.respond('{"action":"open_app","args":{"name":"chrome"},"reply":""}')
        result = self.agent.reply("Could you open Chrome for me?")
        self.assertIn("Opened", result)
        self.launch.assert_called_once_with([str(self.exe)], shell=False)

    def test_no_automatic_execution_of_ambiguous_requests(self):
        for phrase in (
            "Do not open Chrome",
            "What does open Chrome mean?",
            "Open Chrome --flags",
            "Open Chrome and run a command",
            "Search YouTube for music then delete file",
            "Open https://example.org",
            "Google Chrome is frozen",
            "Open Chrome and search YouTube then take a screenshot",
        ):
            self.assertIsNone(match_shortcut(phrase), phrase)

    def test_chrome_unavailable_and_launch_error(self):
        self.locate.return_value = None
        self.assertIn("Could not find", self.agent.reply("Open Chrome and search YouTube"))
        self.launch.assert_not_called()
        self.browser.assert_not_called()
        self.locate.return_value = self.exe
        self.launch.side_effect = OSError("unavailable")
        self.assertIn("Could not open", self.agent.reply("Open Chrome"))

    def test_document_questions_do_not_become_shortcuts(self):
        result = self.agent.reply("Document: Open Chrome and search YouTube")
        self.assertIn("Attach", result)
        self.launch.assert_not_called()
