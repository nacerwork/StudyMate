"""Streamlit journeys with isolated files and no paid requests."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import os
from streamlit.testing.v1 import AppTest
from src.study.storage import Store
from tests.test_study import NOTES, SimulatedAPI, sample_pdf

APP = Path(__file__).resolve().parents[1] / "app.py"


class StudentJourney(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = Store(self.folder / "work")
        # Never load a student's local configuration, even when testing an installed copy.
        self.enterContext(patch("dotenv.dotenv_values", return_value={}))
        self.enterContext(patch.dict(os.environ, {
            "STUDYMATE_DATA": tmp.name, "OPENAI_API_KEY": "", "GEMINI_API_KEY": "",
            "STUDYMATE_BASE_URL": "", "GEMINI_MODEL": "", "STUDYMATE_API_KEY": "",
        }))
        self.api = SimulatedAPI()
        self.addCleanup(self.api.http.close)

    def run_app(self):
        app = AppTest.from_file(str(APP), default_timeout=45).run()
        self.assertFalse(app.exception)
        return app

    def click(self, app, label):
        next(b for b in app.button if b.label == label).click().run()
        self.assertFalse(app.exception)

    def send(self, app, answer, label="Check answer"):
        app.text_area[0].set_value(answer)
        self.click(app, label)

    def compose(self, app, title):
        next(w for w in app.segmented_control if w.label == "Source").set_value("Paste text").run()
        app.text_area[0].set_value(NOTES.text).run()
        self.assertFalse(app.exception)
        self.click(app, title)

    def test_independent_summary(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.compose(app, "Summarize")
            self.assertFalse(app.number_input)
            self.assertEqual(len(self.api.calls), 1)
            self.assertFalse(self.store.load().rounds)
            self.assertEqual(len(self.store.load().guides), 1)
            app = self.run_app()
            self.click(app, "Progress")
            self.click(app, "Open summary")
            self.assertEqual(app.session_state["view"], "guide")

    def test_fifty_question_entry(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.compose(app, "Create quiz")
            app.number_input[0].set_value(50).run()
            self.click(app, "Start quiz")
            self.assertEqual(self.store.load().rounds[0].total, 50)
            self.assertEqual(len(app.text_area), 1)
            self.assertFalse(self.store.load().guides)

    def test_pause_reopen_recover(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.compose(app, "Create quiz")
            app.number_input[0].set_value(3).run()
            self.click(app, "Start quiz")
            self.click(app, "Check answer")
            self.assertTrue(app.warning)
            self.send(app, "wrong")
            self.click(app, "Pause & exit")
            app = self.run_app()
            self.click(app, "Resume")
            self.send(app, "right", "Send check-in")
            for _ in range(3):
                self.send(app, "right")
            book = self.store.load()
            self.assertEqual(book.rounds[0].phase, "done")
            self.assertEqual(book.stats(book.rounds[0].key), (3, 1, 0, True))
            self.click(app, "Progress")
            self.click(app, "Review")
            self.assertEqual(len(app.text_area), 0)

    def upload_pdf(self, app):
        self.assertIn("pdf", [ext.lstrip(".") for ext in app.file_uploader[0].allowed_type])
        app.file_uploader[0].set_value(("Networks.pdf", sample_pdf(), "application/pdf")).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["upload"][0], "Networks.pdf")
        self.assertFalse(self.api.calls)

    def test_one_pdf_can_be_summarized_then_quizzed(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.upload_pdf(app)
            self.click(app, "Summarize")
            self.assertEqual(self.store.load().guides[0].source, "Networks.pdf")
            self.assertEqual(len(self.api.calls), 1)
            self.click(app, "Quiz me on this resource")
            self.assertFalse(app.file_uploader)
            self.assertEqual(len(self.api.calls), 1)
            self.click(app, "Start quiz")
            self.assertEqual(self.store.load().rounds[0].source, "Networks.pdf")
            inputs = [json.loads(call["input"]) for call in self.api.calls[:2]]
            self.assertEqual(inputs[0]["notes"], inputs[1]["notes"])
            self.assertIn("router", inputs[0]["notes"])
            self.assertEqual(len(self.store.load().guides), 1)
            self.assertNotIn("A router connects", self.store.path.read_text(encoding="utf-8"))
            self.click(app, "Pause & exit")
            self.assertEqual(app.session_state["upload"][0], "Networks.pdf")

    def test_upload_switch_remove_and_replace(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.upload_pdf(app)
            self.click(app, "Create quiz")
            self.assertEqual(app.session_state["active_source"].name, "Networks.pdf")
            self.click(app, "Back to home")
            self.click(app, "Progress")
            self.click(app, "Home")
            self.assertIn("Remove", [b.label for b in app.button])
            self.click(app, "Remove")
            self.assertNotIn("upload", app.session_state)
            self.assertTrue(app.file_uploader)
            self.click(app, "Summarize")
            self.assertFalse(self.api.calls)
            app.file_uploader[0].set_value(("course.txt", NOTES.text.encode(), "text/plain")).run()
            self.click(app, "Summarize")
            self.assertEqual(self.store.load().guides[0].source, "course.txt")
            self.assertEqual(json.loads(self.api.calls[0]["input"])["notes"], NOTES.text)
            self.assertFalse(self.store.load().rounds)

    def test_pdf_directly_to_quiz_and_empty_new_session(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            app = self.run_app()
            self.upload_pdf(app)
            self.click(app, "Create quiz")
            self.assertFalse(self.api.calls)
            self.click(app, "Start quiz")
            self.assertEqual(self.store.load().rounds[0].source, "Networks.pdf")
            self.assertFalse(self.store.load().guides)
            new_app = self.run_app()
            self.assertNotIn("upload", new_app.session_state)
            self.assertTrue(new_app.file_uploader)

    def test_folder_and_paste_only_use_active_source(self):
        with patch("src.study.agents.Team.online", return_value=self.api.team):
            notes = self.folder / "notes"
            notes.mkdir()
            chosen = notes / "course.md"
            chosen.write_text(NOTES.text, encoding="utf-8")
            app = self.run_app()
            self.upload_pdf(app)
            app.segmented_control[0].set_value("Notes folder").run()
            app.selectbox[0].set_value(chosen).run()
            self.click(app, "Summarize")
            self.assertEqual(self.store.load().guides[0].source, "course.md")
            self.click(app, "Home")
            self.compose(app, "Create quiz")
            self.assertEqual(app.session_state["active_source"].name, "Pasted notes.txt")
            self.click(app, "Back to home")
            self.assertEqual(app.text_area[0].value, NOTES.text)
            app.segmented_control[0].set_value("Upload file").run()
            self.click(app, "Create quiz")
            self.assertEqual(app.session_state["active_source"].name, "Networks.pdf")

    def test_unreadable_upload_stops_both_actions(self):
        with patch("src.study.agents.Team.online", side_effect=AssertionError("unexpected API request")):
            app = self.run_app()
            app.file_uploader[0].set_value(("empty.pdf", b"broken", "application/pdf")).run()
            for label in ("Summarize", "Create quiz"):
                self.click(app, label)
                self.assertEqual(app.session_state["view"], "home")
            self.assertTrue(self.store.load().decisions)
            self.assertFalse(self.store.load().rounds)
            self.assertFalse(self.store.load().guides)

    def test_two_search_categories_without_credentials(self):
        with patch("src.study.agents.Team.online", side_effect=AssertionError("unexpected API request")):
            app = self.run_app()
            for category in ("Study resources", "Past exams"):
                next(x for x in app.text_input if x.label == "Topic or subject").set_value("Calculus")
                next(w for w in app.segmented_control if w.label == "Look for").set_value(category)
                self.click(app, "Search")
                self.assertEqual(app.session_state["result_query"], ("Calculus", category))
                self.assertEqual(app.session_state["view"], "search")
            self.assertFalse(self.store.load().rounds)
            self.assertFalse(self.store.load().guides)
