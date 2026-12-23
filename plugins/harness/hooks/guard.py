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

import functools
import json
import os
import re
import subprocess
import sys
from pathlib import Path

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
    return agent_type.removeprefix("harness:") if agent_type and agent_type.startswith("harness:") else None


def project_root(data: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".").resolve()


@functools.lru_cache(maxsize=None)
def git_output(where: Path, *args: str) -> str:
    """What git prints, or nothing if it fails."""
    try:
        return subprocess.run(["git", "-C", str(where), *args], capture_output=True, encoding="utf-8",
                              errors="replace", timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def marker_file(where: Path) -> Path | None:
    """Where the open-build marker goes for the repo at `where`, or None outside a git repo."""
    git_dir = git_output(where, "rev-parse", "--absolute-git-dir").strip()
    return Path(git_dir) / MARKER if git_dir else None


def read_marker(places: list[Path]) -> str | None:
    """The marker's text (the spec folder, or empty when specs are not files), or None when there is no marker."""
    for where in places:
        marker = marker_file(where)
        if marker and marker.is_file():
            return marker.read_text(encoding="utf-8").strip()
    return None


def default_homes(places: list[Path]) -> list[Path]:
    """`specs/` in each place, and at the top of the repo it is in, which in a worktree is not the project's."""
    tops = [Path(top) for w in places if (top := git_output(w, "rev-parse", "--show-toplevel").strip())]
    return [d / DEFAULT_SPEC_HOME for d in dict.fromkeys(places + tops)]


def spec_homes(places: list[Path]) -> list[Path]:
    """The folders that hold specs; none when an open build keeps them somewhere that is not a folder."""
    marked = read_marker(places)
    if marked is None:
        return default_homes(places)
    return [Path(marked)] if marked else []


def build_open(places: list[Path]) -> bool:
    """The build skill marked one open, or a plan in `specs/` (not archived) has a log that records acceptance."""
    if read_marker(places) is not None:
        return True
    for plan in (p for home in default_homes(places) for p in home.glob("*/plan.md")):
        if plan.parent.name in {"archive", "ideas"}:
            continue
        try:
            if "Plan accepted" in plan.read_text(encoding="utf-8", errors="replace"):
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


# Reading a shell command ----------------------------------------------------------------------------------------------

HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*(?:(['\"]?)([\w-]+)\1|\\(\w+))([^\n]*)\n.*?^[ \t]*(?:\2|\3)[ \t]*$", re.M | re.S)


def closing_quote(text: str, i: int) -> int:
    """Where the double quote opened at `i` closes, past escapes and any `$(...)` inside it; -1 if it does not."""
    i += 1
    while i < len(text):
        if text[i] == "\\":
            i += 1
        elif text[i] == '"':
            return i
        elif text.startswith("$(", i):
            depth, j = 1, i + 2
            while j < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                j += 1
            if not depth:
                i = j - 1
        i += 1
    return -1


def tokens(text: str) -> list[tuple[str, str]]:
    """The command as ("word", w), ("redirect", operator) and ("end", separator). Quoted text stays in its word and
    heredoc bodies are dropped, so a commit message that mentions a git command is not taken for one."""
    text = HEREDOC.sub(lambda m: m.group(4), text)
    out, word, quoted, i = [], None, False, 0

    def finish():
        nonlocal word, quoted
        if word is not None:
            out.append(("word", word))
        word, quoted = None, False

    while i < len(text):
        c, end = text[i], -1
        if c == "'" and word and word.endswith("$") and (m := re.compile(r"'((?:\\.|[^'\\])*)'", re.S).match(text, i)):
            word, quoted, i = word[:-1] + m.group(1), True, m.end()
            continue
        if c == "'":
            end = text.find("'", i + 1)
        elif c == '"':
            end = closing_quote(text, i)
        if end >= 0:
            word, quoted, i = (word or "") + text[i + 1:end], True, end + 1
            continue
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                word = (word or "") + text[i + 1:i + 2]
            i += 2
            continue
        if c == "#" and word is None:
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline
            continue
        if m := re.compile(r"&>>?|<+&?|>>?[&|]?").match(text, i):
            if word is not None and word.isdigit() and not quoted:
                word = None  # a file descriptor, as in 2>
            finish()
            out.append(("redirect", m.group()))
            i = m.end()
            continue
        if c in ";&|()`\n":
            finish()
            out.append(("end", c))
        elif c.isspace():
            finish()
        else:
            word = (word or "") + c
        i += 1
    finish()
    return out


KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{"}
WRAPPERS = {"sudo", "command", "env", "nice", "nohup", "time", "exec", "timeout", "xargs"}
WRAPPER_OPTIONS_WITH_VALUE = {"-I", "-s", "-u", "-d", "-k", "-a", "-E", "-g"}


def unwrapped(words: list[str]) -> list[str]:
    """The words from the actual command on, past shell keywords, variable assignments and wrappers like `xargs -0`."""
    words = list(words)
    while words and (words[0] in KEYWORDS | WRAPPERS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0])):
        if words.pop(0) in WRAPPERS:
            while words and re.match(r"^(-|\d)", words[0]):
                if words.pop(0) in WRAPPER_OPTIONS_WITH_VALUE and words:
                    words.pop(0)
    return words


def commands(command: str, cwd: Path) -> list[tuple[Path, list[str], list[str]]]:
    """Each simple command as (folder it runs in, words, files redirected into).

    It is a best effort, not a shell parser: a command built at runtime (a variable, an eval) is not seen, which is why
    the agents' prose rules stay in place beside this.
    """
    found, where, previous, outer = [], cwd, cwd, []
    words, targets, redirect = [], [], None
    for kind, text in tokens(command) + [("end", "")]:
        if kind == "redirect":
            redirect = text
        elif kind == "word":
            text = re.sub(r"\$(PWD\b|\{PWD\})", lambda _: str(where), text)
            text = re.sub(r"^(~(?=/|$)|\$HOME\b|\$\{HOME\})", lambda _: str(Path.home()), text)
            if redirect is None:
                words.append(text)
            elif ">" in redirect and not redirect.endswith("&"):
                targets.append(text)
            redirect = None
        else:
            words = unwrapped(words)
            if words[:1] == ["cd"] and len(words) == 2:
                to = previous if words[1] == "-" else where / words[1]
                if to.is_dir():
                    previous, where = where, to
            elif words or targets:
                found.append((where, words, targets))
            words, targets, redirect = [], [], None
            if text == "(":
                outer.append((where, previous))
            elif text == ")" and outer:
                where, previous = outer.pop()
    return found


# Git commands ---------------------------------------------------------------------------------------------------------

GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


def git_call(where: Path, words: list[str]) -> tuple[Path, list[str]] | None:
    """The folder and `<subcommand> <args>` of a git command, without git's global options, or None."""
    if not words or Path(words[0]).name != "git":
        return None
    args = words[1:]
    while args and args[0].startswith("-"):
        opt = args.pop(0)
        if opt in GIT_GLOBAL_WITH_VALUE and args:
            value = args.pop(0)
            if opt == "-C" and (where / value).is_dir():
                where = where / value
    return (where, args) if args else None


def short_flags(args: list[str]) -> set[str]:
    """Single-letter flags, with clusters like -xdf expanded."""
    out = set()
    for a in args:
        if re.match(r"^-[A-Za-z]+$", a):
            out.update(a[1:])
    return out


def checks_out_files(rest: list[str], where: Path) -> bool:
    """`git checkout <file>` or `git checkout <commit> <file>`, as opposed to switching to a branch or commit."""
    if {"-b", "-B", "--orphan", "-t", "--track"} & set(rest):
        return False
    names = [a for a in rest if not a.startswith("-")]
    if len(names) != 1:
        return len(names) > 1
    name = names[0]
    if git_output(where, "rev-parse", "--verify", "--quiet", name):
        return False
    return bool(git_output(where, "ls-files", "--", name))


def discards_work(args: list[str], where: Path) -> str | None:
    """Why this git call would throw away work someone may not have saved, or None."""
    sub, rest = args[0], args[1:]
    flags = short_flags(rest)
    forced = "f" in flags or "--force" in rest
    if sub == "reset" and ("--hard" in rest or "--merge" in rest):
        return "git reset --hard or --merge"
    if sub == "checkout" and ("--" in rest or "." in rest or forced or checks_out_files(rest, where)):
        return "git checkout over files"
    if sub == "switch" and (forced or "--discard-changes" in rest):
        return "a forced git switch"
    if sub == "rm" and forced and "--cached" not in rest:
        return "a forced git rm"
    if sub == "worktree" and rest[:1] == ["remove"] and forced:
        return "a forced worktree removal"
    staged_only = ("--staged" in rest or "S" in flags) and not ("--worktree" in rest or "W" in flags)
    if sub == "restore" and not staged_only:
        return "git restore of the working tree"
    if sub == "clean" and forced and "n" not in flags and "--dry-run" not in rest:
        return "git clean"
    if sub == "stash" and rest and rest[0] in {"drop", "clear"}:
        return f"git stash {rest[0]}"
    if sub == "push" and ("f" in flags or any(a.startswith("--force") for a in rest) or any(a.startswith("+") for a in rest)):
        return "a force push"
    if sub == "branch" and ("D" in flags or ("d" in flags and "f" in flags) or "--delete" in rest and "--force" in rest):
        return "a forced branch delete"
    return None


AGENT_GIT_BLOCKED = {"commit", "merge", "rebase", "cherry-pick", "revert", "am", "push", "pull", "switch", "add",
                     "mv", "rm"}


def agent_changes_git_state(args: list[str]) -> bool:
    sub, rest = args[0], args[1:]
    if sub in AGENT_GIT_BLOCKED:
        return True
    if sub == "checkout" and ("-b" in rest or "-B" in rest):
        return True
    if sub == "tag" and rest and not re.match(r"-l|-n|--(list|contains|no-contains|merged|no-merged|points-at|sort|format)", rest[0]):
        return True
    if sub == "stash" and (not rest or rest[0] in {"push", "save", "pop", "apply"}):
        return True
    return False


def stages_everything(args: list[str], where: Path) -> bool:
    rest = args[1:]
    if args[0] != "add":
        return False
    names = [a for a in rest if not a.startswith("-")]
    if names:
        return any(n in {":/", "*"} or inside(where, where / n) for n in names)
    return bool({"--all", "--update"} & set(rest) or {"A", "u"} & short_flags(rest))


COMMIT_WITH_VALUE = {"--message", "--file", "--author", "--date", "--template", "--reuse-message", "--reedit-message",
                     "--fixup", "--squash", "--trailer", "--cleanup"}


def commit_options(rest: list[str]) -> tuple[set[str], list[str]]:
    """A commit's options (short ones as single letters) and the paths it names, without the message."""
    options, paths, rest = set(), [], iter(rest)
    for a in rest:
        if a == "--":
            paths += rest
        elif a.startswith("--"):
            options.add(a)
            if a in COMMIT_WITH_VALUE:
                next(rest, None)
        elif a.startswith("-"):
            for i, letter in enumerate(a[1:], 2):
                options.add(letter)
                if letter in "mFCct" and i == len(a):
                    next(rest, None)
                if letter in "mFCctuS":
                    break  # the rest of the word is its value
        else:
            paths.append(a)
    return options, paths


# Writes through the shell -------------------------------------------------------------------------------------------


def shell_writes(where: Path, words: list[str], targets: list[str]) -> list[Path]:
    """The files a simple command writes, moves or removes."""
    name = Path(words[0]).name if words else ""
    names = [w for w in words[1:] if not w.startswith("-")]
    if name in {"tee", "mv", "rm", "truncate"}:
        targets = targets + names
    elif name == "cp" and len(names) > 1:
        to = names[-1]
        targets = targets + ([f"{to}/{Path(n).name}" for n in names[:-1]] if (where / to).is_dir() else [to])
    elif name in {"sed", "perl"} and any(re.match(r"-[a-zA-Z]*i|--in-place", w) for w in words[1:]):
        targets = targets + names
    return [where / t for t in targets]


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


def configures_checks(where: Path, path: str) -> bool:
    if not CHECK_CONFIG.search(path):
        return False
    if not MIXED_CONFIG.search(path):
        return True
    return check_sections(git_output(where, "show", f"HEAD:{path}")) != check_sections(git_output(where, "show", f":{path}"))


def lowered_bar(where: Path, options: set[str]) -> list[str]:
    """What the commit about to be made would loosen, read from the staged diff."""
    found = []
    if {"--no-verify", "n"} & options:
        found.append("the commit skips the project's git hooks (--no-verify)")
    diff = git_output(where, "diff", "--cached", "-U0", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/")
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            if path and configures_checks(where, path):
                found.append(f"{path} changed, and it configures the checks")
            continue
        if line.startswith("--- ") or line.startswith("diff --git") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            for pattern, what in LOWERED_BAR:
                if re.search(pattern, line[1:]):
                    found.append(f"{path}: adds {what}: {line[1:].strip()[:100]}")
                    break
        elif line.startswith("-") and REMOVED_TEST.search(line[1:]):
            found.append(f"removes a test: {line[1:].strip()[:100]}")
    deleted = git_output(where, "diff", "--cached", "--name-only", "--diff-filter=D").splitlines()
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


def without_link_targets(text: str) -> str:
    """Links into the spec home are fixed when a document is archived, so where one points is not part of the record."""
    return re.sub(r"\]\([^)\n]*\)", "]()", text)


def broken_record(path: Path, before: str, after: str, agent: str | None) -> str | None:
    """Why this change rewrites something that may only be appended to, or None."""
    if path.name == "spec.md":
        for line in section(before, "Sign-off").splitlines():
            if DATED_LINE.search(line) and line.strip() and line.strip() not in after:
                return f"it changes or removes a sign-off line ({line.strip()}). Sign-off lines are never edited; a re-sign is a new dated line"
    if path.name == "plan.md":
        for name in ("Log", "Amendments"):
            old, new = section(before, name), section(after, name)
            if old and not without_link_targets(new).startswith(without_link_targets(old)):
                return f"it rewrites the plan's {name} section, which is append-only"
        if agent == "orchestrator" and section(before, "Log") != section(after, "Log"):
            return "the plan's Log section is the hub's to write"
    return None


# Checks ---------------------------------------------------------------------------------------------------------------


def places(data: dict, root: Path, *more: Path) -> list[Path]:
    """Where to look for the build and the specs. The project folder stays put when a session enters a worktree."""
    return list(dict.fromkeys([root, Path(data.get("cwd") or root), *more]))


def check_bash(data: dict, agent: str | None, root: Path) -> None:
    if agent is None and data.get("agent_type"):
        return
    command = data.get("tool_input", {}).get("command", "") or ""
    calls = commands(command, Path(data.get("cwd") or root))

    if agent is not None:
        for where, path in ((call[0], p) for call in calls for p in shell_writes(*call)):
            new_plan = agent == "orchestrator" and path.name == "plan.md" and not path.exists()
            if not new_plan and any(inside(path, h) for h in spec_homes(places(data, root, where))):
                deny(f"{agent} may not change files in the spec home through the shell. The spec is the user's and the "
                     "plan is the orchestrator's; report what should change instead")

    questions, staged_here = [], False
    if any(words[:3] == ["gh", "pr", "merge"] for _, words, _ in calls) and agent is None and build_open(places(data, root)):
        questions.append("this merges a pull request during a build. The harness never merges unless you asked for it")
    for where, args in filter(None, (git_call(where, words) for where, words, _ in calls)):
        if agent is None and not build_open(places(data, root, where)):
            continue
        why = discards_work(args, where)
        if why:
            deny(f"{why} can discard work someone has not saved, and nobody in the harness discards work they did not "
                 "create. Report the state instead of cleaning it up")
        if agent is not None:
            if agent_changes_git_state(args):
                deny(f"git {args[0]} changes the repository's history, branches or index, which is the hub's job. Leave "
                     "the changes in the working tree and report them")
            continue
        options, paths = commit_options(args[1:]) if args[0] == "commit" else (set(), [])
        if stages_everything(args, where) or {"a", "--all"} & options:
            deny("stage only the files this workstream touched, by path, so a commit never absorbs someone else's "
                 "uncommitted work")
        if args[0] in {"push", "merge", "pull"}:
            questions.append(f"git {args[0]} during a build. The harness never pushes or merges unless you asked for it "
                             "at close")
        staged_here = staged_here or args[0] in {"add", "rm", "mv"}
        if args[0] == "commit":
            if staged_here or paths or {"p", "o", "i", "--patch", "--only", "--include", "--interactive"} & options:
                deny("stage first, then commit what is staged in a separate command, so it can be checked before it is "
                     "committed")
            found = lowered_bar(where, options)
            if found:
                questions.append("this commit may lower the bar the checks hold the work to. Confirm each is "
                                 "deliberate:\n- " + "\n- ".join(found[:15]))
    if questions:
        ask("\n".join(questions))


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

    if not any(inside(path, home) for home in spec_homes(places(data, root, path.parent))):
        return

    if agent is not None and not (agent == "orchestrator" and path.name == "plan.md"):
        deny(f"{agent} may not edit {path.name}. The spec is the user's, the plan is the orchestrator's, and ideas are "
             "the hub's; report what should change instead")
    if agent is None and data.get("agent_type"):
        return  # some other plugin's or the user's own agent: not ours to police

    if path.name in {"spec.md", "plan.md"} and path.exists() and tool in {"Edit", "Write", "MultiEdit"}:
        try:
            before = path.read_text(encoding="utf-8", errors="replace")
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
