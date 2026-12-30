# RESA — Automated Email Processing Pipeline

**Project:** RESA  
**Runtime:** Windows 10/11, Python 3.10+  
**Outlook integration:** Outlook Classic via pywin32 / COM

## 1. Components

- `RESA_GUI.py` — CustomTkinter configuration and pipeline controls.
- `RESA_SUPERVISOR.py` — component lifecycle, monitoring, restart, and shutdown.
- `RESA_CONFIG.py` / `RESA_CONFIG.json` — central configuration.
- `RESA_EMAIL_LISTENER.py` — incremental Outlook discovery and atomic registration.
- `RESA_OUTLOOK_PROVIDER.py` — Store/Folder resolution and `EmailRecord` creation.
- `RESA_PIPELINE_CORE.py` — SQLite persistence, queues, leases, retries, and state.
- `RESA_HTML_WORKER.py` — exports original Outlook messages to MHTML.
- `RESA_ROSETTA_WORKER.py` — extracts Subject, Received Time, and hyperlinks; writes Excel and enqueues documents.
- `RESA_DOCUMENT_WORKER.py` — sequential Chrome-based document downloads.

Flow:

```text
GUI -> Supervisor -> Listener -> Outlook Provider -> SQLite
                                            SQLite -> HTML -> ROSETTA -> DOCUMENT
```

## 2. Installation

Open PowerShell in this directory. Use the Python launcher (not the Windows Store `python` stub):

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3 -m pip install --upgrade pip
py -3 -m pip install -r requirements.txt
```

If PowerShell blocks activation, use the environment interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Requirements include CustomTkinter, openpyxl, Selenium, and pywin32 on Windows. Outlook Classic must be installed and configured in the Windows user profile. Chrome must be installed for document downloads.

## 3. Configuration

Edit `RESA_CONFIG.json` or use the GUI. Configure:

- `outlook.store_id`: exact Outlook StoreID returned by the Store catalog.
- `outlook.store_name`: display name for operator clarity.
- `outlook.folder_path`: full Outlook `FolderPath` from the selected Store, e.g. `\\\\Mailbox Name\\Inbox`.
- `pipeline.poll_interval`: Listener polling interval in seconds.
- `pipeline.batch_limit`: maximum normal batch size; an equal-ReceivedTime boundary group can extend a batch to protect cursor correctness.
- `pipeline.database_path`: SQLite database path.
- `pipeline.html_output_dir`: MHTML root directory.
- `pipeline.auto_start`: retained configuration flag; GUI manual START remains the safe default.

Do not substitute a Store display name for `store_id`. The Provider resolves the exact StoreID and then resolves the folder inside that Store.

The included `RESA_CONFIG.json` contains machine-specific sample values. Verify them before starting on another Windows profile. Keep a backup of `resa_pipeline.db` and `RESA_ROSETTA.xlsx` before production upgrades.

## 4. Start / stop

GUI:

```powershell
py -3 RESA_GUI.py
```

Select Store and folder, test Outlook, save configuration, then press START PIPELINE. Use STOP PIPELINE for coordinated shutdown.

Headless/manual diagnostic entry points are available in the component scripts, but normal production operation should be controlled through the Supervisor/GUI so all components share one Core instance.

## 5. Verify

```powershell
py -3 -m py_compile RESA_CONFIG.py RESA_PIPELINE_CORE.py RESA_OUTLOOK_PROVIDER.py RESA_EMAIL_LISTENER.py RESA_HTML_WORKER.py RESA_ROSETTA_WORKER.py RESA_DOCUMENT_WORKER.py RESA_SUPERVISOR.py RESA_GUI.py
py -3 -m unittest discover -s tests -v
```

Inspect `logs/` for component logs. SQLite is the authoritative queue/state store. Do not delete or recreate `resa_pipeline.db` to resolve a processing issue.

## 6. Data layout

- MHTML: `HTML/YYYY/MM/DD/` using the email's original ReceivedTime.
- Excel: `RESA_ROSETTA.xlsx` (visible fields: Subject, Received Time, Hyperlink; internal identity columns support idempotency).
- Documents: `Documents/` and temporary download staging under `TEMP/`.
- Database: configured by `pipeline.database_path`.

## 7. Recovery and safety

- Back up SQLite and Excel before upgrades.
- If a file was overwritten or deleted, check **Windows Properties → Previous Versions** early, if File History/restore points are enabled.
- Do not manually edit job status rows while the pipeline is running.
- Failed jobs can be retried through the Core API after reviewing the cause; do not reset the entire database.
- Expired leases are recovered by the Core when the stage is polled again.
- Excel and document workers are designed for sequential processing.

## 8. Known validation limits

The audit package includes offline contract tests, not a Windows production certification. Before 24/7 deployment, validate Outlook Store/Folder resolution, historical scanning order and runtime on the real mailbox, MHTML export, GUI START/STOP, Excel locking/replacement, Chrome downloads, and restart after Windows reboot. See `RESA_AUDIT_REPORT.md` and `RESA_TEST_REPORT.md`.
