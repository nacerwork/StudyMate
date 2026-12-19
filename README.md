# StudyMate

StudyMate is a single-student Python app. It opens in your browser and keeps your progress on your computer. Choose an activity on Home.

**Course project** — Open [the ten-step implementation map](docs/course-guide.md) to see the Researcher, Builder, Reviewer, hooks, permissions and verification steps. [The five scenarios](docs/scenarios.md) explain how to test the development workflow. The Streamlit app uses Gemini independently of Claude Code.

![StudyMate home page](preview.png)

| Activity | What you get | API key |
| --- | --- | --- |
| Summarize | A study guide that you can save as a text file and reopen later | Required |
| Create quiz | 3–50 original questions from your notes, feedback, tutoring and retries | Required |
| Explore a topic → Study resources | Courses, textbooks, reference links and access instructions | Free catalog, optional provider search |
| Explore a topic → Past exams | Links to published papers and exam archives by subject and country | Free catalog, optional provider search |

## Start in PyCharm on Windows

1. Right-click the ZIP and select **Extract All**. Put the extracted folder somewhere writable, such as Documents. Keep the files together.
2. Install [Python for Windows](https://www.python.org/downloads/windows/) if needed. Python 3.12 is recommended. The launcher accepts Python 3.11 through 3.14.
3. In PyCharm choose **File → Open**. Select the inner **StudyMate** folder containing `main.py`, `app.py` and `requirements.txt`. If PyCharm asks for an interpreter, select your installed Python 3.12 or create a virtual environment with that base interpreter.
4. In the Project panel, right-click **main.py → Run 'main'**. The launcher installs missing packages in a private environment on first use. Keep the Run panel open. Allow a few minutes and an internet connection for this step.
5. A browser tab opens automatically. If needed, click the address printed in the Run panel. It usually starts at `http://127.0.0.1:8501`. The launcher selects another port if 8501 is busy.
6. For a quick check, enter **Machine learning** under **Explore a topic**, select **Past exams**, then click **Search**. Select **Study resources** and click **Search** again to see reading material for the same topic.
7. Use the red **Stop** control in PyCharm when finished. Closing a browser tab alone leaves the server running. Next time, run `main.py` again.

**Windows shortcut** Double-click `Start_StudyMate.bat` in the extracted folder and leave its terminal open. To stop, press Ctrl+C in the terminal.

**Manual PowerShell setup** If you prefer to manage the environment yourself, open a terminal in the folder containing `main.py` and run these commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS and Linux** With Python 3.12 and the venv module installed, open a terminal in the project folder and run `python3 main.py`.

## Set up the AI features

Open **Settings**, enter a [Google AI Studio API key](https://aistudio.google.com/apikey) and press Enter. Session input overrides local settings. For future launches copy .env.example to .env beside main.py, set GEMINI_API_KEY and restart. Keep .env private. Environment variables override file entries of the same name. The Google endpoint also accepts a Gemini key in OPENAI_API_KEY. Remove unrelated keys from this app's environment. GEMINI_MODEL defaults to gemini-3.5-flash-lite.

For OpenAI set STUDYMATE_BASE_URL=https://api.openai.com/v1/ and fill OPENAI_API_KEY and OPENAI_MODEL. For another trusted provider set STUDYMATE_BASE_URL to its API root, STUDYMATE_API_KEY to its key and STUDYMATE_MODEL to its model ID. Restart after edits. Providers must accept OpenAI-compatible Chat Completions with JSON object mode. Use HTTPS except for loopback servers. Session model changes also apply to resumed quizzes.

Check provider quotas and data policies before uploading notes. Summarizing normally uses one request. A 50-question quiz normally takes eight preparation requests, then one per graded attempt. A wrong answer triggers additional requests for tutoring and checking understanding. Retries and live web searches can add cost.

## Work with your notes

1. On **Home**, find **Study resource** above the two activity cards. Click **Upload** and select a PDF. You can also choose **Paste text** or **Notes folder**. To use the latter, put a file in `notes/`, click **Refresh files** and select the file. You can skip this section entirely to explore a topic.
2. Confirm that the file name appears. Click **Summarize** for a guide, or **Create quiz** to choose the number of questions. Both actions use the selected resource. Uploading alone starts no AI request.
3. To try both, select **Quiz me on this resource** on a newly generated summary, or return to Home. The upload is available until you click **Remove** or the browser session ends. Use **Remove** to choose a replacement. Switching to pasted notes or a folder file changes the active source. Switch back to **Upload file** to reuse the attachment.

A page reload can start a new session. Your summaries and submitted quizzes remain in **Progress**, but to start a new activity after a reload, add the original resource again. The app keeps raw uploads in session memory and does not copy them to the notes folder.

### Study options and limits

- Use one text-based PDF, UTF-8 TXT or Markdown file per activity. Limits are 12 MB, 120 PDF pages and 90,000 extracted characters. Split long lectures by chapter.
- Images, handwriting and diagrams need a text description. Apply OCR to scans first. Review warnings about missing pages or incomplete text. Automatic checks cannot catch all extraction errors.
- **Summarize** creates concise bullets for key concepts, definitions and relationships. Choose **Download summary** to save a TXT copy, or **Progress → Open summary** to read it later. A quiz starts only if you request one.
- For **Start quiz**, choose any whole number from 3 through 50. Name your topic consistently to group its history, or leave the name blank for automatic naming. If the notes contain too few distinct points, add more detail or reduce the number. A topic with an unfinished quiz can be resumed in Progress.
- Answer one question at a time. An incorrect response brings up a different explanation and one unscored check-in, followed later by a graded retry. Retries add attempts while the original question count stays fixed. Use **Pause & exit** to continue later. Only submitted turns are saved.
- After every original question is resolved, see your results, study guide and attempts. Mastery requires three correct scored answers for the topic across sessions, at least one correct retry and no open misses. A perfect first quiz is complete, with mastery pending under this rule.

## Find a book or past paper

Type a subject, select a category and click **Search**. Open a result title to visit its publisher. Each listing includes a source, a region or reference type, and directions. Some links open a PDF directly. Others open a collection where you choose the year, level or paper.

The local [source index](SOURCES.md) includes university and school-level material. Check the course title, date and syllabus. Coverage varies, and related subjects may appear. If a search is too specific, try a broader course name or the external search shortcuts below the results. Shortcuts open search pages. **Search the web** uses the API only when you click it and requests Google grounding on Gemini. When citations are unavailable, links are labeled as unverified AI suggestions and may be inaccurate or broken. Check their relevance before studying. Opening external sites needs internet access.

![Past exam results for Machine learning](exam-search.png)

## Your data and upgrades

- The launcher binds to the local computer. Use this project for one student. It has no public account or login system.
- Summaries and quizzes send extracted text and the information necessary for each model request to the selected provider. This can include answers, grading criteria and prior weak concepts. Use only material you are allowed to share.
- Catalog matching happens locally. Optional live search uses your subject and the selected category. Opening a shortcut sends the query to the destination search provider.
- Back up `work/state.json` and your own files in `notes/`. The record includes guides, quiz answers, pending prompts, private rubrics, retries and progress. Treat these files as private. The app regenerates private reports in `work/student/`. The team maintains three separate project records in `work/plan.md`, `work/progress.md` and `work/decisions.md`.
- To carry forward saved API-based quizzes from an earlier StudyMate build, extract this ZIP into a **new folder**. Stop both apps, back up the old folder and copy only its `work/state.json` into the new `work/` folder before first use. Leave the new project Markdown files in place. Copy your own notes separately. Do not overwrite a newer study record. Preloaded practice sessions are excluded during import.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| No page appears | Run `main.py` and open the exact local URL printed in the console. Running `app.py` as a normal Python script skips Streamlit. |
| Installation failed | Check your network and Python version, then use the manual setup above. |
| Key or quota error | Reopen Settings, check your key, model access and API balance. The local subject catalog remains available. |
| File is locked or another window saved progress | Close other copies and open reports, refresh the page, then check Progress before submitting again. |
| No relevant exams | Try the full course name or broader subject, use a regional search shortcut or request an optional live search. |

## Project layout

| Path | Responsibility |
| --- | --- |
| `main.py` and `app.py` | PyCharm launcher and Streamlit interface |
| `src/study/` | Application modules, theme and source catalog |
| `CLAUDE.md` and `.claude/` | Development rules, three project agents, procedure, hooks and permissions |
| `docs/` | [PDF implementation map](docs/course-guide.md), [scenario tests](docs/scenarios.md) and [student workflow](docs/study-workflow.md) |
| `work/` | Three shared project Markdown files. Private state and generated student reports are ignored by Git. |
| `tests/` and `tools/` | Offline tests, routing helper and verification command |
| `notes/` | Optional private study material |

## Code and verification

The LangGraph lead in `src/study/lead.py` routes each student action. Summarizer prepares a guide or private evidence for Quizmaster. Quizmaster builds quizzes in batches of up to eight and grades attempts. Tutor handles missed ideas. The independent checks in `src/study/verification.py` run before the app saves the result. Topic search is independent of quiz history.

Run these commands at the root in a Python environment with the requirements installed.

```text
python -m tools.route authentication
python -m tools.verify
```

If you used the automatic Windows launcher, you can run `.\.venv-study\Scripts\python.exe -m tools.verify` in PowerShell. The full check includes syntax checks, the course scenarios, hook behavior, simulated API calls and Streamlit journeys. It needs no API key. The tests use temporary study records and mocked HTTP responses. See [the course guide](docs/course-guide.md) for Claude Code setup and a short demonstration.

## Share the project on GitHub

Use the extracted folder in Git or GitHub Desktop so the shared `.claude/` and `.streamlit/config.toml` files are included. Check the staged file list before publishing. Include the three project records in `work/`. Keep `.env`, personal settings, virtual environments, private notes, `work/state.json` and the generated reports off GitHub. The blank `.env.example` is a template. Each teammate can supply a separate key in the running app.
