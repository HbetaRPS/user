# RESA — Technical Audit Report

**Audit package:** `resa-notificaciones-digitales.zip`  
**Audit date:** 2026-11-09  
**Scope:** all nine runtime modules, configuration, SQLite database, workbook, and package contents.

## Executive result

The ZIP contains all nine expected runtime modules, `RESA_CONFIG.json`, `resa_pipeline.db`, `RESA_ROSETTA.xlsx`, logs, and historical backup artifacts. Static compilation passed for all nine Python modules. Eight modules imported in this Linux audit environment; `RESA_GUI.py` could not import because `customtkinter` is not installed in the audit environment (the dependency is declared in `requirements.txt`).

Several integration defects were found and corrected. The package is **not certified for unattended 24/7 production yet**: Outlook Classic COM, Excel file locking behavior on the target Windows machine, Chrome/Selenium downloads, GUI lifecycle behavior, and large-mailbox performance still require Windows validation. This report deliberately separates completed offline checks from those pending tests.

## Confirmed defects and corrections

### Critical — Outlook Provider / Listener constructor mismatch

- **Files:** `RESA_EMAIL_LISTENER.py`, `RESA_OUTLOOK_PROVIDER.py`
- **Root cause:** Listener constructed the Provider with `lookback_hours` and `overlap_minutes`, but Provider's constructor did not accept those keywords.
- **Correction:** Removed the unsupported constructor arguments; Listener remains the owner of those configuration values. Provider receives only the parameters in its public constructor.

### Critical — Provider cursor method mismatch

- **Files:** `RESA_EMAIL_LISTENER.py`, `RESA_OUTLOOK_PROVIDER.py`
- **Root cause:** Listener called `get_next_cursor(emails, previous_cursor=...)`, while Provider accepted only `emails`.
- **Correction:** Added the optional `previous_cursor` argument and explicit empty-batch preservation. This aligns the public contract and avoids accidental cursor loss on an empty result.

### High — Equal-ReceivedTime cursor boundary could skip messages

- **File:** `RESA_OUTLOOK_PROVIDER.py`
- **Root cause:** Outlook `Items.Sort` sorts by `ReceivedTime`, but does not guarantee `EntryID` ordering for messages with identical timestamps. The cursor uses `(ReceivedTime, EntryID)`. Stopping at an arbitrary batch boundary inside a timestamp group could advance the EntryID cursor past messages not yet returned.
- **Correction:** Once the configured batch threshold is reached, Provider finishes reading the entire boundary `ReceivedTime` group, then sorts the returned records by `(ReceivedTime, EntryID)` before cursor calculation. This may temporarily return more than the nominal batch size when a timestamp group is unusually large; that is intentional to protect cursor correctness.

### High — GUI STOP lost the active Supervisor adapter

- **File:** `RESA_GUI.py`
- **Root cause:** Startup created an adapter inside a background closure but did not retain it on the GUI instance. STOP therefore could not reliably access the Supervisor created by START.
- **Correction:** Retain the adapter in `_active_supervisor` before startup and clear it after successful stop.

### High — configured database and HTML paths were ignored by Supervisor

- **File:** `RESA_SUPERVISOR.py`
- **Root cause:** Supervisor initialized Core with a module-level `DATABASE_PATH` and HTML Worker with its module default, ignoring `pipeline.database_path` and `pipeline.html_output_dir` saved by GUI.
- **Correction:** Supervisor now resolves and uses those configured paths, creates the database parent directory, and passes the configured HTML directory to HTML Worker. It also passes the same configuration path and batch limit to Listener.

### Medium — Listener ignored configured batch limit when instantiated directly

- **File:** `RESA_EMAIL_LISTENER.py`
- **Root cause:** The default branch used a hard-coded batch limit instead of `pipeline.batch_limit`.
- **Correction:** Listener now reads the configured batch limit when no explicit constructor argument is supplied.

### Medium — Outlook fallback folder search used suffix matching

- **File:** `RESA_OUTLOOK_PROVIDER.py`
- **Root cause:** Recursive fallback used `FolderPath.endswith(target)`, which could match a different nested folder with the same suffix.
- **Correction:** Fallback now compares an exact normalized path rooted at the already selected Store. It does not search other Stores.

## Core / SQLite observations

- `EmailRecord.metadata` is encoded as JSON before SQLite insertion.
- Job payloads are encoded as JSON before enqueueing.
- `register_provider_batch()` inserts emails/jobs and advances provider cursor inside one Core transaction.
- Duplicate email/job identities use `INSERT OR IGNORE` and deterministic keys.
- HTML and document completion validate that the referenced output file exists and is non-empty before marking a job complete.
- Existing database copy passed `PRAGMA integrity_check` before and after Core initialization/migration in the audit environment.
- A controlled failure in a provider batch rolled back both the email insertion and cursor update.

## Remaining risks / work not certified

1. **15,000+ Outlook messages:** Provider currently sorts the Outlook `Items` collection and iterates from its oldest item for each batch, filtering by the persistent cursor. It bounds returned records but does not yet use a proven `Restrict`/keyset paging implementation. Correctness is prioritized; runtime and COM-call volume must be measured on the actual mailbox. Do not claim high-volume performance validated.
2. **Supervisor health semantics:** Supervisor verifies component thread liveness and worker `running` status. It does not yet consume every worker's last-success/last-error/heartbeat metrics as a freshness-based health policy. A Listener thread that remains alive while repeated Outlook polls fail may still be represented as running. Production DEGRADED policy needs further work.
3. **GUI execution:** `customtkinter` was unavailable in this audit environment, so GUI import and actual START/STOP click behavior were not executed here. The adapter-retention correction is statically checked, not GUI-runtime certified.
4. **Configuration path review:** The included `RESA_CONFIG.json` contains absolute Windows paths. The configured database path must be checked on the target PC before START; if it does not point to the intended existing database, correct it in GUI and save. The supervisor now honors that configured value rather than silently choosing its own local database.
5. **Outlook COM:** StoreID resolution, selected Store ownership, `FolderPath` equality, message retrieval by EntryID, MHTML export, and COM apartment behavior require tests on the target Outlook Classic profile.
6. **Excel / Rosetta:** Offline workbook readability was verified. Excel COM is not used by the current openpyxl writer; actual workbook locking, atomic replacement, formula/format retention, and production-file contention need Windows validation.
7. **Chrome / documents:** Chrome/Selenium downloads, viewer handling, authentication pages, partial downloads, and shutdown during active downloads require Windows integration tests.
8. **Shutdown/restart:** Core and worker contracts were inspected, but a complete live Supervisor start/stop/restart test with all Windows integrations was not possible here.

## Data preservation

- The original ZIP was not modified.
- The included `resa_pipeline.db` and `RESA_ROSETTA.xlsx` were not used as test targets. Database migration checks ran against a temporary copy; pipeline-cycle tests used temporary databases and temporary files.
- Historical backup files remain in the delivered project.

## Version changes

- `RESA_EMAIL_LISTENER.py`: 1.2.0 → 1.2.1
- `RESA_OUTLOOK_PROVIDER.py`: 1.2.0 → 1.2.1
- `RESA_SUPERVISOR.py`: 1.2.0 → 1.2.1
- `RESA_GUI.py`: 1.2.0 → 1.2.1

See `CHANGELOG.md` and `RESA_TEST_REPORT.md` for the validation record.
