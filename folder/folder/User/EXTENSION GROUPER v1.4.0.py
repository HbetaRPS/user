# ============================================================
# EXTENSION GROUPER
# Recursive file organizer by extension
# ============================================================
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# VERSION: 1.4.0
# PYTHON: 3.10+
# ============================================================

from __future__ import annotations

import csv
import os
import sys
import time
import queue
import shutil
import sqlite3
import threading
import tempfile
import traceback
import uuid

from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import (
    ThreadPoolExecutor,
    wait,
    FIRST_COMPLETED,
)

import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk

try:
    import xxhash
except ImportError:
    xxhash = None

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None


# ============================================================
# CONFIGURATION
# ============================================================

APP_NAME = "EXTENSION GROUPER"
APP_VERSION = "1.4.0"

DEFAULT_EXCLUDED_DIRS = {
    "$RECYCLE.BIN",
    "SYSTEM VOLUME INFORMATION",
    ".GIT",
    ".GITHUB",
    "NODE_MODULES",
    "VENV",
    "__PYCACHE__",
    "__PYTHONCACHE__",
}

NO_EXTENSION_FOLDER = "_NO_EXTENSION"
REPORT_FOLDER = "_REPORTS"

BATCH_SIZE = 500
UI_POLL_INTERVAL = 100

HASH_CHUNK_SIZE = 1024 * 1024
PARTIAL_SAMPLE_SIZE = 64 * 1024
MAX_PENDING_FACTOR = 2

AUDIT_COLUMNS = [
    "SOURCE",
    "DESTINATION",
    "EXTENSION",
    "SIZE_BYTES",
    "STATUS",
    "MESSAGE",
]

DUPLICATE_COLUMNS = [
    "DUPLICATE_GROUP",
    "FILENAME",
    "FILE_ID",
    "EXTENSION",
    "SIZE_BYTES",
    "XXH3",
    "SOURCE",
    "DESTINATION",
    "STATUS",
]

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


# ============================================================
# DATA MODELS
# ============================================================

@dataclass(slots=True)
class FileRecord:
    source: str
    extension: str
    size: int


@dataclass(slots=True)
class FileResult:
    source: str
    destination: str
    extension: str
    size: int
    status: str
    message: str = ""


@dataclass(slots=True)
class HashResult:
    file_id: int
    path: str
    partial_hash: str = ""
    full_hash: str = ""
    error: str = ""


# ============================================================
# HELPERS
# ============================================================

