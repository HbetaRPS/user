# =====================================================================
# EMAIL-LOOKUP-DUAL.py
# VERSION: 2.4.0
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# FEATURES: INBOUND / OUTBOUND / CROSS-EXAMINATION TABS, INDEPENDENT
#           REPORT TYPES, DPI-AWARE VISUAL SETTINGS, CONTROLLED DOWNLOADS.
# PROJECT: GASPAR OS
#
# PURPOSE:
#   OUTLOOK GLOBAL EMAIL LOOKUP AND ATTACHMENT DOWNLOADER
#
# INSTALL:
#   py -m pip install tksheet==7.6.0 openpyxl pywin32
# REQUIREMENTS:
#   Python 3.10+
#   Windows
#   Outlook Classic
#   tksheet 7.6.0
#   openpyxl
#   pywin32
#
# VERSION 1.5.0:
#   - NEW TOGGLE (OFF BY DEFAULT): DESCARGAR HTML DE EMAILS EN COLA.
#       SAVES THE ORIGINAL OUTLOOK HTML BODY BESIDE ITS ATTACHMENTS.
#   - NEW TOGGLE (OFF BY DEFAULT): DESCARGAR TODOS LOS EMAILS HTML.
#       EXPORTS EVERY EMAIL IN THE SELECTED STORE, ALL FOLDERS.
#   - HTML EXPORTS USE A SEPARATE SQLITE MANIFEST AND DUPLICATE CHECK.
#   - BOTH HTML MODES CAN RUN WITH EXISTING ATTACHMENT/CONTACT MODES.
#   - HTML FILES SHARE THE SAME MONTH / DOMAIN / SENDER FOLDER.
#   - EVERYTHING ELSE FROM 1.4.0 REMAINS UNCHANGED.
#
# VERSION 1.4.0:
#   - NEW TOGGLE (OFF BY DEFAULT): DESCARGAR TODOS LOS ATTACHMENTS
#       DOWNLOADS ATTACHMENTS FROM EVERY CONTACT IN THE STORE,
#       NO EMAIL INPUT REQUIRED, SAME FOLDER / REPORT RULES.
#   - NEW TOGGLE (OFF BY DEFAULT): DESCARGAR REPORTE DE CONTACTOS
#       ONE EXCEL ROW PER UNIQUE CONTACT, NO FILES DOWNLOADED.
#       USES THE MOST RECENT EMAIL WITH AN ATTACHMENT; IF THE CONTACT
#       NEVER SENT ONE, USES THE MOST RECENT EMAIL AND MARKS
#       "No se recibio attachment".
#   - BOTH TOGGLES CAN RUN TOGETHER OR COMBINED WITH THE NORMAL MODE.
#   - REPORT SCOPE: EMPTY QUEUE = WHOLE MAILBOX; EMAILS IN THE QUEUE =
#       ONLY THOSE CONTACTS (INDIVIDUALS OR GROUPS), DATES RESPECTED.
#   - OWN ACCOUNT ADDRESSES ARE EXCLUDED FROM THE TWO NEW MODES.
#   - EVERYTHING ELSE FROM 1.3.0 REMAINS UNCHANGED.
#
# VERSION 1.3.0:
#   - CONSOLIDATED MONTHLY REPORT ACROSS ALL DOMAINS
#   - DOMAIN COLUMN IN CONSOLIDATED REPORT
#   - SENDER FOLDER: LOCAL-PART@ - DISPLAY NAME
#   - OUTLOOK STORE SELECTOR
#   - RECURSIVE SCAN OF ALL STORE FOLDERS
#   - GLOBAL NEWEST-TO-OLDEST SEARCH
#   - SENDER DISPLAY NAME RESOLUTION
#   - MONTH / DOMAIN / SENDER FOLDER STRUCTURE
#   - IMAGE SUBFOLDER
#   - ORIGINAL ATTACHMENT FILENAMES
#   - DUPLICATE FILE SUFFIXES
#   - MONTHLY DOMAIN EXCEL REPORTS
#   - DOCUMENT TYPE CLASSIFICATION
#   - SQLITE DOWNLOAD MANIFEST
#   - DUPLICATE-PROOF REPORT RECORDS
#   - PERSISTENT REPORT REBUILD
#   - TKSHEET 7.6.0
#
# OUTPUT:
#   SELECTED ROOT/
#       CONTACTS_REPORT_YYYY-MM-DD_HHMMSS.xlsx   (CONTACT REPORT MODE)
#       YYYY - MM/
#           MONTHLY_ATTACHMENT_REPORT.xlsx
#           @domain.com/
#               ATTACHMENT_REPORT.xlsx
#               sender@ - Display Name/
#                   document.pdf
#                   spreadsheet.xlsx
#                   images/
#                       image.png
#
# =====================================================================

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import re
import sqlite3
import ctypes
import sys
import threading
import tkinter as tk

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path
from typing import Any

from tkinter import ttk, filedialog, messagebox


# =====================================================================
# -- DEPENDENCIES --
# =====================================================================

try:
    import tksheet
    from tksheet import Sheet

    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    import pythoncom
    import win32com.client

except ImportError as exc:

    raise SystemExit(
        f"EMAIL-LOOKUP | MISSING DEPENDENCY: {exc}\n\n"
        "INSTALL:\n"
        "py -m pip install tksheet==7.6.0 openpyxl pywin32"
    )


# =====================================================================
# -- APPLICATION CONFIGURATION --
# =====================================================================

APP_NAME = "EMAIL-LOOKUP DUAL"
APP_VERSION = "2.4.0"

BASE_DIR = Path(__file__).resolve().parent

LOG_FILE = BASE_DIR / "EMAIL-LOOKUP.log"

DEFAULT_OUTPUT = (
    Path.home()
    / "Documents"
    / "EMAIL-LOOKUP-DUAL"
)

APP_SETTINGS_PATH = Path(
    os.environ.get("APPDATA", str(BASE_DIR))
) / "EMAIL-LOOKUP-DUAL" / "settings.json"

DEFAULT_VISUAL_SETTINGS = {
    "ui_scale_percent": 100,
    "layout_density": "Compact",
    "window_size_percent": 90,
    "start_maximized": True,
}


def load_visual_settings():
    settings = dict(DEFAULT_VISUAL_SETTINGS)
    try:
        loaded = json.loads(APP_SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            settings.update(loaded)
    except (OSError, ValueError, TypeError):
        pass
    try:
        settings["ui_scale_percent"] = min(150, max(70, int(settings["ui_scale_percent"])))
    except (ValueError, TypeError, KeyError):
        settings["ui_scale_percent"] = DEFAULT_VISUAL_SETTINGS["ui_scale_percent"]
    if settings.get("layout_density") not in {"Compact", "Comfortable"}:
        settings["layout_density"] = DEFAULT_VISUAL_SETTINGS["layout_density"]
    try:
        settings["window_size_percent"] = min(100, max(70, int(settings["window_size_percent"])))
    except (ValueError, TypeError, KeyError):
        settings["window_size_percent"] = DEFAULT_VISUAL_SETTINGS["window_size_percent"]
    settings["start_maximized"] = bool(settings.get("start_maximized", True))
    return settings


def save_visual_settings(settings):
    APP_SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = APP_SETTINGS_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    temporary.replace(APP_SETTINGS_PATH)

MANIFEST_NAME = ".EMAIL-LOOKUP-MANIFEST.sqlite3"

INITIAL_ROWS = 200

HEADERS = [
    "EMAIL / SENDER",
    "FROM DATE",
    "TO DATE",
    "STATUS",
    "EMAILS FOUND",
    "ATTACHMENTS",
]

OL_MAIL_ITEM = 43
OL_REPORT_ITEM = 46

OL_SMTP_ADDRESS = (
    "http://schemas.microsoft.com/mapi/proptag/0x5D01001E"
)
OL_REPORT_TAG = "http://schemas.microsoft.com/mapi/proptag/0x00310102"

NO_ATTACHMENT_LABEL = "No se recibio attachment"
WITH_ATTACHMENT_LABEL = "Con attachment"

IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif",
    ".bmp", ".tif", ".tiff", ".webp",
    ".ico", ".heic", ".svg"
}

DOCUMENT_TYPES = {
    ".pdf": "PDF DOCUMENT",

    ".doc": "WORD DOCUMENT",
    ".docx": "WORD DOCUMENT",
    ".odt": "WORD DOCUMENT",
    ".rtf": "WORD DOCUMENT",

    ".xls": "SPREADSHEET",
    ".xlsx": "SPREADSHEET",
    ".xlsm": "SPREADSHEET",
    ".xlsb": "SPREADSHEET",
    ".csv": "SPREADSHEET",
    ".ods": "SPREADSHEET",

    ".ppt": "PRESENTATION",
    ".pptx": "PRESENTATION",
    ".odp": "PRESENTATION",

    ".png": "IMAGE",
    ".jpg": "IMAGE",
    ".jpeg": "IMAGE",
    ".gif": "IMAGE",
    ".bmp": "IMAGE",
    ".tif": "IMAGE",
    ".tiff": "IMAGE",
    ".webp": "IMAGE",
    ".ico": "IMAGE",
    ".heic": "IMAGE",
    ".svg": "IMAGE",

    ".msg": "EMAIL MESSAGE",
    ".eml": "EMAIL MESSAGE",

    ".zip": "ARCHIVE",
    ".rar": "ARCHIVE",
    ".7z": "ARCHIVE",
    ".tar": "ARCHIVE",
    ".gz": "ARCHIVE",

    ".txt": "TEXT DOCUMENT",
    ".log": "TEXT DOCUMENT",

    ".html": "WEB DOCUMENT",
    ".htm": "WEB DOCUMENT",

    ".xml": "DATA DOCUMENT",
    ".json": "DATA DOCUMENT",

    ".mp3": "AUDIO",
    ".wav": "AUDIO",
    ".m4a": "AUDIO",

    ".mp4": "VIDEO",
    ".mov": "VIDEO",
    ".avi": "VIDEO",
    ".mkv": "VIDEO",
}


# =====================================================================
# -- LOGGING --
# =====================================================================

logger = logging.getLogger(APP_NAME)
logger.setLevel(logging.INFO)

if not logger.handlers:

    handler = logging.FileHandler(
        LOG_FILE,
        encoding="utf-8"
    )

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)


# =====================================================================
# -- DATA STRUCTURES --
# =====================================================================

@dataclass
class SearchRow:

    row_number: int
    sender: str
    from_date: date | None
    to_date: date | None

    emails_found: int = 0
    attachments_downloaded: int = 0
    errors: int = 0


@dataclass
class StoreInfo:

    name: str
    store_id: str
    display_name: str


@dataclass
class MailRecord:

    received: datetime
    mail: Any
    folder_name: str

    @property
    def timestamp(self):
        return self.received


# =====================================================================
# -- GENERAL HELPERS --
# =====================================================================

def safe_filename(value: str) -> str:

    value = re.sub(
        r'[<>:"/\\|?*]',
        "_",
        str(value)
    )

    value = re.sub(
        r"\s+",
        " ",
        value.strip()
    )

    value = value.rstrip(". ")

    return value[:150] or "UNKNOWN"


def unique_path(path: Path) -> Path:

    if not path.exists():
        return path

    counter = 2

    while True:

        candidate = path.with_name(
            f"{path.stem}_{counter}{path.suffix}"
        )

        if not candidate.exists():
            return candidate

        counter += 1


def parse_date(value: Any) -> date | None:

    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    formats = (
        "%m/%d/%Y",
        "%m/%d/%y",
        "%Y-%m-%d",
        "%m-%d-%Y",
        "%d/%m/%Y",
        "%Y/%m/%d",
    )

    for fmt in formats:

        try:
            return datetime.strptime(
                value,
                fmt
            ).date()

        except ValueError:
            continue

    raise ValueError(
        f"INVALID DATE: {value}. USE MM/DD/YYYY."
    )


def normalize_received(value: Any) -> datetime:

    if isinstance(value, datetime):

        return value.replace(tzinfo=None)

    return datetime(
        value.year,
        value.month,
        value.day,
        value.hour,
        value.minute,
        value.second
    )


def classify_document(filename: str) -> str:

    extension = Path(filename).suffix.lower()

    return DOCUMENT_TYPES.get(
        extension,
        "OTHER"
    )


def get_domain(sender: str) -> str:

    sender = sender.strip().lower()

    if "@" not in sender:
        return "@unknown"

    domain = sender.rsplit("@", 1)[1]

    return "@" + safe_filename(domain).lower()


# =====================================================================
# -- OUTLOOK SENDER RESOLUTION --
# =====================================================================

def get_sender_smtp(mail: Any) -> str:

    try:

        address_type = str(
            getattr(mail, "SenderEmailType", "")
        ).upper()

        address = str(
            getattr(mail, "SenderEmailAddress", "") or ""
        ).strip()

        if address_type == "SMTP" and "@" in address:
            return address.lower()

        try:

            sender = mail.Sender

            if sender:

                exchange_user = sender.GetExchangeUser()

                if exchange_user:

                    smtp = str(
                        exchange_user.PrimarySmtpAddress or ""
                    ).strip()

                    if smtp:
                        return smtp.lower()

                distribution = (
                    sender.GetExchangeDistributionList()
                )

                if distribution:

                    smtp = str(
                        distribution.PrimarySmtpAddress or ""
                    ).strip()

                    if smtp:
                        return smtp.lower()

        except Exception:
            pass

        try:

            smtp = mail.PropertyAccessor.GetProperty(
                OL_SMTP_ADDRESS
            )

            if smtp:
                return str(smtp).strip().lower()

        except Exception:
            pass

        return address.lower()

    except Exception:
        return ""


def get_sender_display_name(mail: Any) -> str:

    # Prefer Outlook's resolved sender display name.

    try:

        value = str(
            getattr(mail, "SenderName", "") or ""
        ).strip()

        if value:
            return value

    except Exception:
        pass

    # Exchange fallback.

    try:

        sender = mail.Sender

        if sender:

            exchange_user = sender.GetExchangeUser()

            if exchange_user:

                value = str(
                    exchange_user.Name or ""
                ).strip()

                if value:
                    return value

    except Exception:
        pass

    # Final fallback: use the local part of the email.

    return "UNKNOWN"


def get_recipient_contacts(mail: Any, own_addresses: set[str]) -> list[tuple[str, str]]:
    """Resolve To/CC/BCC recipients to external SMTP contacts."""
    results = {}
    try:
        recipients = mail.Recipients
        for index in range(1, recipients.Count + 1):
            try:
                recipient = recipients.Item(index)
                entry = recipient.AddressEntry
                smtp = ""
                name = str(getattr(recipient, "Name", "") or "UNKNOWN").strip()
                try:
                    user = entry.GetExchangeUser() if entry else None
                    if user:
                        smtp = str(user.PrimarySmtpAddress or "").strip()
                except Exception:
                    pass
                if not smtp:
                    try:
                        group = entry.GetExchangeDistributionList() if entry else None
                        if group:
                            smtp = str(group.PrimarySmtpAddress or "").strip()
                    except Exception:
                        pass
                if not smtp:
                    try:
                        smtp = str(entry.PropertyAccessor.GetProperty(OL_SMTP_ADDRESS) or "").strip()
                    except Exception:
                        pass
                if not smtp:
                    address = str(getattr(recipient, "Address", "") or "").strip()
                    if "@" in address:
                        smtp = address
                smtp = smtp.lower()
                if smtp and "@" in smtp and smtp not in own_addresses:
                    results[smtp] = (smtp, name or smtp.split("@", 1)[0])
            except Exception as exc:
                logger.debug("RECIPIENT RESOLUTION ERROR | %s", exc)
    except Exception as exc:
        logger.debug("RECIPIENT COLLECTION ERROR | %s", exc)
    return list(results.values())


# =====================================================================
# -- SQLITE MANIFEST --
# =====================================================================

