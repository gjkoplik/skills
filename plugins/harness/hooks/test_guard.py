"""Tests for guard.py. Run with `python3 -m unittest discover plugins/harness/hooks`.

Each test builds a throwaway git repo with a spec home, feeds guard.py the JSON Claude Code would send, and reads the
decision it prints.
"""

import json
import shutil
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

    def guard(self, tool, tool_input, agent=None, cwd=None):
        data = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or self.root), "hook_event_name": "PreToolUse"}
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
        self.assertEqual(self.bash("git add src/a.py"), "allow")
        self.assertEqual(self.bash("git add src/a.py && git commit -m 'Add search index'"), "deny")
        self.assertEqual(self.bash("git restore --staged src/a.py"), "allow")
        self.assertEqual(self.bash("git push origin harness/search"), "ask")

    def test_other_agents_are_left_alone(self):
        self.assertEqual(self.bash("git reset --hard", "Explore"), "allow")
        self.assertEqual(self.bash("git commit -m x", "code-engineer"), "allow")  # the user's own, not harness:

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

    def test_a_skip_that_was_already_there_is_not_raised_again(self):
        run = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], check=True, capture_output=True)
        test = self.root / "test_a.py"
        test.write_text("@pytest.mark.skip\ndef test_x():\n    assert True\n")
        run("add", "test_a.py")
        run("commit", "-qm", "old skip")
        test.write_text(test.read_text() + "\n\ndef test_y():\n    assert True\n")
        run("add", "test_a.py")
        self.assertEqual(self.bash("git commit -m 'Cover y'"), "allow")

    def test_checkout_of_a_file_is_told_from_a_branch(self):
        subprocess.run(["git", "-C", str(self.root), "branch", "other"], check=True)
        for cmd in ["git checkout src/a.py", "git checkout HEAD src/a.py", "cd src && git checkout a.py 2>&1",
                    "git checkout ./src", "git checkout '*.py'"]:
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "deny", cmd)
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ["git checkout other", "git checkout other 2>&1 | tail -1", "git checkout -b new other",
                    "git fetch origin x && git checkout x", "git checkout -"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)

    def test_a_commit_message_is_not_a_command(self):
        for cmd in ["git commit -m 'Fix\n\ngit add .\n'",
                    "git commit -m \"$(cat <<'EOF'\nDon't run\ngit reset --hard; git add .\nEOF\n)\"",
                    "git commit -m $'fix: don\\'t crash'", 'git commit -m "$(printf "a b")"',
                    "git commit -m x  # don't push", "git commit -F - <<'COMMIT-MSG'\ngit push\nCOMMIT-MSG",
                    "git commit --cleanup strip -m x", "git clean -ndf",
                    "git commit -F - <<'EOF'\nIt's\ngit add -A\nEOF"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)
        for cmd in ["git commit -F - <<'EOF'\nx\nEOF\ngit reset --hard", "echo \"it's\"\ngit add .",
                    "git status; git add \\\n  .", "git status & git add ."]:
            self.assertEqual(self.bash(cmd), "deny", cmd)

    def test_pyproject_counts_only_where_it_configures_checks(self):
        run = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], check=True, capture_output=True)
        project = self.root / "pyproject.toml"
        text = '[project]\nversion = "1"\n\n[tool.ruff.lint]\nselect = ["E", "F"]\n'
        project.write_text(text)
        run("add", "pyproject.toml")
        run("commit", "-qm", "p")
        project.write_text(text.replace('"1"', '"2"'))
        run("add", "pyproject.toml")
        self.assertEqual(self.bash("git commit -m 'Bump'"), "allow")
        project.write_text(text.replace('"E", ', ""))
        run("add", "pyproject.toml")
        self.assertEqual(self.bash("git commit -m 'Tidy'"), "ask")

    def test_folder_that_only_ends_like_the_spec_home(self):
        self.assertEqual(self.bash("echo x > tests/specs/a.txt", "harness:test-engineer"), "allow")
        for path in ["./specs/a.md", "src/../specs/a.md", "$PWD/specs/a.md", f"'{self.root.resolve()}/specs/a.md'"]:
            self.assertEqual(self.bash(f"echo x > {path}", "harness:test-engineer"), "deny", path)

    def test_specs_that_git_ignores_are_covered_the_same(self):
        (self.root / ".gitignore").write_text("specs/\n")
        subprocess.run(["git", "-C", str(self.root), "rm", "-rq", "--cached", "specs"], check=True)
        self.assertEqual(self.bash("git add -A"), "deny")
        self.assertEqual(self.edit("specs/search/spec.md", "Signed 2026-12-01 by Gary.", "Signed 2026-12-05 by Gary."), "deny")

    # Ordinary ways past the hook, and ordinary commands it must leave alone

    def stage(self, rel, content):
        (self.root / rel).write_bytes(content)
        subprocess.run(["git", "-C", str(self.root), "add", rel], check=True)

    def test_commit_by_path_must_be_staged_first(self):
        for cmd in ["git commit -m x src/a.py", "git commit -m x -- src/a.py", "git commit -pm x"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ["git commit -mBar", "git commit -uno -m naming", "git commit --amend --no-edit",
                    "git commit --author 'A <a@b.c>' -m x"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)

    def test_commit_in_a_worktree_is_checked_there(self):
        tree = str(self.root) + "-tree"
        self.addCleanup(shutil.rmtree, tree)
        run = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], check=True, capture_output=True)
        run("worktree", "add", "-q", tree)
        (Path(tree) / "src" / "a.py").write_text("x = 1  # noqa\n")
        subprocess.run(["git", "-C", tree, "add", "src/a.py"], check=True)
        self.assertEqual(self.bash("git commit -m x"), "allow")
        self.assertEqual(self.bash(f"cd {tree} && git commit -m x"), "ask")
        self.assertEqual(self.bash(f"git -C {tree} commit -m x"), "ask")
        self.assertEqual(self.guard("Bash", {"command": "git commit -m x"}, cwd=tree), "ask")
        self.assertEqual(self.guard("Write", {"file_path": f"{tree}/specs/search/spec.md", "content": "x"},
                                    "harness:code-engineer", cwd=tree), "deny")

    def test_a_cd_ends_where_the_shell_ends_it(self):
        self.stage("src/b.py", b"y = 1  # noqa\n")
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        for go in [f"(cd {other.name} && ls); ", f"cd {other.name} && ls && cd - && "]:
            self.assertEqual(self.bash(go + "git commit -m x"), "ask", go)
            self.assertEqual(self.bash(go + "git checkout src/a.py"), "deny", go)
        for cmd in ["(cd specs && ls); rm -rf dist", "(cd specs/search && cat plan.md) > out.txt"]:
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "allow", cmd)

    def test_a_file_that_is_not_utf8_does_not_hide_the_rest(self):
        self.stage("src/b.py", b"# caf\xe9\ny = 1  # noqa\n")
        self.assertEqual(self.bash("git commit -m x"), "ask")

    def test_git_inside_shell_structure_is_seen(self):
        for cmd in ["for f in src/a.py; do git checkout -- $f; done", "if true; then git reset --hard; fi",
                    "{ git reset --hard; }", "git diff --name-only | xargs -0 git checkout --",
                    "timeout 60 git clean -fd",
                    "git diff --name-only | xargs -I {} git checkout -- {}", "timeout -s KILL 9 git reset --hard"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "deny", cmd)

    def test_forced_forms_discard_work_too(self):
        for cmd in ["git checkout -qf master", "git switch -f master", "git switch --discard-changes master",
                    "git rm -qf src/a.py", "git worktree remove --force ../x"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ["git reset --keep HEAD", "git rm -rf --cached src", "git rm src/a.py"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)

    def test_pull_is_a_merge(self):
        self.assertEqual(self.bash("git pull --rebase", "harness:code-engineer"), "deny")
        self.assertEqual(self.bash("git pull"), "ask")
        self.assertEqual(self.bash("gh pr merge 3 --squash"), "ask")

    def test_a_question_does_not_hide_a_refusal(self):
        self.assertEqual(self.bash("git push; git reset --hard"), "deny")

    def test_agents_may_read_specs_and_list_tags(self):
        for cmd in ["grep -n 'rm' specs/search/spec.md", "grep -rn tee specs/", "cp specs/search/spec.md /tmp/x",
                    "docker run --rm x cat specs/search/spec.md", "cat specs/search/spec.md > /tmp/x 2>&1",
                    "cat > /tmp/t.py <<'EOF'\n# rm the old one, see specs/search/spec.md\nEOF",
                    "grep -n '>' specs/search/spec.md", "xargs grep rm specs/search/spec.md",
                    "git tag", "git tag -l 'v*'", "git tag --contains HEAD"]:
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "allow", cmd)
        for cmd in ["cp /tmp/x specs/search/spec.md", "cd specs/search && echo x >> spec.md", "rm -rf specs",
                    "echo a>specs/search/spec.md", "cat>specs/search/spec.md <<'EOF'\nx\nEOF",
                    "echo x | tee -a specs/search/plan.md", "perl -pi -e 's/a/b/' specs/search/spec.md", "git tag v1"]:
            self.assertEqual(self.bash(cmd, "harness:code-engineer"), "deny", cmd)

    def test_orchestrator_may_copy_the_template_to_a_new_plan(self):
        (self.root / "specs" / "new").mkdir()
        for to in ["specs/new/plan.md", "specs/new/"]:
            self.assertEqual(self.bash(f"cp /tmp/templates/plan.md {to}", "harness:orchestrator"), "allow", to)
        self.assertEqual(self.bash("cp /tmp/templates/plan.md specs/search/plan.md", "harness:orchestrator"), "deny")

    def test_a_missing_script_does_not_block_the_call(self):
        command = json.loads(GUARD.with_name("hooks.json").read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        run = lambda where: subprocess.run(command, shell=True, input="{}", text=True, capture_output=True,
                                           env={"PATH": "/usr/bin:/bin", "CLAUDE_PLUGIN_ROOT": str(where)}).returncode
        self.assertEqual(run("/nowhere"), 0)
        self.assertEqual(run(GUARD.parent.parent), 0)

    # Specs kept somewhere other than specs/

    def mark(self, *args):
        return subprocess.run([sys.executable, str(GUARD), *args], cwd=self.root, capture_output=True, text=True)

    def move_specs(self, to):
        (self.root / to).parent.mkdir(parents=True, exist_ok=True)
        (self.root / "specs").rename(self.root / to)

    def test_specs_not_in_files_still_get_the_git_checks(self):
        self.move_specs("../" + self.root.name + "-gone")
        self.addCleanup(shutil.rmtree, str(self.root) + "-gone")
        self.assertEqual(self.bash("git add -A"), "allow")
        self.assertEqual(self.mark("open").returncode, 0)
        self.assertEqual(self.bash("git add -A"), "deny")
        self.assertEqual(self.bash("git push"), "ask")
        self.assertEqual(self.bash("git commit --no-verify -m x"), "ask")
        self.mark("close")
        self.assertEqual(self.bash("git add -A"), "allow")

    def test_specs_not_in_files_leave_an_unrelated_specs_folder_alone(self):
        self.mark("open")
        self.assertEqual(self.guard("Write", {"file_path": str(self.root / "specs/openapi.yaml"), "content": "x"},
                                    "harness:code-engineer"), "allow")
        self.assertEqual(self.bash("echo x > specs/openapi.yaml", "harness:code-engineer"), "allow")

    def test_specs_in_another_folder_are_fully_covered(self):
        self.move_specs("docs/specs-live")
        self.assertEqual(self.mark("open", "docs/specs-live").returncode, 0)
        spec = "docs/specs-live/search/spec.md"
        self.assertEqual(self.bash("git add -A"), "deny")
        self.assertEqual(self.edit(spec, "under a second", "fast", "harness:code-engineer"), "deny")
        self.assertEqual(self.edit(spec, "Signed 2026-12-01 by Gary.", "Signed 2026-12-05 by Gary."), "deny")
        self.assertEqual(self.bash(f"echo x >> {spec}", "harness:qa-engineer"), "deny")
        self.assertEqual(self.bash(f"echo x >> {self.root.resolve()}/{spec}", "harness:qa-engineer"), "deny")

    def test_marker_is_never_committed_and_rejects_a_missing_folder(self):
        self.mark("open", "specs")
        status = subprocess.run(["git", "-C", str(self.root), "status", "--porcelain"], capture_output=True, text=True)
        self.assertEqual(status.stdout, "")
        self.mark("close")
        self.assertNotEqual(self.mark("open", "nowhere").returncode, 0)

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

    def test_a_link_in_the_log_can_be_fixed(self):
        plan = self.root / "specs" / "search" / "plan.md"
        plan.write_text(PLAN + "- 2026-12-03 Parked [sorting](../ideas/sorting.md).\n")
        self.assertEqual(self.edit("specs/search/plan.md", "../ideas/sorting.md", "../ideas/archive/sorting.md"), "allow")
        self.assertEqual(self.edit("specs/search/plan.md", "Parked [sorting]", "Dropped [sorting]"), "deny")


if __name__ == "__main__":
    unittest.main()
