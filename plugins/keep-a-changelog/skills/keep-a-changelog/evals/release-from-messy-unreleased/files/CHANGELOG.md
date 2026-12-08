# Changelog

All notable changes to gridkit will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Added `--format csv` option to `gridkit export`.
- Added experimental `gridkit serve` command that serves a grid over HTTP for previewing.
- Added `gridkit export --format csv` now supports `--delimiter`.

### Changed
- Updated CI to use uv instead of pip for installs.
- Refactored the exporter module into `exporters/` with one file per format.
- Error responses from `gridkit validate --json` no longer include the raw input values in the `detail` field. Previously a validation failure echoed the submitted cell values, which could include API tokens stored in grid cells.
- Bumped click from 8.1.3 to 8.1.7.
- The default output directory for `gridkit export` is now `./gridkit-out` instead of `./out`. Scripts that read from `./out` need to pass `--out ./out` or update their paths.

### Removed
- Removed the experimental `gridkit serve` command; it will come back as a separate plugin.

### Fixed
- Fixed column order in CSV export so columns follow the grid's column order instead of alphabetical order.
- Fixed crash in `gridkit validate` when the input file is empty; it now reports "empty grid" and exits with status 2.
- Fixed flaky test in `test_exporters.py`.

## [2.3.1] - 2026-11-03

### Fixed
- `gridkit merge` keeps cell comments from both grids instead of only the first.

## [2.3.0] - 2026-10-14

### Added
- `gridkit diff` command that shows cell-level differences between two grids.

[unreleased]: https://github.com/example/gridkit/compare/v2.3.1...HEAD
[2.3.1]: https://github.com/example/gridkit/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/example/gridkit/releases/tag/v2.3.0
