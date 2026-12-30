# TECHNICAL CONTRACT — OUTLOOK ATTACHMENT DOWNLOADER v1.0.0 (Phase 2)

Single source of truth for module interfaces. Shared types/exceptions: `OAD_TYPES.py`.
Threading rule: **one `OutlookSession` per thread; COM objects never cross threads.**

## Changes from the Phase 1 summary
- Output layout clarified by the user: `ATTACHMENTS/DOMAIN/EMAIL/attachmentfile.extension` (no literal `ACTUAL ATTACHMENTS` folder).
- `is_own_sender(sender_smtp)` takes one argument; the own-address set is held inside `SenderIdentifier` (`set_own_addresses()`).
- Folder progress lives in `folders.status` (no separate `scan_progress` table).
- `scan_store(store_id, stop, rescan=False)`; `get_status()` returns a `ScanStatus` snapshot.
- Added attachment statuses `SKIPPED_INLINE_IMAGE` and `SKIPPED_UNSUPPORTED_TYPE` (reference/OLE attachments).
- Added `OAD_TYPES.py` (shared dataclasses, statuses, exceptions).

## OAD_OUTLOOK.OutlookSession
| Method | Returns | Errors |
|---|---|---|
| `connect()` | None | `OutlookConnectionError` |
| `disconnect()` | None | — |
| `is_connected()` | bool | — |
| `get_stores()` | `list[StoreInfo]` | `OutlookConnectionError` |
| `get_store(store_id)` | COM Store | `StoreUnavailableError`, `OutlookConnectionError` |
| `get_root_folder(store_id)` | COM Folder | same |
| `get_own_smtp_addresses(refresh=False)` | `frozenset[str]` (normalized) | `OutlookConnectionError` |

`ComApartment` — context manager calling `CoInitialize/CoUninitialize` (no-op without pywin32).

## OAD_STORE_MANAGER.StoreManager
`list_stores()`, `select_store(store_id) -> StoreContext(store, db)` (raises `StoreUnavailableError`), `get_context(store_id)`, `current`.

## OAD_SENDER_IDENTIFICATION.SenderIdentifier
`get_sender_smtp(message) -> str | None` (None = unknown, never treated as external) ·
`is_own_sender(sender_smtp) -> bool` · `set_own_addresses(iterable)`.
Module functions: `normalize_smtp(value) -> str | None`, `extract_domain(smtp) -> str`.

## OAD_ATTACHMENT_DOWNLOADER.AttachmentDownloader
`build_dest_dir(domain, smtp) -> Path` (`<root>/<domain>/<smtp>`; files saved directly inside as `attachmentfile.extension`; containment-checked) ·
`attachment_name(att, index) -> str` · `is_inline_image(att, get_html) -> bool` ·
`download_attachment(att, dest_dir, index) -> DownloadResult` (never raises per-attachment errors; raises `OutlookConnectionError` only if Outlook is gone).
Writes `*.part` → SHA-256 → `os.replace`. Never overwrites; byte-identical existing file is reused.

## OAD_DATABASE.StoreDatabase (one file per Store)
`register_folder`, `mark_folder_scanned`, `is_folder_completed`, `is_entry_done`, `get_message_by_key`,
`register_message(...) -> id`, `mark_message_status`, `finalize_message -> status`,
`register_attachment(...) -> id`, `get_attachment_status`, `mark_attachment`,
`reset_stale_processing() -> int`, `log_error`, `get_status() -> StoreStatus`, `close`.
`DatabaseRegistry(data_dir).get_database(store_id, name)`; file = `store_<sha1(StoreID)[:16]>.db`; a DB refuses a foreign StoreID.

## OAD_FOLDER_SCANNER.FolderScanner
`scan_store(store_id, stop: Event, rescan=False) -> ScanSummary` ·
`scan_folder(folder, path, db, stop, folder_id=None, since=None) -> bool` (False = interrupted; used by the monitor) ·
`process_message(message, folder_id, db) -> str` · `iter_folders(root)` · `get_status() -> ScanStatus`.
Raises `OwnAddressesUnavailableError` (no own addresses discovered) and `OutlookConnectionError`.

## Status values
Message: `PENDING, PROCESSING, COMPLETED, FAILED, SKIPPED_OWN_SENDER, SKIPPED_SENDER_UNKNOWN`.
Attachment: `PENDING, PROCESSING, COMPLETED, FAILED, SKIPPED_INLINE_IMAGE, SKIPPED_UNSUPPORTED_TYPE`.
A message is `COMPLETED` only when every attachment is `COMPLETED` or skipped.

## Phase 3 contracts (not yet implemented)
`OAD_MONITOR.start()/stop()` · `OAD_SUPERVISOR.start()/stop()/get_status()`.
