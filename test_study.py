"""Offline tests. API traffic is intercepted at the SDK's HTTP boundary."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlsplit, parse_qs
from unittest.mock import Mock
import httpx
from openai import OpenAI
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
from src.study import lead, discovery
from src.study.agents import Team
from src.study.schema import Book, SourceError, StudyError
from src.study.storage import Store, progress
from src.study.source import Source, extract, sources

NOTES = Source("notes.txt", "The student supplied this text. Only the summarizer should receive it.")
GUIDE = dict(topic="Learning", concepts=["Recall"], definitions=["Recall means remembering."],
             relationships=["Practice supports recall."], warnings=[], usable=True)


def sample_pdf(blank_page=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 720 Td (A router connects different networks using IP addresses.) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    if blank_page:
        writer.add_blank_page(width=600, height=800)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class SimulatedAPI:
    def __init__(self, purpose=None):
        self.purpose = purpose
        self.calls = []
        self.http = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.client = OpenAI(api_key="private-test-key", http_client=self.http)
        self.team = Team.online("private-test-key", "gemini-3.5-flash-lite", self.client)

    def respond(self, req):
        post = json.loads(req.content)
        assert req.url.path.endswith("/chat/completions")
        system, user = post["messages"]
        self.calls.append({"input": user["content"], "instructions": system["content"]})
        if "google" in post:
            assert post["google"] == {"grounding": {"google_search": {}}}
            urls = ["https://university.example.edu/archive/", "javascript:alert(1)",
                    "https://127.0.0.1/example", "https://university.example.edu/archive/"]
            message = {"role": "assistant", "content": "Reading. https://uncited.example.edu/",
                       "annotations": [{"type": "url_citation", "url_citation": {
                           "title": "Course archive", "url": url, "start_index": 0, "end_index": 7}}
                           for url in urls]}
        else:
            assert post["response_format"] == {"type": "json_object"}
            params = json.loads(user["content"])
            name = json.loads(system["content"].split("Schema: ")[-1])["title"]
            if name == "Summary":
                value = GUIDE
            elif name == "QuizBrief":
                count = 2 if self.purpose == "short" else params["requested_questions"]
                value = {"summary": GUIDE, "facts":[f"Evidence {n}" for n in range(count)]}
            elif name == "Batch":
                targets = params["targets"]
                if self.purpose == "duplicate" and params["earlier_questions"]:
                    targets[0] = "Evidence 0"
                value = {"questions": [dict(prompt=f"Explain {x}?", rubric=f"Criterion {x}",
                                             retry=f"How would you apply {x}?", concept=x)
                                       for x in targets]}
            elif name == "Verdict":
                ok = params["student_answer"] == "right"
                value = {"correct":ok,"reason":"Feedback","gap":"" if ok else "Missing concept"}
            elif name == "Lesson":
                value = dict(explanation="A different example.",check="Can you restate it?",
                             check_rubric="The student can apply this idea.")
            elif name == "Understanding":
                value = dict(understood=params["student_answer"] == "right", feedback="Check processed.")
            else:
                raise AssertionError(name)
            message = {"role": "assistant", "content": json.dumps(value)}
        return httpx.Response(200, json=dict(id="chat_1", object="chat.completion",
            created=1700000000, model=post["model"],
            choices=[dict(index=0, finish_reason="stop", message=message)]))


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.api = SimulatedAPI()
        self.addCleanup(self.api.http.close)
        self.team = self.api.team
        self.book = Book()

    def start(self, count=3):
        self.book, self.uid = lead.start(self.book, self.team, NOTES, count=count)
        return self.book.find(self.uid)

    def answer(self, *values):
        for x in values:
            self.book = lead.answer(self.book, self.team, self.uid, x)
        return self.book.find(self.uid)

    def test_standalone_summary_no_quiz(self):
        self.book, key = lead.summarize_notes(self.book, self.team, NOTES)
        self.assertEqual(len(self.api.calls), 1)
        self.assertEqual(self.book.guide(key).summary.topic, "Learning")
        self.assertFalse(self.book.rounds)
        with tempfile.TemporaryDirectory() as temp:
            store = Store(temp)
            store.save(self.book)
            self.assertEqual(store.load().guide(key), self.book.guide(key))
        self.start()
        self.assertEqual(len(self.book.guides), 1)

    def test_older_records_keep_scored_sessions(self):
        self.start(3)
        original = self.book.model_dump()
        del original["guides"]
        original["rounds"].append(dict(original["rounds"][0], mode="practice"))
        restored = Book.model_validate(original)
        self.assertEqual(restored, self.book)

    def test_long_coverage_warning_can_be_reopened(self):
        source = Source("partial.pdf", NOTES.text, ("Missing text " * 155 + "on these pages.",))
        updated, uid = lead.summarize_notes(self.book, self.team, source)
        restored = Book.model_validate_json(updated.model_dump_json())
        self.assertTrue(restored.guide(uid).summary.warnings)
        self.assertTrue(restored.decisions)

    def test_50_then_pause_retry_and_complete(self):
        r = self.start(50)
        self.assertEqual(len({q.prompt for q in r.queue}),50)
        self.assertEqual([json.loads(c["input"])["count"] for c in self.api.calls[1:]],
                         [8,8,8,8,8,8,2])
        self.assertFalse(self.book.guides)
        self.assertTrue(all(NOTES.text not in c["input"] for c in self.api.calls[1:]))
        r = self.answer("wrong")
        self.assertEqual(r.phase,"check")
        self.assertTrue(r.marks[-1].lesson)
        self.assertEqual(len(r.weak),1)
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            store.save(self.book)
            self.book=Store(temp).load()
            self.assertEqual(self.book.find(self.uid).phase,"check")
        r = self.answer("right")
        self.assertEqual(r.correct,0)
        self.assertEqual(r.queue[0].attempt,0)
        r = self.answer("right")
        self.assertEqual(r.queue[0].attempt,1)
        r = self.answer("right")
        self.assertEqual(self.book.stats(r.key),(2,1,0,False))
        r = self.answer(*(["right"] * 48))
        self.assertEqual(r.phase, "done")
        self.assertEqual(self.book.stats(r.key),(50,1,0,True))
        self.assertEqual(progress(self.book).count("status: re-explained"),1)
        self.assertNotIn("private-test-key",self.book.model_dump_json())
        with self.assertRaises(StudyError):
            self.answer("right")

    def test_exact_count_between_batches(self):
        for n in [3,4,5,6,8,9,17,25,49]:
            self.book=Book()
            self.assertEqual(len(self.start(n).queue),n)

    def test_count_limits_before_model_call(self):
        for n in [0,2,51,4.5,True]:
            with self.assertRaises(StudyError):
                self.start(n)
        self.assertFalse(self.api.calls)

    def test_short_and_duplicate_material_does_not_save(self):
        for fault,expected in (("short",SourceError),("duplicate",StudyError)):
            self.api.purpose=fault
            with self.assertRaises(expected):
                self.start(10)
            self.assertFalse(self.book.rounds)

    def test_clean_sweep_and_blank(self):
        self.start()
        with self.assertRaises(StudyError):
            self.answer("  ")
        r=self.answer("right","right","right")
        self.assertEqual(self.book.stats(r.key),(3,0,0,False))
        self.assertTrue(all(not m.lesson for m in r.marks))
        self.assertEqual(r.phase,"done")

    def test_repeated_misses(self):
        self.start()
        r=self.answer("right","right","wrong","unsure","wrong","right")
        self.assertEqual(r.queue[0].attempt,2)
        self.assertEqual(len(r.weak),1)
        r=self.answer("right")
        self.assertEqual(self.book.stats(r.key),(3,1,0,True))
        self.assertIn("status: still weak",progress(self.book))

    def test_duplicate_writer_and_bad_file(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            self.start()
            store.save(self.book)
            stale=store.load()
            self.answer("right")
            store.save(self.book)
            with self.assertRaises(StudyError):
                store.save(stale)
            store.path.write_text("{bad")
            with self.assertRaises(StudyError):
                store.load()
            self.assertEqual(store.path.read_text(),"{bad")

    def test_tutor_failure_rollback(self):
        self.start()
        previous=self.book.model_dump_json()
        team=Team(self.team.summarizer,self.team.quizmaster,Mock())
        team.tutor.teach.side_effect=StudyError("offline")
        with self.assertRaises(StudyError):
            lead.answer(self.book,team,self.uid,"wrong")
        self.assertEqual(previous,self.book.model_dump_json())

    def test_live_search_uses_only_web_citations(self):
        for category in [discovery.EXAMS,discovery.RESOURCES]:
            results=discovery.web_lookup("Linear algebra", category, "test", "gemini-3.5-flash-lite",self.api.client)
            self.assertEqual([r.url for r in results],["https://university.example.edu/archive/"])
            self.assertEqual(json.loads(self.api.calls[-1]["input"]),{"subject":"Linear algebra"})
        self.assertIn("past examination",self.api.calls[0]["instructions"])
        self.assertIn("textbooks",self.api.calls[1]["instructions"])


class SearchTests(unittest.TestCase):
    def test_catalog_and_index(self):
        self.assertGreater(len(discovery.catalog()),2900)
        for category,_,code,item in discovery.catalog():
            self.assertTrue(discovery.safe_link(item.url))
            self.assertEqual(discovery.COLLECTIONS[code][-1],category)
        results=discovery.lookup("Machine learning",discovery.EXAMS)
        self.assertGreaterEqual(len({r.region for r in results}),3)
        self.assertTrue(any(r.url.endswith(".pdf") for r in results))
        guides=discovery.lookup("machine learning",discovery.RESOURCES)
        self.assertTrue(any("Stanford" in r.source for r in guides))
        self.assertTrue({r.url for r in guides}.isdisjoint(r.url for r in results))
        self.assertTrue(discovery.lookup("شبكات الحاسوب",discovery.EXAMS))
        self.assertTrue(discovery.lookup("Data structures and algorithms",discovery.RESOURCES))

    def test_common_subjects_have_both_types(self):
        for name in ("Cloud computing", "Deep learning", "Computer networks", "C++", "Cybersecurity"):
            for category in (discovery.EXAMS, discovery.RESOURCES):
                with self.subTest(name=name, category=category):
                    self.assertTrue(discovery.lookup(name,category))

    def test_unknown_topic_international_shortcuts(self):
        term="C++ & Lambdas"
        urls=discovery.directories(term,discovery.EXAMS)
        self.assertGreaterEqual(len(urls),4)
        self.assertTrue(all(term in parse_qs(urlsplit(url).query)["q"][0] for _,url in urls))
        self.assertEqual(discovery.lookup("nonexistentxyzabc",discovery.EXAMS),[])
        for topic in ["","  ","?","a"*121]:
            with self.assertRaises(StudyError):
                discovery.lookup(topic,discovery.EXAMS)

    def test_bad_links(self):
        for url in ["http://test.org","javascript:alert()","https://test.org@localhost",
                    "https://127.0.0.1:88/test","https://[bad","https://test.local/"]:
            self.assertFalse(discovery.safe_link(url))

class IngestionTests(unittest.TestCase):
    def test_text_and_folder(self):
        data = NOTES.text.encode()
        self.assertEqual(extract("source.md", data).text, NOTES.text)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/"intro.txt").write_bytes(data)
            (p/"file.exe").write_bytes(data)
            self.assertEqual(sources(p), [p/"intro.txt"])

    def test_bad_files(self):
        for name, data in [("a.txt", b""), ("a.txt", b"short"), ("a.pdf", b"broken"),
                           ("a.txt", b"x"*90001), ("a.md", b"\xff"*100), ("x.bin", b"no")]:
            with self.assertRaises(SourceError):
                extract(name, data)

    def test_partial_pdf(self):
        source = extract("class.pdf", sample_pdf(blank_page=True))
        self.assertIn("router", source.text)
        self.assertIn("pages 2", source.warnings[0])

    def test_source_warning_log(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(temp)
            book = store.load()
            store.flag(book, "a.pdf", "Locked PDF")
            self.assertIn("Locked PDF", (Path(temp)/"student"/"decisions.md").read_text(encoding="utf-8"))


