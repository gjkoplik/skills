#!/usr/bin/env python3
"""PreToolUse guard for the harness.

The skills and agents state a few rules that are about structure, not judgment. Written in prose, they hold only as
long as the model remembers them. This hook holds them in code.

Who is calling comes from the hook input. Inside a subagent Claude Code sends `agent_type`, and a plugin's agents are
namespaced, so the harness agents arrive as `harness:code-engineer` and so on. No `agent_type` means the main
session, which in a harness run is the hub.

The hook stays out of everything that is not the harness:

- a harness agent is always checked;
- the main session is checked for git only while a build is open, and for edits only to a spec or plan;
- every other session and subagent passes untouched.

A build is open when the build skill has marked it so, or when `specs/` holds an accepted, unarchived plan. The marker
is what makes this work wherever the specs are kept. The skills set and clear it by running this file:

    guard.py open [folder]   # the folder that holds the specs; leave it out when they are not files (Notion, a wiki)
    guard.py close

It lives in the git directory, so it is never committed and each worktree has its own.

It answers with a PreToolUse decision on stdout and exits 0. If it crashes, Claude Code treats that as a non-blocking
error and the call goes ahead, so a bug here fails open rather than wedging a session.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HARNESS_AGENTS = {
    "orchestrator",
    "design-adversary",
    "build-adversary",
    "api-critic",
    "code-critic",
    "code-engineer",
    "test-engineer",
    "docs-engineer",
    "qa-engineer",
    "ui-evaluator",
}

DEFAULT_SPEC_HOME = "specs"
MARKER = "harness-build-open"


# Decisions ------------------------------------------------------------------------------------------------------------


def decide(decision: str, reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": f"harness: {reason}",
                }
            }
        )
    )
    sys.exit(0)


def deny(reason: str) -> None:
    decide("deny", reason)


def ask(reason: str) -> None:
    decide("ask", reason)


# Who and where --------------------------------------------------------------------------------------------------------


def harness_agent(agent_type: str | None) -> str | None:
    """The harness agent's short name, or None for the main session and any other agent."""
    if not agent_type:
        return None
    name = agent_type.removeprefix("harness:")
    return name if name in HARNESS_AGENTS else None


def project_root(data: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".").resolve()


def marker_file(where: Path) -> Path | None:
    """Where the open-build marker goes for the repo at `where`, or None outside a git repo."""
    try:
        out = subprocess.run(["git", "-C", str(where), "rev-parse", "--absolute-git-dir"],
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(out.stdout.strip()) / MARKER if out.returncode == 0 else None


def read_marker(data: dict, root: Path) -> str | None:
    """The marker's text (the spec folder, or empty when specs are not files), or None when there is no marker."""
    for where in dict.fromkeys([root, Path(data.get("cwd") or root)]):
        marker = marker_file(where)
        if marker and marker.is_file():
            return marker.read_text(encoding="utf-8").strip()
    return None


def spec_home(data: dict, root: Path) -> Path | None:
    """The folder that holds the specs, or None when an open build keeps them somewhere that is not a folder."""
    marked = read_marker(data, root)
    if marked is None:
        return root / DEFAULT_SPEC_HOME
    return Path(marked) if marked else None


def build_open(data: dict, root: Path) -> bool:
    """The build skill marked one open, or a plan in `specs/` (not archived) has a log that records acceptance."""
    if read_marker(data, root) is not None:
        return True
    home = root / DEFAULT_SPEC_HOME
    if not home.is_dir():
        return False
    for plan in home.glob("*/plan.md"):
        if plan.parent.name in {"archive", "ideas"}:
            continue
        try:
            if re.search(r"^.*Plan accepted", plan.read_text(encoding="utf-8"), re.M):
                return True
        except OSError:
            continue
    return False


def inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


# Git commands ---------------------------------------------------------------------------------------------------------

GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


SEPARATORS = ";&|()`\n"
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.M | re.S)