class DownloadManifest:

    def __init__(self, output_directory: Path):

        self.path = (
            output_directory / MANIFEST_NAME
        )

        self.connection = sqlite3.connect(
            self.path,
            timeout=30
        )

        self.connection.execute(
            "PRAGMA journal_mode=WAL"
        )

        self.connection.execute(
            "PRAGMA busy_timeout=30000"
        )

        self._initialize()

    def _initialize(self):

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS downloads (

                attachment_key TEXT PRIMARY KEY,

                received TEXT NOT NULL,

                sender TEXT NOT NULL,

                display_name TEXT NOT NULL,

                subject TEXT NOT NULL,

                attachment_name TEXT NOT NULL,

                document_type TEXT NOT NULL,

                file_type TEXT NOT NULL,

                saved_file TEXT NOT NULL,

                report_path TEXT NOT NULL,

                folder_name TEXT NOT NULL,

                created_at TEXT NOT NULL
            )
        """)

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS html_exports (
                html_key TEXT PRIMARY KEY,
                saved_file TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS attachment_inventory (
                inventory_id INTEGER PRIMARY KEY AUTOINCREMENT,
                attachment_key TEXT NOT NULL,
                entry_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                received TEXT NOT NULL,
                subject TEXT NOT NULL,
                attachment_index INTEGER NOT NULL,
                attachment_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                attachment_size INTEGER,
                destination TEXT NOT NULL,
                processed_at TEXT NOT NULL,
                status TEXT NOT NULL,
                error TEXT NOT NULL,
                folder_name TEXT NOT NULL
            )
        """)

        self.connection.commit()

    def html_exists(self, key: str) -> str | None:

        result = self.connection.execute(
            "SELECT saved_file FROM html_exports WHERE html_key = ?",
            (key,)
        ).fetchone()

        if not result:
            return None

        saved_file = Path(result[0])
        return str(saved_file) if saved_file.exists() else None

    def add_html(self, key: str, saved_file: Path):

        self.connection.execute(
            "INSERT OR IGNORE INTO html_exports (html_key, saved_file, created_at) VALUES (?, ?, ?)",
            (key, str(saved_file), datetime.now().isoformat())
        )
        self.connection.commit()

    def add_inventory(self, record: dict):
        self.connection.execute("""
            INSERT INTO attachment_inventory (
                attachment_key, entry_id, store_id, sender, received,
                subject, attachment_index, attachment_name, file_type,
                attachment_size, destination, processed_at, status, error,
                folder_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record["attachment_key"], record["entry_id"], record["store_id"],
            record["sender"], record["received"], record["subject"],
            record["attachment_index"], record["attachment_name"],
            record["file_type"], record["attachment_size"],
            record["destination"], record["processed_at"], record["status"],
            record["error"], record["folder_name"]
        ))
        self.connection.commit()

    def update_inventory(self, inventory_id: int, record: dict):
        self.connection.execute("""
            UPDATE attachment_inventory
            SET attachment_size=?, destination=?, processed_at=?, status=?, error=?
            WHERE inventory_id=?
        """, (record["attachment_size"], record["destination"], record["processed_at"],
              record["status"], record["error"], inventory_id))
        self.connection.commit()

    def get_inventory(self):
        return self.connection.execute("""
            SELECT entry_id, store_id, sender, received, subject,
                   attachment_index, attachment_name, file_type,
                   attachment_size, destination, processed_at, status,
                   error, folder_name
            FROM attachment_inventory
            ORDER BY received DESC, entry_id, attachment_index, inventory_id
        """).fetchall()

    def get_inventory_summary(self):
        rows = self.connection.execute("""
            SELECT status, COUNT(*) FROM attachment_inventory GROUP BY status
        """).fetchall()
        return {status: count for status, count in rows}

    @staticmethod
    def make_key(
        store_id: str,
        entry_id: str,
        sender: str,
        received: datetime,
        subject: str,
        attachment_index: int,
        attachment_name: str
    ) -> str:

        identity = "|".join([
            store_id,
            entry_id,
            sender,
            received.isoformat(),
            subject,
            str(attachment_index),
            attachment_name
        ])

        return hashlib.sha256(
            identity.encode("utf-8", errors="replace")
        ).hexdigest()

    def exists(self, key: str) -> str | None:

        result = self.connection.execute(
            """
            SELECT saved_file
            FROM downloads
            WHERE attachment_key = ?
            """,
            (key,)
        ).fetchone()

        if not result:
            return None

        saved_file = Path(result[0])

        if saved_file.exists():
            return str(saved_file)

        return None

    def add(self, record: dict):

        self.connection.execute(
            """
            INSERT OR IGNORE INTO downloads (
                attachment_key,
                received,
                sender,
                display_name,
                subject,
                attachment_name,
                document_type,
                file_type,
                saved_file,
                report_path,
                folder_name,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["attachment_key"],
                record["received"],
                record["sender"],
                record["display_name"],
                record["subject"],
                record["attachment_name"],
                record["document_type"],
                record["file_type"],
                record["saved_file"],
                record["report_path"],
                record["folder_name"],
                datetime.now().isoformat()
            )
        )

        self.connection.commit()

    def get_all_report_groups(self):

        cursor = self.connection.execute(
            """
            SELECT
                report_path,
                received,
                sender,
                display_name,
                subject,
                attachment_name,
                document_type,
                file_type,
                saved_file
            FROM downloads
            ORDER BY received DESC
            """
        )

        groups = defaultdict(list)

        for record in cursor:

            groups[record[0]].append(
                record[1:]
            )

        return groups

    def close(self):

        if self.connection:

            self.connection.commit()
            self.connection.close()


# =====================================================================
# -- EXCEL REPORTS --
# =====================================================================

class DomainReportManager:

    INVENTORY_HEADERS = [
        "EMAIL ENTRY ID", "STORE ID", "SENDER", "RECEIVED DATE",
        "EMAIL SUBJECT", "ATTACHMENT INDEX", "ORIGINAL FILENAME",
        "FILE EXTENSION", "SIZE BYTES", "INTENDED DESTINATION",
        "PROCESSED AT", "STATUS", "ERROR DETAILS", "OUTLOOK FOLDER"
    ]

    HEADERS = [
        "RECEIVED DATE",
        "SENDER",
        "DISPLAY NAME",
        "EMAIL SUBJECT",
        "ATTACHMENT NAME",
        "DOCUMENT TYPE",
        "FILE TYPE",
        "SAVED FILE",
    ]

    MONTHLY_HEADERS = ["DOMAIN", *HEADERS]

    DOMAIN_WIDTHS = [
        23, 35, 28, 55,
        42, 24, 16, 75
    ]

    MONTHLY_WIDTHS = [22, *DOMAIN_WIDTHS]

    # CONTACT REPORT (ONE ROW PER UNIQUE CONTACT, NO FILES DOWNLOADED)

    CONTACT_HEADERS = [
        "SENDER",
        "DISPLAY NAME",
        "DOMAIN",
        "RECEIVED DATE",
        "EMAIL SUBJECT",
        "ATTACHMENT NAME(S)",
        "DOCUMENT TYPE(S)",
        "ATTACHMENT STATUS",
        "FOLDER",
        "TOTAL EMAILS FROM CONTACT",
    ]

    CONTACT_WIDTHS = [
        35, 28, 24, 23, 55,
        60, 28, 28, 45, 16
    ]

    @staticmethod
    def _write_workbook(
        destination: Path,
        headers: list[str],
        rows: list[list[Any]],
        widths: list[int],
        sheet_title: str = "ATTACHMENTS"
    ):

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = sheet_title
        sheet.append(headers)

        for cell in sheet[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF",
                name="Segoe UI"
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="193F5C"
            )

            cell.alignment = Alignment(
                horizontal="center",
                vertical="center"
            )

        for row in rows:
            sheet.append(row)

        for index, width in enumerate(widths, 1):

            sheet.column_dimensions[
                get_column_letter(index)
            ].width = width

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 25

        # Atomic replacement avoids leaving a partial workbook.
        temporary = destination.with_name(
            destination.stem + ".tmp.xlsx"
        )

        try:
            workbook.save(temporary)
            temporary.replace(destination)
        finally:
            try:
                workbook.close()
            except Exception:
                pass

    @classmethod
    def save_contacts(
        cls,
        destination: Path,
        rows: list[list[Any]],
        direction: str = "INBOUND",
        sheet_title: str = "CONTACTS",
        include_delivery_status: bool = False,
        grouped_outbound: bool = False
    ):

        headers = list(cls.CONTACT_HEADERS)
        headers[0] = "SENDER" if direction == "INBOUND" else "RECIPIENT"
        headers[3] = "RECEIVED DATE" if direction == "INBOUND" else "SENT DATE"
        headers[9] = "TOTAL EMAILS FROM CONTACT" if direction == "INBOUND" else "TOTAL EMAILS TO CONTACT"
        if grouped_outbound:
            headers[9] = "MATCHING RECIPIENT COUNT"
        widths = list(cls.CONTACT_WIDTHS)
        if include_delivery_status:
            headers.append("DELIVERY STATUS")
            widths.append(55 if grouped_outbound else 30)
        if grouped_outbound:
            widths[0] = 65
            widths[1] = 55
            widths[2] = 42
            widths[9] = 22

        cls._write_workbook(
            destination=destination,
            headers=headers,
            rows=rows,
            widths=widths,
            sheet_title=sheet_title
        )

        # Highlight contacts that never sent an attachment.

        try:

            workbook = load_workbook(destination)
            sheet = workbook[sheet_title]

            status_column = (
                headers.index("ATTACHMENT STATUS") + 1
            )

            highlight = PatternFill(
                "solid",
                fgColor="FCE4D6"
            )

            for row_cells in sheet.iter_rows(min_row=2):

                if (
                    row_cells[status_column - 1].value
                    == NO_ATTACHMENT_LABEL
                ):

                    for cell in row_cells:
                        cell.fill = highlight

            temporary = destination.with_name(
                destination.stem + ".tmp.xlsx"
            )

            workbook.save(temporary)
            workbook.close()
            temporary.replace(destination)

        except Exception:

            logger.exception(
                "CONTACT REPORT HIGHLIGHT ERROR"
            )

    @classmethod
    def save_all(
        cls,
        manifest: DownloadManifest,
        events: queue.Queue,
        direction: str = "INBOUND"
    ):

        inventory_rows = [list(row) for row in manifest.get_inventory()]
        inventory_counts = manifest.get_inventory_summary()
        recorded_count = sum(inventory_counts.values())
        outcome_count = sum(inventory_counts.get(status, 0) for status in ("DOWNLOADED", "FAILED", "ALREADY_REGISTERED", "SKIPPED", "PENDING"))
        successful_count = manifest.connection.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
        downloaded_count = inventory_counts.get("DOWNLOADED", 0)
        current_run_count = getattr(manifest, "current_run_discovered", recorded_count)
        if recorded_count < current_run_count or recorded_count != outcome_count:
            events.put({"event": "LOG", "message": f"ATTACHMENT RECONCILIATION DISCREPANCY | OUTLOOK THIS RUN: {current_run_count} | INVENTORY: {recorded_count} | OUTCOMES: {outcome_count}"})
        else:
            events.put({"event": "LOG", "message": f"ATTACHMENT RECONCILIATION | OUTLOOK THIS RUN: {current_run_count} | INVENTORY TOTAL: {recorded_count} | DOWNLOADED: {inventory_counts.get('DOWNLOADED', 0)} | FAILED: {inventory_counts.get('FAILED', 0)} | ALREADY REGISTERED: {inventory_counts.get('ALREADY_REGISTERED', 0)} | SKIPPED: {inventory_counts.get('SKIPPED', 0)} | SUCCESS MANIFEST KEYS: {successful_count}"})
        inventory_path = manifest.path.parent / "ATTACHMENT_INVENTORY_REPORT.xlsx"
        cls._write_workbook(
            destination=inventory_path,
            headers=cls.INVENTORY_HEADERS,
            rows=inventory_rows,
            widths=[32, 36, 38, 23, 55, 15, 42, 16, 16, 75, 25, 22, 75, 40],
            sheet_title="ATTACHMENT INVENTORY"
        )
        events.put({"event": "LOG", "message": f"ATTACHMENT INVENTORY REPORT UPDATED | {inventory_path} | RECORDS: {len(inventory_rows)}"})

        headers = list(cls.HEADERS)
        headers[0] = "RECEIVED DATE" if direction == "INBOUND" else "SENT DATE"
        headers[1] = "SENDER" if direction == "INBOUND" else "RECIPIENT"
        monthly_headers = ["DOMAIN", *headers]

        domain_groups = manifest.get_all_report_groups()
        monthly_groups = defaultdict(list)

        # Rebuild monthly consolidated rows from the same SQLite
        # records used by the per-domain reports.
        for report_name, records in domain_groups.items():

            domain_report = Path(report_name)
            domain_name = domain_report.parent.name
            month_folder = domain_report.parent.parent

            for record in records:
                monthly_groups[month_folder].append([
                    domain_name,
                    *record
                ])

        # -------------------------------------------------------------
        # PER-DOMAIN REPORTS
        # -------------------------------------------------------------

        for report_name, records in domain_groups.items():

            destination = Path(report_name)

            cls._write_workbook(
                destination=destination,
                headers=headers,
                rows=[list(record) for record in records],
                widths=cls.DOMAIN_WIDTHS
            )

            events.put({
                "event": "LOG",
                "message": (
                    f"DOMAIN REPORT UPDATED | {destination} | "
                    f"ATTACHMENTS: {len(records)}"
                )
            })

        # -------------------------------------------------------------
        # CONSOLIDATED MONTHLY REPORTS (ALL DOMAINS)
        # -------------------------------------------------------------

        for month_folder, records in monthly_groups.items():

            destination = (
                month_folder
                / f"{month_folder.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
            )

            # Keep a deterministic newest-to-oldest ordering.
            records.sort(
                key=lambda item: str(item[1]),
                reverse=True
            )

            cls._write_workbook(
                destination=destination,
                headers=monthly_headers,
                rows=records,
                widths=cls.MONTHLY_WIDTHS
            )

            events.put({
                "event": "LOG",
                "message": (
                    f"MONTHLY CONSOLIDATED REPORT UPDATED | "
                    f"{destination} | "
                    f"DOMAINS: {len({row[0] for row in records})} | "
                    f"ATTACHMENTS: {len(records)}"
                )
            })

# =====================================================================
# -- OUTLOOK STORE CATALOG --
# =====================================================================

def enumerate_outlook_stores() -> list[StoreInfo]:

    pythoncom.CoInitialize()

    try:

        outlook = win32com.client.Dispatch(
            "Outlook.Application"
        )

        namespace = outlook.GetNamespace("MAPI")

        stores = namespace.Stores

        results = []

        for index in range(1, stores.Count + 1):

            try:

                store = stores.Item(index)

                name = str(
                    getattr(
                        store,
                        "DisplayName",
                        f"OUTLOOK STORE {index}"
                    )
                )

                store_id = str(store.StoreID)

                if store_id:

                    results.append(
                        StoreInfo(
                            name=name,
                            store_id=store_id,
                            display_name=name
                        )
                    )

            except Exception as exc:

                logger.warning(
                    "STORE ENUMERATION ERROR | %s",
                    exc
                )

        return results

    finally:

        pythoncom.CoUninitialize()


# =====================================================================
# -- OUTLOOK DOWNLOAD ENGINE --
# =====================================================================

