import unittest
from unittest.mock import MagicMock

from core.replies import formatted_reply, spoken_reply
from core.tts import TextToSpeech


class ReplyTests(unittest.TestCase):
    def test_heading_list_link_separator_and_code(self):
        message = """# **Your daily plan**
---
- **First**, open [YouTube](https://www.youtube.com/).
- *Next*, search for guitar lessons.

***

~~~python
print('skipped')
~~~"""
        self.assertEqual(
            spoken_reply(message),
            "Your daily plan. First, open YouTube. Next, search for guitar lessons.",
        )

    def test_bare_url_and_document_footer(self):
        message = "The meeting starts at **5 PM** [Page 2 · 3].\nURL: https://example.com/room\n\nnotes.pdf · Excerpts used\nPage 2 · 3"
        self.assertEqual(spoken_reply(message), "The meeting starts at 5 PM.")

    def test_table_reads_labels_and_values(self):
        message = "| City | Time |\n| --- | --- |\n| Pune | 9 AM |\n| Mumbai | 2 PM |"
        self.assertEqual(spoken_reply(message), "City Pune, Time 9 AM. City Mumbai, Time 2 PM.")

    def test_emojis_repetition_and_hindi(self):
        self.assertEqual(
            spoken_reply("✅ **Ready**\n\nReady.\n\n---\n\n- कल **सुबह** 9 बजे।"),
            "Ready. कल सुबह 9 बजे।",
        )
        self.assertEqual(spoken_reply("**First** — then ~~old~~ new"), "First, then new.")

    def test_preserve_meaningful_numbers_and_math(self):
        self.assertEqual(spoken_reply("Task #12 - Geometry"), "Task number 12, Geometry.")
        self.assertEqual(
            spoken_reply("Cost: -5.50, and 3 * 4 = 12"), "Cost: -5.50, and 3 times 4 = 12."
        )
        self.assertEqual(spoken_reply("10 - 3 = 7"), "10 minus 3 = 7.")

    def test_only_markup_or_code(self):
        self.assertEqual(spoken_reply("---\n\n***\n\n___"), "")
        self.assertEqual(spoken_reply("~~~text\nsome code\n~~~"), "The code is in the chat.")

    def test_long_reply_ends_at_a_break(self):
        result = spoken_reply("Here is some information. " * 100, limit=130)
        self.assertLessEqual(len(result), 130)
        self.assertTrue(result.endswith("information. The rest is in the chat."))

    def test_inline_code_and_escape_html_and_disable_remote_resources(self):
        msg = "**Info** <b>literal</b> [site](https://example.com/) ![chart](https://example.com/chart.png)"
        html = formatted_reply(msg)
        self.assertIn("<strong>Info</strong>", html)
        self.assertIn("&lt;b&gt;literal&lt;/b&gt;", html)
        self.assertIn("chart", html)
        for tag in ("<img", "href=", "https://"):
            self.assertNotIn(tag, html)
        self.assertEqual(
            spoken_reply("Press \x60Enter\x60 to continue."), "Press Enter to continue."
        )

    def test_both_speech_engines_get_clean_text(self):
        output = MagicMock()
        raw = "# Plan\n\n- **Open** [the report](https://example.org)"
        TextToSpeech.speak(output, raw, "piper:auto")
        output.neural.say.assert_called_once_with(
            output.serial, "Plan. Open the report.", "piper:auto"
        )
        TextToSpeech.speak(output, raw, "")
        output.engine.say.assert_called_once_with("Plan. Open the report.")
        TextToSpeech.speak(output, "---", "piper:auto")
        output.neural.say.assert_called_once()
