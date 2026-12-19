"""Offline verification for the lead, builder, reviewer and Stop hook."""
import argparse
import json
import logging
import os
from pathlib import Path
import sys
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
CODE_DIRS = ("src", "tests", "tools", ".claude/hooks")
CONFIG_FILES = (".claude/settings.json", ".streamlit/config.toml")


def lint_file(path):
    """Check syntax without executing edited files or writing bytecode."""
    if path.suffix == ".py":
        compile(path.read_bytes(), str(path), "exec")
    elif path.suffix == ".json":
        json.loads(path.read_text(encoding="utf-8"))
    elif path.suffix == ".toml":
        tomllib.loads(path.read_text(encoding="utf-8"))


def project_files():
    for name in ("app.py", "main.py", *CONFIG_FILES):
        yield ROOT / name
    for folder in CODE_DIRS:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in {".py", ".json", ".toml"} and path.is_file():
                yield path


def lint():
    failures = []
    items = list(project_files())
    for path in items:
        try:
            if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
                raise ValueError("Unexpected link")
            lint_file(path)
        except (SyntaxError, ValueError, OSError) as exc:
            failures.append(f"{path.relative_to(ROOT)} line {getattr(exc, 'lineno', '?')} "
                            f"({type(exc).__name__})")
    if failures:
        print("Syntax check failed:", *failures, sep="\n", file=sys.stderr)
        return False
    print(f"Syntax checks passed for {len(items)} files.", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lint", action="store_true", help="Only check Python, JSON and TOML syntax")
    args = parser.parse_args()
    os.chdir(ROOT)
    if not lint():
        return 1
    if args.lint:
        return 0
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                      STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    if not suite.countTestCases():
        print("No tests discovered. Verification is incomplete.", file=sys.stderr)
        return 1
    # AppTest runs outside a browser and invalid PDFs are intentional fixtures.
    # Omit their expected warnings from the summary while keeping test failures.
    context_log = logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context")
    context_log.addFilter(lambda record: "missing ScriptRunContext!" not in record.getMessage())
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if result.skipped:
        print("Skipped tests require investigation.", file=sys.stderr)
    return int(not result.wasSuccessful() or bool(result.skipped))


if __name__ == "__main__":
    sys.exit(main())
