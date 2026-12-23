# Changelog

All notable changes to graphweave will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Added `_validate_edges()` helper that checks edge tuples before they reach the layout engine, used by `Graph.add_edges()` and `read_csv()`.
- Added `Graph.to_networkx()` which converts a graphweave `Graph` into a `networkx.MultiDiGraph`, carrying node and edge attributes across. Takes `directed` and `multigraph` keyword arguments (both default `True`) to choose among the four networkx graph classes, and copies graph-level attributes into `G.graph`.
- Added `layout="radial"` option to `draw()`.
- New docs page "Drawing large graphs" with performance tips.
- Added `graphweave.io.read_graphml()` for reading GraphML files, including typed node and edge attributes (`int`, `long`, `float`, `double`, `boolean`, `string`) and default values declared with `<default>`. Nested graphs and hyperedges are not supported and raise `NotImplementedError`.

### Changed
- Refactored the layout engine into a `layouts/` package with one module per layout and a shared `_base.py`.
- `draw()` default `node_size` changed from 10 to 6 so dense graphs are readable by default.
- Updated type hints throughout for compatibility with the `ty` type checker.
- `Graph.edges` now returns an `EdgeView` instead of a `list`. `EdgeView` supports iteration, `len()`, membership tests and attribute filtering (`graph.edges.where(weight=1)`), but not indexing, so code like `graph.edges[0]` raises `TypeError`; use `list(graph.edges)[0]` instead. This was needed so edge filtering doesn't copy the edge list.

### Removed
- Removed `graphweave.legacy_draw()`.

### Fixed
- Fixed `read_csv()` dropping self-loops (edges whose source and target are the same node).
- Fixed typo in `Graph.subgraph()` docstring.

### Tooling Changes
- Drop support for Python 3.9 and add support for Python 3.13.
- The `[viz]` extra now also installs `scipy`, which the radial layout needs.
- Repository moved from `oldorg/graphweave` to `graphweave/graphweave` on GitHub. Old links redirect, but update git remotes with `git remote set-url origin git@github.com:graphweave/graphweave.git`.
- Added the following ruff rules to linting:
  - `E` (pycodestyle errors)
  - `F` (pyflakes)
  - `I` (isort)
  - `UP` (pyupgrade)
  - `B` (flake8-bugbear)
  - `SIM` (flake8-simplify)
  - `RUF` (ruff-specific rules)
  - `PTH` (flake8-use-pathlib)
- Test coverage now uses coverage.py's `sys.monitoring` core.

## [1.8.0] - 2026-09-01

This release adds weighted layouts and deprecates `legacy_draw()`, which will be removed in 2.0.0.

### Added
- `weight` argument for `spring` and `kamada_kawai` layouts.

### Deprecated
- `graphweave.legacy_draw()` is deprecated and will be removed in 2.0.0. Use `draw()` instead.

### Tooling Changes
- CI runs on Python 3.12.

## [1.7.0] - 2026-06-12

### Added
- `Graph.subgraph()`.

[unreleased]: https://github.com/graphweave/graphweave/compare/v1.8.0...HEAD
[1.8.0]: https://github.com/graphweave/graphweave/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/graphweave/graphweave/releases/tag/v1.7.0
