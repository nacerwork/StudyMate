"""Read-only checks on a candidate turn before the lead returns it for saving."""
from .schema import Book, Round, StudyError


def verify_guide(book: Book, uid: str) -> None:
    guides = [g for g in book.guides if g.uid == uid]
    if len(guides) != 1 or book.find(uid) or not guides[0].summary.usable:
        raise StudyError("This summary failed verification. Your previous work is intact.")


def verify_round(current: Round) -> None:
    """Account for every original exactly once, including after a delayed retry."""
    pending = [item.root for item in current.queue]
    resolved = [mark.item.root for mark in current.marks if mark.verdict.correct]
    all_items = [*current.queue, *(mark.item for mark in current.marks)]
    # Derive identities from actual originals, including older saved rounds.
    expected = {item.uid for item in all_items if item.attempt == 0}
    if (len(expected) != current.total
            or len({item.uid for item in all_items}) != len(all_items)
            or any(item.root != item.uid for item in all_items if item.attempt == 0)
            or len(pending) + len(resolved) != current.total
            or set(pending + resolved) != expected
            or any(item.root not in expected for item in all_items)
            or set(current.weak) != {item.root for item in current.queue if item.attempt}):
        raise StudyError("The round failed its consistency check. Your previous turn is intact.")
    if current.phase == "check":
        last = current.marks[-1] if current.marks else None
        if not last or last.verdict.correct or not last.lesson or last.checked is not None:
            raise StudyError("Missing Tutor check-in. Retry your previous answer.")
