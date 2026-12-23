# Keep a Changelog: rationale notes

Paraphrased from https://keepachangelog.com/en/2.0.0/ (published 2026-06-07) and https://keepachangelog.com/en/1.1.0/. MIT licensed, by Olivier Lacan. Read this when the user asks why a rule exists or pushes back on one.

## Guiding principles (2.0.0)

1. Changelogs are for humans, not machines.
2. Every version gets an entry.
3. Changes of the same type are grouped.
4. Versions and sections are linkable.
5. The latest version comes first.
6. Each version shows its release date.
7. Say which versioning scheme you use (SemVer, CalVer, plain numbers and dates are all fine). In 1.1.0 this was "mention whether you follow SemVer".
8. Write plainly, because many readers are not native speakers. New in 2.0.0.

## What changed from 1.1.0 to 2.0.0

The file format did not change: same six types, same `YYYY-MM-DD` dates, same `[Unreleased]` and `[YANKED]` markers, so a 1.1.0 changelog is still valid. 2.0.0 is a breaking revision of the guidance:

- Fixed versus Changed: was the old behavior a bug?
- Security stays separate even when it overlaps Fixed, and leads with the CVE ID.
- "Dependencies", "Known issues", "Improved" and "New" are not types. The list of six will not grow.
- Breaking changes are marked with a bold `**Breaking:**` prefix inside their entry, usually under Changed or Removed, not in a separate section. Long migration steps go in a linked guide.
- An optional one- or two-sentence summary may open a version.
- Issue and PR references are better as reference-style links at the bottom than bare `(#1234)`. Links rot and PR numbers are tied to one host, so tags and commits are preferred where possible.
- Pin the Keep a Changelog link in the preamble to the version you follow.
- Starting late: begin recording now, or reconstruct past releases; both are acceptable.
- Continuous-delivery projects without version numbers can keep dated entries under Unreleased.
- New bad practices: generating entries straight from commits or Conventional Commits is a starting point at best; LLM drafts are fine as drafts ("machines can draft, but humans curate"); don't make a changelog edit a required CI check, because it produces filler lines.
- New FAQ topics: changelog versus release notes (the changelog is the source, release notes are drawn from it), archives for large changelogs, monorepos (one changelog per project, optionally a summary changelog), crediting contributors (optional, brief).
- Rewriting stays allowed; consider noting the date an old entry was updated, and don't delete old entries.

## Why not generate it from commits

A commit records one step in how the code evolved, and commit logs carry noise: merge commits, vague titles, docs-only changes. A changelog entry records a noteworthy difference, often spanning many commits, from the reader's point of view.

## Why deprecations get special weight

Upgrades should make breakage obvious. A release marks something Deprecated and says which version removes it; users migrate; a later release records the removal. If you do nothing else, record deprecations, removals and breaking changes.

## Why ISO 8601 dates

Regional formats disagree on whether month or day comes first. `YYYY-MM-DD` runs from largest unit to smallest, sorts correctly as text, and is an international standard.

## Why consistency matters

A changelog that mentions only some changes is as dangerous as having none: readers treat it as the source of truth. Trivial changes can be skipped, but every notable change must appear.

## Why an Unreleased section

It shows people what's coming, and at release time its contents become the new version section, which makes releasing cheap.

## Yanked releases

Versions pulled for a serious bug or security problem stay in the changelog with `[YANKED]` after the date, loud and bracketed so readers notice and tools can parse it.

## Changelog versus release notes and GitHub Releases

The changelog in the repo is the source. Release notes on GitHub, GitLab or elsewhere are drawn from it, by copying or extracting the version's section. Host-generated notes live in the host's database rather than the repo, which is lock-in.

## Example file structure

- `# Changelog`, then a line saying all notable changes are documented here.
- A paragraph naming the Keep a Changelog version followed and the versioning scheme, each linked.
- `## [Unreleased]`, then versions newest first as `## [1.1.2] - 2024-09-27`.
- `### Added`, `### Changed` and so on as level-3 headings with `-` bullets; empty sections omitted.
- Link reference definitions at the bottom: `[unreleased]` compares the latest tag to `HEAD`, each version compares its tag to the previous one, and the first version links to its tag.
