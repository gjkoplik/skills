# Changelog: keep-a-changelog

Semantic versioning, most recent release first, each with the day it shipped. A release is a
`keep-a-changelog--v<version>` tag; see [RELEASING.md](../../RELEASING.md). While the version is `0.0.x` the shape
is still moving.

## 0.0.1 (unreleased)

First cut. A skill for writing changelog entries the way Keep a Changelog 2.0.0 describes, aimed at the four ways
agent-written changelogs usually go wrong: listing everything, running long, writing as the developer, and keeping
commit order.

### Added

- Adding entries for a change: decide who the reader is, keep only what they would miss, write one or two sentences
  in their terms, and place each entry by importance under Unreleased.
- Cutting a release: propose the version with a reason, edit Unreleased as a whole, write a release summary when the
  version needs one, and update the heading and compare links in the file's own style.
- Starting a changelog from now, with a note that earlier history is in git, rather than reconstructing old releases.
- Conventions some projects use on top of the spec: grouping by reader (for example API and Server), feature-area
  subheadings in large releases, and a final contributor-facing section that never holds user-facing changes.
- `references/spec-notes.md`, the reasoning behind the spec's rules and what changed from 1.1.0 to 2.0.0, read only
  when someone asks why.
