
# ============================================================
# EXTENSION GROUPER
# Recursive OneDrive Files On-Demand organizer
# ============================================================
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# VERSION: 1.4.0
# PYTHON: 3.10+
# ============================================================

from __future__ import annotations

import csv
import ctypes
import os
import queue
import sqlite3
import sys
import threading
import time
import traceback

from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import customtkinter as ctk
from tkinter import filedialog, messagebox, ttk

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None


# ============================================================
# CONFIGURATION
# ============================================================

APP_NAME = "EXTENSION GROUPER"
APP_VERSION = "1.4.0"

NO_EXTENSION_FOLDER = "_NO_EXTENSION"
REPORT_FOLDER = "_REPORTS"

BATCH_SIZE = 500
UI_POLL_INTERVAL = 100
MAX_PENDING_FACTOR = 2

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

# Windows FILE_ATTRIBUTE constants.
FILE_ATTRIBUTE_DIRECTORY = 0x10
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

FILE_ATTRIBUTE_OFFLINE = 0x1000
FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x40000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x400000

FILE_ATTRIBUTE_PINNED = 0x80000
FILE_ATTRIBUTE_UNPINNED = 0x100000

AUDIT_COLUMNS = [
    "SOURCE",
    "DESTINATION",
    "EXTENSION",
    "SIZE_BYTES",
    "SOURCE_CLOUD_STATE",
    "DESTINATION_CLOUD_STATE",
    "STATUS",
    "MESSAGE",
]

SETTINGS_COLUMNS = ["SETTING", "VALUE"]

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
    cloud_state: str


@dataclass(slots=True)
class FileResult:
    source: str
    destination: str
    extension: str
    size: int
    source_cloud_state: str
    destination_cloud_state: str
    status: str
    message: str = ""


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


def wait_if_paused(pause_event, cancel_event):
    while pause_event.is_set() and not cancel_event.is_set():
        time.sleep(0.15)


def unique_candidate(folder: Path, filename: str, index: int) -> Path:
    if index == 0:
        return folder / filename

    original = Path(filename)

    return folder / (
        f"{original.stem} ({index}){original.suffix}"
    )


def bounded_results(executor, function, iterable, workers, cancel_event):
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
# WINDOWS CLOUD FILE ATTRIBUTES
# ============================================================

class CloudFileInspector:
    """
    Reads Windows file attributes without opening file content.

    Attribute retrieval does not intentionally hydrate placeholders.
    """

    @staticmethod
    def get_attributes(path: Path) -> int:

        if sys.platform != "win32":
            raise OSError(
                "Files On-Demand inspection requires Windows."
            )

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        kernel32.GetFileAttributesW.argtypes = [
            ctypes.c_wchar_p
        ]

        kernel32.GetFileAttributesW.restype = ctypes.c_uint32

        attributes = kernel32.GetFileAttributesW(str(path))

        if attributes == 0xFFFFFFFF:
            error = ctypes.get_last_error()

            raise ctypes.WinError(error)

        return attributes

    @classmethod
    def get_state(cls, path: Path) -> str:

        attributes = cls.get_attributes(path)

        recall_open = bool(
            attributes & FILE_ATTRIBUTE_RECALL_ON_OPEN
        )

        recall_data = bool(
            attributes & FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        )

        offline = bool(
            attributes & FILE_ATTRIBUTE_OFFLINE
        )

        pinned = bool(
            attributes & FILE_ATTRIBUTE_PINNED
        )

        unpinned = bool(
            attributes & FILE_ATTRIBUTE_UNPINNED
        )

        if recall_open or recall_data or offline:
            return "ONLINE_ONLY"

        if pinned:
            return "PINNED_LOCAL"

        if unpinned:
            return "UNPINNED_LOCAL"

        return "LOCAL_OR_UNSPECIFIED"

    @classmethod
    def verify_move(
        cls,
        source_state: str,
        destination: Path,
    ) -> tuple[str, str]:

        destination_state = cls.get_state(destination)

        if source_state == "ONLINE_ONLY":
            if destination_state != "ONLINE_ONLY":
                return destination_state, (
                    "WARNING: Online-only state could not be confirmed."
                )

        return destination_state, "Cloud attributes inspected."


# ============================================================
# ONEDRIVE LOCATION VALIDATION
# ============================================================

