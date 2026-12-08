---
name: keep-a-changelog
description: 'Write, edit, review and release CHANGELOG entries the Keep a Changelog way (keepachangelog.com, 2.0.0): curated notes for the people who use the project, grouped under Added, Changed, Deprecated, Removed, Fixed and Security, most important first, with release summaries for big versions and an Unreleased section. Use this whenever you add or change a changelog entry, finish a feature, fix or PR in a repo that has a CHANGELOG (or HISTORY, NEWS, CHANGES, Releases) file in Markdown or reStructuredText, cut a release or bump a version, start a changelog, or write "what changed" release notes, even when the user only says "update the changelog" or "add an entry for this". Not for commit messages or PR descriptions on their own.'
---

# Keep a Changelog

A changelog is for the person deciding whether to upgrade and what will break when they do. It is not a record of the work you did. Having just written the code, your instinct is to describe it the way its developer would: everything you touched, in the order you touched it, with every detail you know. Each of those instincts makes the changelog worse. The fix for all of them is to write from the reader's seat.

Four failures to guard against:

1. **Including everything.** CI tweaks, refactors, test changes, lint rules and dependency bumps go in because they were part of the work. Readers can't use them.
2. **Length that doesn't pay.** Paragraphs explaining the mechanism, the history of the bug, or instructions for maintainers. Length is fine when every sentence tells the reader something they will act on; it is waste otherwise.
3. **The developer's voice.** "Refactored `_resolve_paths` into `PathResolver`" describes the code. "Relative paths in `config.toml` now resolve from the config file's directory" describes what users see.
4. **Chronological order.** Entries listed in the order the work happened. Readers skim the top of each release and the top of each section, so the most important changes go first.

## Adding entries for a change

1. **Read the existing changelog first.** Match its house style: format (Markdown or reStructuredText), heading style, date format, tense, how it links issues, any extra subsections it uses. The spec is the baseline; the file's own consistent conventions win where they don't conflict with the reader's interest. Copy the file's good habits, not its bad ones.
2. **Work out the user-visible difference.** Read the diff, then set it aside and answer: what does someone using this project notice? Several commits often make one entry. A large diff can make zero.
3. **Decide whether it is notable** (see "What belongs"). If nothing in the change is user-visible and the file has no place for contributor-facing notes, tell the user that and add no entry. Don't invent one to have something to show.
4. **Put it under the Unreleased section** at the top of the file, creating it if missing. Never add new work to a version that has already been released.
5. **Pick the section** by its consequence for the reader (table below).
6. **Write the entry** (see "Writing an entry") and place it by importance within its section, not at the bottom.
7. **Leave versions, dates and links alone** unless you were asked to release.

If an Unreleased entry already covers the same feature, revise that entry instead of adding a second one. If the change undoes something still only in Unreleased, remove or edit the earlier entry: a feature added and removed before any release never existed for users.

## Who the reader is

Decide this before writing, because it settles most questions about what belongs. For a library, the reader calls its API and installs it. For a CLI, the reader runs its commands. For a service, the reader calls its endpoints or deploys it. For a container image, the reader pulls and runs it.

How the release pipeline works, which lint rules are on and how tests are run are for maintainers. They belong in contributor docs, the PR, or a clearly separated contributor section if the project keeps one (see "Contributor-facing changes"). Ticket and requirement IDs can be linked if the file already does that, but never replace saying what changed.

Leave out the project's internal circumstances too ("there are no external users yet, so..."). They explain a decision to the team today and read oddly to everyone else later.

### More than one kind of reader

Some projects have distinct readers who care about different things: a service's API clients and the people who deploy it, or a library's users and the people who package it. When the file already does this, or the user asks, group by reader first, then by the six types under each:

```markdown
## [Unreleased]

### API
#### Changed
- **Breaking:** ...

### Server
#### Added
- `APP_ARTIFACT_URI` setting: ...
```

Say in the preamble what each group covers, so readers know which one is theirs. Deployers and operators are real users, so settings, migrations and required dependency versions go in their group in full. Contributors are a different audience again (see "Contributor-facing changes").

## Sections

Use these six, in this order, and omit any that are empty:

| Section | Use it when |
|---|---|
| `Added` | Users can do something they couldn't before |
| `Changed` | Something worked as intended and now works differently |
| `Deprecated` | Something still works but is scheduled to go |
| `Removed` | Something that existed is gone |
| `Fixed` | The old behavior was a bug |
| `Security` | A vulnerability was addressed |

Judgment calls:

