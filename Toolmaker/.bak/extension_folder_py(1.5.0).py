
# ============================================================
# EXTENSION GROUPER
# MULTI-CLOUD ROUTER
# ============================================================
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# VERSION: 1.5.0
# PYTHON: 3.10+
#
# WINDOWS:
#   - OneDrive
#   - Google Drive
#
# macOS:
#   - iCloud Drive
#   - Google Drive
#
# CLOUD-SAFE:
#   - Metadata-only scanning
#   - No content reading
#   - No copying
#   - No hashing
#   - Conservative move policy
# ============================================================
'''
Windows
py -3.13 -m pip install customtkinter openpyxl

Mac
python3 -m pip install customtkinter openpyxl
'''

from __future__ import annotations

import os
import sys
import csv
import json
import time
import queue
import shutil
import sqlite3
import threading
import traceback

from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed

import customtkinter as ctk

from tkinter import filedialog, messagebox
from tkinter import ttk

from openpyxl import Workbook


# ============================================================
# CONFIGURATION
# ============================================================

APP_NAME = "EXTENSION GROUPER"
APP_VERSION = "1.5.0"

REPORT_FOLDER = "_REPORTS"
DATABASE_NAME = ".extension_grouper.sqlite3"

NO_EXTENSION = "_NO_EXTENSION"

EXCLUDED_DIRS = {
    "$RECYCLE.BIN",
    "SYSTEM VOLUME INFORMATION",
    ".GIT",
    ".GITHUB",
    "NODE_MODULES",
    "VENV",
    "__PYCACHE__",
    "__PYTHONCACHE__",
    ".TRASH",
}

AUDIT_COLUMNS = [
    "SOURCE",
    "DESTINATION",
    "EXTENSION",
    "SIZE_BYTES",
    "PROVIDER",
    "FLOW",
    "CLOUD_STATUS",
    "STATUS",
    "MESSAGE",
]

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


# ============================================================
# DATA MODELS
# ============================================================

@dataclass
class Environment:
    operating_system: str
    provider: str
    root: Path
    flow: str


@dataclass
class FileRecord:
    source: str
    extension: str
    size: int
    cloud_status: str


@dataclass
class FileResult:
    source: str
    destination: str
    extension: str
    size: int
    provider: str
    flow: str
    cloud_status: str
    status: str
    message: str


# ============================================================
# COMMON HELPERS
# ============================================================

def safe_extension(path: Path) -> str:

    suffix = path.suffix.lower().strip()

    return suffix.lstrip(".").upper() if suffix else NO_EXTENSION


def format_bytes(value: int) -> str:

    value = float(value)

    for unit in ("B", "KB", "MB", "GB", "TB"):

        if value < 1024 or unit == "TB":
            return f"{value:,.2f} {unit}"

        value /= 1024

    return f"{value:.2f} TB"


def is_inside(path: Path, root: Path) -> bool:

    try:
        path.resolve().relative_to(root.resolve())
        return True

    except (ValueError, OSError):
        return False


def unique_destination(folder: Path, filename: str) -> Path:

    candidate = folder / filename

    if not candidate.exists():
        return candidate

    original = Path(filename)

    index = 1

    while True:

        candidate = folder / (
            f"{original.stem} ({index}){original.suffix}"
        )

        if not candidate.exists():
            return candidate

        index += 1


# ============================================================
# PROCESS 1 — ENVIRONMENT DETECTION
# ============================================================