class OutlookDownloader:

    def __init__(
        self,
        output_directory: Path,
        events: queue.Queue,
        stop_event: threading.Event,
        rows: list[SearchRow],
        selected_store_id: str,
        direction: str = "INBOUND",
        download_attachments: bool = False,
        download_all: bool = False,
        contact_report: bool = False,
        email_report: bool = False,
        grouped_email_report: bool = False,
        download_html: bool = False,
        scan_all: bool = False
    ):

        self.output_directory = output_directory

        self.events = events
        self.stop_event = stop_event

        self.rows = rows
        self.selected_store_id = selected_store_id
        self.direction = direction.upper()
        if self.direction not in {"INBOUND", "OUTBOUND"}:
            raise ValueError("Direction must be INBOUND or OUTBOUND")

        # NEW MODES (BOTH OFF BY DEFAULT).

        # Keep the toggle state separate from the download_attachments()
        # method; an instance attribute with the same name masks that method.
        self.download_all = bool(download_attachments and download_all)
        self.contact_report = contact_report
        self.email_report = email_report
        self.grouped_email_report = grouped_email_report
        self.download_html = download_html
        self.scan_all = scan_all

        # Attachment and HTML manifests are initialized independently.
        self.download_enabled = download_attachments
        self.html_enabled = download_html

        # PSEUDO-ROW THAT COUNTS "DOWNLOAD ALL" ACTIVITY.

        self.all_row = SearchRow(
            row_number=0,
            sender="*",
            from_date=None,
            to_date=None
        )

        # CONTACT REPORT STATE: SENDER -> INFORMATION.

        self.contacts = {}
        self.email_records = []
        self.grouped_email_records = {}
        self.bounce_notices = []

        # THE USER'S OWN ADDRESSES (EXCLUDED FROM THE NEW MODES).

        self.own_addresses = set()

        self.outlook = None
        self.namespace = None
        self.selected_store = None

        self.manifest = None

        self.total_emails = 0
        self.total_attachments = 0
        self.inventory_discovered = 0
        self.inventory_downloaded = 0
        self.inventory_failed = 0
        self.inventory_registered = 0
        self.inventory_skipped = 0
        self.total_html = 0
        self.total_messages_scanned = 0
        self.total_folders_scanned = 0
        self.direction_candidates = 0
        self.contact_date_matches = 0

        self.sender_index = defaultdict(list)

        for row in rows:

            self.sender_index[
                row.sender.lower()
            ].append(row)

    # =================================================================
    # -- EVENTS --
    # =================================================================

    def emit(self, event: str, **data):

        self.events.put({
            "event": event,
            **data
        })

    # =================================================================
    # -- CONNECTION --
    # =================================================================

    def connect(self):

        self.emit(
            "LOG",
            message="CONNECTING TO OUTLOOK CLASSIC..."
        )

        self.outlook = win32com.client.Dispatch(
            "Outlook.Application"
        )

        self.namespace = self.outlook.GetNamespace("MAPI")

        stores = self.namespace.Stores

        for index in range(1, stores.Count + 1):

            if self.stop_event.is_set():
                break

            store = stores.Item(index)

            try:

                if str(store.StoreID) == self.selected_store_id:

                    self.selected_store = store
                    break

            except Exception:
                continue

        if self.selected_store is None:

            raise RuntimeError(
                "SELECTED OUTLOOK STORE NOT FOUND. "
                "REFRESH THE STORE LIST."
            )

        self.emit(
            "LOG",
            message=(
                "OUTLOOK CONNECTED | "
                f"{self.selected_store.DisplayName}"
            )
        )

    # =================================================================
    # -- OWN ADDRESSES --
    # =================================================================

    def load_own_addresses(self):

        addresses = set()

        try:

            for account in self.namespace.Accounts:

                smtp = str(
                    getattr(account, "SmtpAddress", "") or ""
                ).strip().lower()

                if smtp:
                    addresses.add(smtp)

        except Exception as exc:

            logger.warning(
                "OWN ACCOUNT ENUMERATION ERROR | %s",
                exc
            )

        try:

            exchange_user = (
                self.namespace.CurrentUser
                .AddressEntry
                .GetExchangeUser()
            )

            if exchange_user:

                smtp = str(
                    exchange_user.PrimarySmtpAddress or ""
                ).strip().lower()

                if smtp:
                    addresses.add(smtp)

        except Exception:
            pass

        self.own_addresses = addresses

        self.emit(
            "LOG",
            message=(
                "OWN ADDRESSES EXCLUDED FROM NEW MODES | "
                f"{len(addresses)}"
            )
        )

    # =================================================================
    # -- RECURSIVE FOLDER TRAVERSAL --
    # =================================================================

    def get_all_folders(self, root_folder):

        stack = [root_folder]

        while stack:

            if self.stop_event.is_set():
                break

            folder = stack.pop()

            yield folder

            try:

                children = folder.Folders

                for index in range(
                    children.Count,
                    0,
                    -1
                ):

                    try:

                        stack.append(
                            children.Item(index)
                        )

                    except Exception as exc:

                        logger.warning(
                            "SUBFOLDER ERROR | %s",
                            exc
                        )

            except Exception as exc:

                logger.warning(
                    "FOLDER TRAVERSAL ERROR | %s",
                    exc
                )

    # =================================================================
    # -- GLOBAL MESSAGE COLLECTION --
    # =================================================================

    @staticmethod
    def get_report_tag(mail):
        try:
            value = mail.PropertyAccessor.GetProperty(OL_REPORT_TAG)
            if isinstance(value, bytes):
                return value.hex()
            return str(value or "").strip()
        except Exception:
            return ""

    @staticmethod
    def normalize_bounce_subject(subject):
        value = str(subject or "").strip().casefold()
        prefixes = (
            "undeliverable:", "delivery status notification (failure):",
            "delivery has failed:", "returned mail:", "failure notice:",
            "mail delivery failed:", "no se pudo entregar:",
            "informe de no entrega:",
        )
        changed = True
        while changed:
            changed = False
            for prefix in prefixes:
                if value.startswith(prefix):
                    value = value[len(prefix):].strip()
                    changed = True
        return value

    def collect_bounce_notice(self, item, folder_name, item_class):
        try:
            subject = str(getattr(item, "Subject", "") or "")
        except Exception:
            subject = ""
        try:
            body = str(getattr(item, "Body", "") or "")
        except Exception:
            body = ""
        try:
            sender = str(getattr(item, "SenderEmailAddress", "") or "").casefold()
        except Exception:
            sender = ""
        searchable = f"{subject}\n{body}".casefold()
        bounce_terms = (
            "undeliverable", "delivery status notification", "delivery has failed",
            "mail delivery failed", "returned mail", "failure notice",
            "couldn't be delivered", "could not be delivered", "wasn't delivered",
            "no se pudo entregar", "no pudo ser entregado", "fallo de entrega",
        )
        if item_class != OL_REPORT_ITEM and not any(term in searchable for term in bounce_terms) and not any(term in sender for term in ("mailer-daemon", "postmaster")):
            return
        try:
            received = normalize_received(getattr(item, "ReceivedTime"))
        except Exception:
            received = datetime.min
        self.bounce_notices.append({
            "subject": subject,
            "normalized_subject": self.normalize_bounce_subject(subject),
            "text": searchable,
            "recipients": set(re.findall(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", searchable, re.I)),
            "report_tag": self.get_report_tag(item),
            "timestamp": received,
            "folder": folder_name,
        })

    def collect_messages(self):

        records = []

        root_folder = (
            self.selected_store.GetRootFolder()
        )

        self.emit(
            "LOG",
            message=(
                "SCANNING ALL STORE FOLDERS | "
                f"{root_folder.Name}"
            )
        )

        time_field = "ReceivedTime" if self.direction == "INBOUND" else "SentOn"
        for folder in self.get_all_folders(root_folder):

            if self.stop_event.is_set():
                break

            self.total_folders_scanned += 1

            folder_name = str(
                getattr(
                    folder,
                    "FolderPath",
                    getattr(folder, "Name", "UNKNOWN")
                )
            )

            self.emit(
                "FOLDER",
                count=self.total_folders_scanned
            )

            try:

                items = folder.Items

                try:

                    items.Sort(
                        f"[{time_field}]",
                        True
                    )

                except Exception:
                    pass

                count = items.Count

                for index in range(1, count + 1):

                    if self.stop_event.is_set():
                        break

                    try:

                        mail = items.Item(index)
                        item_class = int(getattr(mail, "Class", 0))
                        if self.direction == "OUTBOUND" and (self.email_report or self.grouped_email_report) and item_class in {OL_MAIL_ITEM, OL_REPORT_ITEM}:
                            self.collect_bounce_notice(mail, folder_name, item_class)

                        if item_class != OL_MAIL_ITEM:
                            continue

                        received = normalize_received(getattr(mail, time_field))

                        records.append(
                            MailRecord(
                                received=received,
                                mail=mail,
                                folder_name=folder_name
                            )
                        )

                        self.total_messages_scanned += 1

                        if self.total_messages_scanned % 250 == 0:

                            self.emit(
                                "SCAN_PROGRESS",
                                scanned=self.total_messages_scanned,
                                folders=self.total_folders_scanned
                            )

                    except Exception as exc:

                        logger.warning(
                            "MESSAGE COLLECTION ERROR | %s",
                            exc
                        )

            except Exception as exc:

                logger.warning(
                    "FOLDER ACCESS ERROR | %s | %s",
                    folder_name,
                    exc
                )

        # GLOBAL CHRONOLOGICAL ORDER.

        records.sort(
            key=lambda record: record.received,
            reverse=True
        )

        self.emit(
            "SCAN_COMPLETE",
            scanned=len(records),
            folders=self.total_folders_scanned
        )

        return records

    # =================================================================
    # -- DATE MATCHING --
    # =================================================================

    @staticmethod
    def matches_date(
        received: datetime,
        row: SearchRow
    ) -> bool:

        received_date = received.date()

        if row.from_date and received_date < row.from_date:
            return False

        if row.to_date and received_date > row.to_date:
            return False

        return True

    # =================================================================
    # -- OUTPUT STRUCTURE --
    # =================================================================

    def get_sender_folder(
        self,
        received: datetime,
        sender: str,
        display_name: str
    ) -> tuple[Path, Path]:

        month_folder = (
            self.output_directory
            / received.strftime("%Y - %m")
        )

        domain_folder = (
            month_folder
            / get_domain(sender)
        )

        sender_local = (
            sender.rsplit("@", 1)[0]
            if "@" in sender
            else sender
        )

        sender_folder_name = (
            safe_filename(sender_local + "@")
            + " - "
            + safe_filename(display_name)
        )

        sender_folder = (
            domain_folder
            / sender_folder_name
        )

        sender_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        return sender_folder, domain_folder

    # =================================================================
    # -- ATTACHMENT PATH --
    # =================================================================

    def build_attachment_path(
        self,
        attachment_name: str,
        sender_folder: Path
    ) -> Path:

        original = Path(
            attachment_name.replace("\\", "/")
        ).name

        original_path = Path(original)

        stem = safe_filename(original_path.stem)

        extension = re.sub(
            r"[^A-Za-z0-9.]",
            "",
            original_path.suffix
        )

        filename = stem + extension

        if extension.lower() in IMAGE_EXTENSIONS:

            destination_folder = (
                sender_folder / "images"
            )

        else:

            destination_folder = sender_folder

        destination_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        return unique_path(
            destination_folder / filename
        )

    # =================================================================
    # -- ATTACHMENT DOWNLOAD --
    # =================================================================

    def download_attachments(
        self,
        mail,
        row: SearchRow,
        received: datetime,
        sender: str,
        display_name: str,
        subject: str,
        folder_name: str
    ):

        attachments = mail.Attachments

        attachment_count = attachments.Count

        self.total_emails += 1
        row.emails_found += 1

        self.emit(
            "EMAIL",
            row=row.row_number,
            subject=subject,
            attachments=attachment_count
        )

        if attachment_count == 0:
            return

        try:

            entry_id = str(
                getattr(mail, "EntryID", "") or ""
            )

        except Exception:
            entry_id = ""

        try:
            store_id = str(getattr(mail, "StoreID", "") or self.selected_store_id)
        except Exception:
            store_id = self.selected_store_id

        sender_folder = domain_folder = None
        report_path = self.output_directory / "ATTACHMENT_REPORT.xlsx"
        try:
            sender_folder, domain_folder = self.get_sender_folder(received, sender, display_name)
            report_path = domain_folder / "ATTACHMENT_REPORT.xlsx"
        except Exception as exc:
            logger.exception("ATTACHMENT DESTINATION SETUP ERROR")
            self.emit("ATTACHMENT_ERROR", row=row.row_number, filename="(destination folder)", error=str(exc))

        for attachment_index in range(
            1,
            attachment_count + 1
        ):

            if self.stop_event.is_set():
                return

            original_name = f"ATTACHMENT_{attachment_index}"
            inventory = None

            try:

                attachment = attachments.Item(
                    attachment_index
                )

                original_name = str(
                    attachment.FileName or "ATTACHMENT"
                )

                extension = Path(original_name.replace("\\", "/")).suffix.lower() or "NO EXTENSION"
                try:
                    attachment_size = int(getattr(attachment, "Size", 0) or 0)
                except Exception:
                    attachment_size = None

                key = DownloadManifest.make_key(
                    self.selected_store_id,
                    entry_id,
                    sender,
                    received,
                    subject,
                    attachment_index,
                    original_name
                )

                destination = self.build_attachment_path(original_name, sender_folder) if sender_folder else self.output_directory / safe_filename(Path(original_name).name)
                inventory = {
                    "attachment_key": key, "entry_id": entry_id, "store_id": store_id,
                    "sender": sender, "received": received.isoformat(sep=" "),
                    "subject": subject, "attachment_index": attachment_index,
                    "attachment_name": original_name, "file_type": extension,
                    "attachment_size": attachment_size, "destination": str(destination),
                    "processed_at": datetime.now().isoformat(sep=" "),
                    "status": "DISCOVERED", "error": "", "folder_name": folder_name
                }
                self.manifest.add_inventory(inventory)
                inventory_id = self.manifest.connection.execute("SELECT last_insert_rowid()").fetchone()[0]
                self.inventory_discovered += 1
                self.manifest.current_run_discovered = self.inventory_discovered
                self.emit("ATTACHMENT_INVENTORY", row=row.row_number, filename=original_name, status="DISCOVERED", counts=self.inventory_counts())

                if sender_folder is None:
                    raise RuntimeError("Could not create attachment destination folder")

                # Avoid duplicate downloads on reruns.

                existing = self.manifest.exists(key)

                if existing:

                    inventory.update({"destination": existing, "processed_at": datetime.now().isoformat(sep=" "), "status": "ALREADY_REGISTERED"})
                    self.manifest.update_inventory(inventory_id, inventory)
                    self.inventory_registered += 1

                    self.emit(
                        "LOG",
                        message=(
                            f"ALREADY REGISTERED | "
                            f"ROW {row.row_number or 'ALL'} | "
                            f"{original_name}"
                        )
                    )

                    continue

                attachment.SaveAsFile(
                    str(destination)
                )

                document_type = classify_document(
                    original_name
                )

                file_type = (
                    Path(original_name).suffix.lower()
                    or "NO EXTENSION"
                )

                record = {
                    "attachment_key": key,
                    "received": received.isoformat(
                        sep=" "
                    ),
                    "sender": sender,
                    "display_name": display_name,
                    "subject": subject,
                    "attachment_name": original_name,
                    "document_type": document_type,
                    "file_type": file_type,
                    "saved_file": str(destination),
                    "report_path": str(report_path),
                    "folder_name": folder_name
                }

                self.manifest.add(record)
                inventory.update({"destination": str(destination), "processed_at": datetime.now().isoformat(sep=" "), "status": "DOWNLOADED"})
                self.manifest.update_inventory(inventory_id, inventory)
                self.inventory_downloaded += 1

                row.attachments_downloaded += 1
                self.total_attachments += 1

                self.emit(
                    "ATTACHMENT",
                    row=row.row_number,
                    filename=destination.name,
                    saved=str(destination),
                    attachments=row.attachments_downloaded
                )

            except Exception as exc:

                if inventory is None:
                    # Metadata access itself failed; retain a traceable row.
                    inventory = {
                        "attachment_key": hashlib.sha256(f"{store_id}|{entry_id}|{attachment_index}|{original_name}".encode("utf-8", errors="replace")).hexdigest(),
                        "entry_id": entry_id, "store_id": store_id, "sender": sender,
                        "received": received.isoformat(sep=" "), "subject": subject,
                        "attachment_index": attachment_index, "attachment_name": original_name,
                        "file_type": Path(original_name).suffix.lower() or "NO EXTENSION",
                        "attachment_size": None, "destination": "", "processed_at": datetime.now().isoformat(sep=" "),
                        "status": "FAILED", "error": str(exc), "folder_name": folder_name
                    }
                else:
                    inventory.update({"processed_at": datetime.now().isoformat(sep=" "), "status": "FAILED", "error": str(exc)})
                if "inventory_id" not in locals():
                    self.manifest.add_inventory(inventory)
                    inventory_id = self.manifest.connection.execute("SELECT last_insert_rowid()").fetchone()[0]
                self.manifest.update_inventory(inventory_id, inventory)
                self.inventory_failed += 1
                row.errors += 1

                logger.exception(
                    "ATTACHMENT DOWNLOAD ERROR"
                )

                self.emit(
                    "ATTACHMENT_ERROR", row=row.row_number, filename=original_name,
                    error=str(exc), counts=self.inventory_counts()
                )

            finally:
                inventory_id = None

    def inventory_counts(self):
        return {
            "discovered": self.inventory_discovered,
            "downloaded": self.inventory_downloaded,
            "failed": self.inventory_failed,
            "registered": self.inventory_registered,
            "skipped": self.inventory_skipped
        }

    # =================================================================
    # -- HTML EMAIL EXPORT --
    # =================================================================

    def download_email_html(
        self,
        mail,
        received: datetime,
        sender: str,
        display_name: str,
        subject: str
    ):

        """Save the Outlook message body as an HTML file beside attachments."""

        try:
            entry_id = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_id = ""

        identity = "|".join((
            self.selected_store_id,
            entry_id,
            sender,
            received.isoformat(),
            subject
        ))
        html_key = hashlib.sha256(
            identity.encode("utf-8", errors="replace")
        ).hexdigest()

        existing = self.manifest.html_exists(html_key)
        if existing:
            self.emit("LOG", message=f"HTML ALREADY REGISTERED | {existing}")
            return

        sender_folder, _ = self.get_sender_folder(
            received,
            sender or "unknown@unknown",
            display_name or "UNKNOWN"
        )

        try:
            html_body = str(getattr(mail, "HTMLBody", "") or "")
        except Exception:
            html_body = ""

        if not html_body.strip():
            # Preserve a valid HTML document even for plain-text/empty messages.
            body = str(getattr(mail, "Body", "") or "")
            escaped = (
                body.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
            )
            html_body = (
                "<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head>"
                "<body><pre>" + escaped + "</pre></body></html>"
            )

        stamp = received.strftime("%Y%m%d_%H%M%S")
        stem = safe_filename(f"{stamp} - {subject or 'EMAIL'}")
        destination = unique_path(sender_folder / f"{stem}.html")
        temporary = destination.with_name(destination.name + ".tmp")

        try:
            temporary.write_text(html_body, encoding="utf-8", errors="replace")
            temporary.replace(destination)
            self.manifest.add_html(html_key, destination)
        finally:
            if temporary.exists():
                temporary.unlink(missing_ok=True)

        self.total_html += 1
        self.emit(
            "HTML_EMAIL",
            filename=destination.name,
            saved=str(destination),
            total=self.total_html
        )

    # =================================================================
    # -- CONTACT REPORT TRACKING --
    # =================================================================

    def track_contact(
        self,
        mail,
        sender: str,
        received: datetime,
        subject: str,
        folder_name: str
    ):

        # Messages arrive newest to oldest, so the first message seen
        # for a sender is its most recent email, and the first message
        # with attachments is its most recent email with attachments.

        entry = self.contacts.get(sender)

        if entry is None:

            entry = {
                "total": 0,
                "latest": (
                    received,
                    subject,
                    folder_name,
                    self.contact_display_name(mail, sender)
                ),
                "latest_attachment": None
            }

            self.contacts[sender] = entry

        entry["total"] += 1

        if entry["latest_attachment"] is not None:
            return

        try:

            attachments = mail.Attachments

            names = []

            for index in range(1, attachments.Count + 1):

                try:

                    names.append(
                        str(
                            attachments.Item(index).FileName
                            or "ATTACHMENT"
                        )
                    )

                except Exception:

                    names.append("ATTACHMENT")

            if names:

                entry["latest_attachment"] = (
                    received,
                    subject,
                    names,
                    folder_name,
                    self.contact_display_name(mail, sender)
                )

        except Exception as exc:

            logger.warning(
                "CONTACT ATTACHMENT READ ERROR | %s | %s",
                sender,
                exc
            )

    def save_contact_report(self):

        if not self.contacts:
            self.emit(
                "LOG",
                message="CONTACT REPORT | NO MATCHES; SAVING AN EMPTY REPORT."
            )

        rows = []

        without_attachments = 0

        for sender, entry in self.contacts.items():

            with_attachment = entry["latest_attachment"]

            if with_attachment:

                received, subject, names, folder, display = (
                    with_attachment
                )

                document_types = []

                for name in names:

                    document_type = classify_document(name)

                    if document_type not in document_types:
                        document_types.append(document_type)

                attachment_names = "; ".join(names)
                document_types_text = "; ".join(document_types)
                status = WITH_ATTACHMENT_LABEL

            else:

                received, subject, folder, display = (
                    entry["latest"]
                )

                attachment_names = ""
                document_types_text = ""
                status = NO_ATTACHMENT_LABEL

                without_attachments += 1

            rows.append([
                sender,
                display,
                get_domain(sender),
                received.strftime("%Y-%m-%d %H:%M:%S"),
                subject,
                attachment_names,
                document_types_text,
                status,
                folder,
                entry["total"]
            ])

        # Newest shown email first.

        rows.sort(
            key=lambda item: item[3],
            reverse=True
        )

        destination = (
            self.output_directory
            / (
                "CONTACTS_REPORT_"
                f"{datetime.now():%Y-%m-%d_%H%M%S}.xlsx"
            )
        )

        DomainReportManager.save_contacts(
            destination,
            rows,
            direction=self.direction
        )

        self.emit(
            "LOG",
            message=(
                f"CONTACT REPORT SAVED | {destination} | "
                f"CONTACTS: {len(rows)} | "
                f"{NO_ATTACHMENT_LABEL.upper()}: "
                f"{without_attachments}"
            )
        )

    def track_email_report(self, mail, contact, timestamp, subject, folder_name):
        """Keep one report row for every message/contact match in scope."""
        names = []
        try:
            attachments = mail.Attachments
            for index in range(1, attachments.Count + 1):
                try:
                    names.append(str(attachments.Item(index).FileName or "ATTACHMENT"))
                except Exception:
                    names.append("ATTACHMENT")
        except Exception as exc:
            logger.warning("EMAIL REPORT ATTACHMENT READ ERROR | %s | %s", contact, exc)
        types = []
        for name in names:
            kind = classify_document(name)
            if kind not in types:
                types.append(kind)
        self.email_records.append({
            "contact": contact,
            "display": self.contact_display_name(mail, contact),
            "timestamp": timestamp,
            "subject": subject,
            "names": names,
            "types": types,
            "folder": folder_name,
            "report_tag": self.get_report_tag(mail),
            "recipient_count": len(get_recipient_contacts(mail, self.own_addresses)) if self.direction == "OUTBOUND" else 1,
        })

    def has_bounceback(self, record):
        record_tag = record.get("report_tag", "")
        original_subject = self.normalize_bounce_subject(record.get("subject", ""))
        contact = record.get("contact", "").casefold()
        for notice in self.bounce_notices:
            if notice["timestamp"] != datetime.min and notice["timestamp"] < record["timestamp"]:
                continue
            if record_tag and notice["report_tag"] and record_tag == notice["report_tag"]:
                notice_recipients = {address.casefold() for address in notice["recipients"]}
                if contact in notice_recipients or (not notice_recipients and record.get("recipient_count") == 1):
                    return True
                continue
            if contact not in {address.casefold() for address in notice["recipients"]}:
                continue
            if original_subject and (
                original_subject in notice["text"]
                or original_subject == notice["normalized_subject"]
                or notice["normalized_subject"] in original_subject
            ):
                return True
        return False

    def save_email_report(self):
        if not self.email_records:
            self.emit("LOG", message="EMAIL REPORT | NO MATCHES; SAVING AN EMPTY REPORT.")
        totals = defaultdict(int)
        for record in self.email_records:
            totals[record["contact"]] += 1
        rows = []
        for record in self.email_records:
            names = record["names"]
            bounced = self.direction == "OUTBOUND" and self.has_bounceback(record)
            rows.append([
                record["contact"],
                record["display"],
                get_domain(record["contact"]),
                record["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
                record["subject"],
                "; ".join(names),
                "; ".join(record["types"]),
                WITH_ATTACHMENT_LABEL if names else NO_ATTACHMENT_LABEL,
                record["folder"],
                totals[record["contact"]],
            ])
            if self.direction == "OUTBOUND":
                rows[-1].append("BOUNCEBACK" if bounced else "NO BOUNCEBACK DETECTED")
        rows.sort(key=lambda row: row[3], reverse=True)
        destination = unique_path(
            self.output_directory / f"EMAILS_REPORT_{datetime.now():%Y-%m-%d_%H%M%S}.xlsx"
        )
        DomainReportManager.save_contacts(
            destination,
            rows,
            direction=self.direction,
            sheet_title="EMAILS",
            include_delivery_status=(self.direction == "OUTBOUND")
        )
        bounce_count = sum(1 for row in rows if row[-1] == "BOUNCEBACK") if self.direction == "OUTBOUND" else 0
        self.emit("LOG", message=f"EMAIL REPORT SAVED | {destination} | EMAILS: {len(rows)} | CONTACTS: {len(totals)} | BOUNCEBACKS: {bounce_count}")

    def track_grouped_email_report(self, mail, contact, timestamp, subject, folder_name):
        try:
            entry_id = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_id = ""
        key = entry_id or f"{timestamp.isoformat()}|{subject}|{folder_name}"
        group = self.grouped_email_records.get(key)
        if group is None:
            names = []
            try:
                attachments = mail.Attachments
                for index in range(1, attachments.Count + 1):
                    try:
                        names.append(str(attachments.Item(index).FileName or "ATTACHMENT"))
                    except Exception:
                        names.append("ATTACHMENT")
            except Exception as exc:
                logger.warning("GROUPED EMAIL REPORT ATTACHMENT READ ERROR | %s", exc)
            types = []
            for name in names:
                kind = classify_document(name)
                if kind not in types:
                    types.append(kind)
            group = {
                "timestamp": timestamp,
                "subject": subject,
                "names": names,
                "types": types,
                "folder": folder_name,
                "report_tag": self.get_report_tag(mail),
                "recipient_count": len(get_recipient_contacts(mail, self.own_addresses)),
                "contacts": {},
            }
            self.grouped_email_records[key] = group
        if contact not in group["contacts"]:
            group["contacts"][contact] = self.contact_display_name(mail, contact)

    def save_grouped_email_report(self):
        if not self.grouped_email_records:
            self.emit("LOG", message="GROUPED OUTBOUND REPORT | NO MATCHES; SAVING AN EMPTY REPORT.")
        rows = []
        bouncebacks = 0
        for group in self.grouped_email_records.values():
            contacts = list(group["contacts"].keys())
            displays = [group["contacts"][contact] for contact in contacts]
            domains = list(dict.fromkeys(get_domain(contact) for contact in contacts))
            record_statuses = []
            for contact in contacts:
                if self.has_bounceback({
                    "report_tag": group["report_tag"],
                    "contact": contact,
                    "subject": group["subject"],
                    "timestamp": group["timestamp"],
                    "recipient_count": group["recipient_count"],
                }):
                    record_statuses.append(contact)
            if record_statuses:
                bouncebacks += 1
                delivery = "BOUNCEBACK: " + "; ".join(record_statuses)
            else:
                delivery = "NO BOUNCEBACK DETECTED"
            names = group["names"]
            rows.append([
                "; ".join(contacts),
                "; ".join(displays),
                "; ".join(domains),
                group["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
                group["subject"],
                "; ".join(names),
                "; ".join(group["types"]),
                WITH_ATTACHMENT_LABEL if names else NO_ATTACHMENT_LABEL,
                group["folder"],
                len(contacts),
                delivery,
            ])
        rows.sort(key=lambda row: row[3], reverse=True)
        destination = unique_path(
            self.output_directory / f"OUTBOUND_EMAILS_BY_MESSAGE_{datetime.now():%Y-%m-%d_%H%M%S}.xlsx"
        )
        DomainReportManager.save_contacts(
            destination,
            rows,
            direction="OUTBOUND",
            sheet_title="EMAILS BY MESSAGE",
            include_delivery_status=True,
            grouped_outbound=True,
        )
        self.emit("LOG", message=f"GROUPED OUTBOUND REPORT SAVED | {destination} | MESSAGES: {len(rows)} | BOUNCEBACKS: {bouncebacks}")

    # =================================================================
    # -- PER-MESSAGE HANDLING --
    # =================================================================

    def contact_display_name(self, mail, contact):
        if self.direction == "INBOUND":
            return get_sender_display_name(mail)
        for smtp, name in get_recipient_contacts(mail, set()):
            if smtp == contact:
                return name
        return contact.split("@", 1)[0]

    def handle_message(
        self,
        record: MailRecord,
        sender: str
    ):

        mail = record.mail
        received = record.received

        # INBOUND matching follows the confirmed v1.3 rule: match the actual
        # sender against the queue and date range. Account ownership is only
        # relevant when classifying outbound messages; applying it here can
        # discard valid inbound matches (for example, aliases in the profile).
        is_own = self.direction == "OUTBOUND" and sender in self.own_addresses

        matching_rows = self.sender_index.get(
            sender,
            []
        )

        date_rows = [
            row for row in matching_rows
            if self.matches_date(received, row)
        ]
        all_date_match = self.matches_date(received, self.all_row)

        # Contact report: whole mailbox when the queue is empty,
        # otherwise only the queued contacts (dates respected).

        track = (
            self.contact_report
            and not is_own
            and ((not self.rows and all_date_match) or bool(date_rows))
        )
        report_scope_match = (not self.rows and all_date_match) or bool(date_rows)

        # Attachment targets retain the original sender/date matching.
        targets = list(date_rows) if self.download_enabled else []

        if self.download_all and not targets and not is_own and all_date_match:
            targets = [self.all_row]

        # Normal HTML mode follows the queue and date filters. The all-HTML
        # mode deliberately exports every message in the selected store.
        html_target = bool(
            self.download_html
            and (bool(date_rows) or (not self.rows and all_date_match))
        )

        email_report_match = self.email_report and not is_own and report_scope_match
        grouped_report_match = self.grouped_email_report and not is_own and report_scope_match
        if not track and not targets and not html_target and not email_report_match and not grouped_report_match:
            return

        subject = str(
            getattr(mail, "Subject", "") or ""
        )

        if track:

            self.track_contact(
                mail,
                sender,
                received,
                subject,
                record.folder_name
            )

        if email_report_match:
            self.track_email_report(
                mail, sender, received, subject, record.folder_name
            )

        if grouped_report_match and self.direction == "OUTBOUND":
            self.track_grouped_email_report(
                mail, sender, received, subject, record.folder_name
            )

        if date_rows and not self.download_enabled:
            for row in date_rows:
                row.emails_found += 1

        display_name = self.contact_display_name(mail, sender)

        if html_target and not self.stop_event.is_set():
            self.download_email_html(
                mail=mail,
                received=received,
                sender=sender,
                display_name=display_name,
                subject=subject
            )

        if not targets:
            return

        for row in targets:

            if self.stop_event.is_set():
                break

            self.emit(
                "MATCH",
                row=row.row_number,
                sender=sender,
                subject=subject,
                received=received.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

            self.download_attachments(
                mail=mail,
                row=row,
                received=received,
                sender=sender,
                display_name=display_name,
                subject=subject,
                folder_name=record.folder_name
            )

    # =================================================================
    # -- GLOBAL MATCHING --
    # =================================================================

    def process_messages(self, records):

        total = len(records)

        self.emit(
            "SEARCH_START",
            total=total
        )

        for position, record in enumerate(records, 1):

            if self.stop_event.is_set():
                break

            try:

                sender = get_sender_smtp(record.mail)
                was_sent = bool(getattr(record.mail, "Sent", False))
                if self.direction == "INBOUND":
                    # Match inbound mail the same way as v1.3: resolve sender,
                    # then apply only the sender queue and date filters. Do not
                    # use MailItem.Sent or the account-address exclusion here.
                    if sender:
                        self.direction_candidates += 1
                        matching_rows = self.sender_index.get(sender, [])
                        if any(self.matches_date(record.received, row) for row in matching_rows):
                            self.contact_date_matches += 1
                        self.handle_message(record, sender)
                elif was_sent and sender in self.own_addresses:
                    for recipient, _display in get_recipient_contacts(record.mail, self.own_addresses):
                        self.direction_candidates += 1
                        if any(self.matches_date(record.received, row) for row in self.sender_index.get(recipient, [])):
                            self.contact_date_matches += 1
                        self.handle_message(record, recipient)

            except Exception as exc:

                logger.exception(
                    "MESSAGE PROCESSING ERROR"
                )

                self.emit(
                    "LOG",
                    message=f"MESSAGE ERROR | {exc}"
                )

            if position % 25 == 0 or position == total:

                self.emit(
                    "SEARCH_PROGRESS",
                    position=position,
                    total=total,
                    emails=self.total_emails,
                    attachments=self.total_attachments
                )

        self.emit(
            "SEARCH_COMPLETE",
            emails=self.total_emails,
            attachments=self.total_attachments
        )
        self.emit(
            "LOG",
            message=(
                f"DIRECTION CLASSIFICATION | {self.direction} CANDIDATES: "
                f"{self.direction_candidates} | CONTACT/DATE MATCHES: {self.contact_date_matches}"
            )
        )

    # =================================================================
    # -- ROW FINALIZATION --
    # =================================================================

    def finalize_rows(self):

        for row in self.rows:

            if self.stop_event.is_set():
                status = "STOPPED"

            elif row.errors:
                status = "COMPLETED WITH ERRORS"

            elif row.emails_found:
                status = "COMPLETED"

            else:
                status = "NO EMAILS FOUND"

            self.emit(
                "ROW_COMPLETE",
                row=row.row_number,
                status=status,
                emails=row.emails_found,
                attachments=row.attachments_downloaded,
                errors=row.errors
            )

        if self.download_all:

            self.emit(
                "LOG",
                message=(
                    "DOWNLOAD ALL ATTACHMENTS | "
                    f"EMAILS: {self.all_row.emails_found} | "
                    f"NEW ATTACHMENTS: "
                    f"{self.all_row.attachments_downloaded} | "
                    f"ERRORS: {self.all_row.errors}"
                )
            )

    # =================================================================
    # -- EXECUTION --
    # =================================================================

    def run(self):

        pythoncom.CoInitialize()

        try:

            self.output_directory.mkdir(
                parents=True,
                exist_ok=True
            )

            # The manifest is only needed when files are downloaded.

            if self.download_enabled or self.html_enabled or self.contact_report or self.email_report or self.grouped_email_report:

                self.manifest = DownloadManifest(
                    self.output_directory
                )

            self.emit(
                "LOG",
                message="GLOBAL STORE SEARCH INITIALIZED."
            )

            self.connect()

            self.load_own_addresses()

            records = self.collect_messages()

            if not self.stop_event.is_set():

                self.process_messages(records)

            else:

                self.emit(
                    "LOG",
                    message="SEARCH STOPPED DURING COLLECTION."
                )

            self.finalize_rows()

            # Contact report (no files downloaded). Written even when
            # stopped so partial results are not lost.

            if self.contact_report:

                if self.stop_event.is_set():

                    self.emit(
                        "LOG",
                        message="CONTACT REPORT | PARTIAL (STOPPED)."
                    )

                self.save_contact_report()

            if self.email_report:
                if self.stop_event.is_set():
                    self.emit("LOG", message="EMAIL REPORT | PARTIAL (STOPPED).")
                self.save_email_report()

            if self.grouped_email_report:
                if self.stop_event.is_set():
                    self.emit("LOG", message="GROUPED OUTBOUND REPORT | PARTIAL (STOPPED).")
                self.save_grouped_email_report()

            # Rebuild per-domain and consolidated monthly reports
            # from SQLite, preserving previous successful downloads.

            if self.download_enabled:

                DomainReportManager.save_all(
                    self.manifest,
                    self.events,
                    direction=self.direction
                )

            elif self.manifest:
                inventory_rows = [list(item) for item in self.manifest.get_inventory()]
                inventory_path = self.manifest.path.parent / "ATTACHMENT_INVENTORY_REPORT.xlsx"
                DomainReportManager._write_workbook(
                    inventory_path, DomainReportManager.INVENTORY_HEADERS, inventory_rows,
                    [32, 36, 38, 23, 55, 15, 42, 16, 16, 75, 25, 22, 75, 40],
                    "ATTACHMENT INVENTORY"
                )
                self.emit("LOG", message=f"ATTACHMENT INVENTORY REPORT UPDATED | {inventory_path} | RECORDS: {len(inventory_rows)}")

            self.emit(
                "FINISHED",
                emails=self.total_emails,
                attachments=self.total_attachments,
                html=self.total_html,
                scanned=self.total_messages_scanned,
                folders=self.total_folders_scanned,
                inventory=self.inventory_counts(),
                stopped=self.stop_event.is_set()
            )

        except Exception as exc:

            logger.exception(
                "GLOBAL PIPELINE FAILURE"
            )

            self.emit(
                "FATAL",
                message=str(exc)
            )

        finally:

            if self.manifest:

                try:
                    self.manifest.close()
                except Exception:
                    pass

            self.selected_store = None
            self.namespace = None
            self.outlook = None

            pythoncom.CoUninitialize()


# =====================================================================
# -- GUI APPLICATION --
# =====================================================================

class EmailLookupApp:

    def __init__(self, root: tk.Misc, direction: str, selected_store: tk.StringVar):

        self.root = root
        self.direction = direction.upper()
        self.queue_headers = list(HEADERS)
        self.queue_headers[0] = "EMAIL / SENDER" if self.direction == "INBOUND" else "EMAIL / RECIPIENT"

        self.events = queue.Queue()
        self.stop_event = threading.Event()

        self.worker = None

        self.running = False
        self.closing = False

        self.stores = []
        self.store_display_map = {}

        self.selected_store = selected_store
        self.store_status = tk.StringVar(
            value="LOADING STORES"
        )

        self.output_directory = tk.StringVar(
            value=str(DEFAULT_OUTPUT)
        )

        self.from_date_var = tk.StringVar()
        self.to_date_var = tk.StringVar()

        # NEW MODES: BOTH OFF BY DEFAULT.

        self.download_attachments_var = tk.BooleanVar(value=False)
        self.contact_report_var = tk.BooleanVar(value=False)
        self.email_report_var = tk.BooleanVar(value=False)
        self.grouped_email_report_var = tk.BooleanVar(value=False)
        self.download_html_var = tk.BooleanVar(value=False)
        self.all_scans_var = tk.BooleanVar(value=False)

        self.status_text = tk.StringVar(
            value="READY"
        )

        self.progress_text = tk.StringVar(
            value="0 / 0"
        )

        self.email_text = tk.StringVar(value="0")
        self.attachment_text = tk.StringVar(value="0")
        self.inventory_summary_text = tk.StringVar(value="Discovered 0 · Downloaded 0 · Failed 0 · Registered 0 · Skipped 0")
        self.scanned_text = tk.StringVar(value="0")
        self.folders_text = tk.StringVar(value="0")

        self.total_messages = 0

        self._build_style()
        self._build_interface()

        self.root.after(
            100,
            self._process_events
        )

        self.root.after(
            300,
            self._refresh_stores
        )

        logger.info(
            "%s v%s INITIALIZED",
            APP_NAME,
            APP_VERSION
        )

    # =================================================================
    # -- STYLE --
    # =================================================================

    def _build_style(self):

        try:
            self.root.configure(background="#F0F2F5")
        except tk.TclError:
            pass

        style = ttk.Style()

        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "Tree.Horizontal.TProgressbar",
            thickness=14,
            background="#245A81",
            troughcolor="#D9E0E7"
        )

    # =================================================================
    # -- INTERFACE --
    # =================================================================

    def _build_interface(self):

        viewport = tk.Frame(self.root, bg="#F0F2F5")
        viewport.pack(fill="both", expand=True)
        canvas = tk.Canvas(viewport, bg="#F0F2F5", highlightthickness=0)
        scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        main = tk.Frame(canvas, bg="#F0F2F5", padx=12, pady=8)
        self.main_frame = main
        window_id = canvas.create_window((0, 0), window=main, anchor="nw")

        def resize_content(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            if main.winfo_reqheight() > canvas.winfo_height() + 2:
                if not scrollbar.winfo_ismapped():
                    scrollbar.pack(side="right", fill="y")
            else:
                if scrollbar.winfo_ismapped():
                    scrollbar.pack_forget()
                canvas.yview_moveto(0)

        def resize_viewport(event):
            canvas.itemconfigure(window_id, width=event.width)

        main.bind("<Configure>", resize_content, add="+")
        canvas.bind("<Configure>", resize_viewport, add="+")

        # HEADER

        header = tk.Frame(
            main,
            bg="#193F5C",
            padx=16,
            pady=12
        )

        header.pack(
            fill="x",
            pady=(0, 10)
        )

        tk.Label(
            header,
            text="EMAIL-LOOKUP",
            font=("Segoe UI", 16, "bold"),
            fg="white",
            bg="#193F5C"
        ).pack(side="left")

        tk.Label(
            header,
            text=(
                f"VERSION {APP_VERSION} | "
                "GLOBAL OUTLOOK ATTACHMENT SEARCH"
            ),
            font=("Segoe UI", 9),
            fg="#D5E5F0",
            bg="#193F5C"
        ).pack(side="right")

        # STORE PANEL

        store_panel = tk.Frame(
            main,
            bg="white",
            padx=12,
            pady=10
        )

        store_panel.pack(
            fill="x",
            pady=(0, 10)
        )

        store_top = tk.Frame(
            store_panel,
            bg="white"
        )

        store_top.pack(fill="x")

        tk.Label(
            store_top,
            text="OUTLOOK STORE SELECTION",
            font=("Segoe UI", 11, "bold"),
            fg="#193F5C",
            bg="white"
        ).pack(side="left")

        self._button(
            store_top,
            "REFRESH STORES",
            self._refresh_stores
        )

        store_bottom = tk.Frame(
            store_panel,
            bg="white"
        )

        store_bottom.pack(
            fill="x",
            pady=(8, 0)
        )

        self.store_combo = ttk.Combobox(
            store_bottom,
            textvariable=self.selected_store,
            state="readonly",
            font=("Segoe UI", 10),
            width=75
        )

        self.store_combo.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=5
        )

        self.store_combo.bind(
            "<<ComboboxSelected>>",
            self._on_store_selected
        )

        tk.Label(
            store_bottom,
            textvariable=self.store_status,
            font=("Segoe UI", 9, "bold"),
            fg="#245A81",
            bg="white"
        ).pack(
            side="left",
            padx=12
        )

        # TOOLBAR

        toolbar = tk.Frame(
            main,
            bg="#F0F2F5"
        )

        toolbar.pack(
            fill="x",
            pady=(0, 10)
        )

        self._button(
            toolbar,
            "ADD 100 ROWS",
            self._add_rows
        )

        self._button(
            toolbar,
            "DELETE SELECTED",
            self._delete_selected
        )

        self._button(
            toolbar,
            "CLEAR INPUT",
            self._clear_input
        )

        self._button(
            toolbar,
            "START SEARCH",
            self._start,
            "#245A81",
            "white"
        )

        self._button(
            toolbar,
            "STOP",
            self._stop,
            "#8B3434",
            "white"
        )

        # DATA RANGE APPLIES TO THE DIRECTION-SPECIFIC TIMESTAMP.
        date_frame = tk.Frame(main, bg="#F0F2F5")
        date_frame.pack(fill="x", pady=(0, 8))
        tk.Label(date_frame, text="DATA RANGE", font=("Segoe UI", 10, "bold"), bg="#F0F2F5", fg="#193F5C").pack(side="left", padx=(0, 10))
        tk.Label(date_frame, text="FROM DATE", bg="#F0F2F5").pack(side="left")
        tk.Entry(date_frame, textvariable=self.from_date_var, width=14).pack(side="left", padx=(5, 12), ipady=4)
        tk.Label(date_frame, text="TO DATE", bg="#F0F2F5").pack(side="left")
        tk.Entry(date_frame, textvariable=self.to_date_var, width=14).pack(side="left", padx=5, ipady=4)
        tk.Label(date_frame, text="MM/DD/YYYY; blank = all dates", fg="#687888", bg="#F0F2F5").pack(side="left", padx=8)

        # SEARCH SCOPE, REPORT TYPES AND DOWNLOAD PERMISSIONS
        settings = tk.Frame(main, bg="#F0F2F5")
        settings.pack(fill="x", pady=(0, 10))

        scope_box = tk.LabelFrame(settings, text="SEARCH SCOPE", font=("Segoe UI", 9, "bold"), bg="#F0F2F5", fg="#193F5C", padx=8, pady=6)
        scope_box.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self._toggle_button(scope_box, "ALL EMAIL SCANS", self.all_scans_var)
        tk.Label(scope_box, text="On = ignore contact queue; dates still apply.", font=("Segoe UI", 8), fg="#687888", bg="#F0F2F5").pack(anchor="w", pady=(6, 0))

        reports_box = tk.LabelFrame(settings, text="REPORT TYPES (each creates its own Excel file)", font=("Segoe UI", 9, "bold"), bg="#F0F2F5", fg="#193F5C", padx=8, pady=6)
        reports_box.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self._toggle_button(reports_box, "CONTACTS · latest per contact", self.contact_report_var)
        self._toggle_button(reports_box, "EMAILS · one row per recipient", self.email_report_var)
        if self.direction == "OUTBOUND":
            self._toggle_button(reports_box, "EMAILS · one row per message", self.grouped_email_report_var)
        tk.Label(reports_box, text="Reports use queue contacts and the data range.", font=("Segoe UI", 8), fg="#687888", bg="#F0F2F5").pack(anchor="w", pady=(6, 0))

        downloads_box = tk.LabelFrame(settings, text="DOWNLOADS (off unless enabled)", font=("Segoe UI", 9, "bold"), bg="#F0F2F5", fg="#193F5C", padx=8, pady=6)
        downloads_box.pack(side="left", fill="both", expand=True)
        self._toggle_button(downloads_box, "DOWNLOAD ATTACHMENTS", self.download_attachments_var)
        self._toggle_button(downloads_box, "DOWNLOAD HTML", self.download_html_var)
        tk.Label(downloads_box, text="Only these switches authorize file downloads.", font=("Segoe UI", 8), fg="#687888", bg="#F0F2F5").pack(anchor="w", pady=(6, 0))

        # DATA GRID

        grid_panel = tk.Frame(
            main,
            bg="white",
            padx=10,
            pady=10
        )

        grid_panel.pack(
            fill="both",
            expand=True,
            pady=(0, 10)
        )

        tk.Label(
            grid_panel,
            text="EMAIL SEARCH QUEUE",
            font=("Segoe UI", 12, "bold"),
            bg="white",
            fg="#193F5C"
        ).pack(
            anchor="w",
            pady=(0, 8)
        )

        initial_data = [
            ["", "", "", "READY", "", ""]
            for _ in range(INITIAL_ROWS)
        ]

        self.sheet = Sheet(
            grid_panel,
            data=initial_data,
            headers=self.queue_headers,
            show_x_scrollbar=True,
            show_y_scrollbar=True,
            height=260
        )

        self.sheet.pack(
            fill="both",
            expand=True
        )

        self.sheet.enable_bindings((
            "single_select",
            "row_select",
            "column_select",
            "drag_select",
            "select_all",
            "copy",
            "cut",
            "paste",
            "delete",
            "undo",
            "edit_cell",
            "right_click_popup_menu",
            "rc_select",
            "arrowkeys",
            "tab",
            "enter",
            "column_width_resize",
            "row_height_resize",
        ))

        self._last_sheet_width = 0
        self._sheet_resize_job = None
        self.sheet.bind("<Configure>", self._on_sheet_configure, add="+")
        self.sheet.after_idle(self._fit_sheet_columns)

        # OUTPUT DIRECTORY

        output_frame = tk.Frame(
            main,
            bg="#F0F2F5"
        )

        output_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        tk.Label(
            output_frame,
            text="SELECTED ROOT / DOWNLOAD DIRECTORY",
            font=("Segoe UI", 10, "bold"),
            bg="#F0F2F5",
            fg="#193F5C"
        ).pack(anchor="w")

        tk.Entry(
            output_frame,
            textvariable=self.output_directory,
            font=("Segoe UI", 10),
            relief="solid",
            bd=1
        ).pack(
            side="left",
            fill="x",
            expand=True,
            ipady=6,
            pady=4
        )

        self._button(
            output_frame,
            "BROWSE",
            self._browse
        )

        # PROGRESS PANEL

        progress_panel = tk.Frame(
            main,
            bg="white",
            padx=12,
            pady=10
        )

        progress_panel.pack(
            fill="x",
            pady=(0, 10)
        )

        top = tk.Frame(
            progress_panel,
            bg="white"
        )

        top.pack(fill="x")

        tk.Label(
            top,
            text="PIPELINE STATUS",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#193F5C"
        ).pack(side="left")

        tk.Label(
            top,
            textvariable=self.status_text,
            font=("Segoe UI", 10, "bold"),
            bg="white",
            fg="#245A81"
        ).pack(side="right")

        self.progress = ttk.Progressbar(
            progress_panel,
            style="Tree.Horizontal.TProgressbar",
            mode="determinate",
            maximum=100
        )

        self.progress.pack(
            fill="x",
            pady=8
        )

        stats = tk.Frame(
            progress_panel,
            bg="white"
        )

        stats.pack(fill="x")

        self._stat(
            stats,
            "MESSAGES SCANNED",
            self.scanned_text
        )

        self._stat(
            stats,
            "FOLDERS SCANNED",
            self.folders_text
        )

        self._stat(
            stats,
            "EMAILS FOUND",
            self.email_text
        )

        self._stat(
            stats,
            "ATTACHMENTS",
            self.attachment_text
        )

        tk.Label(stats, textvariable=self.inventory_summary_text, font=("Segoe UI", 9, "bold"), fg="#193F5C", bg="white").pack(side="left", padx=12)

        self._stat(
            stats,
            "PROGRESS",
            self.progress_text
        )

        # ACTIVITY LOG

        log_panel = tk.Frame(
            main,
            bg="white",
            padx=10,
            pady=8
        )

        log_panel.pack(
            fill="both",
            expand=False
        )

        tk.Label(
            log_panel,
            text="ACTIVITY LOG",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#193F5C"
        ).pack(anchor="w")

        self.log_text = tk.Text(
            log_panel,
            height=4,
            font=("Consolas", 9),
            bg="#17212B",
            fg="#D8E4EC",
            insertbackground="white",
            relief="flat",
            wrap="word",
            state="disabled"
        )

        self.log_text.pack(
            fill="both",
            expand=True,
            pady=(6, 0)
        )

        self._log(f"{APP_NAME} v{APP_VERSION} | {self.direction} READY.")

        self._log(
            "SELECT AN OUTLOOK STORE BEFORE STARTING."
        )

        self._log(
            "ALL STORE FOLDERS WILL BE SCANNED."
        )

        self._log(
            "REPORTS: PER-DOMAIN + CONSOLIDATED MONTHLY EXCEL."
        )

        self._log(
            "ALL SETTINGS START OFF. Choose report types and explicitly enable file downloads."
        )

    # =================================================================
    # -- GUI HELPERS --
    # =================================================================

    def _button(
        self,
        parent,
        label,
        command,
        background="#E1E7EC",
        foreground="#193F5C"
    ):

        button = tk.Button(
            parent,
            text=label,
            command=command,
            font=("Segoe UI", 10, "bold"),
            bg=background,
            fg=foreground,
            activebackground="#193F5C",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=8
        )

        button.pack(
            side="left",
            padx=(0, 6)
        )

        return button

    def _toggle_button(
        self,
        parent,
        label,
        variable
    ):

        off_background = "#E1E7EC"
        on_background = "#245A81"

        button = tk.Checkbutton(
            parent,
            text=f"{label}  |  OFF",
            variable=variable,
            indicatoron=False,
            font=("Segoe UI", 10, "bold"),
            bg=off_background,
            fg="#193F5C",
            selectcolor=on_background,
            activebackground="#193F5C",
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=12,
            pady=8
        )

        def refresh():

            if variable.get():

                button.configure(
                    text=f"{label}  |  ON",
                    fg="white"
                )

            else:

                button.configure(
                    text=f"{label}  |  OFF",
                    fg="#193F5C"
                )

        button.configure(command=refresh)

        button.pack(
            side="top",
            anchor="w",
            fill="x",
            pady=2
        )

        return button

    def _stat(self, parent, label, variable):

        frame = tk.Frame(
            parent,
            bg="white"
        )

        frame.pack(
            side="left",
            padx=(0, 20)
        )

        tk.Label(
            frame,
            text=label,
            font=("Segoe UI", 9),
            fg="#687888",
            bg="white"
        ).pack(anchor="w")

        tk.Label(
            frame,
            textvariable=variable,
            font=("Segoe UI", 12, "bold"),
            fg="#193F5C",
            bg="white"
        ).pack(anchor="w")

    def _log(self, message: str):

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        self.log_text.configure(
            state="normal"
        )

        self.log_text.insert(
            "end",
            f"{timestamp} | {message}\n"
        )

        self.log_text.see("end")

        self.log_text.configure(
            state="disabled"
        )

        logger.info(message)

    # =================================================================
    # -- STORE SELECTION --
    # =================================================================

    def _refresh_stores(self):

        if self.running:
            return

        self.store_status.set(
            "LOADING STORES..."
        )

        self._log(
            "REFRESHING OUTLOOK STORE LIST..."
        )

        try:

            previous_id = self.store_display_map.get(
                self.selected_store.get()
            )

            stores = enumerate_outlook_stores()

            self.stores = stores
            self.store_display_map = {}

            values = []

            for index, store in enumerate(stores, 1):

                display = (
                    f"{index:02d} | {store.display_name}"
                )

                values.append(display)

                self.store_display_map[display] = (
                    store.store_id
                )

            self.store_combo["values"] = values

            selected = None

            if previous_id:

                for display, store_id in (
                    self.store_display_map.items()
                ):

                    if store_id == previous_id:
                        selected = display
                        break

            if selected is None and values:
                selected = values[0]

            if selected:

                self.selected_store.set(selected)

                self.store_status.set(
                    f"{len(stores)} STORE(S) AVAILABLE"
                )

                self._on_store_selected()

            else:

                self.selected_store.set("")

                self.store_status.set(
                    "NO STORES FOUND"
                )

                self._log(
                    "NO OUTLOOK STORES FOUND."
                )

        except Exception as exc:

            self.store_status.set(
                "STORE CONNECTION ERROR"
            )

            logger.exception(
                "STORE REFRESH ERROR"
            )

            self._log(
                f"STORE REFRESH ERROR | {exc}"
            )

            messagebox.showerror(
                "OUTLOOK STORE ERROR",
                str(exc)
            )

    def _on_store_selected(self, event=None):

        display = self.selected_store.get()

        store_id = self.store_display_map.get(
            display
        )

        if not store_id:

            self.store_status.set(
                "INVALID STORE"
            )

            return

        self.store_status.set(
            "STORE SELECTED"
        )

        self._log(
            f"SELECTED STORE | {display}"
        )

    def _get_selected_store_id(self):

        store_id = self.store_display_map.get(
            self.selected_store.get()
        )

        if not store_id:

            raise ValueError(
                "SELECT A VALID OUTLOOK STORE."
            )

        return store_id

    # =================================================================
    # -- TKSHEET 7.6.0 DATA ACCESS --
    # =================================================================

    def _get_sheet_data(self):

        return self.sheet.get_sheet_data()

    def apply_layout_density(self, density):
        compact = density == "Compact"
        self.main_frame.configure(padx=12 if compact else 20, pady=8 if compact else 16)
        self.sheet.configure(height=220 if compact else 340)
        self.log_text.configure(height=4 if compact else 7)
        self.root.update_idletasks()

    def _on_sheet_configure(self, event):
        if event.width < 200 or abs(event.width - self._last_sheet_width) < 12:
            return
        if self._sheet_resize_job is None:
            self._sheet_resize_job = self.root.after_idle(self._fit_sheet_columns)

    def _fit_sheet_columns(self):
        self._sheet_resize_job = None
        width = self.sheet.winfo_width()
        if width < 200 or abs(width - self._last_sheet_width) < 12:
            return
        self._last_sheet_width = width
        available = max(700, width - 12)
        ratios = (0.38, 0.14, 0.14, 0.16, 0.09, 0.09)
        widths = [int(available * ratio) for ratio in ratios]
        widths[-1] += available - sum(widths)
        self.sheet.set_column_widths(widths)

    def _set_sheet_data(self, data):

        self.sheet.set_sheet_data(
            data,
            reset_col_positions=False,
            reset_row_positions=False
        )

        self.sheet.set_column_widths([
            310, 120, 120, 190, 110, 110
        ])

    def _add_rows(self):

        if self.running:
            return

        data = self._get_sheet_data()

        data.extend([
            ["", "", "", "READY", "", ""]
            for _ in range(INITIAL_ROWS)
        ])

        self._set_sheet_data(data)

        self._log(
            f"ADDED {INITIAL_ROWS} ROWS."
        )

    def _delete_selected(self):

        if self.running:
            return

        selected = self.sheet.get_selected_rows()

        if not selected:

            self._log(
                "NO ROWS SELECTED."
            )

            return

        data = self._get_sheet_data()

        for index in sorted(selected, reverse=True):

            if 0 <= index < len(data):
                data.pop(index)

        if not data:

            data = [
                ["", "", "", "READY", "", ""]
                for _ in range(INITIAL_ROWS)
            ]

        self._set_sheet_data(data)

        self._log(
            f"DELETED {len(selected)} ROWS."
        )

    def _clear_input(self):

        if self.running:
            return

        data = self._get_sheet_data()

        for row in data:

            while len(row) < len(self.queue_headers):
                row.append("")

            row[:] = [
                "",
                "",
                "",
                "READY",
                "",
                ""
            ]

        self._set_sheet_data(data)

        self._log(
            "INPUT QUEUE CLEARED."
        )

    # =================================================================
    # -- INPUT VALIDATION --
    # =================================================================

    def _collect_rows(self):

        data = self._get_sheet_data()

        rows = []

        for index, values in enumerate(data):

            values = list(values)

            while len(values) < 3:
                values.append("")

            sender = str(
                values[0] or ""
            ).strip().lower()

            if not sender:
                continue

            if not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                sender
            ):

                raise ValueError(
                    f"ROW {index + 1}: INVALID EMAIL: {sender}"
                )

            from_date = parse_date(values[1])
            to_date = parse_date(values[2])

            if (
                from_date
                and to_date
                and from_date > to_date
            ):

                raise ValueError(
                    f"ROW {index + 1}: "
                    "FROM DATE CANNOT BE AFTER TO DATE."
                )

            rows.append(
                SearchRow(
                    row_number=index + 1,
                    sender=sender,
                    from_date=from_date,
                    to_date=to_date
                )
            )

        return rows

    # =================================================================
    # -- OUTPUT DIRECTORY --
    # =================================================================

    def _browse(self):

        selected = filedialog.askdirectory(
            title="SELECT DOWNLOAD ROOT",
            initialdir=self.output_directory.get()
        )

        if selected:
            self.output_directory.set(selected)

    # =================================================================
    # -- START --
    # =================================================================

    def _start(self):

        if self.running:
            return

        download_attachments = bool(self.download_attachments_var.get())
        contact_report = bool(self.contact_report_var.get())
        email_report = bool(self.email_report_var.get())
        grouped_email_report = bool(self.grouped_email_report_var.get())
        download_html = bool(self.download_html_var.get())

        try:

            rows = self._collect_rows()
            global_from = parse_date(self.from_date_var.get())
            global_to = parse_date(self.to_date_var.get())
            if global_from and global_to and global_from > global_to:
                raise ValueError("FROM DATE CANNOT BE AFTER TO DATE.")
            for row in rows:
                row.from_date = max(filter(None, (row.from_date, global_from)), default=None)
                row.to_date = min(filter(None, (row.to_date, global_to)), default=None)
                if row.from_date and row.to_date and row.from_date > row.to_date:
                    raise ValueError(f"ROW {row.row_number}: DATE RANGE DOES NOT OVERLAP THE DATA RANGE.")

            all_scans = bool(self.all_scans_var.get())
            download_all = download_attachments and (all_scans or not rows)

            store_id = self._get_selected_store_id()

        except Exception as exc:

            messagebox.showerror(
                "INPUT VALIDATION",
                str(exc)
            )

            return

        if not (contact_report or email_report or grouped_email_report or download_attachments or download_html):

            messagebox.showwarning(
                "NO OPERATION SELECTED",
                "Choose a report type, or turn on DOWNLOAD ATTACHMENTS "
                "or DOWNLOAD HTML before starting the search."
            )

            return

        output_text = self.output_directory.get().strip()

        if not output_text:

            messagebox.showerror(
                "OUTPUT DIRECTORY",
                "SELECT A DOWNLOAD DIRECTORY."
            )

            return

        output = Path(output_text) / self.direction

        try:

            output.mkdir(
                parents=True,
                exist_ok=True
            )

        except Exception as exc:

            messagebox.showerror(
                "OUTPUT DIRECTORY",
                str(exc)
            )

            return

        self.stop_event.clear()
        self.running = True

        self.total_messages = 0

        self.progress.configure(value=0)

        self.progress_text.set("0 / 0")

        self.email_text.set("0")
        self.attachment_text.set("0")
        self.inventory_summary_text.set(self._format_inventory_counts({}))
        self.scanned_text.set("0")
        self.folders_text.set("0")

        if not all_scans:
            data = self._get_sheet_data()
            for row in rows:
                index = row.row_number - 1
                data[index][3] = "QUEUED"
                data[index][4] = ""
                data[index][5] = ""
            self._set_sheet_data(data)

        self.status_text.set(
            "CONNECTING TO OUTLOOK"
        )

        self._log(
            f"{self.direction} STARTING SEARCH | ROWS: {len(rows)}"
        )

        self._log(
            f"SELECTED STORE | {self.selected_store.get()}"
        )

        self._log(
            "SEARCH SCOPE | ALL STORE FOLDERS."
        )

        self._log(
            f"SEARCH ORDER | {('ReceivedTime' if self.direction == 'INBOUND' else 'SentOn')} DESC | NEWEST TO OLDEST."
        )

        self._log(
            "OUTPUT | YYYY - MM / @DOMAIN / SENDER."
        )

        self._log(
            "REPORT | ATTACHMENT_REPORT.XLSX PER DOMAIN."
        )

        self._log(
            "SETTINGS | QUEUE: "
            + ("IGNORED (ALL SCAN)" if all_scans else (f"{len(rows)} CONTACT ROW(S)" if rows else "ALL CONTACTS"))
            + " | DOWNLOAD ATTACHMENTS: "
            + ("ON" if download_attachments else "OFF")
            + " | CONTACT REPORT: "
            + ("ON" if contact_report else "OFF")
            + " | EMAIL REPORT: "
            + ("ON" if email_report else "OFF")
            + " | MESSAGE-GROUPED REPORT: "
            + ("ON" if grouped_email_report else "OFF")
            + " | DOWNLOAD HTML: "
            + ("ON" if download_html else "OFF")
        )

        if contact_report:

            self._log(
                "CONTACT REPORT SCOPE | "
                + (
                    f"{len(rows)} QUEUED ROW(S)."
                    if rows and not all_scans
                    else "WHOLE MAILBOX."
                )
            )

        if email_report:
            self._log(
                "EMAIL REPORT SCOPE | "
                + (f"{len(rows)} QUEUED ROW(S)." if rows and not all_scans else "ALL CONTACTS IN DATA RANGE.")
            )

        if grouped_email_report:
            self._log("GROUPED OUTBOUND REPORT SCOPE | ONE ROW PER MESSAGE; MATCHING RECIPIENTS IN ONE CELL.")

        engine_rows = [] if all_scans else rows
        engine = OutlookDownloader(
            output_directory=output,
            events=self.events,
            stop_event=self.stop_event,
            rows=engine_rows,
            selected_store_id=store_id,
            direction=self.direction,
            download_attachments=download_attachments,
            download_all=download_all,
            contact_report=contact_report,
            email_report=email_report,
            grouped_email_report=grouped_email_report,
            download_html=download_html,
            scan_all=all_scans
        )
        engine.all_row.from_date = global_from
        engine.all_row.to_date = global_to

        self.worker = threading.Thread(
            target=engine.run,
            name="EMAIL-LOOKUP-STORE-WORKER",
            daemon=True
        )

        self.worker.start()

    # =================================================================
    # -- STOP --
    # =================================================================

    def _stop(self):

        if not self.running:
            return

        self.stop_event.set()

        self.status_text.set(
            "STOPPING..."
        )

        self._log(
            "STOP REQUESTED."
        )

    # =================================================================
    # -- ROW UPDATE --
    # =================================================================

    def _update_row(
        self,
        row_number,
        status,
        emails=None,
        attachments=None
    ):

        data = self._get_sheet_data()

        index = row_number - 1

        # ROW 0 = "DOWNLOAD ALL" PSEUDO-ROW (NOT IN THE GRID).

        if not 0 <= index < len(data):
            return

        while len(data[index]) < len(self.queue_headers):
            data[index].append("")

        data[index][3] = status

        if emails is not None:
            data[index][4] = str(emails)

        if attachments is not None:
            data[index][5] = str(attachments)

        self._set_sheet_data(data)

    # =================================================================
    # -- EVENT PROCESSING --
    # =================================================================

    def _process_events(self):

        try:

            while True:

                event = self.events.get_nowait()

                name = event.get("event")

                if name == "LOG":

                    self._log(
                        event.get("message", "")
                    )

                elif name == "FOLDER":

                    self.folders_text.set(
                        str(event["count"])
                    )

                elif name == "SCAN_PROGRESS":

                    self.scanned_text.set(
                        str(event["scanned"])
                    )

                    self.folders_text.set(
                        str(event["folders"])
                    )

                elif name == "SCAN_COMPLETE":

                    self.scanned_text.set(
                        str(event["scanned"])
                    )

                    self.folders_text.set(
                        str(event["folders"])
                    )

                    self._log(
                        f"COLLECTION COMPLETE | "
                        f"FOLDERS: {event['folders']} | "
                        f"MESSAGES: {event['scanned']}"
                    )

                elif name == "EMAIL":

                    self._log(
                        f"EMAIL FOUND | ROW {event['row'] or 'ALL'} | "
                        f"{event['subject']} | "
                        f"ATTACHMENTS: {event['attachments']}"
                    )

                elif name == "MATCH":

                    self._update_row(
                        event["row"],
                        "MATCH FOUND"
                    )

                    self._log(
                        f"MATCH | ROW {event['row'] or 'ALL'} | "
                        f"{event['sender']} | "
                        f"{event['received']} | "
                        f"{event['subject']}"
                    )

                elif name == "ATTACHMENT":

                    self._update_row(
                        event["row"],
                        "DOWNLOADING",
                        attachments=event["attachments"]
                    )

                    self._log(
                        f"DOWNLOADED | ROW {event['row'] or 'ALL'} | "
                        f"{event['filename']} | "
                        f"{event['saved']}"
                    )

                elif name == "ATTACHMENT_INVENTORY":
                    self.inventory_summary_text.set(self._format_inventory_counts(event.get("counts", {})))

                elif name == "ATTACHMENT_ERROR":
                    self.inventory_summary_text.set(self._format_inventory_counts(event.get("counts", {})))
                    detail = f"ATTACHMENT FAILED | {event.get('filename', '(unknown filename)')} | {event.get('error', 'Unknown error')}"
                    self._log(detail)

                elif name == "HTML_EMAIL":

                    self._log(
                        f"HTML SAVED | {event['filename']} | {event['saved']}"
                    )

                elif name == "SEARCH_START":

                    self.total_messages = event["total"]

                    self.progress.configure(
                        maximum=max(1, self.total_messages),
                        value=0
                    )

                    self.progress_text.set(
                        f"0 / {self.total_messages}"
                    )

                    self.status_text.set(
                        "SEARCHING CHRONOLOGICALLY"
                    )

                    self._log(
                        f"GLOBAL SEARCH STARTED | "
                        f"{self.total_messages} MESSAGES."
                    )

                elif name == "SEARCH_PROGRESS":

                    self.progress.configure(
                        value=event["position"]
                    )

                    self.progress_text.set(
                        f"{event['position']} / {event['total']}"
                    )

                    self.email_text.set(
                        str(event["emails"])
                    )

                    self.attachment_text.set(
                        str(event["attachments"])
                    )

                elif name == "SEARCH_COMPLETE":

                    self.progress.configure(
                        value=self.total_messages
                    )

                    self.progress_text.set(
                        f"{self.total_messages} / "
                        f"{self.total_messages}"
                    )

                    self._log(
                        "GLOBAL MATCHING COMPLETE."
                    )

                elif name == "ROW_COMPLETE":

                    self._update_row(
                        event["row"],
                        event["status"],
                        event["emails"],
                        event["attachments"]
                    )

                    self._log(
                        f"ROW {event['row']} | {event['status']} | "
                        f"EMAILS: {event['emails']} | "
                        f"ATTACHMENTS: {event['attachments']}"
                    )

                elif name == "FINISHED":

                    self.running = False

                    self.email_text.set(
                        str(event["emails"])
                    )

                    self.attachment_text.set(
                        str(event["attachments"])
                    )

                    self.scanned_text.set(
                        str(event["scanned"])
                    )

                    self.folders_text.set(
                        str(event["folders"])
                    )

                    self.status_text.set(
                        "STOPPED" if event["stopped"]
                        else "COMPLETED"
                    )

                    self.inventory_summary_text.set(self._format_inventory_counts(event.get("inventory", {})))

                    self._log(
                        f"FINISHED | EMAILS: {event['emails']} | "
                        f"NEW ATTACHMENTS: {event['attachments']} | "
                        f"HTML EMAILS: {event.get('html', 0)} | "
                        f"FOLDERS: {event['folders']} | "
                        f"MESSAGES: {event['scanned']}"
                    )

                    counts = event.get("inventory", {})
                    if counts.get("failed", 0):
                        messagebox.showwarning(
                            "Attachment download failures",
                            f"Discovered: {counts.get('discovered', 0)}\n"
                            f"Downloaded: {counts.get('downloaded', 0)}\n"
                            f"Failed: {counts.get('failed', 0)}\n"
                            f"Already registered: {counts.get('registered', 0)}\n"
                            f"Skipped: {counts.get('skipped', 0)}\n\n"
                            "See the activity log and ATTACHMENT_INVENTORY_REPORT.xlsx for filenames and error details."
                        )

                    self._log(
                        "REPORTS UPDATED."
                    )

                    if self.closing:

                        self.root.destroy()
                        return

                elif name == "FATAL":

                    self.running = False

                    self.status_text.set("FAILED")

                    self._log(
                        f"FATAL ERROR | {event['message']}"
                    )

                    messagebox.showerror(
                        "EMAIL-LOOKUP ERROR",
                        event["message"]
                    )

                    if self.closing:

                        self.root.destroy()
                        return

        except queue.Empty:
            pass

        if not self.closing:

            self.root.after(
                100,
                self._process_events
            )

    # =================================================================
    # -- SHUTDOWN --
    # =================================================================

    def _on_close(self):

        if self.running:

            answer = messagebox.askyesno(
                "EXIT EMAIL-LOOKUP",
                "A SEARCH IS RUNNING.\n\n"
                "STOP AND CLOSE WHEN THE WORKER FINISHES?"
            )

            if not answer:
                return

            self.closing = True
            self.stop_event.set()

            self.status_text.set(
                "STOPPING BEFORE EXIT"
            )

            self._log(
                "CLOSE REQUESTED | WAITING FOR WORKER."
            )

            return

        self.root.destroy()

    @staticmethod
    def _format_inventory_counts(counts):
        return (f"Discovered {counts.get('discovered', 0)} · Downloaded {counts.get('downloaded', 0)} · "
                f"Failed {counts.get('failed', 0)} · Registered {counts.get('registered', 0)} · "
                f"Skipped {counts.get('skipped', 0)}")


# =====================================================================
# -- CROSS-EXAMINATION ENGINE AND TAB --
# =====================================================================

class CrossExaminationEngine:

    def __init__(self, store_id, contacts, events, stop_event, output_path):
        self.store_id = store_id
        self.contacts = contacts
        self.events = events
        self.stop_event = stop_event
        self.output_path = output_path
        self.own_addresses = set()
        self.namespace = None
        self.outlook = None
        self.store = None
        self.sent = []
        self.replies = []
        self.folder_count = 0
        self.scanned = 0

    def emit(self, name, **data):
        self.events.put({"event": name, **data})

    def connect(self):
        self.outlook = win32com.client.Dispatch("Outlook.Application")
        self.namespace = self.outlook.GetNamespace("MAPI")
        for index in range(1, self.namespace.Stores.Count + 1):
            if self.stop_event.is_set():
                break
            try:
                store = self.namespace.Stores.Item(index)
                if str(store.StoreID) == self.store_id:
                    self.store = store
                    break
            except Exception:
                continue
        if self.store is None:
            raise RuntimeError("Selected Outlook Store was not found. Refresh the Store list.")
        self.load_own_addresses()
        self.emit("LOG", message=f"CROSS-EXAMINATION | STORE: {self.store.DisplayName}")

    def load_own_addresses(self):
        try:
            for account in self.namespace.Accounts:
                try:
                    address = str(getattr(account, "SmtpAddress", "") or "").strip().lower()
                    if address:
                        self.own_addresses.add(address)
                except Exception:
                    pass
        except Exception as exc:
            logger.warning("CROSS-EXAMINATION ACCOUNT ENUMERATION ERROR | %s", exc)
        try:
            user = self.namespace.CurrentUser.AddressEntry.GetExchangeUser()
            if user and user.PrimarySmtpAddress:
                self.own_addresses.add(str(user.PrimarySmtpAddress).strip().lower())
        except Exception:
            pass

    def iter_folders(self, root):
        stack = [root]
        while stack and not self.stop_event.is_set():
            folder = stack.pop()
            yield folder
            try:
                children = folder.Folders
                for index in range(children.Count, 0, -1):
                    try:
                        stack.append(children.Item(index))
                    except Exception as exc:
                        logger.warning("CROSS-EXAMINATION SUBFOLDER ERROR | %s", exc)
            except Exception as exc:
                logger.warning("CROSS-EXAMINATION FOLDER ERROR | %s", exc)

    @staticmethod
    def subject_key(subject):
        value = str(subject or "").strip().casefold()
        prefix = re.compile(r"^(?:(?:re|fw|fwd|aw|sv|答复|回复)\s*:\s*)+", re.I)
        while True:
            cleaned = prefix.sub("", value).strip()
            if cleaned == value:
                break
            value = cleaned
        return re.sub(r"\s+", " ", value)

    @staticmethod
    def body_text(mail):
        try:
            value = str(getattr(mail, "Body", "") or "")
        except Exception:
            value = ""
        value = value.replace("\x00", "")
        if len(value) > 30000:
            value = value[:29980] + "\n[TRUNCATED TO FIT EXCEL CELL]"
        return value

    def message_record(self, mail, folder, timestamp, contact, display, kind):
        try:
            conversation_id = str(getattr(mail, "ConversationID", "") or "").strip()
        except Exception:
            conversation_id = ""
        try:
            conversation_index = str(getattr(mail, "ConversationIndex", "") or "").strip()
        except Exception:
            conversation_index = ""
        return {
            "mail": mail,
            "timestamp": timestamp,
            "contact": contact,
            "display": display,
            "subject": str(getattr(mail, "Subject", "") or ""),
            "subject_key": self.subject_key(getattr(mail, "Subject", "")),
            "body": self.body_text(mail),
            "conversation_id": conversation_id,
            "conversation_index": conversation_index,
            "folder": str(getattr(folder, "FolderPath", getattr(folder, "Name", "UNKNOWN"))),
            "kind": kind,
        }

    def collect(self):
        root = self.store.GetRootFolder()
        for folder in self.iter_folders(root):
            if self.stop_event.is_set():
                break
            self.folder_count += 1
            try:
                items = folder.Items
                try:
                    items.Sort("[ReceivedTime]", True)
                except Exception:
                    pass
                count = items.Count
                for index in range(1, count + 1):
                    if self.stop_event.is_set():
                        break
                    try:
                        mail = items.Item(index)
                        if int(getattr(mail, "Class", 0)) != OL_MAIL_ITEM:
                            continue
                        self.scanned += 1
                        if self.scanned % 250 == 0:
                            self.emit("PROGRESS", scanned=self.scanned, folders=self.folder_count)
                        sender = get_sender_smtp(mail)
                        is_sent = bool(getattr(mail, "Sent", False))
                        if is_sent and sender in self.own_addresses:
                            sent_time = normalize_received(mail.SentOn)
                            subject_key = self.subject_key(getattr(mail, "Subject", ""))
                            recipients = get_recipient_contacts(mail, self.own_addresses)
                            for address, display in recipients:
                                rows = self.contacts.get(address, [])
                                if not rows or not any(self.date_allowed(sent_time, row) for row in rows):
                                    continue
                                self.sent.append(self.message_record(mail, folder, sent_time, address, display, "sent"))
                        elif not is_sent and sender in self.contacts:
                            try:
                                received_time = normalize_received(mail.ReceivedTime)
                            except Exception:
                                continue
                            self.replies.append(self.message_record(mail, folder, received_time, sender, get_sender_display_name(mail), "reply"))
                    except Exception as exc:
                        logger.debug("CROSS-EXAMINATION ITEM ERROR | %s", exc)
            except Exception as exc:
                logger.warning("CROSS-EXAMINATION STORE SCAN ERROR | %s | %s", getattr(folder, "Name", "UNKNOWN"), exc)
        self.sent.sort(key=lambda item: item["timestamp"])
        self.replies.sort(key=lambda item: item["timestamp"])
        self.emit("PROGRESS", scanned=self.scanned, folders=self.folder_count)

    @staticmethod
    def date_allowed(timestamp, row):
        if row.from_date and timestamp.date() < row.from_date:
            return False
        if row.to_date and timestamp.date() > row.to_date:
            return False
        return True

    @staticmethod
    def match_method(sent, reply):
        if sent["conversation_id"] and reply["conversation_id"] and sent["conversation_id"] == reply["conversation_id"]:
            return "CONVERSATION ID"
        sent_index = sent["conversation_index"]
        reply_index = reply["conversation_index"]
        if len(sent_index) >= 22 and len(reply_index) > len(sent_index) and reply_index.startswith(sent_index):
            return "CONVERSATION INDEX"
        if sent["subject_key"] and sent["subject_key"] == reply["subject_key"]:
            return "CONTACT + SUBJECT"
        return ""

    def pair_messages(self):
        sent_by_contact = defaultdict(list)
        for sent in self.sent:
            sent_by_contact[sent["contact"]].append(sent)
        pairs = []
        used_reply_entry_ids = set()
        for reply in self.replies:
            possible = []
            for sent in sent_by_contact.get(reply["contact"], []):
                if sent["timestamp"] > reply["timestamp"]:
                    continue
                method = self.match_method(sent, reply)
                if method:
                    possible.append((sent, method))
            if not possible:
                continue
            sent, method = max(possible, key=lambda item: item[0]["timestamp"])
            try:
                reply_id = str(getattr(reply["mail"], "EntryID", "") or "")
            except Exception:
                reply_id = ""
            pair_key = (reply_id, reply["contact"])
            if reply_id and pair_key in used_reply_entry_ids:
                continue
            used_reply_entry_ids.add(pair_key)
            pairs.append((sent, reply, method))
        pairs.sort(key=lambda pair: pair[0]["timestamp"], reverse=True)
        return pairs

    def write_report(self, pairs):
        headers = [
            "CONTACT EMAIL", "CONTACT NAME", "SENT DATE", "SENT SUBJECT", "SENT MESSAGE",
            "REPLY DATE", "REPLY SUBJECT", "REPLY MESSAGE", "RESPONSE TIME (HOURS)",
            "MATCH METHOD", "SENT FOLDER", "REPLY FOLDER",
        ]
        destination = unique_path(self.output_path / f"CROSS_EXAMINATION_{datetime.now():%Y-%m-%d_%H%M%S}.xlsx")
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "CROSS-EXAMINATION"
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
            cell.fill = PatternFill("solid", fgColor="193F5C")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for sent, reply, method in pairs:
            latency = (reply["timestamp"] - sent["timestamp"]).total_seconds() / 3600.0
            sheet.append([
                sent["contact"], sent["display"], sent["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
                sent["subject"], sent["body"], reply["timestamp"].strftime("%Y-%m-%d %H:%M:%S"),
                reply["subject"], reply["body"], round(latency, 2), method, sent["folder"], reply["folder"],
            ])
        widths = [34, 28, 22, 55, 72, 22, 55, 72, 20, 24, 40, 40]
        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 32
        for row in sheet.iter_rows(min_row=2):
            row[4].alignment = Alignment(vertical="top", wrap_text=True)
            row[7].alignment = Alignment(vertical="top", wrap_text=True)
        temporary = destination.with_name(destination.stem + ".tmp.xlsx")
        workbook.save(temporary)
        workbook.close()
        temporary.replace(destination)
        return destination

    def run(self):
        pythoncom.CoInitialize()
        try:
            self.output_path.mkdir(parents=True, exist_ok=True)
            self.connect()
            self.emit("LOG", message="Scanning all Store folders for sent messages and replies.")
            self.collect()
            pairs = [] if self.stop_event.is_set() else self.pair_messages()
            destination = self.write_report(pairs) if not self.stop_event.is_set() else None
            pair_counts_by_row = {}
            for contact, rows in self.contacts.items():
                for row in rows:
                    pair_counts_by_row[row.row_number] = sum(
                        1 for sent, _reply, _method in pairs
                        if sent["contact"] == contact and self.date_allowed(sent["timestamp"], row)
                    )
            self.emit("FINISHED", pairs=len(pairs), pair_counts_by_row=pair_counts_by_row, scanned=self.scanned, folders=self.folder_count, stopped=self.stop_event.is_set(), path=str(destination or ""))
        except Exception as exc:
            logger.exception("CROSS-EXAMINATION FAILURE")
            self.emit("FATAL", message=str(exc))
        finally:
            self.store = None
            self.namespace = None
            self.outlook = None
            pythoncom.CoUninitialize()


class CrossExaminationApp:

    HEADERS = ["CONTACT EMAIL", "FROM DATE", "TO DATE", "STATUS", "PAIRS FOUND"]

    def __init__(self, root, selected_store):
        self.root = root
        self.selected_store = selected_store
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.running = False
        self.closing = False
        self.worker = None
        self.store_display_map = {}
        self.output_directory = tk.StringVar(master=root, value=str(DEFAULT_OUTPUT / "CROSS-EXAMINATION"))
        self.scanned_text = tk.StringVar(master=root, value="0")
        self.folders_text = tk.StringVar(master=root, value="0")
        self.pairs_text = tk.StringVar(master=root, value="0")
        self.status_text = tk.StringVar(master=root, value="READY")
        self._build_interface()
        self.root.after(100, self._process_events)
        self.root.after(300, self._refresh_stores)

    def _build_interface(self):
        self.viewport = tk.Frame(self.root, bg="#F0F2F5")
        self.viewport.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(self.viewport, bg="#F0F2F5", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.viewport, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.main_frame = tk.Frame(self.canvas, bg="#F0F2F5", padx=12, pady=8)
        self.window_id = self.canvas.create_window((0, 0), window=self.main_frame, anchor="nw")
        self.main_frame.bind("<Configure>", self._resize_scroll_content, add="+")
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self.window_id, width=event.width), add="+")

        header = tk.Frame(self.main_frame, bg="#193F5C", padx=14, pady=8)
        header.pack(fill="x", pady=(0, 8))
        tk.Label(header, text="CROSS-EXAMINATION", font=("Segoe UI", 16, "bold"), fg="white", bg="#193F5C").pack(side="left")
        tk.Label(header, text="PAIR SENT EMAILS WITH REPLIES", font=("Segoe UI", 9), fg="#D5E5F0", bg="#193F5C").pack(side="right")

        store_panel = tk.LabelFrame(self.main_frame, text="OUTLOOK STORE", bg="white", fg="#193F5C", padx=10, pady=8)
        store_panel.pack(fill="x", pady=(0, 8))
        store_row = tk.Frame(store_panel, bg="white")
        store_row.pack(fill="x")
        self.store_combo = ttk.Combobox(store_row, textvariable=self.selected_store, state="readonly")
        self.store_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.store_status = tk.StringVar(master=self.root, value="Loading Stores")
        ttk.Label(store_row, textvariable=self.store_status).pack(side="left", padx=(0, 8))
        ttk.Button(store_row, text="REFRESH", command=self._refresh_stores).pack(side="left")

        controls = tk.Frame(self.main_frame, bg="#F0F2F5")
        controls.pack(fill="x", pady=(0, 8))
        for label, command in (("ADD 100 ROWS", self._add_rows), ("DELETE SELECTED", self._delete_rows), ("CLEAR INPUT", self._clear_rows), ("GENERATE REPORT", self._start), ("STOP", self._stop)):
            color = "#245A81" if label == "GENERATE REPORT" else ("#8B3434" if label == "STOP" else "#E1E7EC")
            fg = "white" if label in {"GENERATE REPORT", "STOP"} else "#193F5C"
            tk.Button(controls, text=label, command=command, bg=color, fg=fg, relief="flat", padx=10, pady=6, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        tk.Label(controls, text="Only replied pairs are included.", bg="#F0F2F5", fg="#687888").pack(side="left", padx=8)

        queue_panel = tk.LabelFrame(self.main_frame, text="CONTACT QUEUE", bg="white", fg="#193F5C", padx=8, pady=8)
        queue_panel.pack(fill="both", expand=True, pady=(0, 8))
        self.sheet = Sheet(queue_panel, data=[["", "", "", "READY", ""] for _ in range(100)], headers=self.HEADERS, show_x_scrollbar=True, show_y_scrollbar=True, height=230)
        self.sheet.pack(fill="both", expand=True)
        self.sheet.enable_bindings(("single_select", "row_select", "column_select", "drag_select", "select_all", "copy", "cut", "paste", "delete", "undo", "edit_cell", "right_click_popup_menu", "rc_select", "arrowkeys", "tab", "enter", "column_width_resize", "row_height_resize"))
        self.sheet.set_column_widths([340, 130, 130, 180, 120])

        output = tk.Frame(self.main_frame, bg="#F0F2F5")
        output.pack(fill="x", pady=(0, 8))
        tk.Label(output, text="REPORT OUTPUT FOLDER", bg="#F0F2F5", fg="#193F5C", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Entry(output, textvariable=self.output_directory).pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(output, text="BROWSE", command=self._browse, bg="#E1E7EC", fg="#193F5C", relief="flat", padx=10, pady=5).pack(side="left", padx=(6, 0))

        progress = tk.LabelFrame(self.main_frame, text="SCAN STATUS", bg="white", fg="#193F5C", padx=10, pady=6)
        progress.pack(fill="x", pady=(0, 8))
        tk.Label(progress, textvariable=self.status_text, bg="white", fg="#245A81", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        stats = tk.Frame(progress, bg="white")
        stats.pack(fill="x")
        for label, var in (("FOLDERS", self.folders_text), ("MESSAGES", self.scanned_text), ("REPLIED PAIRS", self.pairs_text)):
            tk.Label(stats, text=f"{label}: ", bg="white", fg="#687888").pack(side="left")
            tk.Label(stats, textvariable=var, bg="white", fg="#193F5C", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 16))
        self.log_text = tk.Text(self.main_frame, height=4, font=("Consolas", 9), bg="#17212B", fg="#D8E4EC", insertbackground="white", relief="flat", wrap="word", state="disabled")
        self.log_text.pack(fill="both", expand=False)
        self._log("Sent/reply matches use Outlook conversation data first, then contact + normalized subject.")

    def _resize_scroll_content(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        if self.main_frame.winfo_reqheight() > self.canvas.winfo_height() + 2:
            if not self.scrollbar.winfo_ismapped():
                self.scrollbar.pack(side="right", fill="y")
        elif self.scrollbar.winfo_ismapped():
            self.scrollbar.pack_forget()
            self.canvas.yview_moveto(0)

    def apply_layout_density(self, density):
        compact = density == "Compact"
        self.main_frame.configure(padx=12 if compact else 20, pady=8 if compact else 16)
        self.sheet.configure(height=220 if compact else 340)
        self.log_text.configure(height=4 if compact else 7)

    def _log(self, message):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{datetime.now():%H:%M:%S} | {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        logger.info("CROSS-EXAMINATION | %s", message)

    def _refresh_stores(self):
        try:
            stores = enumerate_outlook_stores()
            self.store_display_map = {f"{index:02d} | {store.display_name}": store.store_id for index, store in enumerate(stores, 1)}
            self.store_combo["values"] = list(self.store_display_map)
            if not self.selected_store.get() and self.store_display_map:
                self.selected_store.set(next(iter(self.store_display_map)))
            self.store_status.set(f"{len(stores)} Store(s)")
        except Exception as exc:
            self.store_status.set("Store connection error")
            self._log(f"Store refresh error: {exc}")

    def _get_data(self):
        return self.sheet.get_sheet_data()

    def _set_data(self, data):
        self.sheet.set_sheet_data(data, reset_col_positions=False, reset_row_positions=False)

    def _add_rows(self):
        if self.running:
            return
        self._set_data(self._get_data() + [["", "", "", "READY", ""] for _ in range(100)])

    def _delete_rows(self):
        if self.running:
            return
        selected = self.sheet.get_selected_rows()
        data = self._get_data()
        for index in sorted(selected, reverse=True):
            if 0 <= index < len(data):
                data.pop(index)
        self._set_data(data or [["", "", "", "READY", ""] for _ in range(100)])

    def _clear_rows(self):
        if self.running:
            return
        data = self._get_data()
        for row in data:
            row[:] = ["", "", "", "READY", ""]
        self._set_data(data)

    def _collect_contacts(self):
        contacts = defaultdict(list)
        for index, values in enumerate(self._get_data(), 1):
            values = list(values) + [""] * max(0, 3 - len(values))
            address = str(values[0] or "").strip().lower()
            if not address:
                continue
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
                raise ValueError(f"Row {index}: invalid email address {address}")
            from_date, to_date = parse_date(values[1]), parse_date(values[2])
            if from_date and to_date and from_date > to_date:
                raise ValueError(f"Row {index}: FROM DATE cannot be after TO DATE.")
            contacts[address].append(SearchRow(index, address, from_date, to_date))
        if not contacts:
            raise ValueError("Add at least one contact email to the queue.")
        return contacts

    def _get_store_id(self):
        store_id = self.store_display_map.get(self.selected_store.get())
        if not store_id:
            raise ValueError("Select a valid Outlook Store.")
        return store_id

    def _browse(self):
        selected = filedialog.askdirectory(initialdir=self.output_directory.get(), title="Select Cross-Examination output folder")
        if selected:
            self.output_directory.set(selected)

    def _start(self):
        if self.running:
            return
        try:
            contacts = self._collect_contacts()
            store_id = self._get_store_id()
            output_text = self.output_directory.get().strip()
            if not output_text:
                raise ValueError("Choose an output folder.")
            path = Path(output_text)
            path.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            messagebox.showerror("Cross-Examination input", str(exc))
            return
        self.stop_event.clear()
        self.running = True
        self.status_text.set("SCANNING OUTLOOK STORE")
        self.pairs_text.set("0")
        self._log(f"Starting | contacts: {len(contacts)} | selected Store: {self.selected_store.get()}")
        engine = CrossExaminationEngine(store_id, contacts, self.events, self.stop_event, path)
        self.worker = threading.Thread(target=engine.run, name="CROSS-EXAMINATION-WORKER", daemon=True)
        self.worker.start()

    def _stop(self):
        if self.running:
            self.stop_event.set()
            self.status_text.set("STOPPING...")
            self._log("Stop requested.")

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                name = event.get("event")
                if name == "LOG":
                    self._log(event.get("message", ""))
                elif name == "PROGRESS":
                    self.scanned_text.set(str(event.get("scanned", 0)))
                    self.folders_text.set(str(event.get("folders", 0)))
                elif name == "FINISHED":
                    self.running = False
                    self.pairs_text.set(str(event["pairs"]))
                    self.status_text.set("STOPPED" if event["stopped"] else ("COMPLETED" if event["pairs"] else "NO REPLIED PAIRS"))
                    data = self._get_data()
                    counts = event.get("pair_counts_by_row", {})
                    for row_index, row in enumerate(data, 1):
                        if len(row) >= 5 and str(row[0] or "").strip():
                            row[3] = "STOPPED" if event["stopped"] else ("REPLIED" if counts.get(row_index, 0) else "NO REPLY")
                            row[4] = str(counts.get(row_index, 0))
                    self._set_data(data)
                    if event.get("path"):
                        self._log(f"Report saved: {event['path']}")
                elif name == "FATAL":
                    self.running = False
                    self.status_text.set("FAILED")
                    messagebox.showerror("Cross-Examination error", event["message"])
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self._process_events)


# =====================================================================
# -- ENTRY POINT --
# =====================================================================

def enable_windows_dpi_awareness():
    """Ask Windows for per-monitor DPI coordinates before creating Tk."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        logger.warning("WINDOWS DPI AWARENESS COULD NOT BE ENABLED")

def main():

    logger.info(
        "================================================"
    )

    logger.info(
        "%s v%s STARTING",
        APP_NAME,
        APP_VERSION
    )

    enable_windows_dpi_awareness()
    root = tk.Tk()
    visual_settings = load_visual_settings()
    root.title(f"{APP_NAME} | v{APP_VERSION}")
    root.update_idletasks()
    try:
        initial_tk_scaling = (96.0 / 72.0) * (visual_settings["ui_scale_percent"] / 100.0)
        root.tk.call("tk", "scaling", initial_tk_scaling)
    except (TypeError, ValueError, tk.TclError):
        logger.warning("TK UI SCALE COULD NOT BE APPLIED")
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    window_size_percent = visual_settings["window_size_percent"]
    initial_width = min(1800, int(screen_width * window_size_percent / 100))
    initial_height = min(1100, int(screen_height * window_size_percent / 100))
    root.geometry(f"{initial_width}x{initial_height}")
    root.minsize(min(1050, screen_width), min(700, screen_height))
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True)
    selected_store = tk.StringVar(master=root)
    inbound_frame = ttk.Frame(notebook)
    outbound_frame = ttk.Frame(notebook)
    cross_exam_frame = ttk.Frame(notebook)
    settings_frame = ttk.Frame(notebook, padding=24)
    notebook.add(inbound_frame, text="INBOUND")
    notebook.add(outbound_frame, text="OUTBOUND")
    notebook.add(cross_exam_frame, text="CROSS-EXAMINATION")
    notebook.add(settings_frame, text="SETTINGS")
    inbound = EmailLookupApp(inbound_frame, "INBOUND", selected_store)
    outbound = EmailLookupApp(outbound_frame, "OUTBOUND", selected_store)
    cross_exam = CrossExaminationApp(cross_exam_frame, selected_store)
    inbound.apply_layout_density(visual_settings["layout_density"])
    outbound.apply_layout_density(visual_settings["layout_density"])
    cross_exam.apply_layout_density(visual_settings["layout_density"])

    ttk.Label(settings_frame, text="VISUAL SETTINGS", font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(0, 6))
    ttk.Label(settings_frame, text="Adjust the interface independently from Windows monitor scaling. Changes apply to both work tabs and are saved for the next launch.", wraplength=900).pack(anchor="w", pady=(0, 20))

    appearance_card = ttk.LabelFrame(settings_frame, text="INTERFACE SCALE", padding=16)
    appearance_card.pack(fill="x", pady=(0, 14))
    ttk.Label(appearance_card, text="UI scale").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=6)
    scale_var = tk.StringVar(master=root, value=f"{visual_settings['ui_scale_percent']}%")
    scale_values = [f"{percent}%" for percent in range(70, 151, 5)]
    scale_combo = ttk.Combobox(appearance_card, textvariable=scale_var, values=scale_values, state="readonly", width=12)
    scale_combo.grid(row=0, column=1, sticky="w", pady=6)
    ttk.Label(appearance_card, text="100% = standard 96-DPI Tk sizing; lower values make controls more compact.", wraplength=800).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 6))

    layout_card = ttk.LabelFrame(settings_frame, text="LAYOUT", padding=16)
    layout_card.pack(fill="x", pady=(0, 14))
    ttk.Label(layout_card, text="Density").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=6)
    density_var = tk.StringVar(master=root, value=visual_settings["layout_density"])
    density_combo = ttk.Combobox(layout_card, textvariable=density_var, values=["Compact", "Comfortable"], state="readonly", width=16)
    density_combo.grid(row=0, column=1, sticky="w", pady=6)
    ttk.Label(layout_card, text="Window size when not maximized").grid(row=1, column=0, sticky="w", padx=(0, 16), pady=6)
    window_size_var = tk.StringVar(master=root, value=f"{visual_settings['window_size_percent']}%")
    window_size_combo = ttk.Combobox(layout_card, textvariable=window_size_var, values=["70%", "80%", "90%", "100%"], state="readonly", width=16)
    window_size_combo.grid(row=1, column=1, sticky="w", pady=6)
    maximize_var = tk.BooleanVar(master=root, value=visual_settings["start_maximized"])
    ttk.Checkbutton(layout_card, text="Start the application maximized", variable=maximize_var).grid(row=2, column=0, columnspan=2, sticky="w", pady=6)

    monitor_dpi = tk.StringVar(master=root, value="Windows monitor DPI: detecting…")
    ttk.Label(settings_frame, textvariable=monitor_dpi).pack(anchor="w", pady=(0, 10))
    settings_status = tk.StringVar(master=root, value=f"Settings file: {APP_SETTINGS_PATH}")
    ttk.Label(settings_frame, textvariable=settings_status, wraplength=1000).pack(anchor="w", pady=(0, 12))

    def refresh_monitor_dpi():
        try:
            dpi = int(ctypes.windll.user32.GetDpiForWindow(root.winfo_id()))
        except Exception:
            try:
                dpi = int(ctypes.windll.user32.GetDpiForSystem())
            except Exception:
                dpi = 96
        monitor_dpi.set(f"Current monitor DPI: {dpi} ({dpi / 96:.0%} Windows scale) | UI scale: {scale_var.get()}")

    def apply_visual_settings(show_status=True):
        try:
            percent = int(scale_var.get().rstrip("%"))
            density = density_var.get()
            window_size = int(window_size_var.get().rstrip("%"))
            maximized = bool(maximize_var.get())
            root.tk.call("tk", "scaling", (96.0 / 72.0) * (percent / 100.0))
            inbound.apply_layout_density(density)
            outbound.apply_layout_density(density)
            cross_exam.apply_layout_density(density)
            if maximized and sys.platform == "win32":
                root.state("zoomed")
            elif not maximized:
                root.state("normal")
                current_width = min(1800, int(screen_width * window_size / 100))
                current_height = min(1100, int(screen_height * window_size / 100))
                root.geometry(f"{current_width}x{current_height}")
            visual_settings.update({
                "ui_scale_percent": percent,
                "layout_density": density,
                "window_size_percent": window_size,
                "start_maximized": maximized,
            })
            save_visual_settings(visual_settings)
            settings_status.set(f"Saved settings: {APP_SETTINGS_PATH}")
            refresh_monitor_dpi()
            root.update_idletasks()
            if show_status:
                settings_status.set(f"Applied {percent}% UI scale · {density} layout. Saved for next launch.")
        except (ValueError, OSError, tk.TclError) as exc:
            logger.exception("VISUAL SETTINGS ERROR")
            settings_status.set(f"Could not apply/save settings: {exc}")

    settings_buttons = ttk.Frame(settings_frame)
    settings_buttons.pack(anchor="w", pady=(0, 16))
    ttk.Button(settings_buttons, text="APPLY SETTINGS", command=apply_visual_settings).pack(side="left", padx=(0, 8))

    def restore_visual_defaults():
        scale_var.set(f"{DEFAULT_VISUAL_SETTINGS['ui_scale_percent']}%")
        density_var.set(DEFAULT_VISUAL_SETTINGS["layout_density"])
        window_size_var.set(f"{DEFAULT_VISUAL_SETTINGS['window_size_percent']}%")
        maximize_var.set(DEFAULT_VISUAL_SETTINGS["start_maximized"])
        apply_visual_settings()

    ttk.Button(settings_buttons, text="RESTORE DEFAULTS", command=restore_visual_defaults).pack(side="left")
    root.after(300, refresh_monitor_dpi)
    monitor_refresh_job = [None]

    def schedule_monitor_dpi_refresh(event=None):
        if monitor_refresh_job[0] is not None:
            try:
                root.after_cancel(monitor_refresh_job[0])
            except tk.TclError:
                pass
        monitor_refresh_job[0] = root.after(250, refresh_monitor_dpi)

    root.bind("<Configure>", schedule_monitor_dpi_refresh, add="+")

    def close_window():
        active = [app for app in (inbound, outbound, cross_exam) if app.running]
        if active:
            if not messagebox.askyesno("EXIT EMAIL-LOOKUP DUAL", "Stop active operations and close when they finish?"):
                return
            for app in active:
                app.closing = True
                app.stop_event.set()
            def wait_for_workers():
                if any(app.running for app in (inbound, outbound, cross_exam)):
                    root.after(150, wait_for_workers)
                else:
                    root.destroy()
            wait_for_workers()
        else:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_window)
    if visual_settings["start_maximized"] and sys.platform == "win32":
        try:
            root.state("zoomed")
        except tk.TclError:
            pass
    logger.info("TK SCALING | %s | SCREEN: %sx%s", root.tk.call("tk", "scaling"), screen_width, screen_height)
    root.mainloop()


if __name__ == "__main__":
    main()


# =====================================================================
# END OF FILE
# EMAIL-LOOKUP-DUAL.py | VERSION 2.4.0
# =====================================================================
