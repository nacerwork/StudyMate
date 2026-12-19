# StudyMate and the Claude Code playbook

This guide maps the ten steps in Dr. Maksat Atagoziev’s *Building an Agentic Structure in Claude* to StudyMate. Start at the project root, the folder containing `main.py`.

## Two workflows

| Who uses it | Lead | Specialists | How results are checked |
| --- | --- | --- | --- |
| Developer using Claude Code | The main Claude Code session | Researcher, Builder, Reviewer | Syntax checks, offline tests and independent review for nontrivial work |
| Student using Streamlit | LangGraph in `src/study/lead.py` | Summarizer, Quizmaster, Tutor | Pydantic schema validation and separate consistency checks in `src/study/verification.py` |

A developer can ask Claude Code to improve how quizzes resume. The Researcher locates the checkpoint logic, the Builder updates it and tests the change, and the Reviewer independently checks the result. When a student later resumes a quiz, only StudyMate runs. The student can use the local catalog without either service.

## Where to find each step

| Step | PDF pages | Project evidence |
| --- | --- | --- |
| 1. Organize files | 4 | [Rules](../CLAUDE.md), [agent definitions](../.claude/agents/), [procedures](../.claude/skills/), [source](../src/study/), [tests](../tests/) and [state](../work/) have separate locations. |
| 2. Write the constitution | 5 | [CLAUDE.md](../CLAUDE.md) sets the objective, delegation rules, boundaries and conditions for completion. |
| 3. Specialize | 6–7 | [Researcher](../.claude/agents/researcher.md), [Builder](../.claude/agents/builder.md) and [Reviewer](../.claude/agents/reviewer.md) specify tools, model, permission mode, turn limit and output. |
| 4. Delegate explicitly | 8 | [The procedure](../.claude/skills/studymate-change/SKILL.md) includes a handoff template and a worked example. |
| 5. Preserve state | 9 | The lead maintains [the plan](../work/plan.md), [progress](../work/progress.md) and [decisions](../work/decisions.md). Student history stays private. |
| 6. Choose the right mechanism | 10 | Agents exercise judgment, the procedure coordinates steps, hooks enforce checks and files retain state. Page 19 leaves MCP integrations for later. |
| 7. Verify and correct | 11–12 | [The verifier](../tools/verify.py) checks syntax and runs tests. [The hooks](../.claude/hooks/) check commands, edits and completion. |
| 8. Control permissions | 13–14 | [Shared settings](../.claude/settings.json) allow specific local checks, ask about external actions and deny access to sensitive files and destructive commands. Personal overrides stay local. |
| 9. Parallelize independent work | 15 | [The route helper](../tools/route.py) groups only independent read-only investigations. Builders work sequentially. |
| 10. Limit context | 16 | Each agent returns a short result with evidence. The lead records concise decisions and risks. |

Pages 17–21 cover the [five scenarios and measurements](scenarios.md), the three-role baseline and the review checklist. The [progress record](../work/progress.md) distinguishes offline checks from live sessions.

## Demonstrate the project

1. Open the folder in PyCharm and run `main.py`. Search for **Machine learning** under **Past exams** to demonstrate a local feature without keys.
2. Open `CLAUDE.md` and the three files under `.claude/agents/`. Show that only the Builder has file editing tools. Open `work/plan.md` to show measurable acceptance criteria.
3. In a terminal using the project's Python environment, run `python -m tools.route authentication`. Explain why independent review follows testing.
4. Run `python -m tools.verify`. The suite includes a deliberately failing *temporary* project to verify that Stop blocks completion until the failure is corrected. The actual project must pass.
5. Open `work/progress.md` to show the measured results and remaining checks. A student's responses never belong in this file.

## Use the configuration in Claude Code

To run the developer workflow, install and sign in to Claude Code separately. A Gemini key is used only by the student app. Review the shared settings and hooks before trusting any checkout. Use an environment where `python` runs the project interpreter. If the launcher created `.venv-study`, activate it in a Windows Command Prompt with `.venv-study\Scripts\activate.bat`. For a new environment, install the requirements first.

```text
python -m pip install -r requirements.txt
python -m tools.verify
claude doctor
claude
```

Open the project root and check `/agents` and `/hooks` in Claude Code. Example request inside a session follows.

```text
/studymate-change Investigate how an incorrect answer survives a restart. Inspect the storage code and tests only. Return the evidence and remaining risks without editing the application.
```

The lead uses [the procedure](../.claude/skills/studymate-change/SKILL.md) to choose the route and delegate. A routing command alone only prints a plan.

## How the checks work

- **PreToolUse** inspects Bash and PowerShell input. It blocks common destructive commands and sensitive paths, asks for confirmation on publishing or migration commands and restricts named specialists to approved verification commands. It never executes the submitted command.
- **PostToolUse** reports syntax problems in an edited project Python, JSON or TOML file. The developer still needs to correct the edit.
- **Stop** runs the syntax checks and offline suite from the project root. Exit 0 indicates a pass. On failure the hook returns 2 and asks for a correction. It runs the checks again after correction. A repeated failure ends the loop with a visible BLOCKED reason and a nonzero exit. It never records a pass on failure.

These settings apply inside Claude Code. They do not control actions typed manually in PyCharm, a terminal or GitHub. Review proposed commands and protect real keys and student files separately. Use only synthetic data in development. A human or Claude reviewer still needs to assess requirements and quality.

## References

- Dr. Maksat Atagoziev, OSTİM Technical University, *Building an Agentic Structure in Claude*, course PDF supplied with the project request, pp. 2–21.
- Claude Code documentation on [subagents](https://code.claude.com/docs/en/sub-agents), [skills](https://code.claude.com/docs/en/skills), [permissions](https://code.claude.com/docs/en/permissions) and [hooks](https://code.claude.com/docs/en/hooks).