- **Fixed or Changed?** Ask whether the old behavior was a bug. If yes, `Fixed`. If it worked as designed and the design changed, `Changed`.
- **A fix that breaks people who relied on the bug** gets one entry, under `Changed`, marked `**Breaking:**`, saying it fixes the bug and what to do. Two entries for one change makes readers count two changes and hunt for the link between them. If the release has a summary, mention it there too (see "Release summaries").
- **Security** gets its own section even when the change is also a fix, because the urgency and audience differ. Lead with the CVE or advisory ID when there is one. Watch for security fixes that don't look like one: an error response that stops echoing request values is a fix for leaking secrets, not a change to validation, and readers who were exposed need to find it under `Security`.
- **Deprecated** entries name the replacement and the version that will remove it. When that version comes, the removal is its own `Removed` entry, and it helps to say the deprecation was announced in version N.
- **Supported platforms and runtimes** are user-facing. Dropping a Python, Node or OS version goes under `Removed`; adding one goes under `Added`. Mark a drop `**Breaking:**` if the project's versioning policy treats it as breaking.
- Don't invent new top-level types such as "Improvements", "Dependencies", "Known issues" or "Breaking Changes". A dependency change is described by its effect under one of the six, or left out. A known issue goes in the tracker, then under `Fixed` once fixed.

## Breaking changes

Mark each one with a bold `**Breaking:**` prefix inside its entry, under `Changed` or `Removed`, and put breaking entries first in their section. If the file already groups them under a "Breaking changes" subheading inside `Changed`, keep doing that; it serves the reader just as well. Each one says what to do. When migration takes more than a sentence or two, link to a migration guide.

If time is short, get deprecations, removals and breaking changes right before anything else.

## Release summaries

A version with a lot going on, or with consequences that are hard to see from the bullets, opens with a short summary before the sections. This is where a reader learns in ten seconds whether the release matters to them. Write it at release time, or keep it updated in Unreleased as major work lands.

A good summary says:

- the theme or headline change, in plain terms
- what is breaking or removed, and who is affected
- consequences the bullets can't carry well, such as "outputs are numerically identical except edge coordinates now differ in the last few decimal places, which only matters if you compare arrays exactly"
- where to go for migration help

Keep it short. It's a summary, not a second copy of the sections. Small releases don't need one; a patch release with two fixes is better without.

The summary is prose. It says what the release is about, how its changes connect and who should care, which a list can't do. When the reader has several separate things to check, usually the breaking changes, the prose can end by handing off to a short list, one bullet per thing to do. Don't bullet the story itself.

The summary is also where a story that spans entries lives. A fix that changes behavior, a deprecation that became a removal, or a feature whose pieces landed in several sections can be told once there, while each bullet stays focused on its own consequence.

## What belongs

Include anything that changes what the reader touches or relies on: public API, CLI flags and commands, config keys, defaults, output and file formats, numeric results, error messages people match on, supported runtime and platform versions, install extras and required dependencies, noticeable performance changes, where the project lives (a repo or package move), and how it is installed or distributed.

Leave out, unless the project keeps a contributor section:

- refactors with no behavior change, internal renames and moved private modules
- tests, CI, linting, type-checker compliance, release pipelines and dev environment setup
- typo fixes and docs restructuring. A new docs page belongs when it is how users learn about a feature in the same release, ideally linked from that feature's entry.
- dependency bumps users can't observe. A dependency change belongs when it changes a minimum version, an extra's contents, results, or fixes a vulnerability users are exposed to.

When unsure, ask: would someone upgrading miss this if it weren't here? Leaving out a trivial change is fine. Leaving out an important one is worse than a slightly long changelog, because readers treat the changelog as the complete record.

## Contributor-facing changes

Some projects, often open source ones where users become contributors, keep a final section for changes to how the project is built and checked, under a name like "Tooling Changes" or "Development". It is outside the spec's six types, but it's a reasonable house convention when it follows three rules:

- **Nothing user-facing goes there.** Dropping a Python version, changing what an install extra pulls in, or moving the repository affects users, so it goes in the six sections, where users look. A contributor section is the easiest place for a user-facing change to hide.
- **It comes last**, after the six sections.
- **It stays high level.** "Stricter lint rules (see `pyproject.toml`)" in one line, not a bullet per rule.

Use one if the file already does. Don't introduce one on your own; if it seems worth having, suggest it to the user.

## Writing an entry

- **One bullet per consequence, written as prose.** When several changes add up to one thing the reader experiences, such as a breaking change that touched a signature, a return type and an error, or a new capability whose pieces landed across several functions, give them one bullet and tell them together in a few connected sentences: what changed as a whole, why if it helps the reader accept the cost, and what to do. Don't split them across bullets or sub-bullets; the reader would have to put the story back together.
- **Length follows the consequence.** A single small change gets one or two sentences. A combined entry can run longer, but it should be shorter than the separate bullets it replaces, and every sentence should serve that one consequence. Reference material, like a full list of supported options or every input form a validator rejects, belongs in the docs, with the entry linking there.
- **Steps to take before upgrading** (drain a queue, run a migration, back up a database) go in the entry and in the release summary. They are the most expensive thing for a reader to miss.
- **Write plainly.** Many readers are not native English speakers. Short sentences, common words.
- **Name the thing users touch**, in backticks or the file's cross-reference syntax: the flag, function, class, config key, endpoint or command. Not the internal module behind it.
- **Say what is different, concretely.** "`load()` now raises `FileNotFoundError` for missing paths instead of returning `None`" beats "Improved error handling in `load()`".
- **Say whether existing users are affected.** "The default keeps current behavior" is one of the most useful sentences an entry can have.
- **Skip the backstory.** How the bug was found and which approaches were tried first don't help the reader. A short reason is worth keeping for a breaking change, since it helps users accept the cost.
- **Say only what the source supports.** Every claim and instruction should come from the diff, the PR or the user. Advice that sounds plausible but isn't there ("make sure the system libraries are in your image") can be wrong and readers will act on it. If an entry seems to need it, ask the user instead.
- **Don't repeat the section's verb.** Under `Added`, write "`--dry-run` flag for `deploy`", not "Added a `--dry-run` flag". If the file's existing entries do repeat it, match the file.
- **No commit hashes, file paths or internal function names** unless they are the public interface.
- **Issue and PR links**: follow the file. With no precedent, prefer reference-style links at the bottom over bare `(#1234)` inline, and don't add them if the file doesn't.
- **No marketing.** "Faster", "better", "improved experience" say nothing. Give the number or the behavior.
- Follow the user's own prose rules if they have them (for example, no em-dashes); a changelog is customer-facing.