def simple_commands(command: str) -> list[list[str]]:
    """The command split at the shell's separators, each part as words. Quoted text and heredocs are not split, so a
    commit message that mentions a git command is not taken for one."""
    text = HEREDOC.sub(r"\3", command).replace("\\\n", " ")
    text = re.sub(r"^\s*#.*$", "", text, flags=re.M)
    lexer = shlex.shlex(text, posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:  # unbalanced quotes: split bluntly rather than see nothing
        return [part.split() for part in re.split(r"[;&|()`\n]+", text)]
    parts = [[]]
    for word in words:
        if word and set(word) <= set(SEPARATORS):
            parts.append([])
        else:
            parts[-1].append(word)
    return parts


def without_redirections(words: list[str]) -> list[str]:
    out, skip = [], False
    for w in words:
        if skip:
            skip = False
        elif re.fullmatch(r"\d*(>>?|<)", w):
            skip = True
        elif not re.match(r"\d*[<>]", w):
            out.append(w)
    return out


def git_invocations(command: str) -> list[list[str]]:
    """Every `git <subcommand> <args>` in a shell command, as argument lists starting at the subcommand.

    Drops git's global options, so `cd x && git -C y reset --hard` is seen as `reset --hard`. It is a best effort, not
    a shell parser: a command built at runtime (a variable, an eval) is not seen, which is why the agents' prose rules
    stay in place beside this.
    """
    found = []
    for words in simple_commands(command):
        words = without_redirections(words)
        while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
            words = words[1:]  # VAR=value git ...
        while words and words[0] in {"sudo", "command", "env", "nice", "nohup", "time", "exec"}:
            words = words[1:]
        if not words or Path(words[0]).name != "git":
            continue
        args = words[1:]
        while args and args[0].startswith("-"):
            opt = args.pop(0)
            if opt in GIT_GLOBAL_WITH_VALUE and args:
                args.pop(0)
        if args:
            found.append(args)
    return found


def short_flags(args: list[str]) -> set[str]:
    """Single-letter flags, with clusters like -xdf expanded."""
    out = set()
    for a in args:
        if re.match(r"^-[A-Za-z]+$", a):
            out.update(a[1:])
    return out


def git_output(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def checks_out_files(rest: list[str], root: Path) -> bool:
    """`git checkout <file>` or `git checkout <commit> <file>`, as opposed to switching to a branch or commit."""
    if {"-b", "-B", "--orphan", "-t", "--track"} & set(rest):
        return False
    names = [a for a in rest if not a.startswith("-")]
    if len(names) != 1:
        return len(names) > 1
    name = names[0]
    if git_output(root, "rev-parse", "--verify", "--quiet", name):
        return False
    if name.startswith(f"{root}/"):
        name = name[len(str(root)) + 1:]
    name = re.sub(r"^(\.{1,2}/)+", "", name).rstrip("/")
    return bool(git_output(root, "ls-files", "--", f":(top,glob)**/{name}", f":(top,glob)**/{name}/**"))


def discards_work(args: list[str], root: Path) -> str | None:
    """Why this git call would throw away work someone may not have saved, or None."""
    sub, rest = args[0], args[1:]
    flags = short_flags(rest)
    if sub == "reset" and ("--hard" in rest or "--merge" in rest or "--keep" in rest):
        return "git reset --hard"
    if sub == "checkout" and ("--" in rest or "." in rest or "-f" in rest or "--force" in rest
                              or checks_out_files(rest, root)):
        return "git checkout over files"
    staged_only = ("--staged" in rest or "S" in flags) and not ("--worktree" in rest or "W" in flags)
    if sub == "restore" and not staged_only:
        return "git restore of the working tree"
    if sub == "clean" and ("f" in flags or "--force" in rest):
        return "git clean"
    if sub == "stash" and rest and rest[0] in {"drop", "clear"}:
        return f"git stash {rest[0]}"
    if sub == "push" and ("f" in flags or any(a.startswith("--force") for a in rest) or any(a.startswith("+") for a in rest)):
        return "a force push"
    if sub == "branch" and ("D" in flags or ("d" in flags and "f" in flags) or "--delete" in rest and "--force" in rest):
        return "a forced branch delete"
    return None


AGENT_GIT_BLOCKED = {"commit", "merge", "rebase", "cherry-pick", "revert", "am", "push", "tag", "switch", "add", "mv", "rm"}


def agent_changes_git_state(args: list[str]) -> bool:
    sub, rest = args[0], args[1:]
    if sub in AGENT_GIT_BLOCKED:
        return True
    if sub == "checkout" and ("-b" in rest or "-B" in rest):
        return True
    if sub == "stash" and (not rest or rest[0] in {"push", "save", "pop", "apply"}):
        return True
    return False


def stages_everything(args: list[str]) -> bool:
    sub, rest = args[0], args[1:]
    if sub == "add":
        return bool({"-A", "--all", "-u", "--update", ".", ":/", "*"} & set(rest)) or "A" in short_flags(rest)
    if sub == "commit":
        return "a" in short_flags(rest) or "--all" in rest
    return False


# Writes through the shell -------------------------------------------------------------------------------------------


def shell_writes_spec_home(command: str, home: Path, root: Path) -> bool:
    names = {str(home), os.path.relpath(home, root)}
    # The folder itself, however it is reached (./, ../, $PWD/), but not one like tests/specs/ that ends the same way.
    folder = rf"(?<![\w./}}-])(?:\$\{{?\w+\}}?/)?(?:\.{{1,2}}/)*(?:{'|'.join(re.escape(n) for n in names)})/"
    writes = [
        rf"\b(sed|perl)\b[^;&|\n]*\s-i\S*[^;&|\n]*{folder}",
        rf">>?\s*['\"]?\S*{folder}",
        rf"\btee\b[^;&|\n]*{folder}",
        rf"\b(mv|rm|truncate)\b[^;&|\n]*{folder}",
    ]
    return any(re.search(p, command) for p in writes)


# The bar --------------------------------------------------------------------------------------------------------------

LOWERED_BAR = [
    (r"#\s*noqa", "a noqa"),
    (r"#\s*type:\s*ignore", "a type: ignore"),
    (r"#\s*pragma:\s*no cover", "a no-cover pragma"),
    (r"(pylint|pyright|mypy):\s*(disable|ignore)", "a linter disable"),
    (r"pytest\.mark\.(skip|skipif|xfail)|pytest\.skip\(|unittest\.skip|@skip\b", "a skipped test"),
    (r"eslint-disable|@ts-ignore|@ts-expect-error|@ts-nocheck|biome-ignore", "a lint or type suppression"),
    (r"\b(it|test|describe)\.(skip|todo)\(|\bx(it|describe|test)\(", "a skipped test"),
    (r"\b(it|test|describe)\.only\(", "a focused test, which skips the rest"),
    (r"\bt\.Skip\(|//\s*nolint|#\[ignore\]|@Disabled|@SuppressWarnings", "a skip or suppression"),
]

CHECK_CONFIG = re.compile(
    r"(^|/)(pyproject\.toml|setup\.cfg|tox\.ini|pytest\.ini|mypy\.ini|\.flake8|\.?ruff\.toml|\.coveragerc|"
    r"\.pre-commit-config\.ya?ml|tsconfig[^/]*\.json|\.eslintrc[^/]*|eslint\.config\.[^/]+|"
    r"(jest|vitest)\.config\.[^/]+|codecov\.ya?ml|\.golangci\.ya?ml)$|^\.github/workflows/"
)

# These hold project metadata as well, so only a change to a section that configures a check counts.
MIXED_CONFIG = re.compile(r"(^|/)(pyproject\.toml|setup\.cfg)$")
CHECK_SECTION = re.compile(
    r"^\[+(tool[.:])?(pytest|ruff|mypy|coverage|pylint|pyright|basedpyright|ty|flake8|black|isort|bandit|tox|interrogate)\b"
)

REMOVED_TEST = re.compile(r"^\s*(async\s+def\s+test_|def\s+test_|func\s+Test|(it|test)\(['\"])")


def check_sections(text: str) -> list[str]:
    kept, keep = [], False
    for line in text.splitlines():
        if re.match(r"^\[+[A-Za-z][^\]]*\]+\s*(#.*)?$", line):
            keep = bool(CHECK_SECTION.match(line))
        if keep and line.strip():
            kept.append(line.rstrip())
    return kept


def configures_checks(root: Path, path: str) -> bool:
    if not CHECK_CONFIG.search(path):
        return False
    if not MIXED_CONFIG.search(path):
        return True
    return check_sections(git_output(root, "show", f"HEAD:{path}")) != check_sections(git_output(root, "show", f":{path}"))


def lowered_bar(root: Path, args: list[str]) -> list[str]:
    """What the commit about to be made would loosen, read from the staged diff."""
    found = []
    if "--no-verify" in args or "n" in short_flags(args[1:]):
        found.append("the commit skips the project's git hooks (--no-verify)")
    try:
        diff = subprocess.run(
            ["git", "-C", str(root), "diff", "--cached", "-U0", "--no-color"],
            capture_output=True, text=True, timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return found
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            if path and configures_checks(root, path):
                found.append(f"{path} changed, and it configures the checks")
            continue
        if line.startswith("--- ") or line.startswith("diff --git") or line.startswith("@@"):
            continue
        if line.startswith("deleted file mode") or line.startswith("+++ /dev/null"):
            continue
        if line.startswith("+"):
            for pattern, what in LOWERED_BAR:
                if re.search(pattern, line[1:]):
                    found.append(f"{path}: adds {what}: {line[1:].strip()[:100]}")
                    break
        elif line.startswith("-") and REMOVED_TEST.search(line[1:]):
            found.append(f"removes a test: {line[1:].strip()[:100]}")
    deleted = subprocess.run(
        ["git", "-C", str(root), "diff", "--cached", "--name-only", "--diff-filter=D"],
        capture_output=True, text=True, timeout=10,
    ).stdout.split()
    found += [f"deletes {p}" for p in deleted if re.search(r"(^|/)(tests?/|test_[^/]*$|[^/]*_test\.|[^/]*\.(test|spec)\.)", p)]
    return list(dict.fromkeys(found))  # keep order, drop repeats


# Append-only parts of the spec and plan -------------------------------------------------------------------------------


def resulting_text(tool: str, tool_input: dict, current: str) -> str | None:
    """The file as it would be after this call, or None if that cannot be worked out."""
    if tool == "Write":
        return tool_input.get("content", "")
    edits = tool_input.get("edits") if tool == "MultiEdit" else [tool_input]
    text = current
    for e in edits or []:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if not old:
            return None
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).rstrip() if m else ""


DATED_LINE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def broken_record(path: Path, before: str, after: str, agent: str | None) -> str | None:
    """Why this change rewrites something that may only be appended to, or None."""
    if path.name == "spec.md":
        for line in section(before, "Sign-off").splitlines():
            if DATED_LINE.search(line) and line.strip() and line.strip() not in after:
                return f"it changes or removes a sign-off line ({line.strip()}). Sign-off lines are never edited; a re-sign is a new dated line"
    if path.name == "plan.md":
        for name in ("Log", "Amendments"):
            old, new = section(before, name), section(after, name)
            if old and not new.startswith(old):
                return f"it rewrites the plan's {name} section, which is append-only"
        if agent == "orchestrator" and section(before, "Log") != section(after, "Log"):
            return "the plan's Log section is the hub's to write"
    return None


# Checks ---------------------------------------------------------------------------------------------------------------


def check_bash(data: dict, agent: str | None, root: Path) -> None:
    command = data.get("tool_input", {}).get("command", "") or ""
    is_agent = agent is not None
    hub_in_build = agent is None and not data.get("agent_type") and build_open(data, root)
    if not (is_agent or hub_in_build):
        return

    home = spec_home(data, root) if is_agent else None
    if home and shell_writes_spec_home(command, home, root):
        deny(f"{agent} may not change files in the spec home through the shell. The spec is the user's and the plan is "
             "the orchestrator's; report what should change instead")

    staged_here = False
    for args in git_invocations(command):
        why = discards_work(args, root)
        if why:
            deny(f"{why} can discard work someone has not saved, and nobody in the harness discards work they did not "
                 "create. Report the state instead of cleaning it up")
        if is_agent and agent_changes_git_state(args):
            deny(f"git {args[0]} changes the repository's history, branches or index, which is the hub's job. Leave the "
                 "changes in the working tree and report them")
        if hub_in_build:
            if stages_everything(args):
                deny("stage only the files this workstream touched, by path, so a commit never absorbs someone else's "
                     "uncommitted work")
            if args[0] in {"push", "merge"}:
                ask(f"git {args[0]} during a build. The harness never pushes or merges unless you asked for it at close")
            staged_here = staged_here or args[0] in {"add", "rm", "mv"}
            if args[0] == "commit":
                if staged_here:
                    deny("stage and commit in two separate commands, so what is staged can be checked before it is "
                         "committed")
                found = lowered_bar(root, args)
                if found:
                    ask("this commit may lower the bar the checks hold the work to. Confirm each is deliberate:\n- "
                        + "\n- ".join(found[:15]))


def check_file(data: dict, agent: str | None, root: Path) -> None:
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input", {}) or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return
    path = Path(raw)
    if not path.is_absolute():
        path = Path(data.get("cwd") or root) / path

    if agent == "ui-evaluator" and inside(path, root):
        deny("the UI evaluator writes its scripts, screenshots and logs to a temp directory, never into the project")

    home = spec_home(data, root)
    if home is None or not inside(path, home):
        return

    if agent is not None and not (agent == "orchestrator" and path.name == "plan.md"):
        deny(f"{agent} may not edit {path.name}. The spec is the user's, the plan is the orchestrator's, and ideas are "
             "the hub's; report what should change instead")
    if agent is None and data.get("agent_type"):
        return  # some other plugin's or the user's own agent: not ours to police

    if path.name in {"spec.md", "plan.md"} and path.exists() and tool in {"Edit", "Write", "MultiEdit"}:
        try:
            before = path.read_text(encoding="utf-8")
        except OSError:
            return
        after = resulting_text(tool, tool_input, before)
        if after is not None:
            why = broken_record(path, before, after, agent)
            if why:
                deny(f"{path.name}: {why}")


def mark(args: list[str]) -> None:
    """`open [folder]` and `close`, run by the build and close skills from inside the project."""
    marker = marker_file(Path.cwd())
    if marker is None:
        print("Not a git repository, so there is no build to mark.")
    elif args == ["close"]:
        marker.unlink(missing_ok=True)
        print("Build marked closed.")
    elif args[0] == "open" and len(args) <= 2:
        if len(args) == 2 and not Path(args[1]).is_dir():
            sys.exit(f"{args[1]} is not a folder. Leave it out if the specs are not kept as files.")
        marker.write_text(str(Path(args[1]).resolve()) if len(args) == 2 else "", encoding="utf-8")
        print("Build marked open.")
    else:
        sys.exit("usage: guard.py open [spec folder] | close")


def main() -> None:
    if sys.argv[1:]:
        mark(sys.argv[1:])
        return
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return
    agent = harness_agent(data.get("agent_type"))
    root = project_root(data)
    tool = data.get("tool_name", "")
    if tool == "Bash":
        check_bash(data, agent, root)
    elif tool in {"Edit", "Write", "MultiEdit", "NotebookEdit"}:
        check_file(data, agent, root)


if __name__ == "__main__":
    main()