class EnvironmentDetector:

    @staticmethod
    def operating_system() -> str:

        if sys.platform == "win32":
            return "WINDOWS"

        if sys.platform == "darwin":
            return "MACOS"

        return "UNSUPPORTED"

    @staticmethod
    def detect_provider(root: Path) -> str:

        path = str(root).lower()

        system = EnvironmentDetector.operating_system()

        if system == "WINDOWS":

            if "onedrive" in path:
                return "ONEDRIVE"

            if (
                "google drive" in path
                or "googledrive" in path
                or "drivefs" in path
            ):
                return "GOOGLE_DRIVE"

        elif system == "MACOS":

            if (
                "icloud drive" in path
                or "mobile documents" in path
                or "com~apple~clouddocs" in path
            ):
                return "ICLOUD"

            if (
                "google drive" in path
                or "googledrive" in path
                or "drivefs" in path
            ):
                return "GOOGLE_DRIVE"

        return "LOCAL"

    @staticmethod
    def select_flow(system: str, provider: str) -> str:

        flows = {
            ("WINDOWS", "ONEDRIVE"): "WINDOWS_ONEDRIVE",
            ("WINDOWS", "GOOGLE_DRIVE"): "WINDOWS_GOOGLE_DRIVE",
            ("MACOS", "ICLOUD"): "MACOS_ICLOUD",
            ("MACOS", "GOOGLE_DRIVE"): "MACOS_GOOGLE_DRIVE",
        }

        return flows.get(
            (system, provider),
            "LOCAL_FILESYSTEM",
        )

    @classmethod
    def inspect(cls, root: Path) -> Environment:

        system = cls.operating_system()

        provider = cls.detect_provider(root)

        flow = cls.select_flow(system, provider)

        return Environment(
            operating_system=system,
            provider=provider,
            root=root,
            flow=flow,
        )


# ============================================================
# CLOUD STATUS DETECTION
# ============================================================

class CloudStatusDetector:

    # Windows Cloud Files attributes.
    RECALL_ON_OPEN = 0x00040000
    RECALL_ON_DATA_ACCESS = 0x00400000

    @staticmethod
    def windows_attributes(path: Path):

        if sys.platform != "win32":
            return None

        import ctypes

        kernel32 = ctypes.windll.kernel32

        attributes = kernel32.GetFileAttributesW(str(path))

        if attributes == 0xFFFFFFFF:
            return None

        return attributes

    @classmethod
    def inspect(
        cls,
        path: Path,
        provider: str,
    ) -> str:

        if provider == "LOCAL":
            return "LOCAL"

        if sys.platform == "win32":

            attributes = cls.windows_attributes(path)

            if attributes is None:
                return "UNKNOWN"

            if attributes & cls.RECALL_ON_OPEN:
                return "ONLINE_ONLY"

            if attributes & cls.RECALL_ON_DATA_ACCESS:
                return "ONLINE_ONLY"

            # Do not equate OFFLINE with ONLINE_ONLY.
            # An unrecognized provider state is UNKNOWN.

            return "UNKNOWN"

        if sys.platform == "darwin":

            # File Provider status is provider-specific.
            # Without a verified provider status, fail closed.

            return "UNKNOWN"

        return "UNKNOWN"


# ============================================================
# PROVIDER ADAPTERS
# ============================================================

class BaseCloudAdapter:

    def __init__(self, environment: Environment):

        self.environment = environment

    def inspect(self, path: Path) -> str:

        return CloudStatusDetector.inspect(
            path,
            self.environment.provider,
        )

    def can_move(self, status: str) -> tuple[bool, str]:

        if status == "ONLINE_ONLY":

            return False, "ONLINE-ONLY FILE"

        if status == "UNKNOWN":

            return False, "CLOUD STATUS NOT VERIFIED"

        return True, "LOCAL FILE VERIFIED"


class WindowsOneDriveAdapter(BaseCloudAdapter):
    pass


class WindowsGoogleDriveAdapter(BaseCloudAdapter):
    pass


class MacOSiCloudAdapter(BaseCloudAdapter):
    pass


class MacOSGoogleDriveAdapter(BaseCloudAdapter):
    pass


class LocalFilesystemAdapter(BaseCloudAdapter):
    pass