## Large releases

When a section has many entries, group them under feature-area subheadings (for example "Graph metrics" and "Export" under `Added`), ordered by importance. Readers can then skip whole areas they don't use. Don't add subheadings to a section with a handful of entries.

## Ordering

Within a release: the summary, then the six sections in order. Within a section: breaking changes first, then what affects the most users, then niche items. Never the order the commits landed. When you add an entry to an existing Unreleased section, put it where it ranks, which may be above entries already there.

## Example

Developer-shaped:

```markdown
### Changed
- Refactored the config loader to use pydantic models, replacing the hand-written dict validation in `_load_config`. Added a `ConfigModel` class and `_coerce_paths` helper. Unknown keys are now caught by `extra="forbid"`, which surfaced several typos in our own test fixtures that we also fixed.
- Updated tests for new loader.
- Bumped pydantic to 2.7.
```

Reader-shaped:

```markdown
### Changed
- **Breaking:** config files are validated on load, and unknown keys raise an error instead of being ignored. Check your config for misspelled or removed keys before upgrading.
- Requires pydantic 2.7 or later.
```

The first block has three bullets and nothing a user can act on except, buried mid-sentence, the one breaking change. The second has two bullets and leads with what will break.

## Releasing a version

Do this only when asked to cut a release or bump the version.

1. **Pick the version** using the project's scheme. Under SemVer: breaking changes or removals bump major (once at 1.0 or later), `Added` or `Deprecated` bumps minor, `Fixed` or `Security` alone bumps patch. Propose the number with the reason and let the user confirm; don't choose silently.
2. **Edit Unreleased as a whole**, the way an upgrader will read it. Merge duplicates, drop things added and removed within the window, check every breaking change is marked, reorder each section by importance, and cut entries that fail "would they miss it".
3. **Write or update the release summary** if the release warrants one.
4. **Turn Unreleased into the version heading** with the release date. Keep a Changelog uses `## [X.Y.Z] - YYYY-MM-DD` with ISO 8601 dates; an established file that uses another heading or date format keeps its own. Put a fresh, empty Unreleased above it.
5. **Update link references** if the file has them. The old `[unreleased]` link becomes `[X.Y.Z]` comparing `vPREV...vX.Y.Z`, and a new `[unreleased]` compares `vX.Y.Z...HEAD`. Copy the existing tag naming (`v1.2.3` versus `1.2.3`) from the current links or `git tag`.
6. A release pulled for a serious bug or security problem stays in the file, marked `[YANKED]` after its date. Don't delete it.

## Starting a changelog

Name it `CHANGELOG.md` at the repo root unless the project already has a HISTORY, NEWS or CHANGES file, or its docs need reStructuredText. Start recording from now: the first entry goes under Unreleased, and notes that earlier history is in the git log and tags. Don't reconstruct past releases unless the user asks. Old history is hard to fact-check, commit messages often misdescribe what changed, and readers rarely need it.

```markdown
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/2.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- This changelog. Earlier changes are in the git history and release tags.
```

Name whatever versioning scheme the project actually uses (SemVer, CalVer, plain numbers). If the project is below 1.0.0 and lets minor releases break things, say so in the preamble ("Before 1.0.0, a minor release may include breaking changes; each one is marked **Breaking**"), so readers know how to read the version numbers. Add link references once there is a tag to compare from.

If the user does ask for a backfill, write one section per tag summarizing what users would have noticed, never a pasted `git log`, use the tag dates, and tell the user which entries you inferred so they can check them.

## Fixing an existing changelog

Improving a changelog is always allowed: adding a forgotten breaking-change note, correcting a wrong entry, moving an entry to the right section. Correct released entries rather than deleting them. If the Unreleased section shows the four failures above, offer to rewrite it; leave released sections alone unless asked.

## When the user asks why

For the reasoning behind any rule (why not generate from commits, why ISO dates, why not GitHub Releases alone, what changed between spec 1.1.0 and 2.0.0), read `references/spec-notes.md`.
