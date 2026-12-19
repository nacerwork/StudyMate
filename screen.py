"""Rendering helpers for source links and plain text study guides."""
from html import escape
import streamlit as st
from .provider import GOOGLE
from . import discovery


def text(value, style="readable"):
    st.html(f'<div class="{style}" dir="auto">{escape(str(value))}</div>')


def guide_sections(summary):
    return [("Key concepts", summary.concepts), ("Definitions", summary.definitions),
            ("Relationships and dependencies", summary.relationships)]


def render_guide(summary, uid):
    plain = [summary.topic, ""]
    if summary.warnings:
        plain.extend(["Source warnings", *summary.warnings, ""])
    for title, items in guide_sections(summary):
        items = items or ["No details in the source."]
        plain += [title, *["• " + x for x in items], ""]
        lines = "".join(f'<li dir="auto">{escape(x)}</li>' for x in items)
        st.html(f'<b>{title}</b><ul dir="auto" style="margin:6px 0 0;padding-inline-start:22px">{lines}</ul>')
    st.download_button("Download summary", "\n".join(plain).encode("utf-8-sig"),
                       file_name="StudyMate-summary.txt", mime="text/plain",
                       icon=":material/download:", key="save-" + uid)


def links(items):
    blocks = []
    for item in items:
        if not discovery.safe_link(item.url):
            continue
        blocks.append(f'<div class="finditem"><small>{escape(item.source)} · {escape(item.region)}</small>'
                      f'<a href="{escape(item.url)}" target="_blank" rel="noopener noreferrer" dir="auto">'
                      f'{escape(item.title)} ↗</a><div class="muted">{escape(item.access)}</div></div>')
    if blocks:
        st.html('<div class="resultlist">' + "".join(blocks) + '</div>')


def results(topic, category, key, model, base_url=GOOGLE):
    found = discovery.lookup(topic, category)
    with st.container(key="results"):
        text(category, "eyebrow")
        text(topic, "smalltitle")
        if found:
            hint = ("Papers and archives, including broader subjects. Check the title and syllabus before studying."
                    if category == discovery.EXAMS else
                    "Courses, textbooks and references. Open a title to view the original material.")
            text(hint, "muted")
            links(found)
        else:
            text("No close catalog match. Try a broader subject, a search shortcut or live web search.",
                 "tutorline")
        st.divider()
        text("Search other collections", "history")
        text("These shortcuts open a search for your topic. Results vary by subject.", "muted")
        shortcuts = discovery.directories(topic, category)
        anchors = "".join(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">'
                          f'{escape(label)} ↗</a>' for label, url in shortcuts)
        st.html('<div class="directlinks">' + anchors + '</div>')
        st.divider()
        text("Find more on the web", "history")
        text("Only the topic and search type go to your provider. If live citations are unavailable, links may be unverified AI suggestions."
             + ("" if key else " Add a key in Settings."), "muted")
        if st.button("Search the web", icon=":material/travel_explore:", disabled=not key):
            with st.spinner("Looking for sources…"):
                try:
                    st.session_state.web = discovery.web_lookup(topic, category, key, model, base_url=base_url)
                except discovery.StudyError as exc:
                    st.session_state.web = None
                    text(exc, "amberline")
        if st.session_state.get("web") is not None:
            if st.session_state.web:
                text("Source links · Check each publisher and date", "history")
                links(st.session_state.web)
            else:
                text("No usable source citations were returned. Try the links above.", "muted")
