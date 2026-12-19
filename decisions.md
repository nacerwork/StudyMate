# Project decisions

| Date | Decision | Reason and consequence |
| --- | --- | --- |
| 2026-12-16 | Keep Claude Code in charge of development and Gemini in the student application. | Researchers, builders and reviewers work on the repository. Learners still use Summarizer, Quizmaster and Tutor with the same provider settings. |
| 2026-12-16 | Keep the two root entry points and place the study package in `src/study/`. | Windows and PyCharm launch instructions remain the same. Imports inside the project use `src.study`. |
| 2026-12-16 | Leave the checkpoint at `work/state.json` and put regenerated reports in `work/student/`. | Old checkpoints stay readable. App saves cannot replace the team's project records. Only the three project Markdown files under `work/` belong in Git. |
| 2026-12-16 | Verify each guide and quiz turn separately before saving. | The lead can reject a questionable result without changing the previous checkpoint or calling another model. |
| 2026-12-16 | Use Python hooks and the active project interpreter. | The same checks run on Windows and Linux without separate shell scripts. Launch Claude Code in an environment with the requirements installed. |
| 2026-12-16 | Keep the three developer roles and postpone extra integrations. | The five offline scenarios cover the baseline. Evaluate real sessions before adding MCP servers, more agents or parallel writers. |
