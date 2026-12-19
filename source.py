"""Read text without following filenames from the browser or executing note contents."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from pypdf import PdfReader
from .schema import SourceError

MAX_BYTES = 12 * 1024 * 1024
MAX_CHARS = 90000
MAX_PAGES = 120
TYPES = (".txt", ".md", ".pdf")


@dataclass(frozen=True)
class Source:
    name: str
    text: str
    warnings: tuple[str, ...] = ()


def sources(folder: Path):
    if not folder.exists():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and not p.is_symlink() and p.suffix.lower() in TYPES)


def extract(name: str, data: bytes) -> Source:
    if not data:
        raise SourceError("The file is empty. Add your notes and try again.")
    if len(data) > MAX_BYTES:
        raise SourceError("This file exceeds 12 MB. Split it into smaller sections.")
    suffix = Path(name).suffix.lower()
    warnings = []
    if suffix == ".pdf":
        try:
            pdf = PdfReader(BytesIO(data))
            if pdf.is_encrypted and not pdf.decrypt(""):
                raise SourceError("This PDF is locked. Provide an unlocked copy.")
            if len(pdf.pages) > MAX_PAGES:
                raise SourceError("Over 120 pages. Split the PDF by chapter before studying.")
            parts, failed, length = [], [], 0
            for index, page in enumerate(pdf.pages, 1):
                try:
                    block = (page.extract_text() or "").strip()
                except Exception:
                    block = ""
                if not block or not any(c.isalnum() for c in block):
                    failed.append(str(index))
                else:
                    length += len(block)
                    if length > MAX_CHARS:
                        raise SourceError("Over 90,000 characters. Split this PDF by chapter.")
                    parts.append(f"[Page {index}]\n{block}")
            if not parts:
                raise SourceError("No readable PDF text. Use OCR on a scan or paste the text.")
            if failed:
                warnings.append("No readable text on PDF pages " + ", ".join(failed) +
                                ". Only readable pages are covered. Use OCR to include the others.")
            text = "\n".join(parts)
        except SourceError:
            raise
        except Exception as exc:
            raise SourceError("Cannot read this PDF. Re-export it or paste the notes.") from exc
    elif suffix in TYPES:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError as exc:
            raise SourceError("Save your notes as UTF-8 text or paste them here.") from exc
    else:
        raise SourceError("Choose a PDF, TXT or Markdown file.")
    text = text.strip()
    if len(text) > MAX_CHARS:
        raise SourceError("Over 90,000 characters. Split these notes into smaller sections.")
    if "\x00" in text or text.count("�") > max(2, len(text) // 100):
        raise SourceError("The text is garbled. Check the encoding or paste readable notes.")
    if len(re.sub(r"\W", "", text)) < 35:
        raise SourceError("Too little readable material. Include a few complete sentences.")
    if text.endswith(("...", "…")):
        warnings.append("The ending may be cut off. Check the last sentence for missing text.")
    return Source(name, text, tuple(warnings))
