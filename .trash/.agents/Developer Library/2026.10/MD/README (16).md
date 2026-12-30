# Classifier Family

Version 1.0.4 — audited GUI integration, built 2026-10-19.

A portable worker package for the Email System. Production workbook processing was **not run**. Tests use synthetic files only.

## Architecture

The official GUI entry point is `Classifier_Orchestrato_GUI_launcher.py`. From this project directory, launch it with `python Classifier_Orchestrato_GUI_launcher.py`. It starts a responsive Tk interface and runs `classifier_family.orchestrator.run_pipeline` on a worker thread. The CLI uses that exact same orchestration path: `python -m classifier_family.orchestrator`. GUI callbacks contain no workbook-processing logic. The GUI requires an explicit confirmation before starting writes. Diagnostic execution is available with `python -m classifier_family.orchestrator --worker formatter` (replace `formatter` with the selected worker); `--dry-run` is supported.

Canonical configuration paths for orchestration are `config/pipeline.toml`, `config/classifier.toml`, root `matcher.toml`, root `format.toml`, and `config/<Bitacora stem>/<Bitacora stem>_cleaner.toml`. Relative data paths resolve from the project root. Existing nested per-bitacora classifier/matcher/format TOMLs are retained as legacy examples; they are not read by the resolver, and conflicting examples are not silently selected. The Matcher is explicitly `null` in the shipped pipeline config until reference schema, search columns, and destination policy are approved.

- `workers/email_classifier.py` — imports worksheets with a nonblank record schema into `Bitacora - <worksheet>.xlsx`, deduplicates solely on `SEARCH_KEY`, and sorts `Received Time` newest first. Blank worksheets and underscore-prefixed metadata sheets are skipped and logged. A per-sheet output-name mapping is supported in canonical `config/classifier.toml`.
- `workers/cleaner.py` — processes each bitacora using its own `{bitacora}_cleaner.toml`. Missing configurations create an empty template and skip that workbook; malformed configurations are preserved and isolated. Rules support retain/exclude/hide, and scoped literal replacements.
- `workers/matcher.py` — has a reusable Excel reference adapter and relationship decision engine (`classifier_family/matcher_core.py`). It reports one/ambiguous/zero matches, but workbook extraction and writes are deliberately gated until search fields and destination policy are configured. No relationship expansion is activated by default.
- `workers/formatter.py` — validates/reorders by `Received Time` newest-first with invalid dates last, then sets safe widths, wrapping, filter and freeze pane.

Shared code lives in `classifier_family/`. Excel writes use a same-folder temporary output, reopen validation, replacement, and a temporary backup for in-place edits. Cleaner high-impact changes also receive permanent backups. This does not promise Excel-level transactional guarantees. `openpyxl` may not preserve every advanced Excel feature (for example, some embedded objects, external connections, or VBA). Use `.xlsx` only.

## Production inspection notes

The inspected Email System contains two zero-byte worker files (`Classifier/workers/Email_Classifier.py` and `Email_formatter.py`), two existing bitacoras, `Database/Sentencias.xlsx`, and the Universe workbook. No GROUND RULES folder or cleaner/matcher script was found in the inspected tree. Existing `cleaner.toml` and `format.toml` paths are directories. Existing project files were left unchanged.

Observed Universe worksheets: `Sheet1` (empty), `Notificaciones` (17 columns, first header blank, includes `SEARCH_KEY` and `Received Time`), `hbetancourt@rushparalegals.com` (16 columns), and `_OUTLOOK_STORE_MAP` (metadata). The empty sheet and metadata are not treated as email workbooks. The Hamilton bitacora has a matching worksheet but no cell values. Notificaciones already contains data. The reference workbook has `Data - Sentencia` with `CASO NUM = Normalizado` and `Caso ID` fields, but the actual destinations and identifier search fields are not established.

GitHub review found general Excel/email scripts but no compatible implementation to reuse. The reference candidates are general-purpose reporting and cleanup tools and do not satisfy the established schema, idempotency, and backup contracts. The package uses `openpyxl`.

## Database layout

`Database/README.md` documents setup. `Database/reference/` is the optional location for a user-supplied workbook; `Database/sqlite/` is reserved for a future adapter. The ZIP contains no reference data or SQLite database.

## Setup (Windows PowerShell)

Run from this folder:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

