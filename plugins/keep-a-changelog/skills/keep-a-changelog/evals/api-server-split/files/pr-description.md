# Statements, transfer pagination, and validation cleanup

## Summary

This PR adds account statements and cleans up some long-standing issues in the transfers service.

## Changes

- **Statements endpoint.** New `GET /v1/accounts/{id}/statements?month=YYYY-MM&format=pdf|csv`. PDFs are rendered with WeasyPrint and cached in object storage; CSVs are streamed. Returns `404` for months before the account existed.
- **Statement storage.** New required setting `LEDGER_STATEMENT_BUCKET` (an `s3://` or `gs://` URI) when `LEDGER_STATEMENTS_ENABLED=true`. The server refuses to start if statements are enabled and the bucket is unset or unreachable.
- **Migration `a1b2c3d4e5f6`.** Adds the `statements` table and builds a new index on `transfers.created_at`. The index build is not concurrent: on our largest staging database it took about 11 minutes and held a lock on `transfers` the whole time, blocking writes. Run it in a maintenance window.
- **Transfer validation.** Refactored `services/transfer.py` validation into `validators/transfer.py`. As part of this, `422` responses from `POST /v1/transfers` no longer include the submitted request body in `detail`. Before, a failed transfer echoed the full body, including `source_account_number` and `destination_account_number`, into the response and into our request logs.
- **Pagination.** `GET /v1/transfers` default `limit` lowered from 100 to 50 to cut p99 latency. The max is still 500. Clients that page through results relying on the default size need to pass `limit=100`.
- Bumped SQLAlchemy 2.0.29 → 2.0.36.
- Added integration tests for statements and a `docker-compose.dev.yml` with MinIO for local development.
- Switched the test DB fixture to use transactions instead of truncating tables (tests run 40% faster).
