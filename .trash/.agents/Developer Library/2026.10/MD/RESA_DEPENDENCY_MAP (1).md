# RESA — Dependency and Contract Map

## Runtime flow

```text
RESA_GUI
  └─ RESASupervisorAdapter
       └─ RESASupervisor
            ├─ RESAPipelineCore (one shared SQLite authority)
            ├─ RESAHTMLWorker ───────────────┐
            ├─ RESARosettaWorker ────────────┤
            ├─ RESADocumentWorker ───────────┤
            └─ RESAEmailListener             │
                 └─ RESAOutlookProvider      │
                      └─ Outlook Classic COM │
                                             ▼
                                  RESAPipelineCore queues

HTML:      Outlook message -> MHTML -> HTML job DONE -> ROSETTA job
ROSETTA:   MHTML -> extraction -> Excel -> DOCUMENT jobs -> ROSETTA DONE
DOCUMENT:  URL -> Chrome download -> verified file -> DOCUMENT DONE
```

## Shared contracts

| Contract | Provider | Consumer | Required shape |
|---|---|---|---|
| Email identity | Outlook Provider | Listener/Core | `EmailRecord(email_key, subject, sender, received_at, entry_id, store_id, internet_message_id, metadata)` |
| Provider batch | Listener | Core | `register_provider_batch(emails, provider_name, cursor) -> int` |
| Cursor | Core | Listener/Provider | Opaque string or `None`; batch registration and cursor update share one SQLite transaction |
| Job claim | Core | Each worker | `claim_next(stage, worker_id, lease_seconds) -> Job | None` |
| HTML completion | HTML Worker | Core | `complete_html(job, html_path)`; file must exist and be non-empty |
| Rosetta completion | Rosetta Worker | Core | `complete_rosetta(job, excel_result, documents)`; document metadata JSON-serializable |
| Document completion | Document Worker | Core | `complete_document(job, output_path)`; file must exist and be non-empty |
| Lifecycle | Supervisor | Each component | `start()`, `stop(timeout=...)`, `get_status()`; `wait()` also exposed by workers |

## Component constructors

| Component | Constructor inputs used by Supervisor |
|---|---|
| Listener | shared `core`, `logger`, `poll_interval`, `config_path`, `batch_limit` |
| HTML Worker | shared `core`, `logger`, `poll_interval`, `worker_id`, `output_dir`, `lease_seconds` |
| Rosetta Worker | shared `core`, `logger`, `poll_interval`, `worker_id`, `lease_seconds`; workbook uses module default |
| Document Worker | shared `core`, `logger`, `poll_interval`, `worker_id`, `lease_seconds`; download/temp paths use module defaults |

## State authority

SQLite is authoritative for email/job processing state. The Supervisor owns component lifecycle state. GUI labels are a presentation of Supervisor/SQLite state and must not be treated as an independent source of truth.

## Paths

- `RESA_CONFIG.json` selects Outlook Store and folder and configures polling, batch limit, database path, and HTML output directory.
- Supervisor now passes configured database and HTML paths to the relevant components.
- Rosetta workbook and document download/temp paths currently use module defaults in the project directory; these are not yet exposed as GUI settings.
- The included database and workbook are retained. Tests use temporary copies/databases.