class OneDriveValidator:

    @staticmethod
    def known_roots() -> list[Path]:

        roots = []

        for variable in (
            "OneDrive",
            "OneDriveConsumer",
            "OneDriveCommercial",
        ):
            value = os.environ.get(variable)

            if value:
                path = Path(value)

                if path.exists():
                    roots.append(path.resolve())

        return roots

    @classmethod
    def find_root(cls, path: Path) -> Path | None:

        try:
            resolved = path.resolve()
        except OSError:
            return None

        for root in cls.known_roots():

            if is_relative_to(resolved, root):
                return root

        return None

    @classmethod
    def validate(
        cls,
        source: Path,
        destination: Path,
    ) -> tuple[bool, str]:

        source_root = cls.find_root(source)
        destination_root = cls.find_root(destination)

        if source_root is None:
            return False, (
                "SOURCE IS NOT INSIDE A DETECTED ONEDRIVE ROOT."
            )

        if destination_root is None:
            return False, (
                "DESTINATION IS NOT INSIDE A DETECTED ONEDRIVE ROOT."
            )

        if os.path.normcase(str(source_root)) != os.path.normcase(
            str(destination_root)
        ):
            return False, (
                "SOURCE AND DESTINATION MUST USE THE SAME "
                "ONEDRIVE ROOT."
            )

        if source.stat().st_dev != destination.parent.stat().st_dev:
            return False, (
                "SOURCE AND DESTINATION MUST USE THE SAME VOLUME."
            )

        return True, str(source_root)


# ============================================================
# FILE SCANNER
# ============================================================

