"""Tests for guard.py. Run with `python3 -m unittest discover plugins/harness/hooks`.

Each test builds a throwaway git repo with a spec home, feeds guard.py the JSON Claude Code would send, and reads the
decision it prints.
"""

import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

GUARD = Path(__file__).with_name("guard.py")

SPEC = textwrap.dedent("""\
    # Spec: search

    ## Outcome

    Search returns in under a second.

    ## Sign-off

    ```
    Signed 2026-12-01 by Gary.
    ```
    """)

PLAN = textwrap.dedent("""\
    # Plan: search

    ## Workstreams

    ### 1. index

    - **Done when:** the index builds.

    ## Amendments

    ## Log

    - 2026-12-02 Plan accepted.
    """)


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        run = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], check=True, capture_output=True)
        run("init", "-q")
        run("config", "user.email", "t@example.com")
        run("config", "user.name", "t")
        (self.root / "specs" / "search").mkdir(parents=True)
        (self.root / "specs" / "search" / "spec.md").write_text(SPEC)
        (self.root / "specs" / "search" / "plan.md").write_text(PLAN)
        (self.root / "src").mkdir()
        (self.root / "src" / "a.py").write_text("x = 1\n")
        run("add", "-A")
        run("commit", "-qm", "base")

    def tearDown(self):
        self.tmp.cleanup()

    def guard(self, tool, tool_input, agent=None):
        data = {"tool_name": tool, "tool_input": tool_input, "cwd": str(self.root), "hook_event_name": "PreToolUse"}
        if agent:
            data["agent_type"] = agent
        out = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(data), capture_output=True, text=True,
                             env={"CLAUDE_PROJECT_DIR": str(self.root), "PATH": "/usr/bin:/bin"})
        self.assertEqual(out.returncode, 0, out.stderr)
        if not out.stdout.strip():
            return "allow"
        return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]

    def bash(self, command, agent=None):
        return self.guard("Bash", {"command": command}, agent)

    def edit(self, rel, old, new, agent=None):
        return self.guard("Edit", {"file_path": str(self.root / rel), "old_string": old, "new_string": new}, agent)

    def close_build(self):
        plan = self.root / "specs" / "search" / "plan.md"
        plan.write_text(plan.read_text().replace("Plan accepted", "Plan drafted"))

    # Harness agents

    def test_agent_may_not_discard_work(self):
        for cmd in ["git reset --hard", "cd src && git -C . clean -fdx", "git checkout -- src/a.py",
                    "git restore src/a.py", "git stash drop", "git push --force origin x"]:
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "deny", cmd)

    def test_agent_may_not_commit_or_stage(self):
        for cmd in ["git commit -m x", "git add src/a.py", "git switch -c x", "git checkout -b x", "git stash"]:
            self.assertEqual(self.bash(cmd, "harness:qa-engineer"), "deny", cmd)

    def test_agent_may_read_git(self):
        for cmd in ["git status", "git diff HEAD~1 -- src", "git log --oneline -5", "git show HEAD:src/a.py"]:
            self.assertEqual(self.bash(cmd, "harness:build-adversary"), "allow", cmd)

    def test_bare_agent_name_counts(self):
        self.assertEqual(self.bash("git commit -m x", "code-engineer"), "deny")

    def test_agent_may_not_edit_spec_or_ideas(self):
        self.assertEqual(self.edit("specs/search/spec.md", "under a second", "in two seconds", "harness:code-engineer"), "deny")
        self.assertEqual(self.guard("Write", {"file_path": str(self.root / "specs/ideas/x.md"), "content": "x"},
                                    "harness:docs-engineer"), "deny")

    def test_agent_may_not_write_specs_through_shell(self):
        self.assertEqual(self.bash("sed -i 's/second/minute/' specs/search/spec.md", "harness:qa-engineer"), "deny")
        self.assertEqual(self.bash("echo done >> specs/search/plan.md", "harness:test-engineer"), "deny")
        self.assertEqual(self.bash("cat specs/search/spec.md", "harness:test-engineer"), "allow")

    def test_orchestrator_owns_plan_but_not_log(self):
        self.assertEqual(self.edit("specs/search/plan.md", "the index builds", "the index builds in CI",
                                   "harness:orchestrator"), "allow")
        self.assertEqual(self.edit("specs/search/plan.md", "Plan accepted.", "Plan accepted.\n- 2026-12-03 x",
                                   "harness:orchestrator"), "deny")
        self.assertEqual(self.edit("specs/search/spec.md", "under a second", "fast", "harness:orchestrator"), "deny")

    def test_ui_evaluator_writes_outside_the_project_only(self):
        self.assertEqual(self.guard("Write", {"file_path": str(self.root / "walk.py"), "content": "x"},
                                    "harness:ui-evaluator"), "deny")
        self.assertEqual(self.guard("Write", {"file_path": "/tmp/ui-walk/walk.py", "content": "x"},
                                    "harness:ui-evaluator"), "allow")

    def test_code_engineer_writes_source(self):
        self.assertEqual(self.edit("src/a.py", "x = 1", "x = 2", "harness:code-engineer"), "allow")

    # The hub, during a build

    def test_hub_outside_a_build_is_left_alone(self):
        self.close_build()
        for cmd in ["git reset --hard", "git add -A", "git push --force"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)

    def test_hub_in_a_build(self):
        self.assertEqual(self.bash("git reset --hard HEAD"), "deny")
        self.assertEqual(self.bash("git add -A"), "deny")
        self.assertEqual(self.bash("git add ."), "deny")
        self.assertEqual(self.bash("git commit -am x"), "deny")
        self.assertEqual(self.bash("git add src/a.py && git commit -m 'Add search index'"), "allow")
        self.assertEqual(self.bash("git restore --staged src/a.py"), "allow")
        self.assertEqual(self.bash("git push origin harness/search"), "ask")

    def test_other_agents_are_left_alone(self):
        self.assertEqual(self.bash("git reset --hard", "Explore"), "allow")

    def test_commit_that_lowers_the_bar_is_shown_first(self):
        (self.root / "src" / "a.py").write_text("x = 1  # noqa\n")
        subprocess.run(["git", "-C", str(self.root), "add", "src/a.py"], check=True)
        self.assertEqual(self.bash("git commit -m 'Tidy'"), "ask")

    def test_commit_that_removes_a_test_is_shown_first(self):
        tests = self.root / "tests"
        tests.mkdir()
        (tests / "test_a.py").write_text("def test_x():\n    assert True\n")
        subprocess.run(["git", "-C", str(self.root), "add", "tests"], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "t"], check=True)
        (tests / "test_a.py").write_text("\n")
        subprocess.run(["git", "-C", str(self.root), "add", "tests"], check=True)
        self.assertEqual(self.bash("git commit -m 'Simplify'"), "ask")

    def test_clean_commit_and_no_verify(self):
        (self.root / "src" / "a.py").write_text("x = 2\n")
        subprocess.run(["git", "-C", str(self.root), "add", "src/a.py"], check=True)
        self.assertEqual(self.bash("git commit -m 'Bump'"), "allow")
        self.assertEqual(self.bash("git commit --no-verify -m 'Bump'"), "ask")

    # Records that only grow

    def test_sign_off_lines_are_never_edited(self):
        self.assertEqual(self.edit("specs/search/spec.md", "Signed 2026-12-01 by Gary.", "Signed 2026-12-05 by Gary."), "deny")
        self.assertEqual(self.edit("specs/search/spec.md", "Signed 2026-12-01 by Gary.",
                                   "Signed 2026-12-01 by Gary.\nRe-signed 2026-12-05 by Gary."), "allow")

    def test_template_sign_off_can_be_filled(self):
        spec = self.root / "specs" / "search" / "spec.md"
        spec.write_text(SPEC.replace("Signed 2026-12-01 by Gary.", "Signed YYYY-MM-DD by <name>."))
        self.assertEqual(self.edit("specs/search/spec.md", "Signed YYYY-MM-DD by <name>.", "Signed 2026-12-06 by Gary."), "allow")

    def test_plan_log_only_grows(self):
        self.assertEqual(self.edit("specs/search/plan.md", "- 2026-12-02 Plan accepted.",
                                   "- 2026-12-02 Plan accepted.\n- 2026-12-03 Preflight clean."), "allow")
        self.assertEqual(self.edit("specs/search/plan.md", "- 2026-12-02 Plan accepted.", "- 2026-12-02 Plan accepted (amended)."), "deny")


if __name__ == "__main__":
    unittest.main()
