# Database directory

This folder holds reference sources used by Matcher. No production database or real reference workbook is distributed here.

## Supported formats

- Excel `.xlsx` through the read-only `ExcelReference` adapter.
- SQLite is reserved for a future adapter implementing the `ReferenceDatabase` protocol. No empty database file is created.

## Setup

Place a user-approved reference workbook under `Database/reference/`, or configure `reference.path` in the single project-root `matcher.toml` to an approved path. Relative paths resolve from the project root; absolute paths are supported for production deployment. Set the real worksheet and `reference.columns` only after confirming their schema. `matcher.toml` ships with placeholders.

`Database/sqlite/` is reserved. The Matcher core accepts a database adapter through a small `lookup(identifier_type, identifier)` interface so database access can change without changing relationship decision logic.