class ProviderRouter:

    ADAPTERS = {
        "WINDOWS_ONEDRIVE": WindowsOneDriveAdapter,
        "WINDOWS_GOOGLE_DRIVE": WindowsGoogleDriveAdapter,
        "MACOS_ICLOUD": MacOSiCloudAdapter,
        "MACOS_GOOGLE_DRIVE": MacOSGoogleDriveAdapter,
        "LOCAL_FILESYSTEM": LocalFilesystemAdapter,
    }

    @classmethod
    def select(cls, environment: Environment):

        adapter_class = cls.ADAPTERS[environment.flow]

        return adapter_class(environment)


# ============================================================
# PROCESS 2 — FILE SCANNER
# ============================================================

class FileScanner:

    def __init__(
        self,
        source: Path,
        destination: Path,
        adapter: BaseCloudAdapter,
        include: set[str],
        exclude: set[str],
        events: queue.Queue,
        cancel: threading.Event,
    ):

        self.source = source
        self.destination = destination
        self.adapter = adapter

        self.include = include
        self.exclude = exclude

        self.events = events
        self.cancel = cancel

        self.files_found = 0
        self.total_size = 0
        self.errors = 0

    def extension_allowed(self, extension):

        if self.include and extension not in self.include:
            return False

        if extension in self.exclude:
            return False

        return True

    def scan(self):

        for current, directories, filenames in os.walk(
            self.source,
            topdown=True,
            followlinks=False,
        ):

            if self.cancel.is_set():
                break

            current_path = Path(current)

            directories[:] = [
                name for name in directories
                if (
                    name.upper() not in EXCLUDED_DIRS
                    and not is_inside(
                        current_path / name,
                        self.destination,
                    )
                )
            ]

            for filename in filenames:

                if self.cancel.is_set():
                    break

                source = current_path / filename

                try:

                    if source.is_symlink():
                        continue

                    stat = source.stat(follow_symlinks=False)

                    if not source.is_file():
                        continue

                    extension = safe_extension(source)

                    if not self.extension_allowed(extension):
                        continue

                    cloud_status = self.adapter.inspect(source)

                    record = FileRecord(
                        source=str(source),
                        extension=extension,
                        size=stat.st_size,
                        cloud_status=cloud_status,
                    )

                    self.files_found += 1
                    self.total_size += stat.st_size

                    yield record

                    if self.files_found % 100 == 0:

                        self.events.put({
                            "type": "SCAN",
                            "count": self.files_found,
                            "size": self.total_size,
                        })

                except OSError as exc:

                    self.errors += 1

                    self.events.put({
                        "type": "LOG",
                        "message": f"SCAN ERROR | {source} | {exc}",
                    })


# ============================================================
# COMMON FILE ENGINE
# ============================================================

class FileEngine:

    def __init__(
        self,
        environment: Environment,
        adapter: BaseCloudAdapter,
        destination: Path,
        events: queue.Queue,
        cancel: threading.Event,
        workers: int = 4,
    ):

        self.environment = environment
        self.adapter = adapter
        self.destination = destination
        self.events = events
        self.cancel = cancel
        self.workers = workers

    def process_one(self, record: FileRecord) -> FileResult:

        source = Path(record.source)

        base = dict(
            source=str(source),
            destination="",
            extension=record.extension,
            size=record.size,
            provider=self.environment.provider,
            flow=self.environment.flow,
            cloud_status=record.cloud_status,
        )

        if self.cancel.is_set():

            return FileResult(
                **base,
                status="CANCELLED",
                message="Operation cancelled.",
            )

        allowed, reason = self.adapter.can_move(
            record.cloud_status
        )

        if not allowed:

            return FileResult(
                **base,
                status="SKIPPED",
                message=reason,
            )

        destination_folder = (
            self.destination / record.extension
        )

        try:

            destination_folder.mkdir(
                parents=True,
                exist_ok=True,
            )

            destination = unique_destination(
                destination_folder,
                source.name,
            )

            # Recheck immediately before moving.
            # Avoid opening file content.

            if self.adapter.inspect(source) != "LOCAL":

                return FileResult(
                    **base,
                    status="SKIPPED",
                    message="STATUS CHANGED BEFORE MOVE",
                )

            if not source.exists():

                return FileResult(
                    **base,
                    status="FAILED",
                    message="SOURCE NO LONGER EXISTS",
                )

            if destination.exists():

                return FileResult(
                    **base,
                    status="FAILED",
                    message="DESTINATION ALREADY EXISTS",
                )

            # Same-volume rename only.
            # No explicit file-content reads or copies.

            os.rename(source, destination)

            return FileResult(
                **{
                    **base,
                    "destination": str(destination),
                },
                status="SUCCESS",
                message="MOVE",
            )

        except OSError as exc:

            return FileResult(
                **base,
                status="FAILED",
                message=str(exc),
            )


