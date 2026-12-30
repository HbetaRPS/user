# Changelog

## 1.0.2 — 2026-10-19
Final audit fixes: deterministic invalid-date handling and blank-row cleanup during sorting; formatter idempotency; Cleaner permanent backups for any applied text replacement; missing-config dry runs remain write-free. Expanded tests to 18.

## 1.0.1 — 2026-10-19
Post-generation audit corrections: added Database distribution structure and documentation; canonicalized configuration locations; corrected per-bitacora cleaner config resolution; added Matcher project-root relative path resolution, read-only workbook validation, and clear missing-source errors; expanded synthetic validation to 16 tests; verified ZIP extraction and worker entry points.

## 1.0.0 — 2026-10-19
Initial isolated implementation. Matcher workbook writes and relationship expansion remain gated pending verified schemas and write policy.
