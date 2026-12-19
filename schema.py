"""Contracts shared across the three narrow agents and the lead."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


MIN_QUESTIONS = 3
MAX_QUESTIONS = 50


def require_count(count):
    if type(count) is not int or not MIN_QUESTIONS <= count <= MAX_QUESTIONS:
        raise StudyError(f"Choose a whole number from {MIN_QUESTIONS} to {MAX_QUESTIONS}.")


def canonical(text):
    return " ".join(text.casefold().split()).rstrip(" .?!؟")


class StudyError(Exception):
    """Safe to display to a student."""


class SourceError(StudyError):
    """A student action on the source is required."""


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Summary(Contract):
    topic: str
    concepts: list[str]
    definitions: list[str]
    relationships: list[str]
    warnings: list[str]
    usable: bool

    @model_validator(mode="after")
    def verify(self):
        items = self.concepts + self.definitions + self.relationships
        if len(" ".join([self.topic, *items]).split()) > 285:
            raise ValueError("Summary exceeds the word limit.")
        if self.usable and (not self.topic or not self.concepts or len(self.topic) > 85):
            raise ValueError("Missing topic or key concepts.")
        return self


class QuizBrief(Contract):
    # This extra evidence is transient. It is never displayed in the quiz.
    summary: Summary
    facts: list[str]


class Guide(Contract):
    uid: str
    created: str
    source: str
    summary: Summary


class Question(Contract):
    concept: str
    prompt: str
    rubric: str
    retry: str

    @model_validator(mode="after")
    def verify(self):
        for field in (self.prompt, self.retry):
            if not field or len(field) > 500 or field.count("?") + field.count("؟") > 1:
                raise ValueError("Use one short question per prompt.")
        if not self.rubric or not self.concept or canonical(self.retry) == canonical(self.prompt):
            raise ValueError("Missing rubric, concept or distinct retry.")
        return self


class Batch(Contract):
    questions: list[Question]


class Plan(Contract):
    questions: list[Question]

    @model_validator(mode="after")
    def verify(self):
        if len({canonical(q.prompt) for q in self.questions}) != len(self.questions):
            raise ValueError("Duplicate prompts.")
        if not MIN_QUESTIONS <= len(self.questions) <= MAX_QUESTIONS:
            raise ValueError("Expected 3 to 50 original questions.")
        return self


class Verdict(Contract):
    correct: bool
    reason: str
    gap: str

    @model_validator(mode="after")
    def verify(self):
        if not self.reason or (not self.correct and not self.gap):
            raise ValueError("Missing verdict feedback.")
        return self


class Lesson(Contract):
    explanation: str
    check: str
    check_rubric: str

    @model_validator(mode="after")
    def verify(self):
        if not all((self.explanation, self.check, self.check_rubric)):
            raise ValueError("Incomplete tutoring handoff.")
        if self.check.count("?") + self.check.count("؟") > 1:
            raise ValueError("Ask only one check-in question.")
        return self


class Understanding(Contract):
    understood: bool
    feedback: str


class Item(Contract):
    uid: str
    root: str
    question: Question
    attempt: int = 0

    @property
    def prompt(self):
        return self.question.retry if self.attempt % 2 else self.question.prompt


class Mark(Contract):
    item: Item
    answer: str
    verdict: Verdict
    date: str
    lesson: Lesson | None = None
    check_answer: str = ""
    checked: Understanding | None = None


class Round(Contract):
    uid: str
    created: str
    mode: Literal["openai"] = "openai"
    model: str
    source: str
    topic: str
    summary: Summary
    queue: list[Item]
    total: int = Field(ge=MIN_QUESTIONS, le=MAX_QUESTIONS)
    marks: list[Mark] = Field(default_factory=list)
    phase: Literal["quiz", "check", "done"] = "quiz"
    notice: str = ""

    @property
    def correct(self):
        return sum(m.verdict.correct for m in self.marks)

    @property
    def recovered(self):
        return sum(m.verdict.correct and m.item.attempt > 0 for m in self.marks)

    @property
    def weak(self):
        missing = {}
        for mark in self.marks:
            if mark.verdict.correct:
                missing.pop(mark.item.root, None)
            else:
                missing[mark.item.root] = mark
        return missing

    @property
    def key(self):
        return (self.mode, " ".join(self.topic.casefold().split()))


class Book(Contract):
    revision: int = 0
    guides: list[Guide] = Field(default_factory=list)
    rounds: list[Round] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def import_v2(cls, data):
        # Older archives may include local practice rounds. Only real API
        # sessions are part of the student's record in this edition.
        if isinstance(data, dict) and "guides" not in data and "rounds" in data:
            data = dict(data)
            data["rounds"] = [r for r in data["rounds"]
                              if not isinstance(r, dict) or r.get("mode", "openai") == "openai"]
        return data

    def guide(self, uid):
        return next((g for g in self.guides if g.uid == uid), None)

    def find(self, uid):
        return next((r for r in self.rounds if r.uid == uid), None)

    def stats(self, key):
        related = [r for r in self.rounds if r.key == key]
        correct = sum(r.correct for r in related)
        repeats = sum(r.recovered for r in related)
        weak = sum(len(r.weak) for r in related)
        return correct, repeats, weak, correct >= 3 and repeats > 0 and weak == 0
