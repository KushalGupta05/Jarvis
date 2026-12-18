from unittest.mock import patch
from zipfile import ZipFile

from docx import Document

from tests.test_assistant import IsolatedTest
from tools import file_manager, web


class WordTests(IsolatedTest):
    def test_model_file_call_writes_word_markup_and_round_trips(self):
        path = self.folder / "report.docx"
        content = (
            "# Roadmap\n\n## Plan\n\n- **First** review [source](https://example.org).\n"
            "- Test\n\n| Step | Status |\n|---|---|\n| One | Done |"
        )
        self.router.route("create_file", {"path": str(path), "content": content})
        with ZipFile(path) as archive:
            self.assertIn("word/document.xml", archive.namelist())
            self.assertIsNone(archive.testzip())
        doc = Document(path)
        self.assertEqual(doc.paragraphs[0].style.name, "Title")
        self.assertTrue(doc.paragraphs[2].runs[0].bold)
        self.assertEqual(doc.paragraphs[2].hyperlinks[0].url, "https://example.org")
        self.assertEqual(doc.tables[0].cell(1, 1).text, "Done")
        self.assertIn("Roadmap", file_manager.read_file(path))
        self.agent.attach(path)
        self.assertIn("Done", str(self.agent.document.chunks))

    def test_explicit_replacement_and_failure_preserve_valid_word_data(self):
        path = self.folder / "draft.DOCX"
        file_manager.create_file(path, "Draft")
        with self.assertRaises(FileExistsError):
            file_manager.create_file(path, "other content")
        with self.assertRaises(ValueError):
            file_manager.overwrite_file(path, "   ")
        self.assertEqual(Document(path).paragraphs[0].text, "Draft")
        self.agent.reply(f'Overwrite file "{path}" with New content')
        self.assertEqual(Document(path).paragraphs[0].text, "New content")

    def test_unsupported_binary_format_does_not_create_a_text_file(self):
        for ext in (".doc", ".pptx", ".xlsx", ".pdf"):
            path = self.folder / ("unsupported" + ext)
            with self.assertRaises(ValueError):
                file_manager.create_file(path, "text")
            self.assertFalse(path.exists())

    def test_course_request_uses_real_result_fields_and_never_replaces_prior_files(self):
        result = web.Result("Java training", "Build a web service.", "https://example.org/java")
        with (
            patch.object(file_manager, "ROOT", self.folder),
            patch("tools.web.search_results", return_value=[result]) as search,
        ):
            for typed in (False, True):
                answer = self.agent.reply(
                    "Make a word document which contains the list of restapi courses", typed=typed
                )
                self.assertIn("Saved", answer)
            self.assertEqual(search.call_args.args[0], "REST API courses")
        docs = sorted((self.folder / "outputs").glob("*.docx"))
        self.assertEqual(len(docs), 2)
        for path in docs:
            doc = Document(path)
            self.assertEqual(doc.paragraphs[-1].hyperlinks[0].url, result.url)
            self.assertIn(result.snippet, file_manager.read_file(path))

    def test_empty_search_does_not_fake_a_document(self):
        with (
            patch.object(file_manager, "ROOT", self.folder),
            patch("tools.web.search_results", return_value=[]),
        ):
            with self.assertRaisesRegex(ValueError, "No usable"):
                self.agent.reply("Create a Word document listing REST API courses")
        self.assertFalse(list(self.folder.rglob("*.docx")))

    def test_abilities_are_local(self):
        self.assertIn("Word documents", self.agent.reply("What are your abilities?"))