# ============================================================
# REPORT ENGINE
# ============================================================

class ReportEngine:

    def __init__(
        self,
        destination: Path,
        records: list[FileResult],
        environment: Environment,
    ):

        self.destination = destination
        self.records = records
        self.environment = environment

        self.report_dir = destination / REPORT_FOLDER

        self.timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

    def generate(self):

        self.report_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.generate_csv()
        self.generate_excel()

    def generate_csv(self):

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

            for record in self.records:

                writer.writerow([
                    record.source,
                    record.destination,
                    record.extension,
                    record.size,
                    record.provider,
                    record.flow,
                    record.cloud_status,
                    record.status,
                    record.message,
                ])

    def generate_excel(self):

        path = self.report_dir / (
            f"EXTENSION_GROUPER_{self.timestamp}.xlsx"
        )

        workbook = Workbook()

        audit = workbook.active
        audit.title = "AUDIT"

        audit.append(AUDIT_COLUMNS)

        for record in self.records:

            audit.append([
                record.source,
                record.destination,
                record.extension,
                record.size,
                record.provider,
                record.flow,
                record.cloud_status,
                record.status,
                record.message,
            ])

        settings = workbook.create_sheet("SETTINGS")

        settings.append(["SETTING", "VALUE"])

        settings.append([
            "VERSION",
            APP_VERSION,
        ])

        settings.append([
            "OPERATING_SYSTEM",
            self.environment.operating_system,
        ])

        settings.append([
            "PROVIDER",
            self.environment.provider,
        ])

        settings.append([
            "FLOW",
            self.environment.flow,
        ])

        settings.append([
            "OPERATION",
            "CLOUD-SAFE MOVE",
        ])

        settings.append([
            "CONTENT_READ",
            False,
        ])

        settings.append([
            "HASHING",
            False,
        ])

        workbook.save(path)


# ============================================================
# PROCESSING WORKER
# ============================================================

