"""Private study data and public project records have separate owners."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.study import lead
from src.study.schema import Book, StudyError
from src.study.storage import Store
from src.study.verification import verify_guide, verify_round
from tests.test_study import NOTES, SimulatedAPI


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        api = SimulatedAPI()
        self.addCleanup(api.http.close)
        self.team = api.team

    def test_save_resume_and_rebuild_preserve_project_records(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "work"
            store = Store(root)
            records = [root / f"{n}.md" for n in ("plan", "progress", "decisions")]
            for path in records:
                path.write_text(f"Project {path.stem}", encoding="utf-8")
            before = [p.read_bytes() for p in records]
            book, uid = lead.start(Book(), self.team, NOTES, count=3)
            book = lead.answer(book, self.team, uid, "wrong")
            store.save(book)
            store.flag(book, "unreadable.pdf", "Locked PDF")
            report = root / "student/progress.md"
            report.unlink()
            reopened = Store(root).load()
            self.assertEqual(reopened.find(uid).phase, "check")
            self.assertIn("Missing concept", report.read_text(encoding="utf-8"))
            self.assertIn("Locked PDF", (root / "student/decisions.md").read_text(encoding="utf-8"))
            self.assertEqual([p.read_bytes() for p in records], before)

    def test_unknown_or_reused_guide_id_fails_verification(self):
        book, uid = lead.summarize_notes(Book(), self.team, NOTES)
        verify_guide(book, uid)
        with self.assertRaises(StudyError):
            verify_guide(book, "unknown")
        book.guides.append(book.guides[0].model_copy(deep=True))
        with self.assertRaises(StudyError):
            verify_guide(book, uid)

    def test_invalid_pending_question_or_tutor_state_cannot_pass(self):
        book, uid = lead.start(Book(), self.team, NOTES, count=3)
        original = book.find(uid)
        verify_round(original)
        bad = original.model_copy(deep=True)
        bad.queue[0].root = "another-session-Q1"
        with self.assertRaises(StudyError):
            verify_round(bad)
        bad = original.model_copy(deep=True)
        bad.phase = "check"
        with self.assertRaises(StudyError):
            verify_round(bad)
        verify_round(original)
