# GASPAR2 — PY_INITIALIZE

A standalone Windows desktop application that maintains a persistent inventory of `.py` files beneath `C:\` and launches only the script explicitly selected and confirmed by the user. It uses Python's standard library only.

## Files created beside the application

- `GASPAR2_PY_INITIALIZE.py` — application source.
- `gaspar2_script_registry.sqlite3` — persistent inventory and scan/launch history, created on first start.
- `gaspar2_py_initialize.log` — operational log.

The database and log are located beside the source file, so the application can be moved as a folder. Keep the database with the application if you want to retain its inventory.

## Windows PowerShell startup

1. Create or choose the GASPAR2 worker folder.
2. Place `GASPAR2_PY_INITIALIZE.py` in that folder.
3. Open PowerShell and change to the folder, for example:

   ```powershell
   Set-Location "C:\path\to\GASPAR2\PY_INITIALIZE"
   py -3.13 .\GASPAR2_PY_INITIALIZE.py
   ```

   Alternatively, use the exact interpreter path you intend the worker to use:

   ```powershell
   & "C:\Path\To\Python313\python.exe" .\GASPAR2_PY_INITIALIZE.py
   ```

4. On startup the app loads the saved inventory. It does **not** scan the disk or launch scripts automatically.
5. Press **SCAN** and confirm to scan `C:\`. A full scan can take a long time. The GUI shows the current directory and progress counts.
6. Use the search field or click column headings to filter/sort. Select a row to use **OPEN LOCATION**, **COPY PATH**, or **LAUNCH SELECTED**.
7. **LAUNCH SELECTED** asks for confirmation and starts the selected file using the interpreter running this launcher, with the script's folder as its working directory and no custom arguments.

## Controls

- **SCAN** — explicitly starts a recursive scan of `C:\`; simultaneous scans are prevented.
- **LOAD MEMORY** — reloads the SQLite inventory without traversing the filesystem.
- **OPEN LOCATION** — opens File Explorer with the selected file highlighted; does not execute it.
- **COPY PATH** — copies the selected full path.
- **LAUNCH SELECTED** — confirms and starts only the selected `.py` file as an independent process, normally in a new Windows console.
- **Search** — filters by script name, full path, or discovery status.
- Click a column heading to sort; click it again to reverse sort order.

## SQLite schema

All timestamps are local, timezone-aware ISO 8601 strings.

### `scripts`

| Column | Meaning |
|---|---|
| `script_path` | Primary key; full path, case-insensitive uniqueness |
| `script_name` | File name |
| `file_size` | Size in bytes from discovery |
| `last_modified` | File modification time at discovery |
| `first_seen` | Timestamp first added to inventory |
| `last_seen_scan_id` | Most recent scan ID that found the file |
| `discovery_status` | `FOUND` or `NOT_SEEN` |

### `scans`

Stores `scan_id`, start/finish timestamps, root, number found, error count, outcome (`RUNNING`, `COMPLETED`, `PARTIAL`, `FAILED`, or `INTERRUPTED`), and explanatory detail.

### `scan_errors`

Stores individual access/traversal/file errors by scan ID, time, path, exception type, and message. The log summarizes operational events; the database retains scan error records.

### `launch_events`

Stores each actual launch attempt, timestamp, selected script path, result, process ID when available, and details. A user cancellation is logged to the text log, not treated as a process-creation attempt.

## Scan reconciliation and integrity behavior

- Every discovered script is upserted as `FOUND`, with the latest size, modification time, and scan ID.
- Previously known records are changed to `NOT_SEEN` **only if the traversal finishes without access or file errors**. If errors occur, the scan is `PARTIAL` and existing `NOT_SEEN` statuses are not recalculated, because an incomplete view cannot prove a file disappeared.
- Old records are not deleted.
- The app skips `$Recycle.Bin` and `System Volume Information` and does not recursively follow symlinks/junctions/reparse points.
- If an existing database fails integrity or schema checks, the app reports an error and does not silently recreate or overwrite it.

## Test plan

1. **First startup / no database:** Start in a new folder. Confirm the GUI opens, creates the database/log, shows no scan history, and performs no scan or launch.
2. **Load existing memory:** Close and reopen after a scan. Confirm prior rows load and no directory traversal starts. Press **LOAD MEMORY** and confirm it reports no scan was performed.
3. **Scan `C:\`:** Press **SCAN**, confirm, and watch the current-directory and count status. Confirm the UI remains responsive.
4. **Discover new scripts:** Create a small `.py` file in an accessible folder beneath `C:\`, run a scan, and confirm it appears as `FOUND`.
5. **Mark a script `NOT_SEEN`:** After a clean scan, temporarily move a test `.py` file outside the scan root or rename its extension, then run another clean scan. Confirm its historical row remains and becomes `NOT_SEEN`.
6. **Inaccessible folders:** Where practical, test against a folder the current user cannot read. Confirm errors are recorded and the scan is reported as `PARTIAL`; prior records are not reconciled to `NOT_SEEN`.
7. **Independent launch:** Select a harmless test script that prints a message and waits briefly. Confirm the prompt appears, the process receives no custom arguments, uses the script folder as working directory, and reports a PID where available.
8. **No automatic execution:** Place a test script that would create a marker file in the scan root. Start the app and press **LOAD MEMORY**; confirm the marker is not created. Only confirm **LAUNCH SELECTED** to execute it.
9. **Database protection:** With the app closed, make a backup of the database and test a copy of it after corruption or removing a required table. Confirm the app reports an error rather than silently replacing the existing database.
10. **Folder portability:** Close the app and move the worker folder including its database/log to another writable folder. Start it there and confirm it uses the moved folder for database/log paths.

## Limitations and assumptions

- A full scan of `C:\` may take considerable time and may encounter Windows-protected paths. Administrator privileges are not requested. Errors make the scan partial rather than falsely complete.
- The app's interpreter is `sys.executable`, meaning the Python interpreter used to start this launcher. Launching a script with a different Python environment is not supported by this version.
- `CREATE_NEW_CONSOLE` is used on Windows. A successful `Popen` only confirms process creation, not successful script completion. The launcher does not monitor, restart, or terminate child processes.
- The scan does not inspect script contents, import scripts, infer their safety, or classify them as active/obsolete/user-authored.
- The database and log must be writable in the worker folder. Back up the SQLite file before manually modifying it.
- Reparse-point detection uses Windows file attributes where available. Filesystems, permissions, and network/removable locations can still report errors; such errors are surfaced as a partial scan.
- If the application is forcibly terminated (for example, through Task Manager), a scan may remain recorded as `RUNNING`. It is not treated as a successful scan, and old inventory rows are not marked `NOT_SEEN` by that interrupted traversal. Closing normally requests an interruption and records `INTERRUPTED` when the worker has time to finalize.