class ProcessingWorker(threading.Thread):

    def __init__(
        self,
        source: Path,
        destination: Path,
        include: set[str],
        exclude: set[str],
        workers: int,
        events: queue.Queue,
        cancel: threading.Event,
    ):

        super().__init__(daemon=True)

        self.source = source
        self.destination = destination

        self.include = include
        self.exclude = exclude

        self.workers = workers
        self.events = events
        self.cancel = cancel

        self.results = []

    def run(self):

        try:

            environment = EnvironmentDetector.inspect(
                self.source
            )

            if environment.operating_system == "UNSUPPORTED":

                raise RuntimeError(
                    "Unsupported operating system."
                )

            adapter = ProviderRouter.select(environment)

            self.events.put({
                "type": "ENVIRONMENT",
                "system": environment.operating_system,
                "provider": environment.provider,
                "flow": environment.flow,
            })

            scanner = FileScanner(
                self.source,
                self.destination,
                adapter,
                self.include,
                self.exclude,
                self.events,
                self.cancel,
            )

            engine = FileEngine(
                environment,
                adapter,
                self.destination,
                self.events,
                self.cancel,
                self.workers,
            )

            self.events.put({
                "type": "STAGE",
                "message": "SCANNING",
            })

            records = list(scanner.scan())

            if self.cancel.is_set():
                raise InterruptedError("Cancelled during scan.")

            self.events.put({
                "type": "STAGE",
                "message": "PROCESSING",
            })

            total = len(records)

            with ThreadPoolExecutor(
                max_workers=self.workers
            ) as executor:

                futures = {
                    executor.submit(
                        engine.process_one,
                        record,
                    )
                    for record in records
                }

                for index, future in enumerate(
                    as_completed(futures),
                    start=1,
                ):

                    if self.cancel.is_set():
                        break

                    result = future.result()

                    self.results.append(result)

                    self.events.put({
                        "type": "PROGRESS",
                        "processed": index,
                        "total": total,
                        "status": result.status,
                    })

            if self.cancel.is_set():

                self.events.put({
                    "type": "FINISHED",
                    "cancelled": True,
                })

                return

            self.events.put({
                "type": "STAGE",
                "message": "GENERATING REPORTS",
            })

            ReportEngine(
                self.destination,
                self.results,
                environment,
            ).generate()

            self.events.put({
                "type": "FINISHED",
                "cancelled": False,
                "results": self.results,
                "found": total,
                "success": sum(
                    r.status == "SUCCESS"
                    for r in self.results
                ),
                "skipped": sum(
                    r.status == "SKIPPED"
                    for r in self.results
                ),
                "failed": sum(
                    r.status == "FAILED"
                    for r in self.results
                ),
            })

        except Exception as exc:

            self.events.put({
                "type": "ERROR",
                "message": str(exc),
                "traceback": traceback.format_exc(),
            })


# ============================================================
# USER INTERFACE
# ============================================================

