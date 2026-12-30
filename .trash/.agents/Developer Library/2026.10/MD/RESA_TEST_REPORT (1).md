# RESA — Test Report

**Date:** 2026-11-09  
**Environment:** Linux audit container; Python runtime available; no Outlook Classic COM, Windows GUI session, or Chrome desktop session.

## Executed checks

| Test | Result | Notes |
|---|---|---|
| Python syntax compilation for all nine modules and offline test module | PASS | `python -m py_compile *.py tests/*.py` |
| Imports: CONFIG, CORE, PROVIDER, LISTENER, HTML, ROSETTA, DOCUMENT, SUPERVISOR | PASS | All eight imported |
| GUI import | BLOCKED | `ModuleNotFoundError: customtkinter`; dependency declared |
| Provider constructor mismatch reproduction | PASS (reproduced before fix) | Unsupported lookback/overlap keywords raised `TypeError`; corrected |
| Listener / Provider cursor contract | PASS | Empty batch preserves prior cursor; Listener poll uses previous_cursor keyword |
| Supervisor construction | PASS | All four components instantiated with a temporary config and configured database/HTML paths |
| Listener poll with fake Provider | PASS | First poll registered one email; repeat was deduplicated; cursor persisted |
| SQLite batch atomicity | PASS | Invalid record rolled back earlier insert and cursor update |
| JSON metadata serialization | PASS | Nested dictionaries and lists survived insertion and downstream job payloads |
| Duplicate registration | PASS | Second registration returned zero new records |
| HTML → ROSETTA → DOCUMENT Core cycle | PASS | Mock MHTML/document files; final email status `COMPLETED` |
| Expired lease recovery | PASS | Expired lease was recovered and job reclaimed |
| Retry scheduling/reclaim | PASS | Retry became claimable after configured delay |
| Existing DB integrity | PASS | Temporary copy passed `PRAGMA integrity_check` before and after Core initialization |
| Workbook readability | PASS | `RESA_ROSETTA.xlsx` opened with openpyxl; sheets `Sheet1`, `Emails` |
| Outlook COM real connection | NOT RUN | Requires Windows + Outlook Classic profile |
| GUI START/STOP click test | NOT RUN | Requires CustomTkinter desktop session |
| Chrome download integration | NOT RUN | Requires Windows Chrome/Selenium session and real document URLs |
| 15,000-email performance benchmark | NOT RUN | Requires target mailbox; current scan strategy requires measurement |

## Test suite in package

Run from the project directory:

```powershell
py -3 -m unittest discover -s tests -v
```

The suite contains seven tests and uses temporary SQLite databases, temporary output files, fake Outlook folder objects, and a fake Provider. It does not access Outlook, modify the included production database, or modify the included workbook.

## Interpretation

PASS means the stated test actually ran and passed in this environment. NOT RUN / BLOCKED is not a pass. In particular, this report does not certify the acceptance criteria that require Outlook, the Windows GUI, Chrome, or a real 15,000-message mailbox.
