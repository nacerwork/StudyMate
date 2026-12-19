"""Local single-student interface. Run via main.py or streamlit run app.py."""
import os
from html import escape
from pathlib import Path

# The app never opts the student into external graph tracing.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import streamlit as st
from dotenv import dotenv_values
from filelock import Timeout

from src.study import lead, discovery, art
from src.study.screen import text, render_guide, results
from src.study.agents import Team
from src.study.provider import GOOGLE, OPENAI, settings
from src.study.schema import SourceError, StudyError, MAX_QUESTIONS, MIN_QUESTIONS
from src.study.source import sources, extract, MAX_BYTES
from src.study.storage import Store, progress

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("STUDYMATE_DATA", ROOT))
ENV = dotenv_values(ROOT / ".env", interpolate=False)
BASE_URL, DEFAULT, ENV_KEY = settings(ENV)
st.set_page_config(page_title="StudyMate", page_icon="📚", layout="wide",
                   initial_sidebar_state="collapsed")
st.html(ROOT / "src" / "study" / "theme.css")
state = st.session_state
state.setdefault("view", "home")
state.setdefault("uid", "")


def heading(title, desc):
    st.html(f'<div class="heading">{escape(title)}</div><div class="sub">{escape(desc)}</div>')


def goto(view, uid=""):
    if view == "home":
        state.pop("web", None)
        state.pop("result_query", None)
    # The extracted copy is only needed between Home, a fresh guide and quiz settings.
    if view not in ("guide", "quiz"):
        state.pop("active_source", None)
    state.view, state.uid = view, uid
    st.rerun()


def header():
    with st.container(key="mast", horizontal=True, vertical_alignment="center", gap="small"):
        with st.container(key="identity", width="stretch"):
            st.html(f'<div class="brand">{art.LOGO}<div>Study<span>Mate</span></div></div>')
        if st.button("Home", icon=":material/home:", type="tertiary", key="study_nav"):
            goto("home")
        if st.button("Progress", icon=":material/insert_chart_outlined:", type="tertiary"):
            goto("history")
        with st.popover("Settings", icon=":material/tune:"):
            text("AI settings", "smalltitle")
            google = BASE_URL == GOOGLE
            st.caption(f"Endpoint · {BASE_URL}")
            st.text_input("Google AI Studio API Key" if google else "Provider API key",
                          type="password", key="entered_key_" + BASE_URL,
                          placeholder="Using local key" if ENV_KEY else ("AIza..." if google else "API key"))
            st.text_input("Model", value=DEFAULT, key="model_" + BASE_URL)
            st.caption("Press Enter to apply. Session input overrides the local key. "
                       "Set STUDYMATE_BASE_URL in .env to change providers.")
            if google:
                st.caption("Use GEMINI_API_KEY or OPENAI_API_KEY in .env.")
                st.link_button("Manage API keys", "https://aistudio.google.com/apikey")
            elif BASE_URL == OPENAI:
                st.link_button("Manage API keys", "https://platform.openai.com/api-keys")
            if api_key():
                st.success("Key provided. Verified on first request.")
            st.caption("Provider quotas and charges may apply. Catalog searches need no key.")


def api_key():
    return state.get("entered_key_" + BASE_URL, "").strip() or ENV_KEY


def feedback(mark):
    ok = mark.verdict.correct
    label = "Correct" if ok else "Incorrect"
    color = "successline" if ok else "amberline"
    st.html(f'<div class="{color}"><b>{label}</b> &nbsp; {escape(mark.verdict.reason)}</div>')


def save_and_open(updated, uid):
    store.save(updated)
    goto("session", uid)


def keep_upload():
    # Streamlit discards widget state when a page changes. Keep a session-only
    # copy so both activities can use this file, even after visiting Progress.
    file = state.get("incoming")
    if file is not None:
        state.upload = (Path(file.name).name, file.getvalue())


def remove_upload():
    state.pop("upload", None)
    state.pop("active_source", None)


