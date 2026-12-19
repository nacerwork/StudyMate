# Project progress

## Goal

Adopt the course baseline for development while keeping StudyMate usable with Gemini.

## Completed

- Located a conflict between generated reports and shared project records. Moved student reports to a private subdirectory and kept the checkpoint path unchanged.
- Separated the developer roles, study roles, source, tests and state. Added the procedure, tool permissions and verification hooks.
- Preserved the original study workflow and added checks for bad handoffs, collisions and the five course scenarios.

## Evidence

Offline verification on 16 December 2026 used Python 3.12 on Linux with the requirements installed in a clean virtual environment.

| Check | Observed result |
| --- | --- |
| Baseline | 32 original tests passed before restructuring. |
| Extracted project | `python -m tools.verify` checked 29 files and passed 50 tests in 8.761 seconds of test execution. This includes the 32 original cases and 18 additional tests. |
| Scenario routing | All five cases matched the expected routes. Planned specialist calls in table order were 0, 1, 3, 0 and 3. No extra calls were planned. The production case stopped for authorization. |
| Hook behavior | Six hook tests passed. The temporary project failed verification with missing or failing tests and passed after correction. No false pass was observed in those negative cases. |
| Application | The launcher returned healthy Streamlit and home page responses. Simulated provider tests exercised uploads, summaries, quizzes, tutoring, pause, resume and search. |
| Packaging | A Git check included the project records and shared configuration while excluding the private files tested. Local document links resolved. |
| Claude Code | Version 2.1.348 ran the local doctor check. The project remained untrusted in the test environment, so the shared allow rules were inactive there. The hook scripts ran separately with test events. |

See [the scenario guide](../docs/scenarios.md) and [the implementation map](../docs/course-guide.md). No live agents were invoked. Real token totals, tool errors, human intervention counts, model latency and agent success rates remain unmeasured.

## Review of the baseline

Keep three developer roles. The current evidence provides no reason to add a fourth. Next, compare the five expected routes with observed behavior in a trusted, signed-in Claude Code session before expanding the workflow.

## Current status and open risks

The offline suite covers application behavior through simulated provider responses. A live Claude Code review, actual usage metrics and a live Gemini response need signed-in sessions. No live review verdict is recorded. Keep any private results out of this shared file.
