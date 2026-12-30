
# ============================================================
# EXTENSION GROUPER
# MULTI-CLOUD ROUTER
# ============================================================
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# VERSION: 1.5.1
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

"""
WINDOWS
py -3.13 -m pip install customtkinter openpyxl

macOS
python3 -m pip install customtkinter openpyxl
"""

from __future__ import annotations

import os
import sys
import csv
import time
import queue
import ctypes
import threading
import traceback
import subprocess

from pathlib import Path
from datetime import datetime
from dataclasses import dataclass

import customtkinter as ctk

from tkinter import filedialog, messagebox
from tkinter import ttk

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


# ============================================================
# CONFIGURATION
# ============================================================

APP_NAME = "EXTENSION GROUPER"
APP_VERSION = "1.5.1"

REPORT_FOLDER = "_REPORTS"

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
    ".DS_STORE",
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


def normalized_path(path: Path) -> Path:

    return Path(os.path.abspath(os.path.expanduser(str(path))))


def is_inside(path: Path, root: Path) -> bool:

    try:

        normalized_path(path).resolve().relative_to(
            normalized_path(root).resolve()
        )

        return True

    except (ValueError, OSError, RuntimeError):

        return False


def same_path(first: Path, second: Path) -> bool:

    try:

        return os.path.normcase(
            str(first.resolve())
        ) == os.path.normcase(
            str(second.resolve())
        )

    except OSError:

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


def parse_extensions(value: str) -> set[str]:

    return {
        item.strip().lstrip(".").upper()
        for item in value.replace(";", ",").split(",")
        if item.strip()
    }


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
    def _windows_roots() -> list[tuple[str, Path]]:

        roots = []

        for variable in (
            "OneDrive",
            "OneDriveConsumer",
            "OneDriveCommercial",
        ):

            value = os.environ.get(variable)

            if value:

                path = Path(value).expanduser()

                if path.is_dir():
                    roots.append(("ONEDRIVE", path))

        return roots

    @staticmethod
    def _macos_roots() -> list[tuple[str, Path]]:

        home = Path.home()

        roots = []

        icloud = (
            home
            / "Library"
            / "Mobile Documents"
            / "com~apple~CloudDocs"
        )

        if icloud.is_dir():
            roots.append(("ICLOUD", icloud))

        google_base = (
            home
            / "Library"
            / "CloudStorage"
        )

        if google_base.is_dir():

            try:

                for candidate in google_base.iterdir():

                    if (
                        candidate.is_dir()
                        and candidate.name.lower().startswith(
                            "googledrive-"
                        )
                    ):

                        roots.append(
                            ("GOOGLE_DRIVE", candidate)
                        )

            except OSError:
                pass

        return roots

    @staticmethod
    def _windows_google_root(source: Path):

        """
        Google Drive for Windows may use a mounted drive letter
        or a configured folder.

        Only recognize an existing path whose directory structure
        identifies it as a Google Drive location.

        Do not use the DriveFS cache directory as a move root.
        """

        parts = [
            part.lower()
            for part in source.parts
        ]

        google_names = {
            "google drive",
            "my drive",
            "shared drives",
        }

        for index, part in enumerate(parts):

            if part in google_names:

                root = Path(*source.parts[:index + 1])

                if root.is_dir():
                    return root

        return None

    @classmethod
    def detect_provider_root(
        cls,
        source: Path,
    ) -> tuple[str, Path | None]:

        system = cls.operating_system()

        source = normalized_path(source)

        if system == "WINDOWS":

            for provider, root in cls._windows_roots():

                if is_inside(source, root):
                    return provider, root

            google_root = cls._windows_google_root(source)

            if google_root and is_inside(source, google_root):

                return "GOOGLE_DRIVE", google_root

        elif system == "MACOS":

            for provider, root in cls._macos_roots():

                if is_inside(source, root):
                    return provider, root

        return "LOCAL", None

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
    def inspect(cls, source: Path) -> Environment:

        system = cls.operating_system()

        provider, root = cls.detect_provider_root(source)

        flow = cls.select_flow(system, provider)

        return Environment(
            operating_system=system,
            provider=provider,
            root=root or source,
            flow=flow,
        )