def resource_picker():
    with st.container(key="resource", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            with st.container(width="stretch"):
                st.html('<div class="resource-title">Study resource <span>Optional</span></div>')
            method = st.segmented_control("Source", ["Upload file", "Paste text", "Notes folder"],
                default=state.get("method", "Upload file"), key="pick_method",
                required=True, label_visibility="collapsed")
        state.method = method
        if method == "Upload file":
            if "upload" in state:
                name, data = state.upload
                with st.container(key="attached", horizontal=True, vertical_alignment="center"):
                    with st.container(width="stretch", gap="xxsmall"):
                        text(name, "filename")
                        text(f"{len(data) / 1024:,.1f} KB · Ready for summary or quiz", "muted")
                    st.button("Remove", icon=":material/close:", on_click=remove_upload)
                return True
            st.file_uploader("Upload a study resource (optional)", type=["pdf", "txt", "md"],
                             key="incoming", on_change=keep_upload, label_visibility="collapsed",
                             max_upload_size=MAX_BYTES // (1024 * 1024))
            return False
        if method == "Paste text":
            state.draft_text = st.text_area("Your notes", height=115, label_visibility="collapsed",
                key="paste_notes", value=state.get("draft_text", ""),
                placeholder="Paste your lecture notes here…")
            return bool(state.draft_text.strip())
        paths = sources(DATA / "notes")
        last = state.get("chosen_path")
        state.chosen_path = st.selectbox("File in notes/", paths, format_func=lambda p: p.name,
            index=paths.index(last) if last in paths else None, key="select_file",
            placeholder="Choose a file from notes/" if paths else "Add a PDF, TXT or MD to notes/")
        if st.button("Refresh files", icon=":material/refresh:", type="tertiary"):
            st.rerun()
        return state.chosen_path is not None


def read_resource():
    if state.method == "Upload file":
        return state.upload
    if state.method == "Paste text":
        return "Pasted notes.txt", state.draft_text.encode("utf-8")
    path = state.chosen_path
    if path not in sources(DATA / "notes"):
        raise StudyError("This file is no longer available. Refresh the folder and choose another file.")
    with path.open("rb") as handle:
        return path.name, handle.read(MAX_BYTES + 1)


def begin_activity(quiz):
    try:
        name, data = read_resource()
        source = extract(name, data)
        state.active_source = source
        if quiz:
            goto("quiz")
        team = Team.online(api_key(), MODEL, base_url=BASE_URL)
        with st.spinner("Writing your study guide…"):
            updated, uid = lead.summarize_notes(book, team, source)
        store.save(updated)
        goto("guide", uid)
    except SourceError as exc:
        store.flag(book, name, str(exc))
        text(str(exc), "amberline")
    except StudyError as exc:
        text(str(exc), "amberline")


def quiz_settings():
    source = state.get("active_source")
    if not source:
        goto("home")
    with st.container(key="composer", gap="small"):
        if st.button("Back to home", type="tertiary", icon=":material/arrow_back:"):
            goto("home")
        text("Create a quiz", "smalltitle")
        text(source.name, "filename")
        for warning in source.warnings:
            text(warning, "amberline")
        text("Choose 3–50 questions. You'll answer one at a time.", "muted")
        a, b = st.columns([2, 1])
        with a:
            topic = st.text_input("Topic (optional)", placeholder="Use the topic in your notes",
                                  max_chars=75)
        with b:
            count = st.number_input("Questions (3–50)", min_value=MIN_QUESTIONS,
                                    max_value=MAX_QUESTIONS, value=5, step=1)
        if count > 10:
            text("Long quizzes need detailed notes. More questions mean more API calls and time.", "muted")
        if api_key():
            text("Notes and responses are sent to the selected provider. Usage limits or charges may apply.", "muted")
        else:
            text("Add your API key in Settings to start the quiz.", "muted")
        if st.button("Start quiz", type="primary", width="stretch",
                     icon=":material/arrow_forward:", icon_position="right"):
            try:
                online = Team.online(api_key(), MODEL, base_url=BASE_URL)
                with st.spinner(f"Preparing {count} questions and checking for duplicates…"):
                    updated, uid = lead.start(book, online, source, topic=topic, count=count, model=MODEL)
                save_and_open(updated, uid)
            except SourceError as exc:
                store.flag(book, source.name, str(exc))
                text(str(exc), "amberline")
            except StudyError as exc:
                text(str(exc), "amberline")


def finder():
    previous = state.get("result_query", ("", discovery.RESOURCES))
    with st.container(key="explore"):
        st.html(f'<div class="searchhead">{art.WORLD}<div><div class="smalltitle">Explore a topic</div>'
                '<div class="muted">Find course materials or past papers from around the world.</div></div></div>')
        with st.form("find_topic", border=False):
            query = st.text_input("Topic or subject", value=previous[0], max_chars=120,
                                  placeholder="Enter a topic, e.g. Machine learning", label_visibility="collapsed")
            a, b = st.columns([3, 1], vertical_alignment="center")
            with a:
                selection = st.segmented_control("Look for", [discovery.RESOURCES, discovery.EXAMS],
                     default=previous[1], required=True, label_visibility="collapsed")
            with b:
                search = st.form_submit_button("Search", type="primary", icon=":material/search:", width="stretch")
        if search:
            try:
                state.result_query = (discovery.normalize(query), selection)
            except StudyError as exc:
                state.pop("result_query", None)
                state.pop("web", None)
                text(exc, "amberline")
            else:
                state.web = None
                goto("search")


def home():
    heading("How would you like to study?", "Add your notes once, then choose an activity. Or explore a topic below.")
    ready = resource_picker()
    if ready:
        text("Summaries and quizzes send your notes to the selected provider. Usage limits or charges may apply." if api_key() else
             "Add your API key in Settings to generate a summary or quiz.", "muted")
    left, right = st.columns(2, gap="medium")
    with left, st.container(key="summary_card"):
        st.html(f'<div class="choice">{art.ILLUSTRATION}<h2>Summary</h2>'
                '<p>Turn your notes into a short, downloadable study guide.</p></div>')
        summarize = st.button("Summarize", icon=":material/arrow_forward:", icon_position="right")
    with right, st.container(key="quiz_card"):
        st.html(f'<div class="choice">{art.CARDS}<h2>Quiz</h2>'
                '<p>Practice with 3–50 questions and get help with anything you miss.</p></div>')
        quiz = st.button("Create quiz", icon=":material/arrow_forward:", icon_position="right")
    if summarize or quiz:
        if ready:
            begin_activity(quiz)
        else:
            text("Upload a PDF, TXT or MD file, paste text or select a file from your notes folder first.",
                 "amberline")
    finder()
    pending = [r for r in reversed(book.rounds) if r.phase != "done"]
    if pending:
        with st.container(key="mini"):
            r = pending[0]
            with st.container(horizontal=True, vertical_alignment="center"):
                with st.container(width="stretch"):
                    text("Continue studying", "eyebrow")
                    text(f"{r.topic} · {r.correct} of {r.total} resolved", "history")
                if st.button("Resume", icon=":material/play_arrow:", key="resume_top"):
                    goto("session", r.uid)


def guide(g):
    if g is None:
        goto("home")
    with st.container(key="report"):
        text("Summary", "eyebrow")
        text(g.summary.topic, "question")
        text(f"{g.source}  ·  {g.created}", "muted")
        for warning in g.summary.warnings:
            text(warning, "amberline")
        render_guide(g.summary, g.uid)
        if state.get("active_source") and st.button("Quiz me on this resource", type="primary",
                                                    icon=":material/quiz:"):
            goto("quiz")
        if st.button("Back to home", type="tertiary", icon=":material/arrow_back:"):
            goto("home")


def review(r):
    with st.container(key="report"):
        text("Session complete", "eyebrow")
        text(r.topic, "question")
        final = r.marks[-1]
        feedback(final)
        details = book.stats(r.key)
        text(f"{r.correct} of {r.total} resolved  ·  {len(r.marks)} attempts  ·  "
             f"{r.recovered} successful {'retry' if r.recovered == 1 else 'retries'}", "history")
        if details[3]:
            text(f"Mastered · {details[0]} correct across sessions, including at least one successful retry.", "successline")
        elif not details[1]:
            text("All correct. Mastery stays pending because there was no earlier miss to retry.", "tutorline")
        else:
            text("Still in progress. Review the outstanding questions for this topic.", "tutorline")
        text("Still weak · " + (", ".join(m.item.question.concept for m in r.weak.values()) or "None"), "muted")
        st.divider()
        text("Your study guide", "smalltitle")
        render_guide(r.summary, r.uid)
        with st.expander("Review your attempts"):
            for m in r.marks:
                text(m.item.prompt, "history")
                text("Your answer · " + m.answer)
                feedback(m)
                if m.lesson:
                    text(m.lesson.explanation, "muted")
                st.divider()
        if st.button("Study another topic", type="primary", width="stretch"):
            goto("home")


def session(r):
    if r is None:
        goto("home")
    for warning in r.summary.warnings:
        text(warning, "amberline")
    if r.phase == "done":
        review(r)
        return
    with st.container(key="session"):
        tag = "Quiz"
        st.html(f'<div class="row"><span class="eyebrow">{tag}</span>'
                f'<span class="muted">{r.correct} of {r.total} resolved</span></div>')
        text(r.topic, "smalltitle")
        st.progress(r.correct / r.total)
        check = r.phase == "check"
        item = r.queue[0]
        if check:
            mark = r.marks[-1]
            feedback(mark)
            text("Tutor · A different angle", "eyebrow")
            text(mark.lesson.explanation, "tutorline")
            text("Quick check · Unscored", "muted")
            prompt = mark.lesson.check
        else:
            if r.notice:
                text(r.notice, "tutorline")
            elif r.marks and r.marks[-1].verdict.correct:
                feedback(r.marks[-1])
            tag = "Retry" if item.attempt else "Question"
            number = item.root.rsplit("Q", 1)[-1]
            text(f"Quizmaster  /  {tag} {number} of {r.total}", "eyebrow")
            prompt = item.prompt
        text(prompt, "question")
        form_id = f"{r.uid}-{r.phase}-{len(r.marks)}"
        with st.form("response-" + form_id, border=False):
            val = st.text_area("Your answer", key="entry-" + form_id, height=116, max_chars=3000,
                               placeholder="Answer in your own words…", label_visibility="collapsed")
            submitted = st.form_submit_button("Send check-in" if check else "Check answer",
                                              type="primary", width="stretch")
        if submitted:
            if not (val or "").strip():
                st.warning("Choose or enter an answer first.")
            else:
                try:
                    team = Team.online(api_key(), MODEL, base_url=BASE_URL)
                    with st.spinner("Reviewing your answer…"):
                        updated = lead.answer(book, team, r.uid, val)
                    save_and_open(updated, r.uid)
                except StudyError as exc:
                    text(str(exc), "amberline")
        with st.container(horizontal=True, vertical_alignment="center"):
            if st.button("Pause & exit", type="tertiary", icon=":material/pause:"):
                goto("home")
            text("Submitted answers are saved on this device.", "muted")


def history():
    heading("Your progress", "Resume a question, review a finished lesson or check your weak spots.")
    if book.guides:
        with st.container(key="summary_list"):
            text("Saved summaries", "smalltitle")
            for g in reversed(book.guides):
                with st.container(horizontal=True, vertical_alignment="center"):
                    with st.container(width="stretch"):
                        text(g.summary.topic, "history")
                        text(f"{g.created}  ·  {g.source}", "muted")
                    if st.button("Open summary", key="open-guide-" + g.uid):
                        goto("guide", g.uid)
    if not book.rounds and not book.guides:
        text("Your saved summaries and quizzes will appear here.", "tutorline")
        if st.button("Start studying", type="primary"):
            goto("home")
    if book.rounds:
        text("Quizzes", "smalltitle")
        keys = {r.key for r in book.rounds}
        metrics = [("Sessions", len(book.rounds)), ("Mastered topics", sum(book.stats(k)[3] for k in keys)),
                   ("Open misses", sum(len(r.weak) for r in book.rounds))]
        for col, (label, count) in zip(st.columns(3), metrics):
            with col:
                st.html(f'<div class="tutorline"><div class="score">{count}</div>{label}</div>')
        with st.container(key="history"):
            for index, r in enumerate(reversed(book.rounds)):
                if index:
                    st.divider()
                done = r.phase == "done"
                status = "Completed" if done else "Tutor check-in" if r.phase == "check" else "In progress"
                with st.container(horizontal=True, vertical_alignment="center"):
                    with st.container(width="stretch"):
                        text(r.topic, "history")
                        text(f"{r.created}  ·  {status}  ·  {r.correct}/{r.total} resolved", "muted")
                    if st.button("Review" if done else "Resume", key="open-" + r.uid):
                        goto("session", r.uid)
                for mark in r.weak.values():
                    text("Practice again · " + mark.item.question.concept, "amberline")
        st.download_button("Download progress", progress(book), file_name="progress.md",
                           mime="text/markdown", icon=":material/download:")
    if book.decisions:
        with st.expander("Source warnings"):
            for line in reversed(book.decisions):
                text(line, "muted")


try:
    store = Store(DATA / "work")
    book = store.load()
    header()
    MODEL = state.get("model_" + BASE_URL, DEFAULT).strip()
    if state.view == "history":
        history()
    elif state.view == "quiz":
        quiz_settings()
    elif state.view == "guide":
        guide(book.guide(state.uid))
    elif state.view == "search":
        finder()
        if state.get("result_query"):
            results(*state.result_query, api_key(), MODEL, BASE_URL)
    elif state.view == "session":
        session(book.find(state.uid))
    else:
        home()
except StudyError as exc:
    text(str(exc), "amberline")
except (OSError, Timeout):
    st.error("Could not access the local files. Close locked files and use a writable project folder. "
             "Check Progress before submitting again.")
