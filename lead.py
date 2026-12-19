"""LangGraph lead. One invocation is one atomic student action, ending at a human turn."""
from datetime import date
from typing import TypedDict
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from .schema import Book, Summary, Guide, QuizBrief, Round, Mark, Item, SourceError, StudyError, require_count
from .source import Source
from .provider import DEFAULT_MODEL
from .verification import verify_guide, verify_round


class Turn(TypedDict, total=False):
    book: Book
    action: str
    uid: str
    answer: str
    source: Source
    count: int
    topic: str
    model: str
    summary: Summary
    brief: QuizBrief
    day: str
    route: str


def _current(state):
    current = state["book"].find(state["uid"])
    if not current or current.phase == "done":
        raise StudyError("This round is closed or missing. Open your saved sessions.")
    return current


def _lead(state):
    if state["action"] == "summary":
        return {"route": "summarizer"}
    if state["action"] == "start":
        require_count(state["count"])
        return {"route": "summarizer"}
    if state["action"] != "answer" or not state["answer"].strip():
        raise StudyError("Enter an answer before continuing.")
    return {"route": "tutor_check" if _current(state).phase == "check" else "quizmaster_grade"}


def _finish_turn(state):
    book, uid = state["book"], state["uid"]
    if state["action"] == "summary":
        verify_guide(book, uid)
    else:
        current = _current(state)
        verify_round(current)
        if not current.queue:
            current.phase = "done"
    return {"book": book}


def build_graph(team):
    def summarize(s):
        if s["action"] == "summary":
            result = team.summarizer.read(s["source"])
            update = {"route": "save_guide"}
        else:
            brief = team.summarizer.prepare(s["source"], s["count"])
            result = brief.summary
            update = {"brief": brief, "route": "quizmaster_plan"}
        if not result.usable:
            raise SourceError(" ".join(result.warnings) or
                              "Add more complete notes to support your request.")
        result.warnings = list(dict.fromkeys([*s["source"].warnings, *result.warnings]))
        for warning in result.warnings:
            s["book"].decisions.append(f'{s["day"]} | {s["source"].name} | Partial coverage | {warning}')
        return {**update, "summary": result, "book": s["book"]}

    def save_guide(s):
        guide = Guide(uid=s["uid"], created=s["day"], source=s["source"].name, summary=s["summary"])
        s["book"].guides.append(guide)
        return {"book": s["book"]}

    def plan(s):
        book, summary = s["book"], s["summary"]
        topic = s["topic"].strip() or summary.topic
        key = ("openai", " ".join(topic.casefold().split()))
        previous = []
        for old in book.rounds:
            if old.key == key:
                if old.phase != "done":
                    raise StudyError(f'Open the unfinished "{old.topic}" round in Progress to continue.')
                previous.extend(m.item.question.concept for m in old.marks if not m.verdict.correct)
        plan = team.quizmaster.plan(s["brief"], s["count"], list(dict.fromkeys(previous))[-12:])
        if len(plan.questions) != s["count"]:
            raise StudyError("The question count did not match. Please retry.")
        queue = []
        for i, question in enumerate(plan.questions, 1):
            ident = f'{s["uid"]}-Q{i}'
            queue.append(Item(uid=ident, root=ident, question=question))
        book.rounds.append(Round(uid=s["uid"], model=s["model"],
                                 created=s["day"], source=s["source"].name, topic=topic,
                                 summary=summary, queue=queue, total=len(queue)))
        return {"book": book}

    def grade(s):
        r = _current(s)
        active = r.queue[0]
        verdict = team.quizmaster.grade(r.summary, active, s["answer"])
        r.marks.append(Mark(item=r.queue.pop(0), answer=s["answer"],
                            verdict=verdict, date=s["day"]))
        r.notice = ""
        if not verdict.correct:
            attempt = active.attempt + 1
            retry = Item(uid=f"{active.root}-R{attempt}", root=active.root,
                         attempt=attempt, question=active.question)
            # Leave one other question in front when possible. Never create two
            # live retries for the same original.
            r.queue.insert(min(1, len(r.queue)), retry)
        return {"book": s["book"], "route": "verify" if verdict.correct else "tutor"}

    def teach(s):
        r = _current(s)
        missed = r.marks[-1]
        last = next((m.lesson.explanation for m in reversed(r.marks[:-1])
                     if m.item.root == missed.item.root and m.lesson), "")
        missed.lesson = team.tutor.teach(r.summary, missed, last)
        r.phase = "check"
        return {"book": s["book"]}

    def check(s):
        r = _current(s)
        mark = r.marks[-1]
        mark.checked = team.tutor.check(mark.lesson, s["answer"])
        mark.check_answer = s["answer"]
        r.notice = mark.checked.feedback
        r.phase = "quiz"
        return {"book": s["book"]}

    graph = StateGraph(Turn)
    for name, node in [
        ("lead", _lead), ("summarizer", summarize), ("save_guide", save_guide),
        ("quizmaster_plan", plan),
        ("quizmaster_grade", grade), ("tutor", teach), ("tutor_check", check),
        ("verify", _finish_turn)
    ]:
        graph.add_node(name, node)
    graph.add_edge(START, "lead")
    graph.add_conditional_edges("lead", lambda s: s["route"],
                                ["summarizer", "quizmaster_grade", "tutor_check"])
    graph.add_conditional_edges("summarizer", lambda s: s["route"], ["save_guide", "quizmaster_plan"])
    graph.add_edge("save_guide", "verify")
    graph.add_conditional_edges("quizmaster_grade", lambda s: s["route"], ["verify", "tutor"])
    for name in ("quizmaster_plan", "tutor", "tutor_check"):
        graph.add_edge(name, "verify")
    graph.add_edge("verify", END)
    return graph.compile()


def summarize_notes(book, team, source):
    uid = uuid4().hex[:12]
    result = build_graph(team).invoke(Turn(
        book=book.model_copy(deep=True), action="summary", uid=uid, source=source,
        day=date.today().isoformat()))
    return result["book"], uid


def start(book, team, source, *, topic="", count=5, model=DEFAULT_MODEL):
    uid = uuid4().hex[:12]
    result = build_graph(team).invoke(Turn(
        book=book.model_copy(deep=True), action="start", uid=uid, source=source,
        topic=topic, count=count, model=model, day=date.today().isoformat()))
    return result["book"], uid


def answer(book, team, uid, text):
    result = build_graph(team).invoke(Turn(book=book.model_copy(deep=True),
        action="answer", uid=uid, answer=text.strip(), day=date.today().isoformat()))
    return result["book"]
