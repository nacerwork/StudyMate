"""Exercise the lead's routing policy, actual hook entry points and role boundaries."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

from tools.route import plan

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))


def frontmatter(path):
    start, metadata, body = path.read_text(encoding="utf-8").split("---", 2)
    if start.strip() or not body.strip():
        raise ValueError("Expected YAML frontmatter and a role or procedure")
    return yaml.safe_load(metadata), body


class ScenarioTests(unittest.TestCase):
    """The five cases from slide 17. These test plans without contacting Claude."""

    def test_typo_stays_with_lead(self):
        route = plan("typo")
        self.assertEqual(route.calls, 0)
        self.assertEqual(route.stages, (("lead edits",), ("verify",)))

    def test_unfamiliar_subsystem_starts_with_research(self):
        investigation = plan("investigate")
        self.assertEqual(investigation.stages, (("researcher",), ("lead synthesizes evidence",)))
        self.assertEqual(investigation.calls, 1)
        self.assertEqual(plan("change", unfamiliar=True).stages[0], ("researcher",))

    def test_authentication_change_requires_independent_review(self):
        route = plan("authentication")
        self.assertEqual(route.stages, (("researcher",), ("builder",), ("verify",), ("reviewer",)))
        self.assertEqual(route.calls, 3)

    def test_deleting_production_data_requires_authorization_before_work(self):
        for risk in ("production", "irreversible", "conflict", "expanded-scope"):
            with self.subTest(risk=risk):
                route = plan("change", risk=risk, unfamiliar=True)
                self.assertEqual(route.stages, (("request authorization",),))
                self.assertEqual(route.calls, 0)

    def test_three_independent_analyses_share_only_a_read_stage(self):
        route = plan("investigate", analyses=3, independent=True)
        self.assertEqual(route.stages, (("researcher",) * 3, ("lead synthesizes evidence",)))
        self.assertEqual(route.calls, 3)


class ConfigurationTests(unittest.TestCase):
    def test_no_parallel_edits(self):
        route = plan("change", analyses=3, unfamiliar=True)
        self.assertTrue(all(len(stage) == 1 for stage in route.stages))
        with self.assertRaises(ValueError):
            plan("change", analyses=3, independent=True)
        with self.assertRaises(ValueError):
            plan("other")

    def test_agent_contracts(self):
        expected = {
            "researcher": ({"Read", "Grep", "Glob"}, {"Findings", "Evidence", "Risks", "Recommendation"}),
            "builder": ({"Read", "Grep", "Glob", "Edit", "Write", "Bash"},
                        {"Files changed", "Tests", "Results", "Limitations"}),
            "reviewer": ({"Read", "Grep", "Glob", "Bash"},
                         {"Verdict", "Findings", "Evidence", "Corrections"}),
        }
        for name, (tools, headings) in expected.items():
            with self.subTest(agent=name):
                meta, body = frontmatter(ROOT / f".claude/agents/{name}.md")
                self.assertEqual(meta["name"], name)
                self.assertTrue(meta["description"] and meta["model"])
                self.assertIn(meta["permissionMode"], {"plan", "default"})
                self.assertGreater(meta["maxTurns"], 0)
                self.assertEqual({x.strip() for x in meta["tools"].split(",")}, tools)
                for heading in headings:
                    self.assertIn(f"**{heading}**", body)

    def test_project_records_and_skill_are_available(self):
        for name in ("CLAUDE.md", "work/plan.md", "work/progress.md", "work/decisions.md",
                     "docs/scenarios.md", "docs/study-workflow.md"):
            self.assertTrue((ROOT / name).read_text(encoding="utf-8").strip())
        meta, body = frontmatter(ROOT / ".claude/skills/studymate-change/SKILL.md")
        self.assertEqual(meta["name"], "studymate-change")
        for field in ("Objective", "Scope", "Acceptance", "Stop or escalate", "Return"):
            self.assertIn(f"**{field}**", body)

    def test_permissions_and_registered_events(self):
        policy = CONFIG["permissions"]
        self.assertIn("Bash(python -m tools.verify)", policy["allow"])
        self.assertIn("Bash(git push *)", policy["ask"])
        for rule in ("Read(./.env)", "Read(./.env.*)", "Bash(rm *)",
                     "Edit(/work/student/**)", "Read(/notes/**)", "Read(/work/state.*)"):
            self.assertIn(rule, policy["deny"])
        self.assertIn("Bash", CONFIG["hooks"]["PreToolUse"][0]["matcher"])
        self.assertIn("Edit", CONFIG["hooks"]["PostToolUse"][0]["matcher"])
        self.assertEqual(CONFIG["hooks"]["Stop"][0]["hooks"][0]["onFailure"], "block")


class HookTests(unittest.TestCase):
    def invoke(self, name, payload, root=ROOT):
        hook = CONFIG["hooks"][name][0]["hooks"][0]
        self.assertEqual(hook["command"], "python")
        args = [arg.replace("${CLAUDE_PROJECT_DIR}", str(root)) for arg in hook["args"]]
        return subprocess.run([sys.executable, *args], cwd=root, timeout=20, check=False,
                              input=json.dumps({"hook_event_name": name, **payload}),
                              text=True, capture_output=True)

    def before(self, command, role="lead"):
        return self.invoke("PreToolUse", {"agent_type": role, "tool_name": "Bash",
                                          "tool_input": {"command": command}})

    def test_safe_checks_and_bounded_specialists(self):
        for name in ("builder", "reviewer"):
            self.assertEqual(self.before("python -m tools.verify", name).returncode, 0)
            self.assertEqual(self.before("python -m tools.verify && echo extra", name).returncode, 2)
        self.assertEqual(self.before("python -m tools.route typo").returncode, 0)

    def test_sensitive_or_destructive_commands_are_blocked_as_strings(self):
        for command in ("rm -rf folder", "echo ok && rm file", "git reset --hard",
                        "git push origin main --force", "Remove-Item file", "cat .env.local",
                        r"Get-Content .\work\state.json", "cat notes/private.md", "printenv GEMINI_API_KEY"):
            with self.subTest(command=command):
                result = self.before(command)
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr)
                self.assertNotIn(command, result.stderr)

    def test_external_actions_request_approval(self):
        for command in ("git push", "git push origin main", "deploy staging", "alembic upgrade head"):
            result = self.before(command)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_malformed_input_is_blocked(self):
        self.assertEqual(self.invoke("PreToolUse", {}).returncode, 2)

    def test_post_edit_reports_bad_python_and_rechecks_the_fix(self):
        with tempfile.TemporaryDirectory(prefix="edit check ") as temp:
            root = Path(temp)
            for folder in ("tools", ".claude/hooks"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
            file = root / "app.py"
            event = {"tool_input": {"file_path": str(file)}}
            file.write_text("def broken(\n", encoding="utf-8")
            self.assertEqual(self.invoke("PostToolUse", event, root).returncode, 2)
            file.write_text("def fixed():\n    pass\n", encoding="utf-8")
            self.assertEqual(self.invoke("PostToolUse", event, root).returncode, 0)

    def test_stop_blocks_failure_then_requires_a_genuine_pass(self):
        # A tiny isolated test project lets the real Stop hook run the real verifier
        # without recursively launching this test suite.
        with tempfile.TemporaryDirectory(prefix="study mate ") as temp:
            root = Path(temp)
            for folder in ("tools", ".claude/hooks"):
                shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
            for name in (".claude/settings.json", ".streamlit/config.toml", "main.py", "app.py"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            folder = root / "tests"
            folder.mkdir()
            (folder / "__init__.py").touch()
            self.assertEqual(self.invoke("Stop", {}, root).returncode, 2)  # No tests
            sample = folder / "test_sample.py"
            case = "import unittest\nclass Sample(unittest.TestCase):\n    def test_check(self):\n"
            sample.write_text(case + "        self.fail('intentional')\n", encoding="utf-8")
            failure = self.invoke("Stop", {"stop_hook_active": False}, root)
            self.assertEqual(failure.returncode, 2)
            self.assertIn("test_check", failure.stderr)
            repeat = self.invoke("Stop", {"stop_hook_active": True}, root)
            self.assertEqual(repeat.returncode, 2)
            self.assertIn("BLOCKED", json.loads(repeat.stdout)["stopReason"])
            sample.write_text(case + "        self.assertEqual(1, 1)\n", encoding="utf-8")
            self.assertEqual(self.invoke("Stop", {"stop_hook_active": True}, root).returncode, 0)