This implementation currently runs on Python 3.12+; the requested target is Python 3.13+. Tested in this environment with Python 3.12.14 and openpyxl 3.1.5.

## Configure paths

Edit `config/classifier.toml` for source path, output folder, and known worksheet-to-workbook names. Relative paths are interpreted from the process working directory; run from the project root. Set the source to an approved Downloader workbook and output to a chosen bitacora folder. Matcher reference paths are resolved from the project root. Do not run against production until mapping and write behavior have been reviewed.

Copy the cleaner templates and edit each independently. Empty lists make no changes. Configure only columns confirmed in the workbook. Each replacement must list its exact `columns` scope.

`matcher.toml` at the project root is the sole Matcher configuration. Its reference path, worksheet, and reference column labels are placeholders. Relative database paths resolve from the project root; absolute paths may be used for a separately configured production source. `search.columns` is a single global list; destinations belong in per-bitacora `mappings`. The CLI validates an existing workbook through a read-only Excel adapter, but matching writes and row expansion are still disabled pending identifier extraction and destination policy.

`format.toml` uses Received Time descending, invalid dates last, body widths capped, and wrapping enabled.

## Run workers independently

```powershell
python workers\email_classifier.py --dry-run
python workers\email_classifier.py
python workers\cleaner.py --dry-run
python workers\cleaner.py
python workers\matcher.py --dry-run
python workers\formatter.py --dry-run
python workers\formatter.py
```

Each worker supports `--help` and explicit path options. Classifier options: `--source`, `--output`, `--backups`, `--logs`. Cleaner and Formatter options: `--root`, `--configs` / `--config`, `--backups`, `--logs`. Matcher options: `--config`, `--logs`. Use dry-run before writes. The orchestrator runs Classifier → Matcher → Cleaner → Formatter. Downloader and Sender are not invoked by this GUI or orchestrator.

## Logs and exit codes

Logs are written under `logs/` and to the console. Exit code 0 means the worker completed; 1 means configured work could not be performed or the Matcher remains gated; 2 means a fatal worker error. Per-bitacora failures are logged while independent bitacoras continue.

## Backups and recovery

Cleaner creates a verified temporary backup before modifying an existing workbook; destructive column deletion or substantial text changes also create a unique permanent backup. After save, the temporary file is reopened and the workbook is reopened after replacement. The temporary backup is removed only after validation. If a write fails, the backup is copied back. If that recovery copy fails, the backup remains and the exception identifies it. Classifier and Formatter write to temporary files and validate before replacement but do not edit source workbooks.

Restore a backup by closing Excel and copying the selected backup over the affected bitacora. Never overwrite a permanent backup as part of cleanup without a separate retention decision.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Executed result: **26 tests passed** on Python 3.12.14 / openpyxl 3.1.5. Tests cover classifier import, deduplication, repeat runs, and source preservation; Cleaner isolation, configuration handling, permanent backups, and simulated failure restoration; read-only Excel Matcher access, matching decisions, and missing-reference safety; Formatter newest-first sorting and idempotency; null-stage no-op; synthetic CLI and GUI pipeline execution; GUI startup, event-loop responsiveness, and accurate failed-stage reporting; and database package layout. No production workbooks were changed.

## Decisions pending before production use

1. Confirm whether `Sheet1` or `_OUTLOOK_STORE_MAP` can ever carry emails; both are skipped by the current classifier.
2. Confirm exact `{email}_role.py` / `prefixall` naming requirement. The four explicit worker names were retained; no duplicate files were introduced.
3. Confirm destination file naming for newly discovered worksheet names and whether generated workbook schemas should retain leading blank columns.
4. Configure and review Matcher search fields, per-bitacora destination columns, duplicate-reference behavior, relationship expansion policy, and safe overwrite policy. No workbook writes or expansions are enabled until this is done. This makes the Matcher **not ready for production**.
5. Confirm workbook features that must be preserved and test on copies in the Windows/Outlook Classic environment.

## Changelog

- 1.0.2 (2026-10-19): Final audit fixes: deterministic invalid-date ordering, formatter idempotency with blank rows, and permanent backups for configured text changes.
- 1.0.1 (2026-10-19): Post-generation audit fixes: canonical cleaner config lookup, safe template generation, Matcher path validation/read-only checks, Database structure, expanded tests, and ZIP extraction verification.
- 1.0.0 (2026-10-19): Initial isolated implementation; synthetic suite; Matcher writes gated pending verified mappings.