def format_bytes(value: int) -> str:
    value = max(0, int(value))
    units = ("B", "KB", "MB", "GB", "TB")

    for unit in units:
        if value < 1024 or unit == "TB":
            return f"{value:,.2f} {unit}"
        value /= 1024

    return f"{value:,.2f} TB"


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "--:--:--"

    seconds = max(0, int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def safe_extension(path: Path) -> str:
    suffix = path.suffix.lower().strip()

    if not suffix:
        return NO_EXTENSION_FOLDER

    return suffix.lstrip(".").upper()


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def wait_if_paused(
    pause_event: threading.Event,
    cancel_event: threading.Event,
) -> None:
    while pause_event.is_set() and not cancel_event.is_set():
        time.sleep(0.15)


def unique_candidate(folder: Path, filename: str, index: int) -> Path:
    if index == 0:
        return folder / filename

    original = Path(filename)
    return folder / f"{original.stem} ({index}){original.suffix}"


def bounded_results(executor, function, iterable, workers, cancel_event):
    """
    Submit no more than workers * MAX_PENDING_FACTOR tasks.
    Results are yielded as soon as futures complete.
    """
    iterator = iter(iterable)
    pending = set()
    exhausted = False
    limit = max(1, workers * MAX_PENDING_FACTOR)

    while pending or not exhausted:
        while (
            not exhausted
            and not cancel_event.is_set()
            and len(pending) < limit
        ):
            try:
                item = next(iterator)
            except StopIteration:
                exhausted = True
                break

            pending.add(executor.submit(function, item))

        if not pending:
            break

        completed, pending = wait(
            pending,
            return_when=FIRST_COMPLETED,
            timeout=0.25,
        )

        for future in completed:
            yield future.result()

        if cancel_event.is_set():
            for future in pending:
                future.cancel()


# ============================================================
# FILE SCANNER
# ============================================================

class FileScanner:

    def __init__(
        self,
        source_root: Path,
        destination_root: Path,
        excluded_dirs: set[str],
        include_extensions: set[str],
        exclude_extensions: set[str],
        skip_system: bool,
        database_path: Path,
        events: queue.Queue,
        cancel_event: threading.Event,
        pause_event: threading.Event,
    ):
        self.source_root = source_root
        self.destination_root = destination_root
        self.excluded_dirs = excluded_dirs
        self.include_extensions = include_extensions
        self.exclude_extensions = exclude_extensions
        self.skip_system = skip_system
        self.database_path = database_path
        self.events = events
        self.cancel_event = cancel_event
        self.pause_event = pause_event

        self.files_found = 0
        self.total_size = 0
        self.errors = 0

    def _is_excluded_directory(self, directory: Path) -> bool:
        if self.skip_system and directory.name.upper() in self.excluded_dirs:
            return True

        try:
            resolved = directory.resolve()
            destination = self.destination_root.resolve()

            if resolved == destination or is_relative_to(
                resolved, destination
            ):
                return True
        except OSError:
            pass

        return False

    def _extension_allowed(self, extension: str) -> bool:
        if self.include_extensions and extension not in self.include_extensions:
            return False

        if extension in self.exclude_extensions:
            return False

        return True

    def scan(self) -> tuple[int, int, int]:
        connection = sqlite3.connect(self.database_path)

        try:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    size INTEGER NOT NULL
                )
            """)
            connection.execute("DELETE FROM files")

            cursor = connection.cursor()
            pending_records = []

            for current_root, directories, filenames in os.walk(
                self.source_root,
                topdown=True,
                followlinks=False,
            ):
                if self.cancel_event.is_set():
                    break

                wait_if_paused(self.pause_event, self.cancel_event)

                if self.cancel_event.is_set():
                    break

                current_path = Path(current_root)

                directories[:] = [
                    name
                    for name in directories
                    if not self._is_excluded_directory(current_path / name)
                ]

                for filename in filenames:
                    if self.cancel_event.is_set():
                        break

                    wait_if_paused(self.pause_event, self.cancel_event)

                    if self.cancel_event.is_set():
                        break

                    source = current_path / filename

                    try:
                        if not source.is_file():
                            continue

                        extension = safe_extension(source)

                        if not self._extension_allowed(extension):
                            continue

                        size = source.stat().st_size

                        pending_records.append((
                            str(source),
                            extension,
                            size,
                        ))

                        self.files_found += 1
                        self.total_size += size

                        if len(pending_records) >= BATCH_SIZE:
                            cursor.executemany(
                                """
                                INSERT INTO files
                                (source, extension, size)
                                VALUES (?, ?, ?)
                                """,
                                pending_records,
                            )
                            connection.commit()
                            pending_records.clear()

                        if self.files_found % 100 == 0:
                            self.events.put({
                                "type": "scan_progress",
                                "files_found": self.files_found,
                                "total_size": self.total_size,
                            })

                    except OSError as exc:
                        self.errors += 1
                        self.events.put({
                            "type": "log",
                            "message": f"SCAN ERROR | {source} | {exc}",
                        })

            if pending_records:
                cursor.executemany(
                    """
                    INSERT INTO files
                    (source, extension, size)
                    VALUES (?, ?, ?)
                    """,
                    pending_records,
                )
                connection.commit()

            return self.files_found, self.total_size, self.errors

        finally:
            connection.close()


# ============================================================
# FILE OPERATIONS
# ============================================================

class FileOperations:

    @staticmethod
    def execute(
        source: Path,
        destination_folder: Path,
        operation: str,
    ) -> tuple[Path, str]:

        destination_folder.mkdir(parents=True, exist_ok=True)

        for index in range(100000):
            destination = unique_candidate(
                destination_folder,
                source.name,
                index,
            )

            try:
                if operation == "COPY":
                    with source.open("rb") as source_file:
                        with destination.open("xb") as destination_file:
                            shutil.copyfileobj(
                                source_file,
                                destination_file,
                                length=HASH_CHUNK_SIZE,
                            )

                elif operation == "MOVE":
                    os.rename(source, destination)

                elif operation == "HARDLINK":
                    os.link(source, destination)

                elif operation == "SYMLINK":
                    os.symlink(source, destination)

                else:
                    raise ValueError(
                        f"Unsupported operation: {operation}"
                    )

                return destination, operation

            except FileExistsError:
                continue

            except Exception:
                if operation == "COPY":
                    try:
                        destination.unlink(missing_ok=True)
                    except OSError:
                        pass
                raise

        raise FileExistsError(
            f"Could not allocate a unique destination for {source.name}"
        )


# ============================================================
# DUPLICATE DETECTION — XXH3
# ============================================================

class DuplicateDetector:
    """
    Read-only duplicate detector.

    1. Group successful output files by exact size.
    2. Skip sizes occurring only once.
    3. Compute deterministic partial XXH3 fingerprints.
    4. Compute full XXH3-64 only for partial-hash candidates.
    5. Export groups with at least two matching size/full-hash pairs.

    XXH3-64 is a fast non-cryptographic hash. A matching hash is a
    practical duplicate indicator, not a mathematical proof against
    hash collisions. No binary comparison is performed.
    """

    def __init__(
        self,
        database_path: Path,
        events: queue.Queue,
        cancel_event: threading.Event,
        pause_event: threading.Event,
        workers: int,
    ):
        self.database_path = database_path
        self.events = events
        self.cancel_event = cancel_event
        self.pause_event = pause_event
        self.workers = workers

        self.files_considered = 0
        self.unique_size_skipped = 0
        self.partial_hashes = 0
        self.full_hashes = 0
        self.duplicate_groups = 0
        self.duplicate_files = 0
        self.errors = 0
        self.started_at = 0.0

    @staticmethod
    def _partial_hash(item) -> HashResult:
        file_id, path, size = item
        result = HashResult(file_id=file_id, path=path)

        try:
            hasher = xxhash.xxh3_64()

            with open(path, "rb") as file:
                if size <= PARTIAL_SAMPLE_SIZE * 3:
                    hasher.update(file.read())
                else:
                    offsets = (
                        0,
                        max(0, (size // 2) - (PARTIAL_SAMPLE_SIZE // 2)),
                        max(0, size - PARTIAL_SAMPLE_SIZE),
                    )

                    previous = -1

                    for offset in offsets:
                        if offset == previous:
                            continue

                        file.seek(offset)
                        hasher.update(file.read(PARTIAL_SAMPLE_SIZE))
                        previous = offset

            result.partial_hash = hasher.hexdigest()

        except Exception as exc:
            result.error = str(exc)

        return result

    @staticmethod
    def _full_hash(item) -> HashResult:
        file_id, path = item
        result = HashResult(file_id=file_id, path=path)

        try:
            hasher = xxhash.xxh3_64()

            with open(path, "rb") as file:
                while True:
                    block = file.read(HASH_CHUNK_SIZE)

                    if not block:
                        break

                    hasher.update(block)

            result.full_hash = hasher.hexdigest()

        except Exception as exc:
            result.error = str(exc)

        return result

    def _setup_tables(self, connection):
        connection.executescript("""
            DROP TABLE IF EXISTS partial_hashes;
            DROP TABLE IF EXISTS full_hashes;
            DROP TABLE IF EXISTS duplicates;

            CREATE TABLE partial_hashes (
                file_id INTEGER PRIMARY KEY,
                partial_hash TEXT NOT NULL
            );

            CREATE TABLE full_hashes (
                file_id INTEGER PRIMARY KEY,
                full_hash TEXT NOT NULL
            );

            CREATE TABLE duplicates (
                duplicate_group TEXT NOT NULL,
                file_id INTEGER NOT NULL,
                full_hash TEXT NOT NULL
            );

            CREATE INDEX idx_partial_hash
            ON partial_hashes(partial_hash);

            CREATE INDEX idx_full_hash
            ON full_hashes(full_hash);
        """)

    def _candidate_rows(self, connection):
        cursor = connection.execute("""
            SELECT a.id, COALESCE(NULLIF(a.hash_path, ''), a.destination), a.size
            FROM audit a
            JOIN (
                SELECT size
                FROM audit
                WHERE status IN ('SUCCESS', 'PLANNED')
                GROUP BY size
                HAVING COUNT(*) > 1
            ) candidates
            ON candidates.size = a.size
            WHERE a.status IN ('SUCCESS', 'PLANNED')
              AND a.destination <> ''
            ORDER BY a.size, a.id
        """)

        yield from cursor

    def _partial_candidates(self, connection):
        cursor = connection.execute("""
            SELECT p.file_id, COALESCE(NULLIF(a.hash_path, ''), a.destination)
            FROM partial_hashes p
            JOIN (
                SELECT partial_hash
                FROM partial_hashes
                GROUP BY partial_hash
                HAVING COUNT(*) > 1
            ) candidates
            ON candidates.partial_hash = p.partial_hash
            JOIN audit a ON a.id = p.file_id
            ORDER BY p.partial_hash, p.file_id
        """)

        yield from cursor

    def run(self) -> dict:
        if xxhash is None:
            raise RuntimeError(
                "The xxhash package is required for duplicate detection."
            )

        self.started_at = time.monotonic()
        connection = sqlite3.connect(self.database_path)

        try:
            self._setup_tables(connection)

            total = connection.execute("""
                SELECT COUNT(*)
                FROM audit
                WHERE status IN ('SUCCESS', 'PLANNED')
                  AND destination <> ''
            """).fetchone()[0]

            self.files_considered = total

            candidate_count = connection.execute("""
                SELECT COUNT(*)
                FROM audit
                WHERE status IN ('SUCCESS', 'PLANNED')
                  AND destination <> ''
                  AND size IN (
                      SELECT size
                      FROM audit
                      WHERE status IN ('SUCCESS', 'PLANNED')
                      GROUP BY size
                      HAVING COUNT(*) > 1
                  )
            """).fetchone()[0]

            self.unique_size_skipped = max(
                0, total - candidate_count
            )

            self.events.put({
                "type": "duplicate_progress",
                "stage": "PARTIAL HASHING",
                "processed": 0,
                "total": candidate_count,
            })

            def partial_items():
                yield from self._candidate_rows(connection)

            with ThreadPoolExecutor(
                max_workers=self.workers,
                thread_name_prefix="XXH3Partial",
            ) as executor:

                completed_count = 0

                for result in bounded_results(
                    executor,
                    self._partial_hash,
                    partial_items(),
                    self.workers,
                    self.cancel_event,
                ):
                    if self.cancel_event.is_set():
                        break

                    if result.error:
                        self.errors += 1
                        self.events.put({
                            "type": "log",
                            "message": (
                                f"XXH3 PARTIAL ERROR | {result.path} | "
                                f"{result.error}"
                            ),
                        })
                    else:
                        connection.execute(
                            """
                            INSERT OR REPLACE INTO partial_hashes
                            (file_id, partial_hash)
                            VALUES (?, ?)
                            """,
                            (result.file_id, result.partial_hash),
                        )
                        self.partial_hashes += 1

                    completed_count += 1

                    if completed_count % 100 == 0:
                        connection.commit()
                        self.events.put({
                            "type": "duplicate_progress",
                            "stage": "PARTIAL HASHING",
                            "processed": completed_count,
                            "total": candidate_count,
                        })

                    wait_if_paused(self.pause_event, self.cancel_event)

                connection.commit()

            if self.cancel_event.is_set():
                return self.metrics()

            partial_candidate_count = connection.execute("""
                SELECT COUNT(*)
                FROM partial_hashes p
                JOIN (
                    SELECT partial_hash
                    FROM partial_hashes
                    GROUP BY partial_hash
                    HAVING COUNT(*) > 1
                ) g ON g.partial_hash = p.partial_hash
            """).fetchone()[0]

            self.events.put({
                "type": "duplicate_progress",
                "stage": "FULL HASHING",
                "processed": 0,
                "total": partial_candidate_count,
            })

            def full_items():
                for row in self._partial_candidates(connection):
                    yield row

            with ThreadPoolExecutor(
                max_workers=self.workers,
                thread_name_prefix="XXH3Full",
            ) as executor:

                completed_count = 0

                for result in bounded_results(
                    executor,
                    self._full_hash,
                    full_items(),
                    self.workers,
                    self.cancel_event,
                ):
                    if self.cancel_event.is_set():
                        break

                    if result.error:
                        self.errors += 1
                        self.events.put({
                            "type": "log",
                            "message": (
                                f"XXH3 FULL ERROR | {result.path} | "
                                f"{result.error}"
                            ),
                        })
                    else:
                        connection.execute(
                            """
                            INSERT OR REPLACE INTO full_hashes
                            (file_id, full_hash)
                            VALUES (?, ?)
                            """,
                            (result.file_id, result.full_hash),
                        )
                        self.full_hashes += 1

                    completed_count += 1

                    if completed_count % 100 == 0:
                        connection.commit()
                        self.events.put({
                            "type": "duplicate_progress",
                            "stage": "FULL HASHING",
                            "processed": completed_count,
                            "total": partial_candidate_count,
                        })

                    wait_if_paused(self.pause_event, self.cancel_event)

                connection.commit()

            if self.cancel_event.is_set():
                return self.metrics()

            groups = connection.execute("""
                SELECT full_hash
                FROM full_hashes
                GROUP BY full_hash
                HAVING COUNT(*) > 1
                ORDER BY full_hash
            """).fetchall()

            group_number = 0

            for (full_hash,) in groups:
                if self.cancel_event.is_set():
                    break

                group_number += 1
                group_name = f"DG-{group_number:06d}"

                connection.execute(
                    """
                    INSERT INTO duplicates
                    (duplicate_group, file_id, full_hash)
                    SELECT ?, file_id, full_hash
                    FROM full_hashes
                    WHERE full_hash = ?
                    """,
                    (group_name, full_hash),
                )

            connection.commit()

            self.duplicate_groups = group_number
            self.duplicate_files = connection.execute(
                "SELECT COUNT(*) FROM duplicates"
            ).fetchone()[0]

            self.events.put({
                "type": "duplicate_progress",
                "stage": "DUPLICATE REPORT",
                "processed": self.duplicate_files,
                "total": self.duplicate_files,
            })

            return self.metrics()

        finally:
            connection.close()

    def metrics(self) -> dict:
        elapsed = (
            time.monotonic() - self.started_at
            if self.started_at
            else 0
        )

        return {
            "files_considered": self.files_considered,
            "unique_size_skipped": self.unique_size_skipped,
            "partial_hashes": self.partial_hashes,
            "full_hashes": self.full_hashes,
            "duplicate_groups": self.duplicate_groups,
            "duplicate_files": self.duplicate_files,
            "errors": self.errors,
            "duration": elapsed,
            "throughput": (
                self.full_hashes / elapsed if elapsed > 0 else 0
            ),
        }


# ============================================================
# REPORT GENERATION
# ============================================================

class ReportGenerator:

    def __init__(
        self,
        database_path: Path,
        destination_root: Path,
        settings: dict,
        duplicate_metrics: dict,
        generate_csv: bool,
        events: queue.Queue,
        report_dir: Path | None = None,
    ):
        self.database_path = database_path
        self.destination_root = destination_root
        self.settings = settings
        self.duplicate_metrics = duplicate_metrics
        self.generate_csv = generate_csv
        self.events = events

        self.report_dir = report_dir or (destination_root / REPORT_FOLDER)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def write_csv(self) -> Path | None:
        if not self.generate_csv:
            return None

        self.report_dir.mkdir(parents=True, exist_ok=True)
        path = self.report_dir / f"EXTENSION_GROUPER_{self.timestamp}.csv"
        connection = sqlite3.connect(self.database_path)

        try:
            with path.open(
                "w",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                writer = csv.writer(file)
                writer.writerow(AUDIT_COLUMNS)

                cursor = connection.execute("""
                    SELECT source, destination, extension,
                           size, status, message
                    FROM audit
                    ORDER BY id
                """)

                for row in cursor:
                    writer.writerow(row)

        finally:
            connection.close()

        self.events.put({
            "type": "log",
            "message": f"CSV REPORT | {path}",
        })
        return path

    def write_excel(self) -> Path:
        if Workbook is None:
            raise RuntimeError(
                "The openpyxl package is required to generate Excel reports."
            )

        self.report_dir.mkdir(parents=True, exist_ok=True)
        path = self.report_dir / f"EXTENSION_GROUPER_{self.timestamp}.xlsx"

        workbook = Workbook(write_only=True)

        audit_sheet = workbook.create_sheet("AUDIT")
        settings_sheet = workbook.create_sheet("SETTINGS")
        duplicates_sheet = workbook.create_sheet("DUPLICATES")

        audit_sheet.append(AUDIT_COLUMNS)
        duplicates_sheet.append(DUPLICATE_COLUMNS)
        settings_sheet.append(["SETTING", "VALUE"])

        for key, value in self.settings.items():
            settings_sheet.append([key, str(value)])

        for key, value in self.duplicate_metrics.items():
            settings_sheet.append([f"XXH3_{key.upper()}", str(value)])

        connection = sqlite3.connect(self.database_path)

        try:
            cursor = connection.execute("""
                SELECT source, destination, extension,
                       size, status, message
                FROM audit
                ORDER BY id
            """)

            for row in cursor:
                audit_sheet.append(list(row))

            duplicate_cursor = connection.execute("""
                SELECT
                    d.duplicate_group,
                    a.destination,
                    a.id,
                    a.extension,
                    a.size,
                    d.full_hash,
                    a.source,
                    a.destination,
                    a.status
                FROM duplicates d
                JOIN audit a ON a.id = d.file_id
                ORDER BY d.duplicate_group, a.id
            """)

            for row in duplicate_cursor:
                duplicates_sheet.append(list(row))

        finally:
            connection.close()

        workbook.save(path)

        self.events.put({
            "type": "log",
            "message": f"EXCEL REPORT | {path}",
        })
        return path


# ============================================================
# PROCESSING WORKER
# ============================================================

class ProcessingWorker(threading.Thread):

    def __init__(
        self,
        source_root: Path,
        destination_root: Path,
        operation: str,
        scanner: FileScanner,
        database_path: Path,
        events: queue.Queue,
        cancel_event: threading.Event,
        pause_event: threading.Event,
        workers: int,
        generate_csv: bool,
        detect_duplicates: bool,
        settings: dict,
    ):
        super().__init__(daemon=True)

        self.source_root = source_root
        self.destination_root = destination_root
        self.operation = operation
        self.scanner = scanner
        self.database_path = database_path
        self.events = events
        self.cancel_event = cancel_event
        self.pause_event = pause_event
        self.workers = workers
        self.generate_csv = generate_csv
        self.detect_duplicates = detect_duplicates
        self.settings = settings

        self.started_at = None
        self.processed = 0
        self.succeeded = 0
        self.failed = 0
        self.processed_size = 0
        self.extension_counts = {}

        self.duplicate_metrics = {}

    def _process_one(self, record: FileRecord) -> FileResult:
        source = Path(record.source)
        destination_folder = self.destination_root / record.extension

        if self.cancel_event.is_set():
            return FileResult(
                str(source), "", record.extension, record.size,
                "CANCELLED", "Cancelled before operation.",
            )

        try:
            destination, operation = FileOperations.execute(
                source,
                destination_folder,
                self.operation,
            )

            return FileResult(
                str(source),
                str(destination),
                record.extension,
                record.size,
                "SUCCESS",
                operation,
            )

        except Exception as exc:
            return FileResult(
                str(source),
                "",
                record.extension,
                record.size,
                "FAILED",
                str(exc),
            )

    def _emit_progress(self, current_file: str = ""):
        elapsed = (
            time.monotonic() - self.started_at
            if self.started_at else 0
        )

        speed = self.processed / elapsed if elapsed > 0 else 0
        remaining = max(0, self.scanner.files_found - self.processed)
        eta = remaining / speed if speed > 0 else None

        percentage = (
            self.processed / self.scanner.files_found * 100
            if self.scanner.files_found else 0
        )

        self.events.put({
            "type": "process_progress",
            "processed": self.processed,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "total": self.scanner.files_found,
            "pending": remaining,
            "percentage": percentage,
            "speed": speed,
            "elapsed": elapsed,
            "eta": eta,
            "processed_size": self.processed_size,
            "current_file": current_file,
        })

    def _record_result(self, connection, result: FileResult):
        connection.execute(
            """
            INSERT INTO audit
            (source, destination, extension, size, status, message, hash_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.source,
                result.destination,
                result.extension,
                result.size,
                result.status,
                result.message,
                "",
            ),
        )

    def run(self):
        self.started_at = time.monotonic()
        connection = None

        try:
            connection = sqlite3.connect(self.database_path)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    hash_path TEXT NOT NULL DEFAULT ''
                )
            """)
            audit_columns = {
                row[1] for row in connection.execute(
                    "PRAGMA table_info(audit)"
                )
            }
            if "hash_path" not in audit_columns:
                connection.execute(
                    "ALTER TABLE audit ADD COLUMN "
                    "hash_path TEXT NOT NULL DEFAULT ''"
                )

            connection.execute("DELETE FROM audit")
            connection.commit()

            self.events.put({
                "type": "stage",
                "stage": "SCANNING",
            })

            scan_count, total_size, scan_errors = self.scanner.scan()

            if self.cancel_event.is_set():
                self.events.put({
                    "type": "finished",
                    "cancelled": True,
                    "message": "Operation cancelled during scan.",
                })
                return

            self.events.put({
                "type": "scan_complete",
                "files_found": scan_count,
                "total_size": total_size,
                "scan_errors": scan_errors,
            })

            if scan_count == 0:
                self.events.put({
                    "type": "stage",
                    "stage": "GENERATING EMPTY REPORTS",
                })

            else:
                self.events.put({
                    "type": "stage",
                    "stage": "PROCESSING",
                })

                cursor = connection.execute("""
                    SELECT source, extension, size
                    FROM files
                    ORDER BY id
                """)

                records = (
                    FileRecord(row[0], row[1], row[2])
                    for row in cursor
                )

                with ThreadPoolExecutor(
                    max_workers=self.workers,
                    thread_name_prefix="ExtensionGrouper",
                ) as executor:

                    for result in bounded_results(
                        executor,
                        self._process_one,
                        records,
                        self.workers,
                        self.cancel_event,
                    ):
                        if self.cancel_event.is_set():
                            break

                        self._record_result(connection, result)
                        self.processed += 1
                        self.processed_size += result.size

                        if result.status == "SUCCESS":
                            self.succeeded += 1
                            self.extension_counts[result.extension] = (
                                self.extension_counts.get(result.extension, 0) + 1
                            )
                        else:
                            self.failed += 1
                            self.events.put({
                                "type": "log",
                                "message": (
                                    f"FILE ERROR | {result.source} | "
                                    f"{result.message}"
                                ),
                            })

                        if self.processed % 100 == 0:
                            connection.commit()

                        self._emit_progress(result.source)
                        wait_if_paused(self.pause_event, self.cancel_event)

                connection.commit()

            cancelled = self.cancel_event.is_set()

            if not cancelled and self.detect_duplicates:
                self.events.put({
                    "type": "stage",
                    "stage": "XXH3 DUPLICATE DETECTION",
                })

                detector = DuplicateDetector(
                    self.database_path,
                    self.events,
                    self.cancel_event,
                    self.pause_event,
                    self.workers,
                )

                self.duplicate_metrics = detector.run()
                cancelled = self.cancel_event.is_set()

            if not cancelled:
                self.events.put({
                    "type": "stage",
                    "stage": "GENERATING REPORTS",
                })

                if not self.duplicate_metrics:
                    self.duplicate_metrics = {
                        "files_considered": 0,
                        "unique_size_skipped": 0,
                        "partial_hashes": 0,
                        "full_hashes": 0,
                        "duplicate_groups": 0,
                        "duplicate_files": 0,
                        "errors": 0,
                        "duration": 0,
                        "throughput": 0,
                    }

                report_settings = dict(self.settings)
                report_settings.update({
                    "SOURCE_ROOT": self.source_root,
                    "DESTINATION_ROOT": self.destination_root,
                    "OPERATION": self.operation,
                    "FILES_FOUND": scan_count,
                    "PROCESSED": self.processed,
                    "SUCCESSFUL": self.succeeded,
                    "FAILED": self.failed,
                    "SCAN_ERRORS": scan_errors,
                    "REPORT_TIMESTAMP": datetime.now().isoformat(
                        timespec="seconds"
                    ),
                })

                reporter = ReportGenerator(
                    self.database_path,
                    self.destination_root,
                    report_settings,
                    self.duplicate_metrics,
                    self.generate_csv,
                    self.events,
                )

                reporter.write_csv()
                reporter.write_excel()

            elapsed = time.monotonic() - self.started_at

            self.events.put({
                "type": "finished",
                "cancelled": cancelled,
                "message": (
                    "Operation cancelled."
                    if cancelled else "Operation completed."
                ),
                "processed": self.processed,
                "succeeded": self.succeeded,
                "failed": self.failed,
                "total_size": total_size,
                "processed_size": self.processed_size,
                "extension_counts": self.extension_counts,
                "duplicate_metrics": self.duplicate_metrics,
                "elapsed": elapsed,
            })

        except Exception as exc:
            self.events.put({
                "type": "fatal_error",
                "message": str(exc),
                "traceback": traceback.format_exc(),
            })

        finally:
            if connection is not None:
                connection.close()


# ============================================================
# DRY RUN WORKER — READ-ONLY AUDIT
# ============================================================

class DryRunWorker(threading.Thread):
    """
    Plans the same extension folders and collision-safe filenames as
    the real operation, but never creates or changes destination files.

    The only persistent output is the Excel/optional CSV report in a
    separate sibling report folder. Its SQLite working database lives
    in the system temporary directory and is removed by the UI.
    """

    def __init__(
        self,
        source_root: Path,
        destination_root: Path,
        scanner: FileScanner,
        database_path: Path,
        report_dir: Path,
        events: queue.Queue,
        cancel_event: threading.Event,
        pause_event: threading.Event,
        workers: int,
        generate_csv: bool,
        detect_duplicates: bool,
        settings: dict,
    ):
        super().__init__(daemon=True)
        self.source_root = source_root
        self.destination_root = destination_root
        self.scanner = scanner
        self.database_path = database_path
        self.report_dir = report_dir
        self.events = events
        self.cancel_event = cancel_event
        self.pause_event = pause_event
        self.workers = workers
        self.generate_csv = generate_csv
        self.detect_duplicates = detect_duplicates
        self.settings = settings

        self.started_at = 0.0
        self.processed = 0
        self.succeeded = 0
        self.failed = 0
        self.processed_size = 0
        self.extension_counts = {}
        self.duplicate_metrics = {}
        self.report_path = ""

    def _create_audit_schema(self, connection):
        connection.execute("""
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                destination TEXT NOT NULL,
                extension TEXT NOT NULL,
                size INTEGER NOT NULL,
                status TEXT NOT NULL,
                message TEXT NOT NULL,
                hash_path TEXT NOT NULL DEFAULT ''
            )
        """)
        connection.execute("DELETE FROM audit")
        connection.commit()

    def _plan_destinations(self, connection):
        """
        Reserve names in deterministic scan order. Existing filesystem
        collisions and collisions among files in this scan are both
        resolved with the same 'name (N).ext' convention as START.
        """
        cursor = connection.execute("""
            SELECT source, extension, size
            FROM files
            ORDER BY id
        """)

        reserved = {}
        pending = []

        for source_text, extension, size in cursor:
            if self.cancel_event.is_set():
                break

            wait_if_paused(self.pause_event, self.cancel_event)
            if self.cancel_event.is_set():
                break

            source = Path(source_text)
            destination_folder = self.destination_root / extension
            key = str(destination_folder).casefold()
            used_names = reserved.setdefault(key, set())

            chosen = None
            chosen_index = 0

            for index in range(100000):
                candidate = unique_candidate(
                    destination_folder,
                    source.name,
                    index,
                )
                candidate_name = candidate.name.casefold()

                if candidate_name in used_names:
                    continue

                try:
                    already_exists = candidate.exists()
                except OSError:
                    already_exists = True

                if not already_exists:
                    chosen = candidate
                    chosen_index = index
                    used_names.add(candidate_name)
                    break

            if chosen is None:
                self.failed += 1
                status = "FAILED"
                destination_text = ""
                message = "Could not allocate a unique projected filename."
            else:
                self.succeeded += 1
                status = "PLANNED"
                destination_text = str(chosen)
                message = (
                    f"COLLISION RESOLVED | NAME INDEX {chosen_index}"
                    if chosen_index
                    else "READY | NO FILE OPERATION PERFORMED"
                )
                self.extension_counts[extension] = (
                    self.extension_counts.get(extension, 0) + 1
                )

            pending.append((
                source_text,
                destination_text,
                extension,
                size,
                status,
                message,
                source_text,
            ))

            self.processed += 1
            self.processed_size += size

            if len(pending) >= BATCH_SIZE:
                connection.executemany("""
                    INSERT INTO audit
                    (source, destination, extension, size,
                     status, message, hash_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, pending)
                connection.commit()
                pending.clear()

            elapsed = max(0.000001, time.monotonic() - self.started_at)
            total = self.scanner.files_found
            percentage = self.processed / total * 100 if total else 100.0
            speed = self.processed / elapsed
            remaining = max(0, total - self.processed)

            self.events.put({
                "type": "process_progress",
                "processed": self.processed,
                "succeeded": self.succeeded,
                "failed": self.failed,
                "total": total,
                "pending": remaining,
                "percentage": percentage,
                "speed": speed,
                "elapsed": elapsed,
                "eta": remaining / speed if speed else None,
                "processed_size": self.processed_size,
                "current_file": source_text,
            })

        if pending:
            connection.executemany("""
                INSERT INTO audit
                (source, destination, extension, size,
                 status, message, hash_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, pending)
            connection.commit()

    def _empty_duplicate_tables(self, connection):
        connection.executescript("""
            DROP TABLE IF EXISTS partial_hashes;
            DROP TABLE IF EXISTS full_hashes;
            DROP TABLE IF EXISTS duplicates;

            CREATE TABLE partial_hashes (
                file_id INTEGER PRIMARY KEY,
                partial_hash TEXT NOT NULL
            );

            CREATE TABLE full_hashes (
                file_id INTEGER PRIMARY KEY,
                full_hash TEXT NOT NULL
            );

            CREATE TABLE duplicates (
                duplicate_group TEXT NOT NULL,
                file_id INTEGER NOT NULL,
                full_hash TEXT NOT NULL
            );

            CREATE INDEX idx_partial_hash
            ON partial_hashes(partial_hash);

            CREATE INDEX idx_full_hash
            ON full_hashes(full_hash);
        """)

    def run(self):
        self.started_at = time.monotonic()
        connection = None

        try:
            connection = sqlite3.connect(self.database_path)
            self._create_audit_schema(connection)

            self.events.put({
                "type": "stage",
                "stage": "DRY RUN | SCANNING SOURCE",
            })

            scan_count, total_size, scan_errors = self.scanner.scan()

            if self.cancel_event.is_set():
                self.events.put({
                    "type": "finished",
                    "cancelled": True,
                    "message": "DRY RUN CANCELLED DURING SCAN.",
                    "processed": self.processed,
                    "succeeded": self.succeeded,
                    "failed": self.failed,
                    "total_size": total_size,
                    "processed_size": self.processed_size,
                    "extension_counts": self.extension_counts,
                })
                return

            self.events.put({
                "type": "scan_complete",
                "files_found": scan_count,
                "total_size": total_size,
                "scan_errors": scan_errors,
            })

            self.events.put({
                "type": "stage",
                "stage": "DRY RUN | PLANNING DESTINATIONS",
            })

            self._plan_destinations(connection)

            if self.cancel_event.is_set():
                self.events.put({
                    "type": "finished",
                    "cancelled": True,
                    "message": "DRY RUN CANCELLED DURING DESTINATION PLANNING.",
                    "processed": self.processed,
                    "succeeded": self.succeeded,
                    "failed": self.failed,
                    "total_size": total_size,
                    "processed_size": self.processed_size,
                    "extension_counts": self.extension_counts,
                })
                return

            if self.detect_duplicates:
                self.events.put({
                    "type": "stage",
                    "stage": "DRY RUN | XXH3 SOURCE ANALYSIS",
                })
                detector = DuplicateDetector(
                    self.database_path,
                    self.events,
                    self.cancel_event,
                    self.pause_event,
                    self.workers,
                )
                self.duplicate_metrics = detector.run()
            else:
                self._empty_duplicate_tables(connection)
                self.duplicate_metrics = {
                    "files_considered": 0,
                    "unique_size_skipped": 0,
                    "partial_hashes": 0,
                    "full_hashes": 0,
                    "duplicate_groups": 0,
                    "duplicate_files": 0,
                    "errors": 0,
                    "duration": 0,
                    "throughput": 0,
                }

            if self.cancel_event.is_set():
                self.events.put({
                    "type": "finished",
                    "cancelled": True,
                    "message": "DRY RUN CANCELLED DURING XXH3 ANALYSIS.",
                    "processed": self.processed,
                    "succeeded": self.succeeded,
                    "failed": self.failed,
                    "total_size": total_size,
                    "processed_size": self.processed_size,
                    "extension_counts": self.extension_counts,
                    "duplicate_metrics": self.duplicate_metrics,
                })
                return

            self.events.put({
                "type": "stage",
                "stage": "DRY RUN | GENERATING EXCEL AUDIT",
            })

            report_settings = dict(self.settings)
            report_settings.update({
                "APP_NAME": APP_NAME,
                "APP_VERSION": APP_VERSION,
                "PYTHON_VERSION": sys.version.split()[0],
                "MODE": "DRY RUN — READ ONLY",
                "SOURCE_ROOT": str(self.source_root),
                "PROJECTED_DESTINATION_ROOT": str(self.destination_root),
                "REPORT_DIRECTORY": str(self.report_dir),
                "FILES_FOUND": scan_count,
                "PLANNED": self.succeeded,
                "FAILED_TO_PLAN": self.failed,
                "SCAN_ERRORS": scan_errors,
                "FILE_OPERATIONS_PERFORMED": False,
                "DESTINATION_TREE_CREATED": False,
                "REPORT_TIMESTAMP": datetime.now().isoformat(
                    timespec="seconds"
                ),
            })

            reporter = ReportGenerator(
                self.database_path,
                self.destination_root,
                report_settings,
                self.duplicate_metrics,
                self.generate_csv,
                self.events,
                report_dir=self.report_dir,
            )

            reporter.write_csv()
            self.report_path = str(reporter.write_excel())

            elapsed = time.monotonic() - self.started_at
            self.events.put({
                "type": "finished",
                "cancelled": False,
                "message": "DRY RUN COMPLETED — NO FILES WERE MODIFIED.",
                "processed": self.processed,
                "succeeded": self.succeeded,
                "failed": self.failed,
                "total_size": total_size,
                "processed_size": self.processed_size,
                "extension_counts": self.extension_counts,
                "duplicate_metrics": self.duplicate_metrics,
                "elapsed": elapsed,
                "report_path": self.report_path,
                "report_dir": str(self.report_dir),
            })

        except Exception as exc:
            self.events.put({
                "type": "fatal_error",
                "message": str(exc),
                "traceback": traceback.format_exc(),
            })

        finally:
            if connection is not None:
                connection.close()


# ============================================================
# PROGRESS PANEL
# ============================================================

class ProgressPanel(ctk.CTkFrame):

    def __init__(self, master):
        super().__init__(master, corner_radius=12)

        self.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.stage_label = ctk.CTkLabel(
            self,
            text="READY",
            font=("Segoe UI", 13, "bold"),
        )
        self.stage_label.grid(
            row=0,
            column=0,
            columnspan=4,
            padx=15,
            pady=(15, 5),
            sticky="w",
        )

        self.progress = ctk.CTkProgressBar(self, height=15)
        self.progress.grid(
            row=1,
            column=0,
            columnspan=4,
            padx=15,
            pady=10,
            sticky="ew",
        )
        self.progress.set(0)

        self.percentage_label = ctk.CTkLabel(
            self,
            text="WAITING",
            font=("Segoe UI", 11, "bold"),
        )
        self.percentage_label.grid(
            row=2,
            column=0,
            columnspan=4,
            padx=15,
            pady=(0, 10),
            sticky="w",
        )

        self.values = {}

        metrics = [
            ("FOUND", "0"),
            ("PROCESSED", "0"),
            ("PENDING", "0"),
            ("FAILED", "0"),
            ("SUCCESSFUL", "0"),
            ("SPEED", "0 files/sec"),
            ("ELAPSED", "00:00:00"),
            ("ETA", "--:--:--"),
        ]

        for index, (name, value) in enumerate(metrics):
            row = 3 + index // 4
            column = index % 4

            card = ctk.CTkFrame(self, corner_radius=8)
            card.grid(
                row=row,
                column=column,
                padx=5,
                pady=5,
                sticky="nsew",
            )

            ctk.CTkLabel(
                card,
                text=name,
                font=("Segoe UI", 9, "bold"),
                text_color=("gray40", "gray70"),
            ).pack(padx=8, pady=(8, 2))

            value_label = ctk.CTkLabel(
                card,
                text=value,
                font=("Segoe UI", 14, "bold"),
            )
            value_label.pack(padx=8, pady=(0, 8))

            self.values[name] = value_label

        self.current_file_label = ctk.CTkLabel(
            self,
            text="CURRENT FILE: --",
            font=("Segoe UI", 10),
            anchor="w",
        )
        self.current_file_label.grid(
            row=5,
            column=0,
            columnspan=4,
            padx=15,
            pady=(12, 5),
            sticky="ew",
        )

        self.detail_label = ctk.CTkLabel(
            self,
            text="",
            font=("Segoe UI", 10),
            anchor="w",
        )
        self.detail_label.grid(
            row=6,
            column=0,
            columnspan=4,
            padx=15,
            pady=(0, 15),
            sticky="ew",
        )

    def set_value(self, name: str, value: str):
        if name in self.values:
            self.values[name].configure(text=value)

    def start_scanning(self):
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.stage_label.configure(text="SCANNING FILES")
        self.percentage_label.configure(text="DISCOVERING FILES...")

        for name, value in {
            "FOUND": "0",
            "PROCESSED": "0",
            "PENDING": "0",
            "FAILED": "0",
            "SUCCESSFUL": "0",
            "SPEED": "0 files/sec",
            "ELAPSED": "00:00:00",
            "ETA": "--:--:--",
        }.items():
            self.set_value(name, value)

        self.current_file_label.configure(text="CURRENT FILE: --")
        self.detail_label.configure(text="")

    def update_scan(self, found: int, total_size: int):
        self.set_value("FOUND", f"{found:,}")
        self.stage_label.configure(
            text=f"SCANNING | {found:,} FILES DISCOVERED"
        )
        self.detail_label.configure(
            text=f"DISCOVERED SIZE: {format_bytes(total_size)}"
        )

    def start_processing(self, total: int):
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(0)

        self.stage_label.configure(
            text=f"PROCESSING | {total:,} FILES"
        )
        self.percentage_label.configure(
            text=f"0.0% | 0 OF {total:,} FILES"
        )

        self.set_value("FOUND", f"{total:,}")
        self.set_value("PROCESSED", "0")
        self.set_value("PENDING", f"{total:,}")

    def update_processing(self, data: dict):
        total = data["total"]
        processed = data["processed"]
        percentage = data["percentage"]

        self.progress.set(min(1.0, max(0.0, percentage / 100)))
        self.stage_label.configure(
            text=f"PROCESSING | {percentage:.1f}%"
        )
        self.percentage_label.configure(
            text=f"{percentage:.1f}% | {processed:,} OF {total:,} FILES"
        )

        self.set_value("FOUND", f"{total:,}")
        self.set_value("PROCESSED", f"{processed:,}")
        self.set_value("PENDING", f"{data['pending']:,}")
        self.set_value("FAILED", f"{data['failed']:,}")
        self.set_value("SUCCESSFUL", f"{data['succeeded']:,}")
        self.set_value("SPEED", f"{data['speed']:.2f} files/sec")
        self.set_value("ELAPSED", format_duration(data["elapsed"]))
        self.set_value("ETA", format_duration(data["eta"]))

        current_file = data.get("current_file", "")
        self.current_file_label.configure(
            text=(
                "CURRENT FILE: "
                f"{Path(current_file).name if current_file else '--'}"
            )
        )

    def update_duplicate(self, data: dict):
        total = data.get("total", 0)
        processed = data.get("processed", 0)
        stage = data.get("stage", "XXH3")

        percentage = (
            processed / total
            if total > 0 else 1
        )

        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(min(1.0, max(0.0, percentage)))

        self.stage_label.configure(text=stage)
        self.percentage_label.configure(
            text=f"{processed:,} OF {total:,} FILES"
        )
        self.detail_label.configure(
            text="READ-ONLY XXH3 ANALYSIS | SOURCE FILES ARE NOT MODIFIED"
        )

    def set_stage(self, stage: str):
        self.progress.stop()
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.stage_label.configure(text=stage.upper())
        self.percentage_label.configure(text=stage.upper())

    def finish(self, message: str):
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(1)
        self.stage_label.configure(text=message.upper())
        self.percentage_label.configure(text=message.upper())


# ============================================================
# MAIN APPLICATION
# ============================================================

class ExtensionGrouperApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title(f"{APP_NAME} | v{APP_VERSION}")

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        width = min(1080, max(850, screen_width - 80))
        height = min(800, max(650, screen_height - 100))

        self.geometry(f"{width}x{height}")
        self.minsize(820, 620)

        self.source_var = ctk.StringVar()
        self.destination_var = ctk.StringVar()

        self.operation_var = ctk.StringVar(value="COPY")
        self.workers_var = ctk.StringVar(value="4")

        self.include_var = ctk.StringVar()
        self.exclude_var = ctk.StringVar()

        self.skip_system_var = ctk.BooleanVar(value=True)
        self.generate_csv_var = ctk.BooleanVar(value=True)
        self.detect_duplicates_var = ctk.BooleanVar(value=True)

        self.events = queue.Queue()

        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()

        self.worker = None
        self.database_path = None

        self.is_running = False
        self.is_paused = False
        self.current_mode = "IDLE"
        self.closing = False
        self.pending_finish = None

        self._build_ui()

        self.after(UI_POLL_INTERVAL, self._poll_events)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, corner_radius=10)
        header.grid(
            row=0,
            column=0,
            padx=15,
            pady=(15, 8),
            sticky="ew",
        )
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="EXTENSION GROUPER",
            font=("Segoe UI", 22, "bold"),
        ).grid(
            row=0,
            column=0,
            padx=15,
            pady=(12, 0),
            sticky="w",
        )

        ctk.CTkLabel(
            header,
            text=(
                "RECURSIVE FILE ORGANIZER | "
                "XXH3 DUPLICATE DETECTION"
            ),
            font=("Segoe UI", 10),
            text_color=("gray40", "gray70"),
        ).grid(
            row=1,
            column=0,
            padx=15,
            pady=(0, 12),
            sticky="w",
        )

        self._build_configuration()

        self.tabs = ctk.CTkTabview(self, corner_radius=10)
        self.tabs.grid(
            row=2,
            column=0,
            padx=15,
            pady=8,
            sticky="nsew",
        )

        self.tabs.add("PROCESSING")
        self.tabs.add("RESULTS")
        self.tabs.add("LOG")

        self._build_processing_tab()
        self._build_results_tab()
        self._build_log_tab()
        self._build_controls()

    def _build_configuration(self):
        frame = ctk.CTkFrame(self, corner_radius=10)
        frame.grid(
            row=1,
            column=0,
            padx=15,
            pady=8,
            sticky="ew",
        )
        frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            frame,
            text="SOURCE ROOT",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, padx=12, pady=7, sticky="w")

        ctk.CTkEntry(
            frame,
            textvariable=self.source_var,
        ).grid(row=0, column=1, padx=5, pady=7, sticky="ew")

        ctk.CTkButton(
            frame,
            text="BROWSE",
            width=90,
            command=self._browse_source,
        ).grid(row=0, column=2, padx=10, pady=7)

        ctk.CTkLabel(
            frame,
            text="DESTINATION",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=1, column=0, padx=12, pady=7, sticky="w")

        ctk.CTkEntry(
            frame,
            textvariable=self.destination_var,
        ).grid(row=1, column=1, padx=5, pady=7, sticky="ew")

        ctk.CTkButton(
            frame,
            text="BROWSE",
            width=90,
            command=self._browse_destination,
        ).grid(row=1, column=2, padx=10, pady=7)

        options = ctk.CTkFrame(frame, fg_color="transparent")
        options.grid(
            row=2,
            column=0,
            columnspan=3,
            padx=8,
            pady=8,
            sticky="ew",
        )

        options.grid_columnconfigure((1, 3, 5), weight=1)

        ctk.CTkLabel(
            options,
            text="OPERATION",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, padx=4)

        ctk.CTkOptionMenu(
            options,
            values=["COPY", "MOVE", "HARDLINK", "SYMLINK"],
            variable=self.operation_var,
            width=130,
        ).grid(row=0, column=1, padx=4, sticky="w")

        ctk.CTkLabel(
            options,
            text="WORKERS",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=2, padx=4)

        ctk.CTkOptionMenu(
            options,
            values=["1", "2", "4", "6", "8", "12", "16"],
            variable=self.workers_var,
            width=75,
        ).grid(row=0, column=3, padx=4, sticky="w")

        ctk.CTkCheckBox(
            options,
            text="SKIP SYSTEM FOLDERS",
            variable=self.skip_system_var,
        ).grid(row=0, column=4, padx=8)

        ctk.CTkCheckBox(
            options,
            text="GENERATE CSV",
            variable=self.generate_csv_var,
        ).grid(row=0, column=5, padx=8)

        ctk.CTkFrame(
            frame,
            height=1,
            fg_color=("gray80", "gray30"),
        ).grid(
            row=3,
            column=0,
            columnspan=3,
            padx=10,
            pady=4,
            sticky="ew",
        )

        ctk.CTkCheckBox(
            frame,
            text="ENABLE XXH3 DUPLICATE DETECTION (READ-ONLY)",
            variable=self.detect_duplicates_var,
            font=("Segoe UI", 10, "bold"),
        ).grid(
            row=4,
            column=0,
            columnspan=3,
            padx=12,
            pady=(5, 8),
            sticky="w",
        )

        filters = ctk.CTkFrame(frame, fg_color="transparent")
        filters.grid(
            row=5,
            column=0,
            columnspan=3,
            padx=8,
            pady=(0, 8),
            sticky="ew",
        )

        filters.grid_columnconfigure(1, weight=1)
        filters.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            filters,
            text="INCLUDE EXTENSIONS",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, padx=4)

        ctk.CTkEntry(
            filters,
            textvariable=self.include_var,
            placeholder_text="PDF, DOCX, XLSX (blank = all)",
        ).grid(row=0, column=1, padx=4, sticky="ew")

        ctk.CTkLabel(
            filters,
            text="EXCLUDE EXTENSIONS",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=2, padx=4)

        ctk.CTkEntry(
            filters,
            textvariable=self.exclude_var,
            placeholder_text="TMP, LOG, BAK",
        ).grid(row=0, column=3, padx=4, sticky="ew")

    def _build_processing_tab(self):
        tab = self.tabs.tab("PROCESSING")
        tab.grid_columnconfigure(0, weight=1)

        self.progress_panel = ProgressPanel(tab)
        self.progress_panel.pack(
            fill="x",
            padx=10,
            pady=10,
        )

        ctk.CTkLabel(
            tab,
            text=(
                "START: COPY, MOVE OR LINK | DRY RUN: PROJECTED AUDIT ONLY | "
                "XXH3: READ-ONLY DUPLICATE ANALYSIS"
            ),
            font=("Segoe UI", 10),
            text_color=("gray40", "gray70"),
            wraplength=900,
        ).pack(padx=10, pady=8, anchor="w")

    def _build_results_tab(self):
        tab = self.tabs.tab("RESULTS")
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        columns = ("extension", "count", "folder")

        self.results_tree = ttk.Treeview(
            tab,
            columns=columns,
            show="headings",
        )

        self.results_tree.heading("extension", text="EXTENSION")
        self.results_tree.heading("count", text="FILES PROCESSED")
        self.results_tree.heading("folder", text="DESTINATION FOLDER")

        self.results_tree.column("extension", width=150)
        self.results_tree.column("count", width=150, anchor="center")
        self.results_tree.column("folder", width=500)

        self.results_tree.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=10,
            pady=10,
        )

        scrollbar = ttk.Scrollbar(
            tab,
            orient="vertical",
            command=self.results_tree.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns", pady=10)
        self.results_tree.configure(yscrollcommand=scrollbar.set)

    def _build_log_tab(self):
        tab = self.tabs.tab("LOG")
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        self.log_text = ctk.CTkTextbox(
            tab,
            font=("Consolas", 10),
            wrap="none",
        )
        self.log_text.grid(
            row=0,
            column=0,
            padx=10,
            pady=10,
            sticky="nsew",
        )

    def _build_controls(self):
        frame = ctk.CTkFrame(self, corner_radius=10)
        frame.grid(
            row=3,
            column=0,
            padx=15,
            pady=(8, 15),
            sticky="ew",
        )
        frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.start_button = ctk.CTkButton(
            frame,
            text="START",
            height=38,
            font=("Segoe UI", 12, "bold"),
            command=self._start,
        )
        self.start_button.grid(
            row=0, column=0, padx=8, pady=10, sticky="ew"
        )

        self.dry_run_button = ctk.CTkButton(
            frame,
            text="DRY RUN",
            height=38,
            font=("Segoe UI", 12, "bold"),
            fg_color="#245A81",
            hover_color="#193F5C",
            command=self._start_dry_run,
        )
        self.dry_run_button.grid(
            row=0, column=1, padx=8, pady=10, sticky="ew"
        )

        self.pause_button = ctk.CTkButton(
            frame,
            text="PAUSE",
            height=38,
            fg_color="#245A81",
            hover_color="#193F5C",
            command=self._toggle_pause,
            state="disabled",
        )
        self.pause_button.grid(
            row=0, column=2, padx=8, pady=10, sticky="ew"
        )

        self.cancel_button = ctk.CTkButton(
            frame,
            text="CANCEL",
            height=38,
            fg_color="#A33B3B",
            hover_color="#7D2929",
            command=self._cancel,
            state="disabled",
        )
        self.cancel_button.grid(
            row=0, column=3, padx=8, pady=10, sticky="ew"
        )

        ctk.CTkButton(
            frame,
            text="OPEN DESTINATION",
            height=38,
            command=self._open_destination,
        ).grid(
            row=0, column=4, padx=8, pady=10, sticky="ew"
        )

    # --------------------------------------------------------
    # INPUTS
    # --------------------------------------------------------

    def _browse_source(self):
        selected = filedialog.askdirectory(
            title="SELECT SOURCE ROOT"
        )

        if selected:
            self.source_var.set(selected)
            source = Path(selected)

            self.destination_var.set(
                str(source.parent / f"{source.name}_By_Extension")
            )

    def _browse_destination(self):
        selected = filedialog.askdirectory(
            title="SELECT DESTINATION PARENT"
        )

        if selected:
            source_text = self.source_var.get().strip()

            if source_text:
                source = Path(source_text)
                self.destination_var.set(
                    str(Path(selected) / f"{source.name}_By_Extension")
                )
            else:
                self.destination_var.set(selected)

    @staticmethod
    def _parse_extensions(value: str) -> set[str]:
        return {
            item.strip().lstrip(".").upper()
            for item in value.replace(";", ",").split(",")
            if item.strip()
        }

    def _validate(self) -> tuple[Path, Path] | None:
        source_text = self.source_var.get().strip()
        destination_text = self.destination_var.get().strip()

        if not source_text or not destination_text:
            messagebox.showwarning(
                APP_NAME,
                "SELECT SOURCE AND DESTINATION FOLDERS.",
            )
            return None

        source = Path(source_text).expanduser()
        destination = Path(destination_text).expanduser()

        if not source.exists() or not source.is_dir():
            messagebox.showerror(
                APP_NAME,
                "THE SOURCE FOLDER DOES NOT EXIST.",
            )
            return None

        try:
            source_resolved = source.resolve()
            destination_resolved = destination.resolve()

            if (
                source_resolved == destination_resolved
                or is_relative_to(destination_resolved, source_resolved)
                or is_relative_to(source_resolved, destination_resolved)
            ):
                messagebox.showerror(
                    APP_NAME,
                    "SOURCE AND DESTINATION CANNOT BE THE SAME OR NESTED.",
                )
                return None

        except OSError as exc:
            messagebox.showerror(
                APP_NAME,
                f"PATH VALIDATION ERROR:\n{exc}",
            )
            return None

        operation = self.operation_var.get()

        if operation in {"HARDLINK", "SYMLINK"}:
            if not hasattr(os, "link") or not hasattr(os, "symlink"):
                messagebox.showerror(
                    APP_NAME,
                    "THE SELECTED LINK OPERATION IS NOT SUPPORTED.",
                )
                return None

        if Workbook is None:
            messagebox.showerror(
                APP_NAME,
                "OPENPYXL IS REQUIRED TO GENERATE THE EXCEL REPORT.",
            )
            return None

        if self.detect_duplicates_var.get() and xxhash is None:
            messagebox.showerror(
                APP_NAME,
                "XXHASH IS REQUIRED FOR DUPLICATE DETECTION.",
            )
            return None

        return source, destination

    # --------------------------------------------------------
    # EXECUTION
    # --------------------------------------------------------

    def _start(self):
        if self.is_running:
            return

        paths = self._validate()

        if not paths:
            return

        source, destination = paths

        try:
            destination.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(
                APP_NAME,
                f"COULD NOT CREATE DESTINATION:\n{exc}",
            )
            return

        include_extensions = self._parse_extensions(
            self.include_var.get()
        )
        exclude_extensions = self._parse_extensions(
            self.exclude_var.get()
        )

        self.cancel_event.clear()
        self.pause_event.clear()

        self.is_running = True
        self.is_paused = False
        self.current_mode = "PROCESSING"

        self.start_button.configure(state="disabled")
        self.dry_run_button.configure(state="disabled")
        self.pause_button.configure(state="normal", text="PAUSE")
        self.cancel_button.configure(state="normal")

        self.progress_panel.start_scanning()

        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        self.log_text.delete("1.0", "end")

        self._log(f"STARTING {APP_NAME} v{APP_VERSION}")
        self._log(f"SOURCE | {source}")
        self._log(f"DESTINATION | {destination}")
        self._log(f"OPERATION | {self.operation_var.get()}")
        self._log(f"WORKERS | {self.workers_var.get()}")
        self._log(
            "XXH3 DUPLICATE DETECTION | "
            f"{'ENABLED' if self.detect_duplicates_var.get() else 'DISABLED'}"
        )
        self._log("EXCEL REPORT | ENABLED")
        self.tabs.set("PROCESSING")

        self.database_path = (
            destination / ".extension_grouper_work.sqlite3"
        )

        # Ensure the report table exists even when duplicate detection
        # is disabled or the scan finds no files.
        db_connection = sqlite3.connect(self.database_path)
        try:
            db_connection.execute("""
                CREATE TABLE IF NOT EXISTS duplicates (
                    duplicate_group TEXT NOT NULL,
                    file_id INTEGER NOT NULL,
                    full_hash TEXT NOT NULL
                )
            """)
            db_connection.execute("DELETE FROM duplicates")
            db_connection.commit()
        finally:
            db_connection.close()

        excluded_dirs = set(DEFAULT_EXCLUDED_DIRS)

        scanner = FileScanner(
            source_root=source,
            destination_root=destination,
            excluded_dirs=excluded_dirs,
            include_extensions=include_extensions,
            exclude_extensions=exclude_extensions,
            skip_system=self.skip_system_var.get(),
            database_path=self.database_path,
            events=self.events,
            cancel_event=self.cancel_event,
            pause_event=self.pause_event,
        )

        settings = {
            "APP_NAME": APP_NAME,
            "APP_VERSION": APP_VERSION,
            "PYTHON_VERSION": sys.version.split()[0],
            "OPERATION": self.operation_var.get(),
            "WORKERS": self.workers_var.get(),
            "SKIP_SYSTEM_FOLDERS": self.skip_system_var.get(),
            "INCLUDE_EXTENSIONS": ", ".join(sorted(include_extensions)) or "ALL",
            "EXCLUDE_EXTENSIONS": ", ".join(sorted(exclude_extensions)) or "NONE",
            "XXH3_DUPLICATE_DETECTION": self.detect_duplicates_var.get(),
            "XXH3_ALGORITHM": "XXH3-64",
            "XXH3_PARTIAL_SAMPLE_BYTES": PARTIAL_SAMPLE_SIZE,
            "XXH3_FULL_HASH_CHUNK_BYTES": HASH_CHUNK_SIZE,
            "CSV_REPORT": self.generate_csv_var.get(),
            "EXCEL_REPORT": True,
            "MAX_PENDING_TASKS": int(self.workers_var.get()) * MAX_PENDING_FACTOR,
        }

        self.worker = ProcessingWorker(
            source_root=source,
            destination_root=destination,
            operation=self.operation_var.get(),
            scanner=scanner,
            database_path=self.database_path,
            events=self.events,
            cancel_event=self.cancel_event,
            pause_event=self.pause_event,
            workers=int(self.workers_var.get()),
            generate_csv=self.generate_csv_var.get(),
            detect_duplicates=self.detect_duplicates_var.get(),
            settings=settings,
        )

        self.worker.start()

    def _start_dry_run(self):
        if self.is_running:
            return

        paths = self._validate()
        if not paths:
            return

        source, destination = paths
        include_extensions = self._parse_extensions(self.include_var.get())
        exclude_extensions = self._parse_extensions(self.exclude_var.get())
        workers = int(self.workers_var.get())

        self.cancel_event.clear()
        self.pause_event.clear()
        self.is_running = True
        self.is_paused = False
        self.current_mode = "DRY_RUN"

        self.start_button.configure(state="disabled")
        self.dry_run_button.configure(state="disabled")
        self.pause_button.configure(state="normal", text="PAUSE")
        self.cancel_button.configure(state="normal")

        self.progress_panel.start_scanning()

        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.log_text.delete("1.0", "end")

        report_dir = source.parent / f"{source.name}_DRY_RUN_REPORTS"
        self.database_path = (
            Path(tempfile.gettempdir())
            / f"extension_grouper_dryrun_{uuid.uuid4().hex}.sqlite3"
        )

        self._log(f"STARTING {APP_NAME} v{APP_VERSION} | DRY RUN")
        self._log(f"SOURCE | {source}")
        self._log(f"PROJECTED DESTINATION | {destination}")
        self._log(f"REPORT DIRECTORY | {report_dir}")
        self._log(f"WORKERS | {workers}")
        self._log("MODE | READ-ONLY — NO FILE OPERATIONS")
        self._log(
            "XXH3 DUPLICATE DETECTION | "
            f"{'ENABLED' if self.detect_duplicates_var.get() else 'DISABLED'}"
        )
        self._log("EXCEL REPORT | ENABLED")
        self._log("DESTINATION TREE WILL NOT BE CREATED")
        self.tabs.set("PROCESSING")

        scanner = FileScanner(
            source_root=source,
            destination_root=destination,
            excluded_dirs=set(DEFAULT_EXCLUDED_DIRS),
            include_extensions=include_extensions,
            exclude_extensions=exclude_extensions,
            skip_system=self.skip_system_var.get(),
            database_path=self.database_path,
            events=self.events,
            cancel_event=self.cancel_event,
            pause_event=self.pause_event,
        )

        settings = {
            "MODE": "DRY RUN — READ ONLY",
            "APP_NAME": APP_NAME,
            "APP_VERSION": APP_VERSION,
            "PYTHON_VERSION": sys.version.split()[0],
            "OPERATION": self.operation_var.get(),
            "WORKERS": workers,
            "SKIP_SYSTEM_FOLDERS": self.skip_system_var.get(),
            "INCLUDE_EXTENSIONS": ", ".join(sorted(include_extensions)) or "ALL",
            "EXCLUDE_EXTENSIONS": ", ".join(sorted(exclude_extensions)) or "NONE",
            "XXH3_DUPLICATE_DETECTION": self.detect_duplicates_var.get(),
            "XXH3_ALGORITHM": "XXH3-64",
            "XXH3_PARTIAL_SAMPLE_BYTES": PARTIAL_SAMPLE_SIZE,
            "XXH3_FULL_HASH_CHUNK_BYTES": HASH_CHUNK_SIZE,
            "CSV_REPORT": self.generate_csv_var.get(),
            "EXCEL_REPORT": True,
            "MAX_PENDING_TASKS": workers * MAX_PENDING_FACTOR,
            "FILE_OPERATIONS_PERFORMED": False,
            "DESTINATION_TREE_CREATED": False,
        }

        self.worker = DryRunWorker(
            source_root=source,
            destination_root=destination,
            scanner=scanner,
            database_path=self.database_path,
            report_dir=report_dir,
            events=self.events,
            cancel_event=self.cancel_event,
            pause_event=self.pause_event,
            workers=workers,
            generate_csv=self.generate_csv_var.get(),
            detect_duplicates=self.detect_duplicates_var.get(),
            settings=settings,
        )
        self.worker.start()

    def _toggle_pause(self):
        if not self.is_running:
            return

        if not self.is_paused:
            self.pause_event.set()
            self.is_paused = True
            self.pause_button.configure(text="RESUME")
            self._log("PROCESS PAUSED")

        else:
            self.pause_event.clear()
            self.is_paused = False
            self.pause_button.configure(text="PAUSE")
            self._log("PROCESS RESUMED")

    def _cancel(self):
        if not self.is_running:
            return

        if messagebox.askyesno(
            APP_NAME,
            "CANCEL THE CURRENT OPERATION?",
        ):
            self.cancel_event.set()
            self.pause_event.clear()

            self.pause_button.configure(state="disabled")
            self.cancel_button.configure(state="disabled")

            self._log("CANCELLATION REQUESTED")

    # --------------------------------------------------------
    # EVENT HANDLING
    # --------------------------------------------------------

    def _poll_events(self):
        try:
            processed_events = 0

            while processed_events < 1000:
                event = self.events.get_nowait()
                processed_events += 1

                event_type = event.get("type")

                if event_type == "scan_progress":
                    self.progress_panel.update_scan(
                        event["files_found"],
                        event["total_size"],
                    )

                elif event_type == "scan_complete":
                    self.progress_panel.start_processing(
                        event["files_found"]
                    )

                    self._log(
                        f"SCAN COMPLETE | {event['files_found']:,} FILES"
                    )
                    self._log(
                        f"TOTAL SIZE | {format_bytes(event['total_size'])}"
                    )

                    if event["scan_errors"]:
                        self._log(
                            f"SCAN ERRORS | {event['scan_errors']:,}"
                        )

                elif event_type == "process_progress":
                    self.progress_panel.update_processing(event)

                elif event_type == "duplicate_progress":
                    self.progress_panel.update_duplicate(event)

                elif event_type == "stage":
                    self.progress_panel.set_stage(event["stage"])
                    self._log(f"STAGE | {event['stage']}")

                elif event_type == "log":
                    self._log(event["message"])

                elif event_type == "finished":
                    self._finish(
                        event.get("cancelled", False),
                        event.get("message", "Finished."),
                        event,
                    )

                elif event_type == "fatal_error":
                    self._log("FATAL ERROR")
                    self._log(event["message"])
                    self._log(event["traceback"])

                    messagebox.showerror(
                        APP_NAME,
                        event["message"],
                    )

                    self._finish(True, "FAILED", event)

        except queue.Empty:
            pass

        if not self.closing:
            self.after(UI_POLL_INTERVAL, self._poll_events)

    def _finish(
        self,
        cancelled: bool,
        message: str,
        data: dict,
    ):
        # Do not remove the SQLite database while the worker still
        # owns an open connection.
        if self.worker and self.worker.is_alive():
            self.pending_finish = (cancelled, message, data)
            self.after(100, self._retry_finish)
            return

        self.pending_finish = None
        self.is_running = False
        self.is_paused = False
        self.current_mode = "IDLE"

        self.pause_event.clear()

        self.start_button.configure(state="normal")
        self.dry_run_button.configure(state="normal")
        self.pause_button.configure(
            state="disabled",
            text="PAUSE",
        )
        self.cancel_button.configure(state="disabled")

        self.progress_panel.finish(
            "CANCELLED" if cancelled else "COMPLETED"
        )

        extension_counts = data.get("extension_counts", {})

        for extension, count in sorted(extension_counts.items()):
            folder = (
                str(Path(self.destination_var.get()) / extension)
                if self.destination_var.get()
                else ""
            )

            self.results_tree.insert(
                "",
                "end",
                values=(extension, f"{count:,}", folder),
            )

        self._log(message)

        if data.get("report_path"):
            self._log(f"EXCEL REPORT | {data['report_path']}")
        if data.get("report_dir"):
            self._log(f"REPORT DIRECTORY | {data['report_dir']}")

        if "processed" in data:
            self._log(f"PROCESSED | {data['processed']:,}")
            self._log(f"SUCCESSFUL | {data['succeeded']:,}")
            self._log(f"FAILED | {data['failed']:,}")
            self._log(
                f"PROCESSED SIZE | {format_bytes(data['processed_size'])}"
            )

        duplicate_metrics = data.get("duplicate_metrics", {})

        if duplicate_metrics:
            self._log("---------------- XXH3 ----------------")
            self._log(
                "FILES CONSIDERED | "
                f"{duplicate_metrics.get('files_considered', 0):,}"
            )
            self._log(
                "UNIQUE-SIZE FILES SKIPPED | "
                f"{duplicate_metrics.get('unique_size_skipped', 0):,}"
            )
            self._log(
                "PARTIAL HASHES | "
                f"{duplicate_metrics.get('partial_hashes', 0):,}"
            )
            self._log(
                "FULL HASHES | "
                f"{duplicate_metrics.get('full_hashes', 0):,}"
            )
            self._log(
                "DUPLICATE GROUPS | "
                f"{duplicate_metrics.get('duplicate_groups', 0):,}"
            )
            self._log(
                "DUPLICATE FILES | "
                f"{duplicate_metrics.get('duplicate_files', 0):,}"
            )
            self._log(
                "HASH ERRORS | "
                f"{duplicate_metrics.get('errors', 0):,}"
            )
            self._log(
                "HASH DURATION | "
                f"{format_duration(duplicate_metrics.get('duration', 0))}"
            )
            self._log(
                "FULL-HASH THROUGHPUT | "
                f"{duplicate_metrics.get('throughput', 0):.2f} files/sec"
            )

        self._log("----------------------------------------------")

        if self.database_path:
            try:
                self.database_path.unlink(missing_ok=True)
            except OSError as exc:
                self._log(
                    f"WARNING | COULD NOT REMOVE TEMP DATABASE | {exc}"
                )

        if not cancelled:
            self.tabs.set("RESULTS")

        if self.closing:
            self.destroy()

    def _retry_finish(self):
        if self.worker and self.worker.is_alive():
            self.after(100, self._retry_finish)
            return

        if self.pending_finish:
            cancelled, message, data = self.pending_finish
            self._finish(cancelled, message, data)

    # --------------------------------------------------------
    # UTILITIES
    # --------------------------------------------------------

    def _log(self, message: str):
        timestamp = datetime.now().strftime("%H:%M:%S")

        self.log_text.insert(
            "end",
            f"[{timestamp}] {message}\n",
        )
        self.log_text.see("end")

    def _open_destination(self):
        destination = self.destination_var.get().strip()

        if not destination:
            return

        path = Path(destination)

        if not path.exists():
            messagebox.showinfo(
                APP_NAME,
                "THE DESTINATION FOLDER DOES NOT EXIST YET.",
            )
            return

        try:
            if sys.platform == "win32":
                os.startfile(str(path))
            elif sys.platform == "darwin":
                os.system(f'open "{path}"')
            else:
                os.system(f'xdg-open "{path}"')

        except Exception as exc:
            messagebox.showerror(APP_NAME, str(exc))

    def _on_close(self):
        if self.is_running:
            if not messagebox.askyesno(
                APP_NAME,
                "AN OPERATION IS RUNNING. CANCEL AND EXIT AFTER IT STOPS?",
            ):
                return

            self.closing = True
            self.cancel_event.set()
            self.pause_event.clear()

            self.pause_button.configure(state="disabled")
            self.cancel_button.configure(state="disabled")

            self._log("CANCELLATION REQUESTED | WAITING FOR WORKER")
            self.after(100, self._wait_before_close)
            return

        self.destroy()

    def _wait_before_close(self):
        if self.worker and self.worker.is_alive():
            self.after(100, self._wait_before_close)
            return

        if self.pending_finish:
            cancelled, message, data = self.pending_finish
            self._finish(cancelled, message, data)
        else:
            self.destroy()


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

def main():
    try:
        if Workbook is None:
            raise RuntimeError(
                "Missing dependency: openpyxl\n"
                "Install with: py -3.13 -m pip install openpyxl"
            )

        app = ExtensionGrouperApp()
        app.mainloop()

    except Exception:
        error = traceback.format_exc()

        try:
            with open(
                "EXTENSION_GROUPER_CRASH.log",
                "a",
                encoding="utf-8",
            ) as file:
                file.write(
                    f"\n\n{datetime.now().isoformat()}\n{error}"
                )
        except OSError:
            pass

        try:
            messagebox.showerror(
                APP_NAME,
                "APPLICATION ERROR:\n\n" + error,
            )
        except Exception:
            print(error)

        try:
            input("\nPress ENTER to close...")
        except EOFError:
            pass


if __name__ == "__main__":
    main()