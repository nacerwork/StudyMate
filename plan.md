# StudyMate development plan

## Goal

Apply the course's Claude Code workflow to StudyMate while preserving the student experience and the existing checkpoint format.

## Scope and ownership

| Stage | Owner | Expected evidence |
| --- | --- | --- |
| Investigate | Researcher | Identify the entry points and ownership of saved files. Check for a collision between the app and project records. |
| Build | Builder | Put application modules in `src/study/`. Add the project roles, development procedure, permission rules, hooks and focused tests. |
| Verify | Lead | Run `python -m tools.verify` and inspect the five task routes. Confirm that private files stay out of version control. |
| Review | Reviewer | Independently check the criteria below and return findings with a verdict. |
| Integrate | Lead | Resolve any findings, repeat the checks and update progress and decisions. |

## Acceptance criteria

- The existing launcher, provider settings, PDF upload, standalone summaries, quizzes, Tutor retries, search and resume behavior still work with the same data models.
- The project has a short constitution, three bounded developer roles and a repeatable change procedure.
- Tests prove that student saves leave all three project records unchanged.
- The command guard rejects dangerous requests, asks before external changes and permits local verification. Syntax errors produce feedback. Failed or missing tests prevent a passing result.
- The five scenarios on slide 17 use the expected routes. Report measured results separately from live model behavior.

## Escalation

Stop before changing provider contracts, migrating private records, publishing to GitHub, deploying or accessing production data. No live credentials, external writes or additional teams are needed for the offline checks.
