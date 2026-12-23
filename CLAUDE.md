# CLAUDE.md

Working instructions for agents in this repo. Operational, not subject matter.

## What this repo is

A marketplace plus the plugins it lists, in one tree. Each plugin under `plugins/` is self-contained: its own
`.claude-plugin/plugin.json`, its own skill, its own changelog, its own version.

## Layout

- `.claude-plugin/marketplace.json` is the only marketplace, and it is named `gjkoplik`, not `skills`. A user can
  hold one marketplace per name, so the namespace is the handle; a generic name is the one most likely to collide
  with someone else's. The repo keeps the name `skills` because `gjkoplik/skills` is already namespaced by owner.
- `plugins/<name>/` is a whole plugin. It is copied to a cache at install time and **cannot read files outside its
  own directory**. No `../shared`. If two plugins need the same asset, each gets a copy.
- `.claude/` is this repo's own tooling, not shipped to anyone: the wiki-maintenance skill and the scheduled sweep.
- **Do not put a `CLAUDE.md` inside `plugins/<name>/`.** It would be copied into every user's install and do nothing
  there. This file loads for work anywhere in the tree, so per-plugin instructions belong here, in their own section.

## Versioning

Two levels, and they answer different questions.

- **Per plugin: semantic versioning**, tracked in `plugins/<name>/CHANGELOG.md`. This is what a user sees.
  **Every plugin is pinned to its own `<name>--v<version>` tag in `marketplace.json`.** Never use a relative-path
  source: it resolves against the default branch, so a fresh install would pull unreleased work off `main`. The
  version field gates updates for existing installs; only the pin protects a first install.
- **This repo: calendar versioning**, tracked in the root `CHANGELOG.md`. A repo release records which plugin
  versions moved and does not carry meaning of its own.

`marketplace.json` on `main` decides **which tag** each plugin sits at; the tag decides **what content** ships.
Pushing plugin code to `main` therefore reaches nobody, and pushing a changed pin is the release. See `RELEASING.md`.
Do not invent a version for the repo in any manifest; the repo's version is its tag.

## Working conventions

- Do not commit or change git state. The maintainer reviews and commits.
- When several agents work at once, each owns its own files. Do not edit another agent's pages; report the problem.
- Run `claude plugin validate . --strict` and `claude plugin validate ./plugins/<name> --strict` for anything you
  touched. `--strict` is what catches unparseable frontmatter, which loads at runtime as **empty metadata with every
  field silently dropped** rather than as an error.
- **A `description` containing `: ` must be quoted.** This shipped twice before anyone noticed.
- `claude plugin validate` only scans `skills/<name>/SKILL.md`. A root-level `SKILL.md` is never checked by it, which
  is why CI parses every `SKILL.md` in the tree separately.
- claude.ai, the Skills API and `package_skill.py` accept only `name`, `description`, `license`, `compatibility`,
  `metadata` and `allowed-tools`. Anything else, including `disable-model-invocation`, pins a skill to Claude Code.

## House style

- **No em-dashes** outside a direct quotation.
- **American spelling** outside quotes. Quote British spelling verbatim when quoting.
- Direct, slightly informal. No "delve", "moreover", "furthermore", "it is worth noting that". No throat-clearing.
- Do not pad. A page that says less and is true beats a long one.

Not enforced in CI. It was, and checking punctuation on every push cost more attention than it returned.

---

# plugins/agent-viz

A quality bar for figures (`SKILL.md`), plus the research behind it (`wiki/`). Anything about visualization itself
belongs in `wiki/`, and anything about how to gather it belongs here.

`SKILL.md` is the only file that loads into a user's context. The wiki is for humans reading the repo and for agents
extending it.

## The two labels, and why they exist

Every wiki page carries a **status**: `primary-read` (someone opened the actual source; quotes come from a local
extraction), `secondary-only` (reached through an abstract or summary), `not-reached` (say where you looked).

Every rule carries an **evidence class**: evidence-backed, authority-asserted, or contested.

They are independent, and neither is decoration. Roughly a third of the received wisdom in this field failed when
someone opened the primary. **Never upgrade a convention into a finding.**

## Retrieval

Provenance belongs on the page ("extracted locally with `pdftotext`"). The mechanics below do not; they live here.

- **Never quote from a fetch summary.** A summarizer once returned, inside quotation marks, the reverse of a paper's
  stated conclusion. Download the source and extract locally.