# ============================================================
# CLOUD STATUS DETECTION
# ============================================================

class CloudStatusDetector:

    FILE_ATTRIBUTE_OFFLINE = 0x00001000
    FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x00040000
    FILE_ATTRIBUTE_PINNED = 0x00080000
    FILE_ATTRIBUTE_UNPINNED = 0x00100000
    FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x00400000

    @staticmethod
    def windows_attributes(path: Path):

        if sys.platform != "win32":
            return None

        try:

            kernel32 = ctypes.WinDLL(
                "kernel32",
                use_last_error=True,
            )

            function = kernel32.GetFileAttributesW

            function.argtypes = [ctypes.c_wchar_p]
            function.restype = ctypes.c_uint32

            attributes = function(str(path))

            if attributes == 0xFFFFFFFF:
                return None

            return attributes

        except Exception:

            return None

    @classmethod
    def inspect_windows_onedrive(
        cls,
        path: Path,
    ) -> str:

        attributes = cls.windows_attributes(path)

        if attributes is None:
            return "UNKNOWN"

        recall_flags = (
            cls.FILE_ATTRIBUTE_RECALL_ON_OPEN
            | cls.FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        )

        if attributes & recall_flags:
            return "ONLINE_ONLY"

        if attributes & cls.FILE_ATTRIBUTE_OFFLINE:
            return "ONLINE_ONLY"

        # A file without recall/offline attributes is treated as
        # locally available for this conservative OneDrive flow.
        #
        # PINNED and UNPINNED are not independently sufficient
        # to determine hydration.

        return "LOCAL_VERIFIED"

    @staticmethod
    def inspect_macos_icloud(path: Path) -> str:

        """
        macOS File Provider metadata is not exposed through one
        stable, dependency-free Python interface.

        Unknown state is deliberately not treated as downloaded.
        """

        return "UNKNOWN"

    @classmethod
    def inspect(
        cls,
        path: Path,
        provider: str,
    ) -> str:

        if provider == "LOCAL":
            return "LOCAL_VERIFIED"

        if sys.platform == "win32":

            if provider == "ONEDRIVE":

                return cls.inspect_windows_onedrive(path)

            if provider == "GOOGLE_DRIVE":

                # Google Drive for Desktop can expose placeholders
                # through different mechanisms and mount types.
                # Do not assume hydration from generic attributes.

                return "UNKNOWN"

        if sys.platform == "darwin":

            if provider == "ICLOUD":

                return cls.inspect_macos_icloud(path)

            if provider == "GOOGLE_DRIVE":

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

        if status == "LOCAL_VERIFIED":

            return True, "LOCAL FILE VERIFIED"

        return False, "UNRECOGNIZED CLOUD STATUS"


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

        adapter_class = cls.ADAPTERS.get(
            environment.flow
        )

        if adapter_class is None:

            raise RuntimeError(
                f"NO ADAPTER AVAILABLE: {environment.flow}"
            )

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

    def extension_allowed(self, extension: str) -> bool:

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
                name
                for name in directories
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

                    stat = source.stat(
                        follow_symlinks=False
                    )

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
                        "message": (
                            f"SCAN ERROR | {source} | {exc}"
                        ),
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
    ):

        self.environment = environment
        self.adapter = adapter
        self.destination = destination
        self.events = events
        self.cancel = cancel

        self.destination_lock = threading.Lock()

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
                message="OPERATION CANCELLED",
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

            # Serialize destination selection and rename.
            # This prevents internal worker collisions.

            with self.destination_lock:

                destination = unique_destination(
                    destination_folder,
                    source.name,
                )

                if destination.exists():

                    return FileResult(
                        **base,
                        status="FAILED",
                        message="DESTINATION ALREADY EXISTS",
                    )

                if not source.exists():

                    return FileResult(
                        **base,
                        status="FAILED",
                        message="SOURCE NO LONGER EXISTS",
                    )

                # Revalidate the cloud state immediately before move.

                current_status = self.adapter.inspect(source)

                if current_status != "LOCAL_VERIFIED":

                    return FileResult(
                        **{
                            **base,
                            "cloud_status": current_status,
                        },
                        status="SKIPPED",
                        message="STATUS CHANGED BEFORE MOVE",
                    )

                # Same-filesystem rename only.
                # No explicit file-content read or copy.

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
        cancelled: bool = False,
    ):

        self.destination = destination
        self.records = records
        self.environment = environment
        self.cancelled = cancelled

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

        audit.freeze_panes = "A2"
        audit.auto_filter.ref = audit.dimensions

        for cell in audit[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF",
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="193F5C",
            )

            cell.alignment = Alignment(
                horizontal="center"
            )

        for column in audit.columns:

            values = [
                len(str(cell.value or ""))
                for cell in column
            ]

            width = min(
                max(max(values, default=10) + 2, 12),
                65,
            )

            audit.column_dimensions[
                get_column_letter(column[0].column)
            ].width = width

        settings = workbook.create_sheet("SETTINGS")

        settings.append(["SETTING", "VALUE"])

        settings_data = [
            ("VERSION", APP_VERSION),
            (
                "OPERATING_SYSTEM",
                self.environment.operating_system,
            ),
            ("PROVIDER", self.environment.provider),
            ("FLOW", self.environment.flow),
            ("OPERATION", "CLOUD-SAFE MOVE"),
            ("CONTENT_READ", False),
            ("COPY", False),
            ("HASHING", False),
            ("CANCELLED", self.cancelled),
            ("GENERATED", datetime.now().isoformat()),
        ]

        for item in settings_data:
            settings.append(list(item))

        for cell in settings[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF",
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="193F5C",
            )

        settings.column_dimensions["A"].width = 28
        settings.column_dimensions["B"].width = 42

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
        events: queue.Queue,
        cancel: threading.Event,
    ):

        super().__init__(daemon=True)

        self.source = source
        self.destination = destination

        self.include = include
        self.exclude = exclude

        self.events = events
        self.cancel = cancel

        self.results: list[FileResult] = []

    def run(self):

        environment = None

        try:

            # Re-detect at execution time.
            # Do not rely exclusively on the UI's earlier detection.

            environment = EnvironmentDetector.inspect(
                self.source
            )

            if environment.operating_system == "UNSUPPORTED":

                raise RuntimeError(
                    "UNSUPPORTED OPERATING SYSTEM"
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
            )

            self.events.put({
                "type": "STAGE",
                "message": "SCANNING",
            })

            records = list(scanner.scan())

            total = len(records)

            if self.cancel.is_set():

                self._generate_partial_report(environment)

                self.events.put({
                    "type": "FINISHED",
                    "cancelled": True,
                    "results": self.results,
                    "found": total,
                    "success": 0,
                    "skipped": 0,
                    "failed": 0,
                })

                return

            self.events.put({
                "type": "STAGE",
                "message": "PROCESSING",
            })

            for index, record in enumerate(
                records,
                start=1,
            ):

                if self.cancel.is_set():

                    self.results.append(
                        FileResult(
                            source=record.source,
                            destination="",
                            extension=record.extension,
                            size=record.size,
                            provider=environment.provider,
                            flow=environment.flow,
                            cloud_status=record.cloud_status,
                            status="CANCELLED",
                            message="CANCELLED BEFORE PROCESSING",
                        )
                    )

                    continue

                result = engine.process_one(record)

                self.results.append(result)

                self.events.put({
                    "type": "PROGRESS",
                    "processed": index,
                    "total": total,
                    "status": result.status,
                })

            cancelled = self.cancel.is_set()

            self.events.put({
                "type": "STAGE",
                "message": "GENERATING REPORTS",
            })

            ReportEngine(
                self.destination,
                self.results,
                environment,
                cancelled=cancelled,
            ).generate()

            self.events.put({
                "type": "FINISHED",
                "cancelled": cancelled,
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

    def _generate_partial_report(
        self,
        environment: Environment,
    ):

        ReportEngine(
            self.destination,
            self.results,
            environment,
            cancelled=True,
        ).generate()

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

        self.events = queue.Queue()
        self.cancel = threading.Event()

        self.worker = None
        self.environment = None

        self.title_label = None

        self._build_ui()

        # Detect OS during initialization.
        self._initialize_environment()

        self.after(100, self._poll)

        self.protocol(
            "WM_DELETE_WINDOW",
            self._close,
        )

    # --------------------------------------------------------
    # INITIALIZATION / ENVIRONMENT
    # --------------------------------------------------------

    def _initialize_environment(self):

        system = EnvironmentDetector.operating_system()

        self.environment_label.configure(
            text=(
                f"SYSTEM: {system} | "
                "PROVIDER: SELECT SOURCE"
            )
        )

        self._log(
            f"INITIALIZED | OPERATING SYSTEM: {system}"
        )

    def _refresh_environment(self):

        source_text = self.source_var.get().strip()

        if not source_text:

            self.environment = None

            self.environment_label.configure(
                text=(
                    f"SYSTEM: "
                    f"{EnvironmentDetector.operating_system()} | "
                    "PROVIDER: NOT SELECTED"
                )
            )

            return

        source = Path(source_text).expanduser()

        if not source.is_dir():

            self.environment = None

            self.environment_label.configure(
                text="ENVIRONMENT: SOURCE NOT AVAILABLE"
            )

            return

        environment = EnvironmentDetector.inspect(source)

        self.environment = environment

        self.environment_label.configure(
            text=(
                f"SYSTEM: {environment.operating_system} | "
                f"PROVIDER: {environment.provider} | "
                f"FLOW: {environment.flow}"
            )
        )

        self._log(
            f"DETECTED | {environment.operating_system} | "
            f"{environment.provider} | {environment.flow}"
        )

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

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
            text=(
                "MULTI-CLOUD ROUTER | "
                "CLOUD-SAFE | v1.5.1"
            ),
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
            placeholder_text=(
                "PDF, DOCX, XLSX (blank = all)"
            ),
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
            text="ENVIRONMENT: INITIALIZING",
        )

        self.environment_label.pack(
            anchor="w",
            padx=15,
            pady=10,
        )

        self.detail_label = ctk.CTkLabel(
            tab,
            text=(
                "CLOUD-SAFE | METADATA ONLY | "
                "NO COPY | NO HASHING"
            ),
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

            self.tree.column(
                column,
                width=130,
                anchor="center",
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

            self._refresh_environment()

    def _browse_destination(self):

        selected = filedialog.askdirectory()

        if selected:

            self.destination_var.set(selected)

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    def _validate_paths(
        self,
        source: Path,
        destination: Path,
    ) -> tuple[bool, str]:

        if not source.is_dir():

            return False, "SOURCE DIRECTORY DOES NOT EXIST."

        if same_path(source, destination):

            return False, "SOURCE AND DESTINATION CANNOT MATCH."

        if is_inside(destination, source):

            return False, (
                "DESTINATION CANNOT BE INSIDE SOURCE."
            )

        if is_inside(source, destination):

            return False, (
                "SOURCE CANNOT BE INSIDE DESTINATION."
            )

        try:

            source_device = os.stat(source).st_dev

            parent_device = os.stat(source.parent).st_dev

            if source_device != parent_device:

                return False, "INVALID SOURCE FILESYSTEM."

        except OSError as exc:

            return False, str(exc)

        environment = EnvironmentDetector.inspect(source)

        if environment.operating_system == "UNSUPPORTED":

            return False, "UNSUPPORTED OPERATING SYSTEM."

        if environment.provider != "LOCAL":

            # The destination must be inside the same detected
            # provider root, not merely contain the provider name.

            if not is_inside(
                destination,
                environment.root,
            ):

                return False, (
                    "DESTINATION MUST BE INSIDE THE SAME "
                    "CLOUD PROVIDER ROOT."
                )

        return True, ""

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

        valid, error = self._validate_paths(
            source,
            destination,
        )

        if not valid:

            messagebox.showerror(
                APP_NAME,
                error,
            )

            return

        # Revalidate environment immediately before execution.

        environment = EnvironmentDetector.inspect(source)

        self.environment = environment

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

        self.start_button.configure(
            state="disabled"
        )

        self.cancel_button.configure(
            state="normal"
        )

        self.progress.set(0)

        self.metrics.configure(
            text="STARTING..."
        )

        self.stage_label.configure(
            text="STARTING"
        )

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
            include=parse_extensions(
                self.include_var.get()
            ),
            exclude=parse_extensions(
                self.exclude_var.get()
            ),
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

                self._log(
                    "CANCELLATION REQUESTED"
                )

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

                    self._log(
                        event["message"]
                    )

                elif event_type == "ERROR":

                    self._log(
                        event["traceback"]
                    )

                    messagebox.showerror(
                        APP_NAME,
                        event["message"],
                    )

                    self._finish()

                elif event_type == "FINISHED":

                    results = event.get(
                        "results",
                        [],
                    )

                    if event["cancelled"]:

                        self._log(
                            "OPERATION CANCELLED"
                        )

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

                    for result in results:

                        counts.setdefault(
                            result.extension,
                            {
                                "SUCCESS": 0,
                                "SKIPPED": 0,
                                "FAILED": 0,
                                "CANCELLED": 0,
                            },
                        )

                        if result.status in counts[result.extension]:

                            counts[result.extension][
                                result.status
                            ] += 1

                    for extension, values in sorted(
                        counts.items()
                    ):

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

                    self._log(
                        "REPORTS GENERATED"
                    )

                    self._finish()

        except queue.Empty:
            pass

        self.after(
            100,
            self._poll,
        )

    def _finish(self):

        self.start_button.configure(
            state="normal"
        )

        self.cancel_button.configure(
            state="disabled"
        )

        self.stage_label.configure(
            text="FINISHED"
        )

    # --------------------------------------------------------
    # UTILITIES
    # --------------------------------------------------------

    def _log(self, message):

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        self.log_text.insert(
            "end",
            f"[{timestamp}] {message}\n",
        )

        self.log_text.see("end")

    def _open_destination(self):

        path_text = self.destination_var.get().strip()

        if not path_text:
            return

        path = Path(path_text).expanduser()

        if not path.exists():

            messagebox.showwarning(
                APP_NAME,
                "DESTINATION DOES NOT EXIST.",
            )

            return

        try:

            if sys.platform == "win32":

                os.startfile(str(path))

            elif sys.platform == "darwin":

                subprocess.Popen([
                    "open",
                    str(path),
                ])

            else:

                subprocess.Popen([
                    "xdg-open",
                    str(path),
                ])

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

                self.after(
                    200,
                    self._wait_close,
                )

            return

        self.destroy()

    def _wait_close(self):

        if self.worker and self.worker.is_alive():

            self.after(
                200,
                self._wait_close,
            )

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

        try:

            Path(
                "EXTENSION_GROUPER_CRASH.log"
            ).write_text(
                error,
                encoding="utf-8",
            )

        except OSError:
            pass

        print(error)


if __name__ == "__main__":

    main()
