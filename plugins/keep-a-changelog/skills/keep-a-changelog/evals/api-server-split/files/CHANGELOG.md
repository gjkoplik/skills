# Changelog

All notable changes to ledgerapi are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**API** lists changes to the HTTP API: what a client sends and gets back.
**Server** lists changes to running and deploying it: settings, dependencies
and database migrations.

## [Unreleased]

## [1.3.0] - 2026-11-10

### API

#### Added
- `GET /v1/accounts/{id}/balance-history`, daily closing balances for up to 365 days.

### Server

#### Added
- `LEDGER_LOG_FORMAT` (`text` or `json`, default `text`).

[unreleased]: https://github.com/example/ledgerapi/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/example/ledgerapi/releases/tag/v1.3.0
