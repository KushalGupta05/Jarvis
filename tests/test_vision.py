from pathlib import Path
from unittest.mock import MagicMock, patch

from httpx import ConnectTimeout, ReadTimeout
from ollama import ResponseError

from core import ollama_service, vision
from core.llm import VISION_MODEL, LLMBrain
from core.ollama_service import LocalModelError
from tests.test_assistant import IsolatedTest

QUESTION = "analyze whats going on in my screen"


class VisionRoutingTests(IsolatedTest):
    def test_natural_questions_bypass_chat_and_approval(self):
        self.agent.capture = MagicMock(return_value=b"image")
        self.agent.llm.prepare_vision = MagicMock()
        self.agent.llm.read_only = MagicMock(return_value="A window.")
        for question in (
            QUESTION,
            "Analyse what's going on on my screen?",
            "can you analyze what's happening on my screen",
            "Hey Jarvis, please tell me what's on my screen.",
            "What's on my screen?",
            "What’s on the display?",
            "Where is the error on my screen?",
            "Look at my screen",
            "Please explain my screen",
            "Analyze my screen",
            "Read the text from this screen",
            "Describe my desktop",
            "screen samjhao",
            "Meri screen pe kya chal raha hai?",
            "मेरी स्क्रीन पर क्या चल रहा है?",
        ):
            for typed in (True, False):
                with self.subTest(question=question, typed=typed):
                    self.agent.capture.reset_mock()
                    self.agent.llm.prepare_vision.reset_mock()
                    self.agent.llm.read_only.reset_mock()
                    self.assertEqual(self.agent.reply(question, typed=typed), "A window.")
                    self.agent.llm.prepare_vision.assert_called_once_with()
                    self.agent.capture.assert_called_once_with()
                    self.agent.llm.read_only.assert_called_once_with(question, image=b"image")
                    self.assertFalse(self.router.pending.actions)
        self.agent.llm._chat.assert_not_called()

    def test_routing_does_not_replace_other_requests(self):
        for phrase in (
            "take a screenshot",
            "How do I take a screenshot?",
            "Why is my screen black?",
            "Analyze screen time trends",
            "Do not analyze my screen",
            "What is a screen reader?",
            "Open Chrome and search YouTube for screen recording",
            "Add task check my screen",
            "Remind me to clean my screen in 20 minutes",
            "Document: explain my screen",
            "Explain screen resolution",
        ):
            self.assertIsNone(vision.question_for_screen(phrase), phrase)

    def test_no_snapshot_without_installed_vision(self):
        for error in (ResponseError("missing", 404), ConnectTimeout("timed out")):
            with self.subTest(error=error):
                self.agent.capture = MagicMock()
                self.agent.llm.client = MagicMock()
                self.agent.llm.client.show.side_effect = error
                with patch("core.ollama_service.start_local"):
                    message = self.agent.reply(QUESTION)
                self.assertIn("No snapshot", message)
                if isinstance(error, ResponseError):
                    self.assertIn("ollama pull " + VISION_MODEL, message)
                self.agent.capture.assert_not_called()
                self.agent.llm.client.chat.assert_not_called()

    def test_original_phrase_recovers_closed_port_and_sends_one_image(self):
        self.agent.capture = MagicMock(return_value=b"test image")
        client = self.agent.llm.client = MagicMock()
        client.show.side_effect = [ConnectTimeout("timed out"), MagicMock(capabilities=["vision"])]
        client.chat.return_value = {"message": {"content": "Example window."}}
        with patch("core.ollama_service.start_local") as launch:
            answer = self.agent.reply(QUESTION)
        self.assertEqual(answer, "Example window.")
        self.agent.capture.assert_called_once_with()
        self.agent.llm._chat.assert_not_called()
        launch.assert_called_once_with()
        self.assertEqual(client.show.call_count, 2)
        client.chat.assert_called_once()
        args = client.chat.call_args.kwargs
        self.assertEqual(args["model"], VISION_MODEL)
        self.assertIn(QUESTION, args["messages"][1]["content"])
        self.assertEqual(args["messages"][1]["images"], [b"test image"])
        self.assertFalse(self.agent.memory.get_recent_context("screen"))

    def test_disconnection_after_capture_reuses_the_same_image(self):
        client = self.agent.llm.client = MagicMock()
        client.show.return_value.capabilities = ["vision"]
        client.chat.side_effect = [ConnectionError(), {"message": {"content": "View"}}]
        self.agent.capture = MagicMock(return_value=b"once")
        with patch("core.ollama_service.start_local") as launch:
            self.assertEqual(self.agent.reply(QUESTION), "View")
        launch.assert_called_once_with()
        self.agent.capture.assert_called_once_with()
        self.assertEqual(client.chat.call_args_list[0], client.chat.call_args_list[1])


class RuntimeTests(IsolatedTest):
    def test_recover_chat_and_document(self):
        for chat in (True, False):
            with self.subTest(chat=chat), patch("core.ollama_service.start_local") as launch:
                brain = LLMBrain("local")
                client = brain.client = MagicMock()
                content = '{"action":"","args":{},"reply":"ok"}' if chat else "ok"
                client.chat.side_effect = [ConnectionError(), {"message": {"content": content}}]
                value = (
                    brain.generate_response("hello", self.router.tools, "", self.config["user"])
                    if chat
                    else brain.read_only("question", context="source")
                )
                self.assertEqual(value, "ok")
                launch.assert_called_once_with()
                self.assertEqual(client.chat.call_count, 2)

    def test_no_start_for_unrelated_client_or_generation_timeout(self):
        with patch("core.ollama_service.start_local") as launch:
            client = MagicMock()
            client.chat.side_effect = ConnectionError()
            with self.assertRaises(ConnectionError):
                LLMBrain("local", client=client).read_only("a")
            client.chat.side_effect = ReadTimeout("took too long")
            self.agent.llm.client = client
            with self.assertRaisesRegex(LocalModelError, "too long"):
                self.agent.llm.read_only("a")
            launch.assert_not_called()

    def test_no_duplicate_server(self):
        with (
            patch("core.ollama_service.ready", return_value=True),
            patch("subprocess.Popen") as create,
        ):
            ollama_service.start_local()
            create.assert_not_called()

    def test_launch_local_only_and_wait_for_readiness(self):
        exe = Path("Ollama/ollama.exe")
        with (
            patch.object(ollama_service, "_process", None),
            patch.object(ollama_service, "installation", return_value=exe),
            patch.object(ollama_service, "ready", side_effect=[False, False, True]),
            patch("time.sleep"),
            patch("subprocess.Popen") as create,
        ):
            create.return_value.poll.return_value = None
            ollama_service.start_local()
            create.assert_called_once()
            self.assertEqual(create.call_args.args[0], [str(exe), "serve"])
            self.assertEqual(create.call_args.kwargs["env"]["OLLAMA_HOST"], "127.0.0.1:11434")
            self.assertEqual(create.call_args.kwargs["env"]["OLLAMA_NO_CLOUD"], "1")

    def test_missing_install(self):
        with (
            patch.object(ollama_service, "ready", return_value=False),
            patch.object(ollama_service, "installation", return_value=None),
            self.assertRaisesRegex(LocalModelError, "Install Ollama"),
        ):
            ollama_service.start_local()