class FileScanner:

    def __init__(
        self,
        source_root: Path,
        destination_root: Path,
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

        if (
            self.skip_system
            and directory.name.upper() in DEFAULT_EXCLUDED_DIRS
        ):
            return True

        try:
            resolved = directory.resolve()
            destination = self.destination_root.resolve()

            if (
                resolved == destination
                or is_relative_to(resolved, destination)
            ):
                return True

        except OSError:
            return True

        return False

    def _extension_allowed(self, extension: str) -> bool:

        if (
            self.include_extensions
            and extension not in self.include_extensions
        ):
            return False

        if extension in self.exclude_extensions:
            return False

        return True

    def scan(self):

        connection = sqlite3.connect(self.database_path)

        try:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    cloud_state TEXT NOT NULL
                )
            """)

            connection.execute("DELETE FROM files")

            cursor = connection.cursor()
            pending = []

            for current_root, directories, filenames in os.walk(
                self.source_root,
                topdown=True,
                followlinks=False,
            ):

                if self.cancel_event.is_set():
                    break

                wait_if_paused(
                    self.pause_event,
                    self.cancel_event,
                )

                if self.cancel_event.is_set():
                    break

                current_path = Path(current_root)

                # Never descend into the output directory.
                directories[:] = [
                    name
                    for name in directories
                    if not self._is_excluded_directory(
                        current_path / name
                    )
                ]

                for filename in filenames:

                    if self.cancel_event.is_set():
                        break

                    wait_if_paused(
                        self.pause_event,
                        self.cancel_event,
                    )

                    if self.cancel_event.is_set():
                        break

                    source = current_path / filename

                    try:

                        attributes = CloudFileInspector.get_attributes(
                            source
                        )

                        if attributes & FILE_ATTRIBUTE_DIRECTORY:
                            continue

                        if attributes & FILE_ATTRIBUTE_REPARSE_POINT:
                            # Do not process arbitrary reparse points.
                            if not (
                                attributes
                                & FILE_ATTRIBUTE_OFFLINE
                            ):
                                continue

                        extension = safe_extension(source)

                        if not self._extension_allowed(extension):
                            continue

                        # Metadata only. Never open the file.
                        size = source.stat(
                            follow_symlinks=False
                        ).st_size

                        cloud_state = CloudFileInspector.get_state(
                            source
                        )

                        pending.append((
                            str(source),
                            extension,
                            size,
                            cloud_state,
                        ))

                        self.files_found += 1
                        self.total_size += size

                        if len(pending) >= BATCH_SIZE:

                            cursor.executemany(
                                """
                                INSERT INTO files
                                (source, extension, size, cloud_state)
                                VALUES (?, ?, ?, ?)
                                """,
                                pending,
                            )

                            connection.commit()
                            pending.clear()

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
                            "message": (
                                f"SCAN ERROR | {source} | {exc}"
                            ),
                        })

            if pending:

                cursor.executemany(
                    """
                    INSERT INTO files
                    (source, extension, size, cloud_state)
                    VALUES (?, ?, ?, ?)
                    """,
                    pending,
                )

                connection.commit()

            return (
                self.files_found,
                self.total_size,
                self.errors,
            )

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
        expected_cloud_state: str,
    ) -> tuple[Path, str, str]:

        if not source.exists():
            raise FileNotFoundError(str(source))

        # Recheck immediately before moving.
        current_state = CloudFileInspector.get_state(source)

        if current_state != expected_cloud_state:
            raise RuntimeError(
                "FILE CLOUD STATE CHANGED AFTER SCANNING: "
                f"{expected_cloud_state} -> {current_state}"
            )

        destination_folder.mkdir(
            parents=True,
            exist_ok=True,
        )

        for index in range(100000):

            destination = unique_candidate(
                destination_folder,
                source.name,
                index,
            )

            try:

                # Same-volume rename. No explicit file-content copy.
                os.rename(source, destination)

                destination_state, verification_message = (
                    CloudFileInspector.verify_move(
                        expected_cloud_state,
                        destination,
                    )
                )

                return (
                    destination,
                    destination_state,
                    verification_message,
                )

            except FileExistsError:
                continue

        raise FileExistsError(
            f"Could not allocate destination for {source.name}"
        )


# ============================================================
# REPORT GENERATION
# ============================================================

class ReportGenerator:

    def __init__(
        self,
        database_path: Path,
        destination_root: Path,
        settings: dict,
        generate_csv: bool,
        events: queue.Queue,
    ):

        self.database_path = database_path
        self.destination_root = destination_root
        self.settings = settings
        self.generate_csv = generate_csv
        self.events = events

        self.report_dir = destination_root / REPORT_FOLDER

        self.timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

    def _rows(self):

        connection = sqlite3.connect(self.database_path)

        try:

            yield from connection.execute("""
                SELECT source,
                       destination,
                       extension,
                       size,
                       source_cloud_state,
                       destination_cloud_state,
                       status,
                       message
                FROM audit
                ORDER BY id
            """)

        finally:
            connection.close()

    def write_csv(self):

        if not self.generate_csv:
            return None

        self.report_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = self.report_dir / (
            f"EXTENSION_GROUPER_{self.timestamp}.csv"
        )

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as file:

            writer = csv.writer(file)
            writer.writerow(AUDIT_COLUMNS)

            for row in self._rows():
                writer.writerow(row)

        self.events.put({
            "type": "log",
            "message": f"CSV REPORT | {path}",
        })

        return path

    def write_excel(self):

        if Workbook is None:
            raise RuntimeError("openpyxl is required.")

        self.report_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = self.report_dir / (
            f"EXTENSION_GROUPER_{self.timestamp}.xlsx"
        )

        workbook = Workbook(write_only=True)

        audit_sheet = workbook.create_sheet("AUDIT")
        settings_sheet = workbook.create_sheet("SETTINGS")
        summary_sheet = workbook.create_sheet("SUMMARY")

        audit_sheet.append(AUDIT_COLUMNS)
        settings_sheet.append(SETTINGS_COLUMNS)

        for key, value in self.settings.items():
            settings_sheet.append([
                key,
                str(value),
            ])

        summary_sheet.append([
            "EXTENSION",
            "FILES",
            "TOTAL_SIZE_BYTES",
            "TOTAL_SIZE",
        ])

        connection = sqlite3.connect(self.database_path)

        try:

            cursor = connection.execute("""
                SELECT source,
                       destination,
                       extension,
                       size,
                       source_cloud_state,
                       destination_cloud_state,
                       status,
                       message
                FROM audit
                ORDER BY id
            """)

            for row in cursor:
                audit_sheet.append(list(row))

            summary = connection.execute("""
                SELECT extension,
                       COUNT(*),
                       SUM(size)
                FROM audit
                WHERE status = 'SUCCESS'
                GROUP BY extension
                ORDER BY extension
            """)

            for extension, count, size in summary:

                summary_sheet.append([
                    extension,
                    count,
                    size,
                    format_bytes(size),
                ])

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
        source_root,
        destination_root,
        scanner,
        database_path,
        events,
        cancel_event,
        pause_event,
        workers,
        generate_csv,
        settings,
    ):

        super().__init__(daemon=True)

        self.source_root = source_root
        self.destination_root = destination_root

        self.scanner = scanner
        self.database_path = database_path
        self.events = events

        self.cancel_event = cancel_event
        self.pause_event = pause_event

        self.workers = workers
        self.generate_csv = generate_csv
        self.settings = settings

        self.started_at = None

        self.processed = 0
        self.succeeded = 0
        self.failed = 0

        self.processed_size = 0

        self.extension_counts = {}

    def _process_one(self, record):

        source = Path(record.source)

        destination_folder = (
            self.destination_root / record.extension
        )

        if self.cancel_event.is_set():

            return FileResult(
                str(source),
                "",
                record.extension,
                record.size,
                record.cloud_state,
                "",
                "CANCELLED",
                "Cancelled before operation.",
            )

        try:

            destination, destination_state, verification = (
                FileOperations.execute(
                    source,
                    destination_folder,
                    record.cloud_state,
                )
            )

            status = "SUCCESS"

            if (
                record.cloud_state == "ONLINE_ONLY"
                and destination_state != "ONLINE_ONLY"
            ):
                status = "VERIFY_WARNING"

            return FileResult(
                str(source),
                str(destination),
                record.extension,
                record.size,
                record.cloud_state,
                destination_state,
                status,
                verification,
            )

        except Exception as exc:

            return FileResult(
                str(source),
                "",
                record.extension,
                record.size,
                record.cloud_state,
                "",
                "FAILED",
                str(exc),
            )

    def _emit_progress(self, current_file=""):

        elapsed = time.monotonic() - self.started_at

        speed = (
            self.processed / elapsed
            if elapsed > 0 else 0
        )

        remaining = max(
            0,
            self.scanner.files_found - self.processed,
        )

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

    def run(self):

        self.started_at = time.monotonic()

        connection = None

        try:

            connection = sqlite3.connect(
                self.database_path
            )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    source_cloud_state TEXT NOT NULL,
                    destination_cloud_state TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL
                )
            """)

            connection.execute("DELETE FROM audit")
            connection.commit()

            self.events.put({
                "type": "stage",
                "stage": "SCANNING METADATA",
            })

            scan_count, total_size, scan_errors = (
                self.scanner.scan()
            )

            if self.cancel_event.is_set():

                self.events.put({
                    "type": "finished",
                    "cancelled": True,
                    "message": "Cancelled during scanning.",
                })

                return

            self.events.put({
                "type": "scan_complete",
                "files_found": scan_count,
                "total_size": total_size,
                "scan_errors": scan_errors,
            })

            cursor = connection.execute("""
                SELECT source, extension, size, cloud_state
                FROM files
                ORDER BY id
            """)

            records = (
                FileRecord(
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                )
                for row in cursor
            )

            self.events.put({
                "type": "stage",
                "stage": "MOVING FILES",
            })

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

                    connection.execute(
                        """
                        INSERT INTO audit
                        (
                            source,
                            destination,
                            extension,
                            size,
                            source_cloud_state,
                            destination_cloud_state,
                            status,
                            message
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            result.source,
                            result.destination,
                            result.extension,
                            result.size,
                            result.source_cloud_state,
                            result.destination_cloud_state,
                            result.status,
                            result.message,
                        ),
                    )

                    self.processed += 1
                    self.processed_size += result.size

                    if result.status == "SUCCESS":

                        self.succeeded += 1

                        self.extension_counts[result.extension] = (
                            self.extension_counts.get(
                                result.extension,
                                0,
                            ) + 1
                        )

                    elif result.status == "VERIFY_WARNING":

                        self.failed += 1

                        self.events.put({
                            "type": "log",
                            "message": (
                                "CLOUD STATE WARNING | "
                                f"{result.destination} | "
                                f"{result.message}"
                            ),
                        })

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

                    wait_if_paused(
                        self.pause_event,
                        self.cancel_event,
                    )

            connection.commit()

            cancelled = self.cancel_event.is_set()

            if not cancelled:

                self.events.put({
                    "type": "stage",
                    "stage": "GENERATING REPORTS",
                })

                report_settings = dict(self.settings)

                report_settings.update({
                    "SOURCE_ROOT": str(self.source_root),
                    "DESTINATION_ROOT": str(self.destination_root),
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
# PROGRESS PANEL
# ============================================================

class ProgressPanel(ctk.CTkFrame):

    def __init__(self, master):

        super().__init__(master, corner_radius=12)

        self.grid_columnconfigure(
            (0, 1, 2, 3),
            weight=1,
        )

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

        self.progress = ctk.CTkProgressBar(
            self,
            height=15,
        )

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

            card = ctk.CTkFrame(
                self,
                corner_radius=8,
            )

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
            ).pack(
                padx=8,
                pady=(8, 2),
            )

            label = ctk.CTkLabel(
                card,
                text=value,
                font=("Segoe UI", 14, "bold"),
            )

            label.pack(
                padx=8,
                pady=(0, 8),
            )

            self.values[name] = label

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

    def set_value(self, name, value):

        if name in self.values:
            self.values[name].configure(text=value)

    def start_scanning(self):

        self.progress.configure(mode="indeterminate")
        self.progress.start()

        self.stage_label.configure(
            text="SCANNING ONEDRIVE METADATA"
        )

        self.percentage_label.configure(
            text="DISCOVERING FILES..."
        )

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

        self.current_file_label.configure(
            text="CURRENT FILE: --"
        )

        self.detail_label.configure(text="")

    def update_scan(self, found, total_size):

        self.set_value("FOUND", f"{found:,}")

        self.stage_label.configure(
            text=f"SCANNING | {found:,} FILES"
        )

        self.detail_label.configure(
            text=f"DISCOVERED SIZE: {format_bytes(total_size)}"
        )

    def start_processing(self, total):

        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(0)

        self.stage_label.configure(
            text=f"MOVING | {total:,} FILES"
        )

        self.percentage_label.configure(
            text=f"0.0% | 0 OF {total:,} FILES"
        )

    def update_processing(self, data):

        total = data["total"]
        processed = data["processed"]
        percentage = data["percentage"]

        self.progress.set(
            min(1.0, max(0.0, percentage / 100))
        )

        self.stage_label.configure(
            text=f"MOVING | {percentage:.1f}%"
        )

        self.percentage_label.configure(
            text=(
                f"{percentage:.1f}% | "
                f"{processed:,} OF {total:,} FILES"
            )
        )

        self.set_value("FOUND", f"{total:,}")
        self.set_value("PROCESSED", f"{processed:,}")
        self.set_value("PENDING", f"{data['pending']:,}")
        self.set_value("FAILED", f"{data['failed']:,}")
        self.set_value("SUCCESSFUL", f"{data['succeeded']:,}")

        self.set_value(
            "SPEED",
            f"{data['speed']:.2f} files/sec",
        )

        self.set_value(
            "ELAPSED",
            format_duration(data["elapsed"]),
        )

        self.set_value(
            "ETA",
            format_duration(data["eta"]),
        )

        current = data.get("current_file", "")

        self.current_file_label.configure(
            text=(
                "CURRENT FILE: "
                f"{Path(current).name if current else '--'}"
            )
        )

    def set_stage(self, stage):

        self.progress.stop()
        self.progress.configure(mode="indeterminate")
        self.progress.start()

        self.stage_label.configure(text=stage.upper())
        self.percentage_label.configure(text=stage.upper())

    def finish(self, message):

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

        self.title(
            f"{APP_NAME} | v{APP_VERSION}"
        )

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        width = min(1080, max(850, screen_width - 80))
        height = min(800, max(650, screen_height - 100))

        self.geometry(f"{width}x{height}")
        self.minsize(820, 620)

        self.source_var = ctk.StringVar()
        self.destination_var = ctk.StringVar()

        self.workers_var = ctk.StringVar(value="4")

        self.include_var = ctk.StringVar()
        self.exclude_var = ctk.StringVar()

        self.skip_system_var = ctk.BooleanVar(value=True)
        self.generate_csv_var = ctk.BooleanVar(value=True)

        self.events = queue.Queue()

        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()

        self.worker = None
        self.database_path = None

        self.is_running = False
        self.is_paused = False
        self.closing = False
        self.pending_finish = None

        self._build_ui()

        self.after(
            UI_POLL_INTERVAL,
            self._poll_events,
        )

        self.protocol(
            "WM_DELETE_WINDOW",
            self._on_close,
        )

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def _build_ui(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(
            self,
            corner_radius=10,
        )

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
                "ONEDRIVE FILES ON-DEMAND | "
                "CLOUD-SAFE METADATA MODE"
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

        self.tabs = ctk.CTkTabview(
            self,
            corner_radius=10,
        )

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

        frame = ctk.CTkFrame(
            self,
            corner_radius=10,
        )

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
        ).grid(
            row=0,
            column=0,
            padx=12,
            pady=7,
            sticky="w",
        )

        ctk.CTkEntry(
            frame,
            textvariable=self.source_var,
        ).grid(
            row=0,
            column=1,
            padx=5,
            pady=7,
            sticky="ew",
        )

        ctk.CTkButton(
            frame,
            text="BROWSE",
            width=90,
            command=self._browse_source,
        ).grid(
            row=0,
            column=2,
            padx=10,
            pady=7,
        )

        ctk.CTkLabel(
            frame,
            text="DESTINATION",
            font=("Segoe UI", 10, "bold"),
        ).grid(
            row=1,
            column=0,
            padx=12,
            pady=7,
            sticky="w",
        )

        ctk.CTkEntry(
            frame,
            textvariable=self.destination_var,
        ).grid(
            row=1,
            column=1,
            padx=5,
            pady=7,
            sticky="ew",
        )

        ctk.CTkButton(
            frame,
            text="BROWSE",
            width=90,
            command=self._browse_destination,
        ).grid(
            row=1,
            column=2,
            padx=10,
            pady=7,
        )

        options = ctk.CTkFrame(
            frame,
            fg_color="transparent",
        )

        options.grid(
            row=2,
            column=0,
            columnspan=3,
            padx=8,
            pady=8,
            sticky="ew",
        )

        options.grid_columnconfigure(
            (1, 3, 5),
            weight=1,
        )

        ctk.CTkLabel(
            options,
            text="OPERATION",
            font=("Segoe UI", 10, "bold"),
        ).grid(
            row=0,
            column=0,
            padx=4,
        )

        ctk.CTkLabel(
            options,
            text="MOVE ONLY",
            font=("Segoe UI", 11, "bold"),
            text_color="#3984D6",
        ).grid(
            row=0,
            column=1,
            padx=4,
            sticky="w",
        )

        ctk.CTkLabel(
            options,
            text="WORKERS",
            font=("Segoe UI", 10, "bold"),
        ).grid(
            row=0,
            column=2,
            padx=4,
        )

        ctk.CTkOptionMenu(
            options,
            values=["1", "2", "4", "6", "8"],
            variable=self.workers_var,
            width=75,
        ).grid(
            row=0,
            column=3,
            padx=4,
            sticky="w",
        )

        ctk.CTkCheckBox(
            options,
            text="SKIP SYSTEM FOLDERS",
            variable=self.skip_system_var,
        ).grid(
            row=0,
            column=4,
            padx=8,
        )

        ctk.CTkCheckBox(
            options,
            text="GENERATE CSV",
            variable=self.generate_csv_var,
        ).grid(
            row=0,
            column=5,
            padx=8,
        )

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

        ctk.CTkLabel(
            frame,
            text=(
                "CLOUD-SAFE MODE | NO FILE CONTENT READING | "
                "NO COPY | NO HASHING"
            ),
            font=("Segoe UI", 10, "bold"),
            text_color=("gray35", "#78B5E8"),
        ).grid(
            row=4,
            column=0,
            columnspan=3,
            padx=12,
            pady=8,
            sticky="w",
        )

        filters = ctk.CTkFrame(
            frame,
            fg_color="transparent",
        )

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
        ).grid(
            row=0,
            column=0,
            padx=4,
        )

        ctk.CTkEntry(
            filters,
            textvariable=self.include_var,
            placeholder_text="PDF, DOCX, XLSX (blank = all)",
        ).grid(
            row=0,
            column=1,
            padx=4,
            sticky="ew",
        )

        ctk.CTkLabel(
            filters,
            text="EXCLUDE EXTENSIONS",
            font=("Segoe UI", 9, "bold"),
        ).grid(
            row=0,
            column=2,
            padx=4,
        )

        ctk.CTkEntry(
            filters,
            textvariable=self.exclude_var,
            placeholder_text="TMP, LOG, BAK",
        ).grid(
            row=0,
            column=3,
            padx=4,
            sticky="ew",
        )

    def _build_processing_tab(self):

        tab = self.tabs.tab("PROCESSING")

        self.progress_panel = ProgressPanel(tab)

        self.progress_panel.pack(
            fill="x",
            padx=10,
            pady=10,
        )

        ctk.CTkLabel(
            tab,
            text=(
                "METADATA SCAN | SAME-ONEDRIVE MOVE | "
                "NO CONTENT DOWNLOAD INTENDED"
            ),
            font=("Segoe UI", 10),
            text_color=("gray40", "gray70"),
            wraplength=900,
        ).pack(
            padx=10,
            pady=8,
            anchor="w",
        )

    def _build_results_tab(self):

        tab = self.tabs.tab("RESULTS")

        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=1)

        columns = (
            "extension",
            "count",
            "folder",
        )

        self.results_tree = ttk.Treeview(
            tab,
            columns=columns,
            show="headings",
        )

        self.results_tree.heading(
            "extension",
            text="EXTENSION",
        )

        self.results_tree.heading(
            "count",
            text="FILES PROCESSED",
        )

        self.results_tree.heading(
            "folder",
            text="DESTINATION FOLDER",
        )

        self.results_tree.column(
            "extension",
            width=150,
        )

        self.results_tree.column(
            "count",
            width=150,
            anchor="center",
        )

        self.results_tree.column(
            "folder",
            width=500,
        )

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

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
            pady=10,
        )

        self.results_tree.configure(
            yscrollcommand=scrollbar.set,
        )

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

        frame = ctk.CTkFrame(
            self,
            corner_radius=10,
        )

        frame.grid(
            row=3,
            column=0,
            padx=15,
            pady=(8, 15),
            sticky="ew",
        )

        frame.grid_columnconfigure(
            (0, 1, 2, 3),
            weight=1,
        )

        self.start_button = ctk.CTkButton(
            frame,
            text="START",
            height=38,
            font=("Segoe UI", 12, "bold"),
            command=self._start,
        )

        self.start_button.grid(
            row=0,
            column=0,
            padx=8,
            pady=10,
            sticky="ew",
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
            row=0,
            column=1,
            padx=8,
            pady=10,
            sticky="ew",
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
            row=0,
            column=2,
            padx=8,
            pady=10,
            sticky="ew",
        )

        ctk.CTkButton(
            frame,
            text="OPEN DESTINATION",
            height=38,
            command=self._open_destination,
        ).grid(
            row=0,
            column=3,
            padx=8,
            pady=10,
            sticky="ew",
        )

    # --------------------------------------------------------
    # INPUTS
    # --------------------------------------------------------

    def _browse_source(self):

        selected = filedialog.askdirectory(
            title="SELECT ONEDRIVE SOURCE ROOT"
        )

        if selected:

            self.source_var.set(selected)

            source = Path(selected)

            self.destination_var.set(
                str(source / "FILE EXTENSION GROUPING")
            )

    def _browse_destination(self):

        selected = filedialog.askdirectory(
            title="SELECT ONEDRIVE DESTINATION PARENT"
        )

        if selected:

            self.destination_var.set(
                str(Path(selected) / "FILE EXTENSION GROUPING")
            )

    @staticmethod
    def _parse_extensions(value):

        return {
            item.strip().lstrip(".").upper()
            for item in value.replace(";", ",").split(",")
            if item.strip()
        }

    def _validate(self):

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

        if source.resolve() == destination.resolve():

            messagebox.showerror(
                APP_NAME,
                "SOURCE AND DESTINATION CANNOT BE IDENTICAL.",
            )

            return None

        if is_relative_to(
            source.resolve(),
            destination.resolve(),
        ):

            messagebox.showerror(
                APP_NAME,
                "DESTINATION CANNOT BE AN ANCESTOR OF SOURCE.",
            )

            return None

        if Workbook is None:

            messagebox.showerror(
                APP_NAME,
                "OPENPYXL IS REQUIRED.",
            )

            return None

        if sys.platform != "win32":

            messagebox.showerror(
                APP_NAME,
                "FILES ON-DEMAND MODE REQUIRES WINDOWS.",
            )

            return None

        # Destination must already exist for safe validation.
        if not destination.parent.exists():

            messagebox.showerror(
                APP_NAME,
                "DESTINATION PARENT MUST ALREADY EXIST.",
            )

            return None

        valid, information = OneDriveValidator.validate(
            source,
            destination.parent,
        )

        if not valid:

            messagebox.showerror(
                APP_NAME,
                information,
            )

            return None

        return source, destination, information

    # --------------------------------------------------------
    # EXECUTION
    # --------------------------------------------------------

    def _start(self):

        if self.is_running:
            return

        paths = self._validate()

        if not paths:
            return

        source, destination, onedrive_root = paths

        if not messagebox.askyesno(
            APP_NAME,
            (
                "CLOUD-SAFE MOVE MODE\n\n"
                "Files will be moved into extension folders.\n\n"
                "No file content will intentionally be read.\n"
                "No COPY or XXH3 operation will be performed.\n\n"
                "A successful rename does not guarantee that "
                "OneDrive has finished synchronizing.\n\n"
                "Continue?"
            ),
        ):
            return

        try:

            destination.mkdir(
                parents=True,
                exist_ok=True,
            )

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

        self.start_button.configure(state="disabled")

        self.pause_button.configure(
            state="normal",
            text="PAUSE",
        )

        self.cancel_button.configure(state="normal")

        self.progress_panel.start_scanning()

        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        self.log_text.delete("1.0", "end")

        self._log(f"STARTING {APP_NAME} v{APP_VERSION}")

        self._log(f"ONEDRIVE ROOT | {onedrive_root}")
        self._log(f"SOURCE | {source}")
        self._log(f"DESTINATION | {destination}")
        self._log("OPERATION | MOVE")
        self._log("MODE | FILES ON-DEMAND CLOUD-SAFE")
        self._log("CONTENT READ | DISABLED")
        self._log("COPY | DISABLED")
        self._log("XXH3 | DISABLED")

        self.tabs.set("PROCESSING")

        self.database_path = (
            destination / ".extension_grouper_work.sqlite3"
        )

        try:

            db_connection = sqlite3.connect(
                self.database_path
            )

            try:

                db_connection.execute("""
                    CREATE TABLE IF NOT EXISTS files (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL,
                        extension TEXT NOT NULL,
                        size INTEGER NOT NULL,
                        cloud_state TEXT NOT NULL
                    )
                """)

                db_connection.execute("""
                    CREATE TABLE IF NOT EXISTS audit (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        source TEXT NOT NULL,
                        destination TEXT NOT NULL,
                        extension TEXT NOT NULL,
                        size INTEGER NOT NULL,
                        source_cloud_state TEXT NOT NULL,
                        destination_cloud_state TEXT NOT NULL,
                        status TEXT NOT NULL,
                        message TEXT NOT NULL
                    )
                """)

                db_connection.commit()

            finally:
                db_connection.close()

        except Exception as exc:

            self.is_running = False

            messagebox.showerror(
                APP_NAME,
                f"DATABASE INITIALIZATION ERROR:\n{exc}",
            )

            return

        scanner = FileScanner(
            source_root=source,
            destination_root=destination,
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
            "MODE": "ONEDRIVE FILES ON-DEMAND",
            "OPERATION": "MOVE",
            "ONEDRIVE_ROOT": str(onedrive_root),
            "WORKERS": self.workers_var.get(),
            "SKIP_SYSTEM_FOLDERS": self.skip_system_var.get(),
            "INCLUDE_EXTENSIONS": (
                ", ".join(sorted(include_extensions)) or "ALL"
            ),
            "EXCLUDE_EXTENSIONS": (
                ", ".join(sorted(exclude_extensions)) or "NONE"
            ),
            "CONTENT_READ": False,
            "COPY_ENABLED": False,
            "XXH3_ENABLED": False,
            "CLOUD_ATTRIBUTE_VERIFICATION": True,
        }

        self.worker = ProcessingWorker(
            source_root=source,
            destination_root=destination,
            scanner=scanner,
            database_path=self.database_path,
            events=self.events,
            cancel_event=self.cancel_event,
            pause_event=self.pause_event,
            workers=int(self.workers_var.get()),
            generate_csv=self.generate_csv_var.get(),
            settings=settings,
        )

        self.worker.start()

    def _toggle_pause(self):

        if not self.is_running:
            return

        if not self.is_paused:

            self.pause_event.set()
            self.is_paused = True

            self.pause_button.configure(
                text="RESUME"
            )

            self._log("PROCESS PAUSED")

        else:

            self.pause_event.clear()
            self.is_paused = False

            self.pause_button.configure(
                text="PAUSE"
            )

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

                elif event_type == "stage":

                    self.progress_panel.set_stage(
                        event["stage"]
                    )

                    self._log(
                        f"STAGE | {event['stage']}"
                    )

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

                    self._finish(
                        True,
                        "FAILED",
                        event,
                    )

        except queue.Empty:
            pass

        if not self.closing:

            self.after(
                UI_POLL_INTERVAL,
                self._poll_events,
            )

    def _finish(self, cancelled, message, data):

        if self.worker and self.worker.is_alive():

            self.pending_finish = (
                cancelled,
                message,
                data,
            )

            self.after(
                100,
                self._retry_finish,
            )

            return

        self.pending_finish = None

        self.is_running = False
        self.is_paused = False

        self.pause_event.clear()

        self.start_button.configure(state="normal")

        self.pause_button.configure(
            state="disabled",
            text="PAUSE",
        )

        self.cancel_button.configure(state="disabled")

        self.progress_panel.finish(
            "CANCELLED" if cancelled else "COMPLETED"
        )

        extension_counts = data.get(
            "extension_counts",
            {},
        )

        for extension, count in sorted(
            extension_counts.items()
        ):

            folder = str(
                Path(self.destination_var.get()) / extension
            )

            self.results_tree.insert(
                "",
                "end",
                values=(
                    extension,
                    f"{count:,}",
                    folder,
                ),
            )

        self._log(message)

        if "processed" in data:

            self._log(
                f"PROCESSED | {data['processed']:,}"
            )

            self._log(
                f"SUCCESSFUL | {data['succeeded']:,}"
            )

            self._log(
                f"FAILED | {data['failed']:,}"
            )

            self._log(
                "PROCESSED SIZE | "
                f"{format_bytes(data['processed_size'])}"
            )

        self._log("----------------------------------------------")

        if self.database_path:

            try:
                self.database_path.unlink(
                    missing_ok=True
                )

            except OSError as exc:

                self._log(
                    f"WARNING | TEMP DATABASE | {exc}"
                )

        if not cancelled:
            self.tabs.set("RESULTS")

        if self.closing:
            self.destroy()

    def _retry_finish(self):

        if self.worker and self.worker.is_alive():

            self.after(
                100,
                self._retry_finish,
            )

            return

        if self.pending_finish:

            cancelled, message, data = self.pending_finish

            self._finish(
                cancelled,
                message,
                data,
            )

    # --------------------------------------------------------
    # UTILITIES
    # --------------------------------------------------------

    def _log(self, message):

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

            messagebox.showerror(
                APP_NAME,
                str(exc),
            )

    def _on_close(self):

        if self.is_running:

            if not messagebox.askyesno(
                APP_NAME,
                (
                    "AN OPERATION IS RUNNING. "
                    "CANCEL AND EXIT AFTER IT STOPS?"
                ),
            ):
                return

            self.closing = True

            self.cancel_event.set()
            self.pause_event.clear()

            self.pause_button.configure(state="disabled")
            self.cancel_button.configure(state="disabled")

            self._log(
                "CANCELLATION REQUESTED | WAITING FOR WORKER"
            )

            self.after(
                100,
                self._wait_before_close,
            )

            return

        self.destroy()

    def _wait_before_close(self):

        if self.worker and self.worker.is_alive():

            self.after(
                100,
                self._wait_before_close,
            )

            return

        if self.pending_finish:

            cancelled, message, data = self.pending_finish

            self._finish(
                cancelled,
                message,
                data,
            )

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


if __name__ == "__main__":
    main()
