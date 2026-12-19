"""Durable checkpoint plus readable projections. Model objects never receive paths."""
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
from filelock import FileLock
from pydantic import ValidationError
from .schema import Book, StudyError


def one_line(text):
    return " ".join(text.split()).replace("<", "‹").replace(">", "›")


def progress(book):
    goal = book.rounds[-1].topic if book.rounds else "General"
    mastered, weak, log, checkpoints = [], [], [], []
    seen = set()
    for r in reversed(book.rounds):
        label = one_line(r.topic)
        count, repeats, _, passed = book.stats(r.key)
        if passed and r.key not in seen:
            mastered.append(f"- {label} | {count} correct | Successful repeats {repeats}")
        seen.add(r.key)
        for root, m in r.weak.items():
            weak.append(f"- {label} | {root} | {one_line(m.item.question.concept)} | {one_line(m.verdict.gap)}")
        active = (r.marks[-1].lesson.check if r.phase == "check" else
                  r.queue[0].prompt if r.queue else "Round complete")
        checkpoints.extend([
            f"- {label} | {r.created} | {one_line(r.source)} | {r.uid} | {r.phase}",
            f"  - Correct {r.correct}/{r.total} | Retries passed {r.recovered}",
            f"  - Current turn — {one_line(active)}",
            "  - Queue — " + (", ".join(q.uid for q in r.queue) or "empty"),
        ])
        for m in r.marks:
            status = "Correct" if m.verdict.correct else "Incorrect"
            checkpoints.append(f"  - {m.item.uid} | {one_line(m.item.prompt)} | {status}")
    for r in book.rounds:
        for m in r.marks:
            if m.checked is not None:
                state = "re-explained" if m.checked.understood else "still weak"
                log.append(f"[{m.date}] - [{one_line(m.item.question.concept)}] - [status: {state}]")
    lines = [f"GOAL: {one_line(goal)}", "", "MASTERED:", *mastered, "", "WEAK SPOTS:", *weak, ""]
    if book.guides:
        lines += ["SUMMARIES:", *[f"- {g.created} | {one_line(g.summary.topic)} | {one_line(g.source)}"
                                  for g in reversed(book.guides)], ""]
    if checkpoints:
        lines += ["CHECKPOINT:", *checkpoints, ""]
    return "\n".join([*lines, "SESSION LOG:", *log, ""])


def write_atomic(path, text):
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                            dir=path.parent, prefix=".new-", delete=False) as tmp:
        try:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
        except Exception:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "state.json"
        self.lock = FileLock(str(self.folder / "state.lock"), timeout=5)

    def _read(self):
        if not self.path.exists():
            return Book()
        try:
            return Book.model_validate_json(self.path.read_text(encoding="utf-8"))
        except ValidationError:
            raise StudyError("The checkpoint is damaged. Restore work/state.json from backup. "
                             "No progress has been overwritten.") from None

    def _reports(self, book):
        # work/*.md belongs to the project lead. Only the private subdirectory
        # contains generated student reports. The existing checkpoint stays put.
        reports = self.folder / "student"
        reports.mkdir(exist_ok=True)
        files = {"progress.md": progress(book), "decisions.md":
                 "# Decisions Log\n" + "".join(f"- {one_line(d)}\n" for d in book.decisions)}
        for name, value in files.items():
            path = reports / name
            if not path.exists() or path.read_text(encoding="utf-8") != value:
                write_atomic(path, value)

    def load(self):
        with self.lock:
            book = self._read()
            if self.path.exists():
                self._reports(book)
            return book

    def save(self, book):
        with self.lock:
            if self._read().revision != book.revision:
                raise StudyError("Another window saved progress first. Refresh before continuing.")
            updated = book.model_copy(update={"revision": book.revision + 1})
            write_atomic(self.path, updated.model_dump_json(indent=2))
            book.revision = updated.revision
            try:
                self._reports(book)
            except OSError:
                raise StudyError("Turn saved. Close any locked progress files and refresh to "
                                 "regenerate the reports.") from None

    def flag(self, book, source, message):
        record = f"{datetime.now():%Y-%m-%d %H:%M} | {source} | Stopped | {message}"
        if record not in book.decisions:
            book.decisions.append(record)
            self.save(book)