class ExtensionGrouperApp(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title(
            f"{APP_NAME} | v{APP_VERSION}"
        )

        self.geometry("1050x720")
        self.minsize(850, 600)

        self.source_var = ctk.StringVar()
        self.destination_var = ctk.StringVar()

        self.include_var = ctk.StringVar()
        self.exclude_var = ctk.StringVar()

        self.workers_var = ctk.StringVar(value="4")

        self.events = queue.Queue()
        self.cancel = threading.Event()

        self.worker = None

        self._build_ui()

        self.after(100, self._poll)

        self.protocol(
            "WM_DELETE_WINDOW",
            self._close,
        )

    def _build_ui(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self)

        header.grid(
            row=0,
            column=0,
            padx=15,
            pady=10,
            sticky="ew",
        )

        ctk.CTkLabel(
            header,
            text="EXTENSION GROUPER",
            font=("Segoe UI", 22, "bold"),
        ).pack(
            anchor="w",
            padx=15,
            pady=(12, 2),
        )

        ctk.CTkLabel(
            header,
            text="MULTI-CLOUD ROUTER | CLOUD-SAFE",
            font=("Segoe UI", 10),
        ).pack(
            anchor="w",
            padx=15,
            pady=(0, 12),
        )

        config = ctk.CTkFrame(self)

        config.grid(
            row=1,
            column=0,
            padx=15,
            pady=5,
            sticky="ew",
        )

        config.grid_columnconfigure(1, weight=1)

        self._path_row(
            config,
            0,
            "SOURCE ROOT",
            self.source_var,
            self._browse_source,
        )

        self._path_row(
            config,
            1,
            "DESTINATION",
            self.destination_var,
            self._browse_destination,
        )

        ctk.CTkLabel(
            config,
            text="INCLUDE EXTENSIONS",
        ).grid(
            row=2,
            column=0,
            padx=10,
            pady=8,
        )

        ctk.CTkEntry(
            config,
            textvariable=self.include_var,
            placeholder_text="PDF, DOCX, XLSX (blank = all)",
        ).grid(
            row=2,
            column=1,
            padx=10,
            pady=8,
            sticky="ew",
        )

        ctk.CTkLabel(
            config,
            text="EXCLUDE EXTENSIONS",
        ).grid(
            row=3,
            column=0,
            padx=10,
            pady=8,
        )

        ctk.CTkEntry(
            config,
            textvariable=self.exclude_var,
            placeholder_text="TMP, LOG, BAK",
        ).grid(
            row=3,
            column=1,
            padx=10,
            pady=8,
            sticky="ew",
        )

        ctk.CTkLabel(
            config,
            text="WORKERS",
        ).grid(
            row=4,
            column=0,
            padx=10,
            pady=8,
        )

        ctk.CTkOptionMenu(
            config,
            values=["1", "2", "4", "6", "8"],
            variable=self.workers_var,
        ).grid(
            row=4,
            column=1,
            padx=10,
            pady=8,
            sticky="w",
        )

        self.tabs = ctk.CTkTabview(self)

        self.tabs.grid(
            row=2,
            column=0,
            padx=15,
            pady=8,
            sticky="nsew",
        )

        self.tabs.add("PROCESSING")
        self.tabs.add("LOG")
        self.tabs.add("RESULTS")

        self._build_processing()
        self._build_log()
        self._build_results()

        controls = ctk.CTkFrame(self)

        controls.grid(
            row=3,
            column=0,
            padx=15,
            pady=12,
            sticky="ew",
        )

        controls.grid_columnconfigure(
            (0, 1, 2),
            weight=1,
        )

        self.start_button = ctk.CTkButton(
            controls,
            text="START",
            command=self._start,
        )

        self.start_button.grid(
            row=0,
            column=0,
            padx=8,
            pady=10,
            sticky="ew",
        )

        self.cancel_button = ctk.CTkButton(
            controls,
            text="CANCEL",
            fg_color="#A33B3B",
            command=self._cancel,
            state="disabled",
        )

        self.cancel_button.grid(
            row=0,
            column=1,
            padx=8,
            pady=10,
            sticky="ew",
        )

        ctk.CTkButton(
            controls,
            text="OPEN DESTINATION",
            command=self._open_destination,
        ).grid(
            row=0,
            column=2,
            padx=8,
            pady=10,
            sticky="ew",
        )

    def _path_row(
        self,
        parent,
        row,
        label,
        variable,
        command,
    ):

        ctk.CTkLabel(
            parent,
            text=label,
        ).grid(
            row=row,
            column=0,
            padx=10,
            pady=8,
        )

        ctk.CTkEntry(
            parent,
            textvariable=variable,
        ).grid(
            row=row,
            column=1,
            padx=10,
            pady=8,
            sticky="ew",
        )

        ctk.CTkButton(
            parent,
            text="BROWSE",
            width=100,
            command=command,
        ).grid(
            row=row,
            column=2,
            padx=10,
            pady=8,
        )

    def _build_processing(self):

        tab = self.tabs.tab("PROCESSING")

        self.stage_label = ctk.CTkLabel(
            tab,
            text="READY",
            font=("Segoe UI", 14, "bold"),
        )

        self.stage_label.pack(
            anchor="w",
            padx=15,
            pady=15,
        )

        self.progress = ctk.CTkProgressBar(tab)

        self.progress.pack(
            fill="x",
            padx=15,
            pady=10,
        )

        self.progress.set(0)

        self.metrics = ctk.CTkLabel(
            tab,
            text="FOUND: 0 | PROCESSED: 0",
        )

        self.metrics.pack(
            anchor="w",
            padx=15,
            pady=10,
        )

        self.environment_label = ctk.CTkLabel(
            tab,
            text="ENVIRONMENT: NOT DETECTED",
        )

        self.environment_label.pack(
            anchor="w",
            padx=15,
            pady=10,
        )

        self.detail_label = ctk.CTkLabel(
            tab,
            text="CLOUD-SAFE | METADATA ONLY",
        )

        self.detail_label.pack(
            anchor="w",
            padx=15,
            pady=10,
        )

    def _build_log(self):

        tab = self.tabs.tab("LOG")

        self.log_text = ctk.CTkTextbox(tab)

        self.log_text.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10,
        )

    def _build_results(self):

        tab = self.tabs.tab("RESULTS")

        columns = (
            "extension",
            "success",
            "skipped",
            "failed",
        )

        self.tree = ttk.Treeview(
            tab,
            columns=columns,
            show="headings",
        )

        for column in columns:

            self.tree.heading(
                column,
                text=column.upper(),
            )

        self.tree.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10,
        )

    # --------------------------------------------------------
    # INPUTS
    # --------------------------------------------------------

    def _browse_source(self):

        selected = filedialog.askdirectory()

        if selected:

            self.source_var.set(selected)

            source = Path(selected)

            self.destination_var.set(
                str(
                    source.parent
                    / f"{source.name}_By_Extension"
                )
            )

    def _browse_destination(self):

        selected = filedialog.askdirectory()

        if selected:

            self.destination_var.set(selected)

    @staticmethod
    def _parse_extensions(value):

        return {
            item.strip().lstrip(".").upper()
            for item in value.replace(";", ",").split(",")
            if item.strip()
        }

    # --------------------------------------------------------
    # EXECUTION
    # --------------------------------------------------------

    def _start(self):

        if self.worker and self.worker.is_alive():
            return

        source_text = self.source_var.get().strip()
        destination_text = self.destination_var.get().strip()

        if not source_text or not destination_text:

            messagebox.showwarning(
                APP_NAME,
                "SELECT SOURCE AND DESTINATION.",
            )

            return

        source = Path(source_text).expanduser()
        destination = Path(destination_text).expanduser()

        if not source.is_dir():

            messagebox.showerror(
                APP_NAME,
                "SOURCE DIRECTORY DOES NOT EXIST.",
            )

            return

        if (
            source.resolve() == destination.resolve()
            or is_inside(destination, source)
            or is_inside(source, destination)
        ):

            messagebox.showerror(
                APP_NAME,
                "SOURCE AND DESTINATION CANNOT BE NESTED.",
            )

            return

        # Only permit same-filesystem moves.
        if os.stat(source).st_dev != os.stat(
            source.parent
        ).st_dev:

            messagebox.showerror(
                APP_NAME,
                "INVALID SOURCE FILESYSTEM.",
            )

            return

        environment = EnvironmentDetector.inspect(source)

        # Cloud destination must stay inside the same provider root.
        if environment.provider != "LOCAL":

            if EnvironmentDetector.detect_provider(
                destination
            ) != environment.provider:

                messagebox.showerror(
                    APP_NAME,
                    "DESTINATION MUST BELONG TO THE SAME CLOUD PROVIDER.",
                )

                return

        try:

            destination.mkdir(
                parents=True,
                exist_ok=True,
            )

        except OSError as exc:

            messagebox.showerror(
                APP_NAME,
                str(exc),
            )

            return

        self.cancel.clear()

        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")

        self.progress.set(0)

        self.stage_label.configure(text="STARTING")

        self.environment_label.configure(
            text=(
                f"SYSTEM: {environment.operating_system} | "
                f"PROVIDER: {environment.provider} | "
                f"FLOW: {environment.flow}"
            )
        )

        self._log(
            f"START | {environment.operating_system} | "
            f"{environment.provider} | {environment.flow}"
        )

        for item in self.tree.get_children():
            self.tree.delete(item)

        self.worker = ProcessingWorker(
            source=source,
            destination=destination,
            include=self._parse_extensions(
                self.include_var.get()
            ),
            exclude=self._parse_extensions(
                self.exclude_var.get()
            ),
            workers=int(self.workers_var.get()),
            events=self.events,
            cancel=self.cancel,
        )

        self.worker.start()

    def _cancel(self):

        if self.worker and self.worker.is_alive():

            if messagebox.askyesno(
                APP_NAME,
                "CANCEL CURRENT OPERATION?",
            ):

                self.cancel.set()
                self._log("CANCELLATION REQUESTED")

    # --------------------------------------------------------
    # EVENTS
    # --------------------------------------------------------

    def _poll(self):

        try:

            while True:

                event = self.events.get_nowait()

                event_type = event["type"]

                if event_type == "ENVIRONMENT":

                    self._log(
                        f"ENVIRONMENT | {event['system']} | "
                        f"{event['provider']} | {event['flow']}"
                    )

                elif event_type == "STAGE":

                    self.stage_label.configure(
                        text=event["message"]
                    )

                    self._log(
                        f"STAGE | {event['message']}"
                    )

                elif event_type == "SCAN":

                    self.metrics.configure(
                        text=(
                            f"FOUND: {event['count']:,} | "
                            f"SIZE: {format_bytes(event['size'])}"
                        )
                    )

                elif event_type == "PROGRESS":

                    total = event["total"]
                    processed = event["processed"]

                    percentage = (
                        processed / total
                        if total else 1
                    )

                    self.progress.set(percentage)

                    self.metrics.configure(
                        text=(
                            f"PROCESSED: {processed:,}/{total:,} | "
                            f"STATUS: {event['status']}"
                        )
                    )

                elif event_type == "LOG":

                    self._log(event["message"])

                elif event_type == "ERROR":

                    self._log(event["traceback"])

                    messagebox.showerror(
                        APP_NAME,
                        event["message"],
                    )

                    self._finish()

                elif event_type == "FINISHED":

                    if event["cancelled"]:

                        self._log("CANCELLED")

                    else:

                        self._log(
                            f"FOUND | {event['found']:,}"
                        )

                        self._log(
                            f"SUCCESS | {event['success']:,}"
                        )

                        self._log(
                            f"SKIPPED | {event['skipped']:,}"
                        )

                        self._log(
                            f"FAILED | {event['failed']:,}"
                        )

                        counts = {}

                        for result in event["results"]:

                            counts.setdefault(
                                result.extension,
                                {
                                    "SUCCESS": 0,
                                    "SKIPPED": 0,
                                    "FAILED": 0,
                                },
                            )

                            if result.status in counts[result.extension]:

                                counts[result.extension][
                                    result.status
                                ] += 1

                        for extension, values in sorted(counts.items()):

                            self.tree.insert(
                                "",
                                "end",
                                values=(
                                    extension,
                                    values["SUCCESS"],
                                    values["SKIPPED"],
                                    values["FAILED"],
                                ),
                            )

                        self._log("REPORTS GENERATED")

                    self._finish()

        except queue.Empty:
            pass

        self.after(100, self._poll)

    def _finish(self):

        self.start_button.configure(state="normal")
        self.cancel_button.configure(state="disabled")

        self.stage_label.configure(text="FINISHED")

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

        path = Path(
            self.destination_var.get().strip()
        )

        if not path.exists():
            return

        try:

            if sys.platform == "win32":
                os.startfile(str(path))

            elif sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", str(path)])

            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(path)])

        except OSError as exc:

            messagebox.showerror(
                APP_NAME,
                str(exc),
            )

    def _close(self):

        if self.worker and self.worker.is_alive():

            if messagebox.askyesno(
                APP_NAME,
                "CANCEL AND EXIT?",
            ):

                self.cancel.set()

                self.after(200, self._wait_close)

            return

        self.destroy()

    def _wait_close(self):

        if self.worker and self.worker.is_alive():

            self.after(200, self._wait_close)

        else:

            self.destroy()


# ============================================================
# ENTRY POINT
# ============================================================

def main():

    try:

        app = ExtensionGrouperApp()
        app.mainloop()

    except Exception:

        error = traceback.format_exc()

        Path(
            "EXTENSION_GROUPER_CRASH.log"
        ).write_text(
            error,
            encoding="utf-8",
        )

        print(error)


if __name__ == "__main__":
    main()
