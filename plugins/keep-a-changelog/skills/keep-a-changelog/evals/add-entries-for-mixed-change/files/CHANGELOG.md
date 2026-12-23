# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- `fetch()` no longer drops the `Authorization` header when following a redirect to the same host.

## [1.4.0] - 2026-10-02

### Added
- `fetch_json()` helper that decodes the response body and raises `DecodeError` on invalid JSON.

### Changed
- `Response.headers` is now case-insensitive.

## [1.3.2] - 2026-08-19

### Fixed
- Streaming downloads no longer hold the whole body in memory when `chunk_size` is set.

[unreleased]: https://github.com/example/tidyfetch/compare/v1.4.0...HEAD
[1.4.0]: https://github.com/example/tidyfetch/compare/v1.3.2...v1.4.0
[1.3.2]: https://github.com/example/tidyfetch/releases/tag/v1.3.2