- **A 403 or an apparently broken PDF is usually the server refusing your client.** Try `curl -sL -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"`, and add `-e <referring page>` when a publisher checks the referer. Three sources were wrongly recorded as unreachable before this was understood, including one filed as an encrypted binary that was neither.
- **Check for a local copy** before recording anything as unreachable.
- **PDF text layers misreport tables.** Interleaved metric blocks and vertically centered cells both shift values into the wrong rows. Cross-check any table number against the running text, and prefer an HTML rendering when one exists.
- **Text layers silently drop characters**, notably `±` and comparison operators, which is the difference between a bound and its negation.
- Public-domain and pre-1930 works are often at archive.org, Gallica or Monoskop. Author pages and institutional repositories frequently host a copy the publisher paywalls.

## Page schema

Near the top of every wiki page: what it is, its status, what it is good for, what it does not settle. Then
substance, then links.

Link between pages rather than repeating them. Cite inventory topics by number.

## Topic numbering

`wiki/inventory.md` topic numbers are referenced across the wiki. **They are stable and have gaps.** Do not renumber
to close a gap.

## Scope

How figures encode data and how readers read them. Where a rule has a mechanical and a social reading, the mechanical
one is the one here.

---

# plugins/what-if

A cheap triage skill with no subject of its own. It writes reports into whatever repo it is pointed at, never into
this one.

Its own conventions live in its `SKILL.md`, which is the spec rather than documentation of one. The two that get
broken most often: it never implements and never produces a plan.

---

# plugins/test-review

One skill that reviews a whole test suite for cruft and writes a report into whatever repo it is pointed at, never
into this one.

- It reports and stops. It never edits a test and never acts on its own report.
- Four kinds of finding and no others. A new kind is a decision for the maintainer, not an edit.
- A wrong finding costs more than a missed one. When an edit would let more findings count as safe, it is going
  the wrong way.
- It has no tie to the harness on purpose: no harness stage runs or mentions it, and its list of problems is free
  to drift from the code critic's.
- It stays `disable-model-invocation: true`. A whole-suite review is expensive and the user starts it.

---

# plugins/harness

Spec-driven development as four skills (`spec`, `plan`, `build`, `close`) and the ten agents they dispatch. It
works on whatever repo it is pointed at and writes specs there, or in whatever store that project names as its
spec home, never here.

- `hub.md` is the one place the dispatching session's rules live. All four skills point at it; do not restate its
  rules in a skill.
- Skills, agents and `hub.md` reference each other through `${CLAUDE_PLUGIN_ROOT}`. Agent types are `harness:<name>`.
- Every agent carries `disallowedTools: Agent`. That makes hub-and-spoke a fact and not a request, whatever the
  platform's default for nested subagents is at the time.
- The stages are the user's gates. The skills are model-invocable so they can be started by voice, which means the
  only thing stopping a session from advancing itself past a signature is the wording: each description says to run
  only when asked, and `hub.md` says a stage never starts the next. Keep both when editing.
- Reviewers (`design-adversary`, `build-adversary`, `api-critic`, `code-critic`, `ui-evaluator`) cannot edit. Keep it that way: a reviewer that fixes what it
  finds stops being independent of the result.
- **The check on every edit is whether it grew the file.** The harness this came from failed by accretion: each real
  incident added a rule, and the rules became the thing agents spent their attention on. Prefer explaining the reason
  once to adding a case. If an agent got something wrong, first ask whether a shorter definition would have gotten
  it right.
- **Model pins go down, never up.** `orchestrator` and `design-adversary` have no `model` line and follow the session.
  Everything else is pinned to Opus, except `ui-evaluator` on Sonnet. Never pin anything to the top tier: a user
  must not find out from their bill. Pin below Opus only where the token savings are large, not merely because the
  work looks easy; a weaker agent that needs a second pass costs more than it saved.
- `design-adversary` and `build-adversary` are one role in two files so the frequent one can carry a pin. Keep their shared
  opening and their unprompted-first section in step.
- Changelog headings mean something, and go in this order. **Added**: a capability, rule, agent or section that was not there. **Changed**:
  something existing now behaves differently. **Fixed**: it did not do what it said. The changelog is for a person
  reading back through it, so while the version is `0.0.x`, rewrite a released entry if that makes it clearer.
- Nothing project-specific goes in an agent: no language, test runner, or directory layout. The plan's `Checks`
  section is where a project's commands are recorded, at planning time.

