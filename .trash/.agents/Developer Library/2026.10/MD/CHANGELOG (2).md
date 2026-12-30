# RESA — Changelog

## 2026-11-09 — Integration audit build

### RESA_EMAIL_LISTENER.py — 1.2.1
- Aligned Provider construction with the Provider's actual constructor contract.
- Passed the configured batch limit through the Listener configuration fallback.

### RESA_OUTLOOK_PROVIDER.py — 1.2.1
- Added `previous_cursor` to `get_next_cursor()` to match Listener calls.
- Preserved the previous cursor for empty batches.
- Completed the full ReceivedTime boundary group before cursor advancement.
- Sorted returned records deterministically by ReceivedTime and EntryID.
- Replaced suffix-based recursive folder matching with exact selected-Store path matching.

### RESA_SUPERVISOR.py — 1.2.1
- Honored configured SQLite database and HTML output paths.
- Passed the selected configuration path and batch limit to Listener.

### RESA_GUI.py — 1.2.1
- Retained the active Supervisor adapter so STOP can target the Supervisor created by START.
- Clears the retained adapter after successful stop or failed startup.

### Package
- Added `requirements.txt` with Windows/Python-compatible dependency declarations.
- Added offline integration/contract tests and technical reports.
- Preserved the included database, workbook, and backup artifacts.

## Existing module versions retained

- `RESA_CONFIG.py` — 1.0.1
- `RESA_PIPELINE_CORE.py` — 1.1.0
- `RESA_HTML_WORKER.py` — 1.1.0
- `RESA_ROSETTA_WORKER.py` — 1.2.0
- `RESA_DOCUMENT_WORKER.py` — 1.0.0
