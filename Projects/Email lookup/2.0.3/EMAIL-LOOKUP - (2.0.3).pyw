
# =====================================================================
# EMAIL-LOOKUP.py
# VERSION: 2.0.3
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PROJECT: GASPAR OS
#
# PURPOSE:
#   OUTLOOK GLOBAL EMAIL LOOKUP AND ATTACHMENT DOWNLOADER
#
# REQUIREMENTS:
#   Python 3.10+
#   Windows
#   Outlook Classic
#   tksheet 7.6.0
#   openpyxl
#   pywin32
#   pypdf (PDF merging)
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
# VERSION 1.5.1:
#   - CONSOLIDATES ALL SUCCESSFUL INDIVIDUAL EMAIL MARKDOWN EXPORTS
#     INTO ONE EMAIL-MASTER.MD WITH A FIXED FOUR-LINE SEPARATOR
#   - USES DETERMINISTIC NEWEST-TO-OLDEST ORDER AND ATOMIC OUTPUT
#
# VERSION 2.0.1:
#   - WRITES ALL SEARCH-MATCHED EMAILS TO AN INDEPENDENT MASTER WORKSHEET
#   - USES THE SELECTED VERSION DIRECTORY AS THE OUTPUT ROOT
#   - VALIDATES PDF/ZIP/EXCEL OUTPUTS AND USES ATOMIC ARTIFACT WRITES
#   - HARDENS INDEPENDENT RECOVERY AND EMPTY MASTER MARKDOWN OUTPUTS
#
# VERSION 2.0.2:
#   - ORGANIZES ATTACHMENTS AND DERIVED FILES IN THE APPROVED OUTPUT FOLDERS
#   - KEEPS THE TIMESTAMPED MASTER ATTACHMENT REPORT IN THE SELECTED ROOT

# VERSION 1.5.0:
#   - INVENTORIES EVERY OUTLOOK ATTACHMENT BEFORE ANY DOWNLOAD ATTEMPT
#   - PERSISTS SUCCESS / FAILED / NOT ATTEMPTED STATUS AND DIAGNOSTICS
#   - MAKES THE INVENTORY INDEPENDENT FROM PHYSICAL FILE EXISTENCE
#   - VALIDATES SAVEASFILE DESTINATIONS AND RESULTING FILES
#   - RECONCILES RETRIES WITHOUT DUPLICATING ATTACHMENT IDENTITIES
#   - MARKDOWN EXCLUSION USES IDENTIFIED PDF/EXCEL TYPES, NOT DOWNLOAD SUCCESS
#   - HARDENS GENERATED PATH FITTING AND PDF INPUT VALIDATION

# VERSION 1.4.9:
#   - SHORTENS GENERATED PATH COMPONENTS TO STAY WITHIN WINDOWS PATH LIMITS
#   - CREATES AND VALIDATES EXPORT DIRECTORIES BEFORE WRITING ARTIFACTS
#   - SKIPS NON-MAIL OUTLOOK FOLDERS BEFORE APPLYING RECEIVEDTIME FILTERS
#   - PRESERVES ORIGINAL ATTACHMENTS WHEN OPTIONAL METADATA EXPORT FAILS
#   - RECORDS PATH LENGTH AND OPERATION CONTEXT IN FILE-OUTPUT ERRORS

# VERSION 1.4.8:
#   - CREATES ONE PDF ZIP PER EMAIL CONTAINING ITS DOWNLOADED PDF ATTACHMENTS
#   - MERGES EACH EMAIL'S PDF ATTACHMENTS INTO ONE EMAIL MASTER PDF
#   - EXPORTS EMAILS WITHOUT PDF/CSV/EXCEL ATTACHMENTS AS MARKDOWN WITH YAML FRONTMATTER
#   - ADDS EMAIL EXPORT ARTIFACTS TO THE STANDALONE MASTER REPORT
#
# VERSION 1.4.7:
#   - ADDS A MASTER REPORT ERRORS WORKSHEET WITH ERROR CONTEXT AND ROOT CAUSE
#   - TRACKS ROW-LEVEL AND SCAN-LEVEL FAILURES FOR REPORTING
#   - PRESERVES STANDALONE MASTER AND INDEPENDENT MONTHLY REPORTS
#
# VERSION 1.4.6:
#   - CREATES A STANDALONE MASTER ATTACHMENT REPORT FOR EACH SCAN
#   - MASTER REPORT INCLUDES ATTACHMENTS AND EMAIL SEARCH QUEUE WORKSHEETS
#   - KEEPS MONTHLY CONSOLIDATED REPORTS INDEPENDENT AND UNCHANGED
#
# VERSION 1.4.5:
#   - FIXED INVALID TUPLE PADDING IN DATE PICKER FRAME OPTIONS
#   - PRESERVED PACK PADDING AND EXISTING DATE PICKER BEHAVIOR
#
# VERSION 1.4.4:
#   - NATIVE-STYLE COMPACT DATE PICKER BUILT IN TKINTER; NO THIRD-PARTY CALENDAR
#   - ONE-MONTH DROPDOWN WITH PREVIOUS/NEXT MONTH NAVIGATION
#   - POPUP ANCHORED TO TRIGGER, OPENS ABOVE WHEN POSSIBLE
#   - ONE-CLICK DATE SELECTION; LAZY CREATION; ESCAPE/OUTSIDE CLICK DISMISSES
#
# VERSION 1.4.3:
#   - CONTEXT-MENU-STYLE CALENDAR POPUP ANCHORED TO SELECT BUTTON
#
# VERSION 1.4.1:
#   - GLOBAL DATE RANGE USES POP-UP CALENDARS FOR BOTH ENDPOINTS
#   - OPTIONAL DATE CLEARING PRESERVES THE NO-LIMIT BEHAVIOR
#
# VERSION 1.4.0:
#   - GLOBAL RECEIVED-TIME RANGE FILTER APPLIED PER OUTLOOK FOLDER
#   - ORIGINAL EXCEL ATTACHMENT PLUS METADATA-ENRICHED COPY
#   - EXCEL METADATA APPENDED TO THE FIRST WORKSHEET
#   - SUBJECT / SENDER / RECEIVED DATE / TIME / SENDER DOMAIN FIELDS
#   - MANIFEST TRACKS ORIGINAL AND EDITED FILE PATHS
#
# OUTPUT:
#   SELECTED ROOT/
#       MASTER_ATTACHMENT_REPORT_YYYYMMDD_HHMMSS.xlsx
#       Domains/@domain/sender/original attachments
#       Domains/Monthly Reports/YYYY - MM/monthly report
#       Correos MDs/individual emails and Markdown masters
#       Excels Con metadata/metadata-enriched workbook copies
#       PDFs merge/per-email PDF ZIPs and merged PDFs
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
import shutil
import threading
import traceback
import tkinter as tk
import zipfile
import csv
import re

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, date, timedelta
from calendar import monthrange
from pathlib import Path
from typing import Any
from html.parser import HTMLParser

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
    from pypdf import PdfWriter, PdfReader

    import pythoncom
    import win32com.client

except ImportError as exc:

    raise SystemExit(
        f"EMAIL-LOOKUP | MISSING DEPENDENCY: {exc}\n\n"
        "INSTALL:\n"
        "py -3.13 -m pip install tksheet==7.6.0 openpyxl pywin32 pypdf"
    )


# =====================================================================
# -- APPLICATION CONFIGURATION --
# =====================================================================

APP_NAME = "EMAIL-LOOKUP"
APP_VERSION = "2.0.3"

BASE_DIR = Path(__file__).resolve().parent

LOG_FILE = BASE_DIR / "EMAIL-LOOKUP.log"

DEFAULT_OUTPUT = (
    Path.home()
    / "Documents"
    / "EMAIL-LOOKUP-DOWNLOADS"
)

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

OL_SMTP_ADDRESS = (
    "http://schemas.microsoft.com/mapi/proptag/0x5D01001E"
)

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
    search_date: str = ""
    date_range_start: str = ""
    date_range_end: str = ""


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
    outlook_folder_path: str = ""


class _EmailHTMLTextParser(HTMLParser):
    """Extract readable text from HTML without preserving layout or images."""

    BLOCK_TAGS = {
        "address", "article", "blockquote", "br", "div", "dl", "dt",
        "dd", "fieldset", "figcaption", "figure", "footer", "form",
        "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li",
        "main", "nav", "ol", "p", "pre", "section", "table", "tr", "td",
        "th", "ul"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "head"}:
            self._skip_depth += 1
        elif not self._skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "head"} and self._skip_depth:
            self._skip_depth -= 1
        elif not self._skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth and data:
            self.parts.append(data)

    def text(self):
        value = "".join(self.parts).replace("\r", "")
        lines = [line.rstrip() for line in value.split("\n")]
        compact = []
        blank = False
        for line in lines:
            if line.strip():
                compact.append(line.strip())
                blank = False
            elif compact and not blank:
                compact.append("")
                blank = True
        return "\n".join(compact).strip()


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


def outlook_restrict_datetime(value: datetime) -> str:

    # Outlook Items.Restrict expects a locale-readable date literal.
    # The date is formatted explicitly in the common US Outlook format.
    return value.strftime("%m/%d/%Y %I:%M %p")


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


def received_date_time_values(received: datetime) -> tuple[str, str]:
    return received.strftime("%m/%d/%Y"), received.strftime("%I:%M:%S %p")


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

                edited_file TEXT NOT NULL DEFAULT '',

                report_path TEXT NOT NULL,

                folder_name TEXT NOT NULL,

                created_at TEXT NOT NULL
            )
        """)

        columns = {
            row[1]
            for row in self.connection.execute(
                "PRAGMA table_info(downloads)"
            ).fetchall()
        }

        migrations = {
            "download_status": "TEXT NOT NULL DEFAULT 'SUCCESS'",
            "diagnostic": "TEXT NOT NULL DEFAULT ''",
            "attachment_index": "INTEGER NOT NULL DEFAULT 0",
            "attachment_kind": "TEXT NOT NULL DEFAULT 'UNKNOWN'",
            "email_key": "TEXT NOT NULL DEFAULT ''",
            "identified": "INTEGER NOT NULL DEFAULT 1",
        }
        if "edited_file" not in columns:
            self.connection.execute(
                "ALTER TABLE downloads ADD COLUMN edited_file TEXT NOT NULL DEFAULT ''"
            )
        for column, definition in migrations.items():
            if column not in columns:
                self.connection.execute(
                    f"ALTER TABLE downloads ADD COLUMN {column} {definition}"
                )

        self.connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_downloads_email_key
            ON downloads(email_key)
        """)
        self.connection.commit()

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
            "SELECT saved_file, download_status FROM downloads WHERE attachment_key = ?",
            (key,)
        ).fetchone()
        if not result or result[1] != "SUCCESS":
            return None
        saved_file = Path(result[0])
        return str(saved_file) if saved_file.is_file() else None

    def update_download(self, key: str, *, status: str, saved_file: str = "",
                        edited_file: str = "", diagnostic: str = ""):
        self.connection.execute(
            """UPDATE downloads SET download_status=?, saved_file=?,
               edited_file=?, diagnostic=? WHERE attachment_key=?""",
            (status, saved_file, edited_file, diagnostic, key)
        )
        self.connection.commit()

    def inventory_summary(self) -> dict[str, int]:
        row = self.connection.execute("""
            SELECT COUNT(*),
                   SUM(CASE WHEN download_status='SUCCESS' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN download_status='FAILED' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN download_status='NOT ATTEMPTED' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN lower(file_type)='.pdf' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN lower(file_type) IN ('.xls','.xlsx','.xlsm','.xlsb','.csv','.xlt','.xltx','.xltm','.ods') THEN 1 ELSE 0 END),
                   SUM(CASE WHEN document_type='IMAGE' THEN 1 ELSE 0 END),
                   COUNT(DISTINCT email_key)
            FROM downloads WHERE identified=1
        """).fetchone()
        names = ("identified", "success", "failed", "not_attempted", "pdf", "excel", "images", "emails_with_attachments")
        result = {name: int(value or 0) for name, value in zip(names, row)}
        file_rows = self.connection.execute(
            "SELECT saved_file FROM downloads WHERE identified=1 AND download_status='SUCCESS'"
        ).fetchall()
        result["physical_files_existing"] = sum(
            1 for (saved_file,) in file_rows if saved_file and Path(saved_file).is_file()
        )
        result["others"] = max(0, result["identified"] - result["pdf"] - result["excel"] - result["images"])
        return result

    def update_edited_file(self, key: str, edited_file: str):

        self.connection.execute(
            "UPDATE downloads SET edited_file = ? WHERE attachment_key = ?",
            (edited_file, key)
        )
        self.connection.commit()

    def add(self, record: dict):
        self.connection.execute(
            """INSERT INTO downloads (
                attachment_key, received, sender, display_name, subject,
                attachment_name, document_type, file_type, saved_file,
                edited_file, report_path, folder_name, created_at,
                download_status, diagnostic, attachment_index, attachment_kind,
                email_key, identified
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(attachment_key) DO UPDATE SET
                saved_file=excluded.saved_file, report_path=excluded.report_path,
                folder_name=excluded.folder_name, attachment_index=excluded.attachment_index,
                attachment_kind=excluded.attachment_kind, email_key=excluded.email_key,
                identified=excluded.identified
            """,
            (record["attachment_key"], record["received"], record["sender"],
             record["display_name"], record["subject"], record["attachment_name"],
             record["document_type"], record["file_type"], record.get("saved_file", ""),
             record.get("edited_file", ""), record["report_path"], record["folder_name"],
             datetime.now().isoformat(), record.get("download_status", "NOT ATTEMPTED"),
             record.get("diagnostic", ""), record.get("attachment_index", 0),
             record.get("attachment_kind", "UNKNOWN"), record.get("email_key", ""), record.get("identified", 1))
        )
        self.connection.commit()

    def get_all_report_groups(self):

        cursor = self.connection.execute(
            """
            SELECT
                rowid,
                report_path,
                received,
                sender,
                display_name,
                subject,
                attachment_name,
                document_type,
                file_type,
                saved_file,
                download_status,
                diagnostic,
                attachment_index,
                attachment_kind,
                email_key,
                (SELECT COUNT(*) FROM downloads d2 WHERE
                    (downloads.email_key<>'' AND d2.email_key=downloads.email_key) OR
                    (downloads.email_key='' AND d2.email_key='' AND
                     d2.sender=downloads.sender AND d2.received=downloads.received AND
                     d2.subject=downloads.subject)
                ) AS email_attachment_count
            FROM downloads
            ORDER BY received DESC
            """
        )

        groups = defaultdict(list)
        migrated_report_paths = False

        for record in cursor:
            report_path = self.path.parent / "Domains" / safe_filename(
                get_domain(record[3])
            ) / "ATTACHMENT_REPORT.xlsx"
            if str(report_path) != record[1]:
                self.connection.execute(
                    "UPDATE downloads SET report_path=? WHERE rowid=?",
                    (str(report_path), record[0]),
                )
                migrated_report_paths = True
            groups[str(report_path)].append(record[2:])

        if migrated_report_paths:
            self.connection.commit()

        return groups

    def close(self):

        if self.connection:

            self.connection.commit()
            self.connection.close()


# =====================================================================
# -- EXCEL REPORTS --
# =====================================================================

class DomainReportManager:

    EMAILS_FOUND_HEADERS = [
        "Sender Name",
        "Sender Email",
        "Subject",
        "Date",
        "Category",
        "Read",
        "Response",
        "Sender Domain",
        "Outlook Folder",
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
        "DOWNLOAD STATUS",
        "DIAGNOSTIC",
        "ATTACHMENT INDEX",
        "ATTACHMENT KIND",
        "EMAIL KEY",
        "ATTACHMENTS IN EMAIL",
    ]

    MONTHLY_HEADERS = ["DOMAIN", *HEADERS]

    DOMAIN_WIDTHS = [
        23, 35, 28, 55, 42, 24, 16, 75, 20, 70, 16, 24, 36, 18
    ]

    MONTHLY_WIDTHS = [22, *DOMAIN_WIDTHS]

    ERROR_HEADERS = [
        "TIMESTAMP",
        "EMAIL / SENDER",
        "QUEUE ROW",
        "STAGE",
        "ERROR TYPE",
        "ERROR MESSAGE",
        "ROOT CAUSE",
        "SUBJECT",
        "RECEIVED DATE",
        "ATTACHMENT",
        "OUTLOOK FOLDER",
        "ERROR DETAILS / TRACEBACK",
    ]

    ERROR_WIDTHS = [
        22, 38, 12, 30, 24, 55,
        65, 48, 22, 42, 55, 90
    ]

    EMAIL_EXPORT_HEADERS = [
        "EMAIL / SENDER",
        "DISPLAY NAME",
        "EMAIL SUBJECT",
        "RECEIVED DATE",
        "EXPORT TYPE",
        "SOURCE PDF COUNT",
        "EXPORTED FILE",
        "OUTLOOK FOLDER",
    ]

    EMAIL_EXPORT_WIDTHS = [
        38, 28, 55, 22, 24, 18, 90, 55
    ]

    @staticmethod
    def monthly_report_folder(root: Path, received: Any) -> Path:
        received_at = datetime.fromisoformat(str(received))
        return Path(root) / "Domains" / "Monthly Reports" / received_at.strftime("%Y - %m")

    @staticmethod
    def _write_workbook(
        destination: Path,
        headers: list[str],
        rows: list[list[Any]],
        widths: list[int]
    ):

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "ATTACHMENTS"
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
    def _add_emails_found_sheet(cls, workbook, messages):
        sheet = workbook.create_sheet("EMAILS FOUND")
        sheet.append(cls.EMAILS_FOUND_HEADERS)

        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
            cell.fill = PatternFill("solid", fgColor="193F5C")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        ordered_messages = sorted(
            messages or [],
            key=lambda message: message.get("received") or datetime.min,
            reverse=True,
        )
        for message in ordered_messages:
            read_value = message.get("read")
            response_value = message.get("response")
            sheet.append([
                message.get("display_name") or "",
                message.get("sender") or "",
                message.get("subject") or "",
                message.get("received") or "",
                message.get("category") or "None",
                read_value if read_value != "Unknown" else None,
                response_value if response_value != "Unknown" else None,
                message.get("domain") or "",
                " | ".join(message.get("outlook_folders") or []),
            ])

        for index, width in enumerate([32, 38, 65, 24, 32, 12, 14, 28, 65], 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 25

    @classmethod
    def save_all(
        cls,
        manifest: DownloadManifest,
        events: queue.Queue,
        search_rows: list[SearchRow] | None = None,
        errors: list[dict[str, Any]] | None = None,
        email_exports: list[dict[str, Any]] | None = None,
        report_error_callback=None,
        emails_found: list[dict[str, Any]] | None = None
    ):

        domain_groups = manifest.get_all_report_groups()
        monthly_groups = defaultdict(list)

        # Rebuild monthly consolidated rows from the same SQLite
        # records used by the per-domain reports.
        for report_name, records in domain_groups.items():

            domain_report = Path(report_name)
            domain_name = domain_report.parent.name

            for record in records:
                month_folder = cls.monthly_report_folder(
                    manifest.path.parent, record[0]
                )
                monthly_groups[month_folder].append([
                    domain_name,
                    *record
                ])

        # -------------------------------------------------------------
        # PER-DOMAIN REPORTS
        # -------------------------------------------------------------

        for report_name, records in domain_groups.items():

            destination = Path(report_name)

            try:
                cls._write_workbook(
                    destination=destination,
                    headers=cls.HEADERS,
                    rows=[list(record) for record in records],
                    widths=cls.DOMAIN_WIDTHS
                )
            except Exception as exc:
                events.put({
                    "event": "LOG",
                    "message": f"DOMAIN REPORT FAILED | {destination} | {type(exc).__name__}: {exc}"
                })
                if report_error_callback is not None:
                    report_error_callback("DOMAIN REPORT GENERATION", destination, exc)
                continue

            events.put({
                "event": "LOG",
                "message": (
                    f"DOMAIN REPORT UPDATED | {destination} | "
                    f"ATTACHMENTS: {len(records)}"
                )
            })

        queue_rows = []
        for row in search_rows or []:
            if row.errors:
                status = "COMPLETED WITH ERRORS"
            elif row.emails_found:
                status = "COMPLETED"
            else:
                status = "NO EMAILS FOUND"

            queue_rows.append([
                row.sender,
                row.from_date,
                row.to_date,
                status,
                row.emails_found,
                row.attachments_downloaded,
                row.search_date,
                row.date_range_start,
                row.date_range_end,
            ])

        # Monthly reports are independent of the standalone master workbook.
        for month_folder, records in monthly_groups.items():
            destination = (
                month_folder
                / f"{month_folder.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
            )
            records.sort(key=lambda item: str(item[1]), reverse=True)
            try:
                cls._write_workbook(
                    destination=destination,
                    headers=cls.MONTHLY_HEADERS,
                    rows=records,
                    widths=cls.MONTHLY_WIDTHS
                )
            except Exception as exc:
                events.put({
                    "event": "LOG",
                    "message": f"MONTHLY REPORT FAILED | {destination} | {type(exc).__name__}: {exc}"
                })
                if report_error_callback is not None:
                    report_error_callback("MONTHLY REPORT GENERATION", destination, exc)
                continue
            events.put({
                "event": "LOG",
                "message": (
                    f"MONTHLY CONSOLIDATED REPORT UPDATED | {destination} | "
                    f"DOMAINS: {len({row[0] for row in records})} | "
                    f"ATTACHMENTS: {len(records)}"
                )
            })

        # -------------------------------------------------------------
        # STANDALONE MASTER REPORT FOR THIS SCAN
        # -------------------------------------------------------------

        master_rows = []
        for report_name, records in domain_groups.items():
            domain_name = Path(report_name).parent.name
            for record in records:
                master_rows.append([domain_name, *record])

        master_rows.sort(
            key=lambda item: str(item[1]),
            reverse=True
        )

        master_headers = ["DOMAIN", *cls.HEADERS]
        master_widths = [22, *cls.DOMAIN_WIDTHS]
        master_path = (
            manifest.path.parent
            / f"MASTER_ATTACHMENT_REPORT_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )

        cls._write_workbook(
            destination=master_path,
            headers=master_headers,
            rows=master_rows,
            widths=master_widths
        )

        # Add queue and diagnostic errors as separate worksheets in the
        # standalone master report. Monthly reports remain independent.
        workbook = load_workbook(master_path)
        try:
            queue_sheet = workbook.create_sheet("EMAIL SEARCH QUEUE")
            queue_sheet.append([
                "EMAIL / SENDER",
                "FROM DATE",
                "TO DATE",
                "STATUS",
                "EMAILS FOUND",
                "ATTACHMENTS",
                "SEARCH DATE",
                "DATE RANGE START",
                "DATE RANGE END",
            ])

            for cell in queue_sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="193F5C")
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center"
                )

            for queue_row in queue_rows:
                queue_sheet.append(queue_row)

            for index, width in enumerate([38, 16, 16, 25, 16, 16, 16, 16, 16], 1):
                queue_sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width

            queue_sheet.freeze_panes = "A2"
            queue_sheet.auto_filter.ref = queue_sheet.dimensions
            queue_sheet.row_dimensions[1].height = 25

            for row_cells in queue_sheet.iter_rows(min_row=2):
                for cell in row_cells:
                    cell.alignment = Alignment(vertical="center")

            error_sheet = workbook.create_sheet("ERRORS")
            error_sheet.append(cls.ERROR_HEADERS)

            for cell in error_sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="8B1E1E")
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True
                )

            for error in errors or []:
                error_sheet.append([
                    error.get("timestamp", ""),
                    error.get("sender", ""),
                    error.get("row_number", ""),
                    error.get("stage", ""),
                    error.get("error_type", ""),
                    error.get("message", ""),
                    error.get("root_cause", ""),
                    error.get("subject", ""),
                    error.get("received", ""),
                    error.get("attachment", ""),
                    error.get("folder", ""),
                    error.get("details", ""),
                ])

            for index, width in enumerate(cls.ERROR_WIDTHS, 1):
                error_sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width

            error_sheet.freeze_panes = "A2"
            error_sheet.auto_filter.ref = error_sheet.dimensions
            error_sheet.row_dimensions[1].height = 32

            for row_cells in error_sheet.iter_rows(min_row=2):
                for cell in row_cells:
                    cell.alignment = Alignment(
                        vertical="top",
                        wrap_text=True
                    )

            exports_sheet = workbook.create_sheet("EMAIL EXPORTS")
            exports_sheet.append(cls.EMAIL_EXPORT_HEADERS)
            for cell in exports_sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="193F5C")
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True
                )

            for export in email_exports or []:
                exports_sheet.append([
                    export.get("sender", ""),
                    export.get("display_name", ""),
                    export.get("subject", ""),
                    export.get("received", ""),
                    export.get("export_type", ""),
                    export.get("source_pdf_count", 0),
                    export.get("exported_file", ""),
                    export.get("folder", ""),
                ])

            for index, width in enumerate(cls.EMAIL_EXPORT_WIDTHS, 1):
                exports_sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width
            exports_sheet.freeze_panes = "A2"
            exports_sheet.auto_filter.ref = exports_sheet.dimensions
            exports_sheet.row_dimensions[1].height = 32
            for row_cells in exports_sheet.iter_rows(min_row=2):
                for cell in row_cells:
                    cell.alignment = Alignment(
                        vertical="top",
                        wrap_text=True
                    )

            cls._add_emails_found_sheet(workbook, emails_found)

            temporary_master = master_path.with_name(
                master_path.stem + ".tmp.xlsx"
            )
            workbook.save(temporary_master)
            temporary_master.replace(master_path)
        finally:
            workbook.close()

        events.put({
            "event": "LOG",
            "message": (
                f"STANDALONE MASTER REPORT CREATED | {master_path} | "
                f"ATTACHMENTS: {len(master_rows)} | "
                f"EMAIL QUEUE ROWS: {len(queue_rows)} | "
                f"ERRORS: {len(errors or [])} | "
                f"EMAIL EXPORTS: {len(email_exports or [])}"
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
        global_from_date: date | None,
        global_to_date: date | None
    ):

        self.output_directory = output_directory

        self.events = events
        self.stop_event = stop_event

        self.rows = rows
        self.selected_store_id = selected_store_id
        self.global_from_date = global_from_date
        self.global_to_date = global_to_date
        search_date = datetime.now().strftime("%m/%d/%Y")
        range_start = global_from_date.strftime("%m/%d/%Y") if global_from_date else ""
        range_end = global_to_date.strftime("%m/%d/%Y") if global_to_date else ""
        for row in self.rows:
            row.search_date = search_date
            row.date_range_start = range_start
            row.date_range_end = range_end

        self.outlook = None
        self.namespace = None
        self.selected_store = None

        self.manifest = None

        self.total_emails = 0
        self.total_attachments = 0
        self.total_messages_scanned = 0
        self.total_folders_scanned = 0
        self.errors: list[dict[str, Any]] = []
        self.email_exports: list[dict[str, Any]] = []
        self.email_export_keys: set[str] = set()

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

    def record_error(
        self,
        stage: str,
        exc: Exception,
        *,
        row: SearchRow | None = None,
        sender: str = "",
        subject: str = "",
        received: datetime | None = None,
        attachment: str = "",
        folder: str = "",
        output_path: Path | str | None = None,
        increment_row: bool = True
    ):
        """Capture a structured diagnostic for the standalone master report."""

        if row is not None and increment_row:
            row.errors += 1

        root = exc
        seen = set()
        while id(root) not in seen:
            seen.add(id(root))
            chained = root.__cause__ or root.__context__
            if chained is None:
                break
            root = chained

        if root is exc:
            root_cause = (
                "No chained exception; failure originated in this operation."
            )
        else:
            root_cause = f"{type(root).__name__}: {root}"

        details = "".join(
            traceback.format_exception(type(exc), exc, exc.__traceback__)
        ).strip()

        message = str(exc) or repr(exc)
        path_diagnostic = ""
        if output_path:
            candidate_path = Path(str(output_path))
            path_diagnostic = (
                f" | OUTPUT_PATH={candidate_path} "
                f"| PATH_LENGTH={len(str(candidate_path))} "
                f"| SAFE_LIMIT={self.MAX_OUTPUT_PATH_CHARS}"
            )

        record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "sender": row.sender if row is not None else sender,
            "row_number": row.row_number if row is not None else "",
            "stage": stage,
            "error_type": type(exc).__name__,
            "message": message + path_diagnostic,
            "root_cause": root_cause,
            "subject": subject,
            "received": received.strftime("%Y-%m-%d %H:%M:%S") if received else "",
            "attachment": attachment,
            "folder": folder,
            "details": details,
        }
        self.errors.append(record)

        logger.error(
            "%s | SENDER=%s | ROW=%s | %s: %s | ROOT=%s",
            stage,
            record["sender"],
            record["row_number"],
            record["error_type"],
            record["message"],
            record["root_cause"],
            exc_info=(type(exc), exc, exc.__traceback__)
        )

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

                        self.record_error(
                            "OUTLOOK SUBFOLDER ENUMERATION",
                            exc,
                            folder=str(getattr(folder, "Name", "UNKNOWN"))
                        )
                        logger.warning("SUBFOLDER ERROR | %s", exc)

            except Exception as exc:

                self.record_error(
                    "OUTLOOK FOLDER TRAVERSAL",
                    exc,
                    folder=str(getattr(folder, "Name", "UNKNOWN"))
                )
                logger.warning("FOLDER TRAVERSAL ERROR | %s", exc)

    # =================================================================
    # -- GLOBAL MESSAGE COLLECTION --
    # =================================================================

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

        for folder in self.get_all_folders(root_folder):

            if self.stop_event.is_set():
                break

            self.total_folders_scanned += 1

            try:
                outlook_folder_path = str(folder.FolderPath or "").strip()
            except Exception:
                outlook_folder_path = ""
            folder_name = outlook_folder_path or str(
                getattr(folder, "Name", "UNKNOWN")
            )

            self.emit(
                "FOLDER",
                count=self.total_folders_scanned
            )

            try:

                # Outlook special folders (Calendar, Contacts, Tasks, Notes,
                # Journal, etc.) do not expose ReceivedTime. Skip them before
                # creating Items or applying a mail-date restriction.
                try:
                    default_item_type = int(folder.DefaultItemType)
                except Exception:
                    default_item_type = None

                if default_item_type is not None and default_item_type != 0:
                    self.emit(
                        "LOG",
                        message=(
                            f"NON-MAIL FOLDER SKIPPED | {folder_name} | "
                            f"DEFAULT ITEM TYPE={default_item_type}"
                        )
                    )
                    continue

                items = folder.Items

                # Restrict the Outlook collection where supported. A manual
                # ReceivedTime check below remains authoritative as fallback.
                restriction_parts = []

                if self.global_from_date:
                    start_dt = datetime.combine(
                        self.global_from_date,
                        datetime.min.time()
                    )
                    restriction_parts.append(
                        "[ReceivedTime] >= '"
                        + outlook_restrict_datetime(start_dt)
                        + "'"
                    )

                if self.global_to_date:
                    end_exclusive = datetime.combine(
                        self.global_to_date + timedelta(days=1),
                        datetime.min.time()
                    )
                    restriction_parts.append(
                        "[ReceivedTime] < '"
                        + outlook_restrict_datetime(end_exclusive)
                        + "'"
                    )

                if restriction_parts:
                    restriction = " AND ".join(restriction_parts)
                    try:
                        items = items.Restrict(restriction)
                        self.emit(
                            "LOG",
                            message=(
                                f"OUTLOOK DATE RESTRICTION | {folder_name} | "
                                f"{restriction}"
                            )
                        )
                    except Exception as exc:
                        logger.warning(
                            "OUTLOOK DATE RESTRICTION UNAVAILABLE; "
                            "FALLING BACK TO ITEM-LEVEL DATE FILTER | %s | %s",
                            folder_name, exc
                        )
                        self.emit(
                            "LOG",
                            message=(
                                f"DATE RESTRICTION UNAVAILABLE; USING SAFE ITEM FILTER | "
                                f"{folder_name} | {exc}"
                            )
                        )
                        # Continue with the original collection. Each mail
                        # item is checked against the same inclusive date range.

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

                        if int(
                            getattr(mail, "Class", 0)
                        ) != OL_MAIL_ITEM:
                            continue

                        received = normalize_received(
                            mail.ReceivedTime
                        )

                        if self.global_from_date and received.date() < self.global_from_date:
                            continue
                        if self.global_to_date and received.date() > self.global_to_date:
                            continue

                        records.append(
                            MailRecord(
                                received=received,
                                mail=mail,
                                folder_name=folder_name,
                                outlook_folder_path=outlook_folder_path,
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

                        self.record_error(
                            "OUTLOOK MESSAGE COLLECTION",
                            exc,
                            folder=folder_name
                        )
                        logger.warning(
                            "MESSAGE COLLECTION ERROR | %s",
                            exc
                        )

            except Exception as exc:

                self.record_error(
                    "OUTLOOK FOLDER ACCESS",
                    exc,
                    folder=folder_name
                )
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
    # -- WINDOWS-SAFE OUTPUT PATHS --
    # =================================================================

    MAX_OUTPUT_PATH_CHARS = 230

    @staticmethod
    def _short_component(value: str, limit: int) -> str:
        value = str(value or "UNKNOWN")
        if len(value) <= limit:
            return value
        suffix = Path(value).suffix
        stem = value[:-len(suffix)] if suffix else value
        digest = hashlib.sha256(value.encode("utf-8", errors="replace")).hexdigest()[:8]
        reserve = len(suffix) + len(digest) + 2
        if limit <= reserve + 1:
            if limit > len(suffix) + 8:
                return digest[:limit - len(suffix)] + suffix
            return digest[:max(1, limit)]
        return stem[:limit - reserve].rstrip(" .") + "~" + digest + suffix

    def fit_output_path(self, path: Path, *, max_chars: int | None = None) -> Path:
        """Return a deterministic path no longer than the conservative 230-char limit."""
        path = Path(path)
        limit = max_chars or self.MAX_OUTPUT_PATH_CHARS
        try:
            relative = path.relative_to(self.output_directory)
            parts = list(self.output_directory.parts) + list(relative.parts)
            protected_count = len(self.output_directory.parts)
        except ValueError:
            parts = list(path.parts)
            protected_count = 0
        if len(str(Path(*parts))) <= limit:
            return Path(*parts)
        # Reduce every generated component deterministically, starting with the
        # longest component; retain each suffix and hash the complete original.
        while len(str(Path(*parts))) > limit:
            candidates = [i for i in range(protected_count, len(parts)) if len(parts[i]) > 16]
            if not candidates:
                break
            index = max(candidates, key=lambda i: len(parts[i]))
            current_len = len(str(Path(*parts)))
            excess = current_len - limit
            component = parts[index]
            reduction = max(1, min(len(component) - 16, excess + 2))
            parts[index] = self._short_component(component, len(component) - reduction)
        candidate = Path(*parts)
        if len(str(candidate)) > limit:
            raise OSError(
                f"CANNOT FIT GENERATED PATH WITHIN SAFE LIMIT ({len(str(candidate))} > {limit}): {candidate}"
            )
        return candidate

    def ensure_output_directory(self, path: Path) -> Path:
        safe_path = self.fit_output_path(path)
        safe_path.mkdir(parents=True, exist_ok=True)
        if not safe_path.is_dir():
            raise NotADirectoryError(str(safe_path))
        return safe_path

    # =================================================================
    # -- OUTPUT STRUCTURE --
    # =================================================================

    def get_sender_folder(
        self,
        received: datetime,
        sender: str,
        display_name: str
    ) -> tuple[Path, Path]:
        domain_folder = self.fit_output_path(
            self.output_directory / "Domains" / safe_filename(get_domain(sender))
        )

        sender_local = (
            sender.rsplit("@", 1)[0]
            if "@" in sender
            else sender
        )

        sender_folder_name = safe_filename(sender_local or display_name or "UNKNOWN")

        sender_folder = self.fit_output_path(
            domain_folder / sender_folder_name
        )

        sender_folder.mkdir(parents=True, exist_ok=True)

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

        sender_folder.mkdir(parents=True, exist_ok=True)
        destination = self.fit_output_path(sender_folder / filename)
        return unique_path(destination)

    def migrate_existing_attachment(
        self,
        saved_path: Path,
        destination: Path,
        extension: str,
    ) -> Path:
        saved_path = Path(saved_path)
        destination = self.fit_output_path(destination)
        self._validate_saved_attachment(saved_path, extension)
        if saved_path.resolve() == destination.resolve():
            return destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            destination = unique_path(destination)
        temporary = self.fit_output_path(
            destination.with_name(f".tmp_{uuid.uuid4().hex[:12]}{destination.suffix}")
        )
        try:
            shutil.copy2(saved_path, temporary)
            self._validate_saved_attachment(temporary, extension)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination

    def reserve_attachment_path(self, path: Path, reserved: set[str], *, allow_existing=False) -> Path:
        path = self.fit_output_path(path)
        normalized = str(path.resolve()).casefold()
        if allow_existing and normalized not in reserved:
            reserved.add(normalized)
            return path
        candidate = path
        counter = 2
        while candidate.exists() or str(candidate.resolve()).casefold() in reserved:
            candidate = self.fit_output_path(
                path.with_name(f"{path.stem}_{counter}{path.suffix}")
            )
            counter += 1
        reserved.add(str(candidate.resolve()).casefold())
        return candidate

    # =================================================================
    # -- EXCEL METADATA COPY --
    # =================================================================

    @staticmethod
    def is_excel_attachment(path: Path) -> bool:
        return path.suffix.lower() in {".xlsx", ".xlsm", ".xls", ".xlsb"}

    def validate_excel_metadata_copy(self, path: Path) -> None:
        if not path.is_file() or path.stat().st_size <= 0:
            raise OSError(f"Excel metadata copy is missing or empty: {path}")
        excel = win32com.client.DispatchEx("Excel.Application")
        workbook = None
        try:
            excel.Visible = False
            excel.DisplayAlerts = False
            workbook = excel.Workbooks.Open(
                str(path.resolve()), UpdateLinks=0, ReadOnly=True, AddToMru=False
            )
            if workbook.Worksheets.Count < 1:
                raise RuntimeError(f"Excel metadata copy has no worksheets: {path}")
            sheet = workbook.Worksheets(1)
            last_column = int(sheet.UsedRange.Columns.Count)
            headers = (
                "SUBJECT", "SENDER", "RECEIVED DATE", "TIME",
                "SENDER DOMAIN", "DOMAIN ROSETTA",
            )
            found = False
            for column in range(1, max(1, last_column - len(headers) + 2)):
                values = tuple(
                    str(sheet.Cells(1, column + offset).Value or "")
                    for offset in range(len(headers))
                )
                if values == headers:
                    found = True
                    break
            if not found:
                raise ValueError(f"Excel metadata headers are missing from copy: {path}")
        finally:
            if workbook is not None:
                try:
                    workbook.Close(SaveChanges=False)
                except Exception as cleanup_exc:
                    logger.warning("EXCEL VALIDATION WORKBOOK CLEANUP FAILED: %s", cleanup_exc)
            try:
                excel.Quit()
            except Exception as cleanup_exc:
                logger.warning("EXCEL VALIDATION APPLICATION CLEANUP FAILED: %s", cleanup_exc)

    def build_metadata_copy_path(self, original_path: Path) -> Path:
        try:
            identity_path = original_path.resolve().relative_to(
                self.output_directory.resolve()
            )
        except ValueError:
            identity_path = original_path.resolve()
        identity = hashlib.sha256(
            str(identity_path).encode("utf-8", errors="replace")
        ).hexdigest()[:12]
        filename = (
            f"{identity}_{safe_filename(original_path.stem)} - EMAIL METADATA"
            f"{original_path.suffix}"
        )
        candidate = self.output_directory / "Excels Con metadata" / filename
        return self.fit_output_path(candidate)

    def create_excel_metadata_copy(
        self,
        original_path: Path,
        subject: str,
        sender: str,
        received: datetime
    ) -> Path:

        if not self.is_excel_attachment(original_path):
            raise ValueError("ATTACHMENT IS NOT A SUPPORTED EXCEL WORKBOOK.")

        edited_path = self.build_metadata_copy_path(original_path)
        temporary_path = self.fit_output_path(
            edited_path.with_name(
                f".tmp_{uuid.uuid4().hex[:12]}{edited_path.suffix}"
            )
        )

        metadata_headers = [
            "SUBJECT",
            "SENDER",
            "RECEIVED DATE",
            "TIME",
            "SENDER DOMAIN",
            "DOMAIN ROSETTA",
        ]

        sender_domain = sender.rsplit("@", 1)[1].strip().casefold() if "@" in sender else ""
        domain_rosetta = getattr(self, "domain_rosetta", {}).get(
            V2Settings.domain_key(sender_domain), ""
        )
        received_date, received_time = received_date_time_values(received)
        metadata_values = [
            subject,
            sender,
            received_date,
            received_time,
            sender_domain,
            domain_rosetta,
        ]

        excel = None
        workbook = None

        try:
            if not original_path.is_file() or original_path.stat().st_size <= 0:
                raise OSError(f"Original Excel attachment is missing or empty: {original_path}")
            temporary_path.parent.mkdir(parents=True, exist_ok=True)
            if not temporary_path.parent.is_dir():
                raise NotADirectoryError(str(temporary_path.parent))
            shutil.copy2(original_path, temporary_path)
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False
            excel.ScreenUpdating = False
            excel.EnableEvents = False

            workbook = excel.Workbooks.Open(
                str(temporary_path.resolve()),
                UpdateLinks=0,
                ReadOnly=False,
                AddToMru=False
            )

            if workbook.Worksheets.Count < 1:
                raise RuntimeError("WORKBOOK HAS NO WORKSHEETS.")

            sheet = workbook.Worksheets(1)
            xl_formulas = -4123
            xl_by_rows = 1
            xl_by_columns = 2
            xl_previous = 2
            xl_part = 2

            last_used_col_cell = sheet.Cells.Find(
                What="*",
                After=sheet.Cells(1, 1),
                LookIn=xl_formulas,
                LookAt=xl_part,
                SearchOrder=xl_by_columns,
                SearchDirection=xl_previous,
                MatchCase=False
            )

            last_used_row_cell = sheet.Cells.Find(
                What="*",
                After=sheet.Cells(1, 1),
                LookIn=xl_formulas,
                LookAt=xl_part,
                SearchOrder=xl_by_rows,
                SearchDirection=xl_previous,
                MatchCase=False
            )

            last_col = (
                int(last_used_col_cell.Column)
                if last_used_col_cell is not None else 0
            )
            last_row = (
                int(last_used_row_cell.Row)
                if last_used_row_cell is not None else 1
            )

            first_metadata_col = last_col + 1
            header_range = sheet.Range(
                sheet.Cells(1, first_metadata_col),
                sheet.Cells(1, first_metadata_col + len(metadata_headers) - 1)
            )
            header_range.Value = (tuple(metadata_headers),)
            header_range.Font.Bold = True
            header_range.Interior.Color = 0x5C3F19
            header_range.Font.Color = 0xFFFFFF
            sheet.Columns(first_metadata_col + 2).NumberFormat = "@"
            sheet.Columns(first_metadata_col + 3).NumberFormat = "@"

            # Add metadata to every populated data row, without altering
            # existing columns or rows. Row 1 remains the header row.
            for row_index in range(2, last_row + 1):
                source_range = sheet.Range(
                    sheet.Cells(row_index, 1),
                    sheet.Cells(row_index, max(last_col, 1))
                )
                if int(excel.WorksheetFunction.CountA(source_range)) == 0:
                    continue

                target_range = sheet.Range(
                    sheet.Cells(row_index, first_metadata_col),
                    sheet.Cells(row_index, first_metadata_col + len(metadata_values) - 1)
                )
                target_range.Value = (tuple(metadata_values),)

            sheet.Columns(first_metadata_col + 2).NumberFormat = "mm/dd/yyyy"
            sheet.Columns(first_metadata_col + 3).NumberFormat = "h:mm:ss AM/PM"

            for offset, width in enumerate((42, 32, 18, 18, 28, 32)):
                sheet.Columns(first_metadata_col + offset).ColumnWidth = width

            workbook.Save()
            workbook.Close(SaveChanges=True)
            workbook = None

            verification = excel.Workbooks.Open(
                str(temporary_path.resolve()),
                UpdateLinks=0,
                ReadOnly=True,
                AddToMru=False
            )
            try:
                if verification.Worksheets.Count < 1:
                    raise RuntimeError("METADATA COPY HAS NO WORKSHEETS.")
                expected_headers = (
                    "SUBJECT", "SENDER", "RECEIVED DATE", "TIME",
                    "SENDER DOMAIN", "DOMAIN ROSETTA",
                )
                actual_headers = tuple(
                    str(verification.Worksheets(1).Cells(1, first_metadata_col + offset).Value or "")
                    for offset in range(len(expected_headers))
                )
                if actual_headers != expected_headers:
                    raise RuntimeError("METADATA COPY VALIDATION FAILED: HEADERS ARE MISSING.")
            finally:
                verification.Close(SaveChanges=False)

            if not temporary_path.is_file() or temporary_path.stat().st_size <= 0:
                raise OSError("METADATA COPY IS MISSING OR EMPTY.")
            temporary_path.replace(edited_path)
            return edited_path

        except Exception:
            try:
                if workbook is not None:
                    workbook.Close(SaveChanges=False)
            except Exception as cleanup_exc:
                logger.warning("EXCEL METADATA WORKBOOK CLEANUP FAILED: %s", cleanup_exc)
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError as cleanup_exc:
                logger.warning("EXCEL METADATA TEMPORARY FILE CLEANUP FAILED: %s", cleanup_exc)
            raise

        finally:
            if excel is not None:
                try:
                    excel.Quit()
                except Exception as cleanup_exc:
                    logger.warning("EXCEL METADATA APPLICATION CLEANUP FAILED: %s", cleanup_exc)

    # =================================================================
    # -- EMAIL EXPORTS --
    # =================================================================

    @staticmethod
    def _yaml_value(value: Any) -> str:
        """JSON double-quoted scalars are valid YAML and safely escape text."""
        return json.dumps(str(value or ""), ensure_ascii=False)

    def _email_export_identity(
        self,
        mail,
        sender: str,
        received: datetime,
        subject: str
    ) -> tuple[str, str]:
        try:
            entry_id = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_id = ""
        identity = "|".join([
            self.selected_store_id or "",
            entry_id,
            sender.casefold(),
            received.isoformat(),
            subject
        ])
        token = hashlib.sha256(
            identity.encode("utf-8", errors="replace")
        ).hexdigest()[:12]
        timestamp = received.strftime("%Y%m%d_%H%M%S")
        subject_part = safe_filename(subject)[:32]
        stem = f"EMAIL_{timestamp}_{subject_part}_{token}"
        return token, stem

    def _email_body_text(self, mail) -> str:
        try:
            body = str(getattr(mail, "Body", "") or "")
        except Exception:
            body = ""
        if body.strip():
            return body.replace("\r\n", "\n").replace("\r", "\n").strip()

        try:
            html_body = str(getattr(mail, "HTMLBody", "") or "")
        except Exception:
            html_body = ""
        if not html_body.strip():
            return ""

        parser = _EmailHTMLTextParser()
        parser.feed(html_body)
        parser.close()
        return parser.text()

    def _write_email_markdown(
        self,
        mail,
        *,
        sender: str,
        display_name: str,
        subject: str,
        received: datetime,
        folder_name: str,
        attachment_names: list[str],
        destination: Path
    ) -> Path:
        try:
            entry_id = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_id = ""
        try:
            to_value = str(getattr(mail, "To", "") or "")
        except Exception:
            to_value = ""
        try:
            cc_value = str(getattr(mail, "CC", "") or "")
        except Exception:
            cc_value = ""
        try:
            bcc_value = str(getattr(mail, "BCC", "") or "")
        except Exception:
            bcc_value = ""

        metadata = [
            ("sender", sender),
            ("display_name", display_name),
            ("subject", subject),
            ("received_date", received.strftime("%Y-%m-%d %H:%M:%S")),
            ("to", to_value),
            ("cc", cc_value),
            ("bcc", bcc_value),
            ("outlook_folder", folder_name),
            ("outlook_entry_id", entry_id),
        ]
        lines = ["---"]
        lines.extend(f"{key}: {self._yaml_value(value)}" for key, value in metadata)
        if attachment_names:
            lines.append("attachments:")
            lines.extend(f"  - {self._yaml_value(name)}" for name in attachment_names)
        else:
            lines.append("attachments: []")
        lines.append("body_format: \"plain_text\"")
        lines.extend(["---", "", f"# {subject or '(NO SUBJECT)' }", ""])

        body = self._email_body_text(mail)
        if body:
            lines.append(body)
        lines.append("")
        destination = self.fit_output_path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.parent.is_dir():
            raise NotADirectoryError(str(destination.parent))
        destination.write_text("\n".join(lines), encoding="utf-8-sig")
        return destination

    def _record_email_export(
        self,
        *,
        sender: str,
        display_name: str,
        subject: str,
        received: datetime,
        export_type: str,
        source_pdf_count: int,
        exported_file: Path,
        folder_name: str
    ):
        self.email_exports.append({
            "sender": sender,
            "display_name": display_name,
            "subject": subject,
            "received": received.strftime("%Y-%m-%d %H:%M:%S"),
            "export_type": export_type,
            "source_pdf_count": source_pdf_count,
            "exported_file": str(exported_file),
            "folder": folder_name,
        })

    def create_email_exports(
        self,
        mail,
        *,
        row: SearchRow,
        received: datetime,
        sender: str,
        display_name: str,
        subject: str,
        folder_name: str,
        sender_folder: Path,
        attachment_names: list[str],
        pdf_paths: list[Path],
        has_csv_or_excel: bool,
        has_pdf_attachment: bool
    ):
        token, stem = self._email_export_identity(
            mail, sender, received, subject
        )
        if token in self.email_export_keys:
            return
        self.email_export_keys.add(token)

        if has_pdf_attachment:
            try:
                export_folder = self.ensure_output_directory(
                    sender_folder
                )
            except Exception as exc:
                self.record_error("EMAIL PDF ZIP CREATION", exc, row=row,
                                  subject=subject, received=received, folder=folder_name)
                self.record_error("EMAIL PDF MERGE", exc, row=row,
                                  subject=subject, received=received, folder=folder_name)
                return

            valid_pdfs = []
            expected_pages = 0
            for pdf_path in pdf_paths:
                try:
                    self._validate_saved_attachment(pdf_path, ".pdf")
                    valid_pdfs.append(pdf_path)
                    expected_pages += len(PdfReader(str(pdf_path), strict=False).pages)
                except Exception as exc:
                    self.record_error(
                        "EMAIL PDF INPUT VALIDATION", exc, row=row,
                        subject=subject, received=received,
                        attachment=pdf_path.name, folder=folder_name,
                        output_path=pdf_path
                    )
            if valid_pdfs:
                zip_path = export_folder / f"{stem}_PDF_ATTACHMENTS.zip"
                zip_temporary = None
                try:
                    zip_path = self.fit_output_path(zip_path)
                    zip_temporary = self.fit_output_path(
                        export_folder / f".{token}_PDF_ATTACHMENTS.tmp"
                    )
                    with zipfile.ZipFile(
                        zip_temporary,
                        mode="w",
                        compression=zipfile.ZIP_DEFLATED
                    ) as archive:
                        for pdf_path in valid_pdfs:
                            archive.write(pdf_path, arcname=pdf_path.name)
                    with zipfile.ZipFile(zip_temporary, mode="r") as archive:
                        if archive.testzip() is not None:
                            raise zipfile.BadZipFile("ZIP validation found a corrupt member.")
                        if len(archive.namelist()) != len(valid_pdfs):
                            raise zipfile.BadZipFile("ZIP validation found an unexpected member count.")
                    zip_temporary.replace(zip_path)
                    self._record_email_export(
                        sender=sender,
                        display_name=display_name,
                        subject=subject,
                        received=received,
                        export_type="PDF ATTACHMENTS ZIP",
                        source_pdf_count=len(valid_pdfs),
                        exported_file=zip_path,
                        folder_name=folder_name
                    )
                except Exception as exc:
                    self.record_error(
                        "EMAIL PDF ZIP CREATION", exc, row=row,
                        subject=subject, received=received,
                        attachment="; ".join(path.name for path in valid_pdfs),
                        folder=folder_name, output_path=zip_path
                    )
                finally:
                    if zip_temporary is not None:
                        try:
                            zip_temporary.unlink(missing_ok=True)
                        except OSError as cleanup_exc:
                            logger.warning("PDF ZIP TEMPORARY FILE CLEANUP FAILED: %s", cleanup_exc)

                merged_folder = self.ensure_output_directory(
                    self.output_directory / "PDFs merge"
                )
                merged_path = merged_folder / f"{stem}_PDF_MASTER.pdf"
                merge_temporary = None
                writer = None
                try:
                    merged_path = self.fit_output_path(merged_path)
                    merge_temporary = self.fit_output_path(
                        merged_folder / f".{token}_PDF_MASTER.tmp"
                    )
                    writer = PdfWriter()
                    for pdf_path in valid_pdfs:
                        writer.append(str(pdf_path))
                    with merge_temporary.open("wb") as output_stream:
                        writer.write(output_stream)
                    self._validate_saved_attachment(merge_temporary, ".pdf")
                    merged_pages = len(PdfReader(str(merge_temporary), strict=False).pages)
                    if merged_pages != expected_pages:
                        raise ValueError(
                            f"PDF merge page count mismatch: expected {expected_pages}, got {merged_pages}."
                        )
                    merge_temporary.replace(merged_path)
                    self._record_email_export(
                        sender=sender,
                        display_name=display_name,
                        subject=subject,
                        received=received,
                        export_type="MERGED PDF MASTER",
                        source_pdf_count=len(valid_pdfs),
                        exported_file=merged_path,
                        folder_name=folder_name
                    )
                except Exception as exc:
                    self.record_error(
                        "EMAIL PDF MERGE", exc, row=row,
                        subject=subject, received=received,
                        attachment="; ".join(path.name for path in valid_pdfs),
                        folder=folder_name, output_path=merged_path
                    )
                finally:
                    if writer is not None:
                        try:
                            writer.close()
                        except Exception as cleanup_exc:
                            logger.warning("PDF MERGE WRITER CLEANUP FAILED: %s", cleanup_exc)
                    if merge_temporary is not None:
                        try:
                            merge_temporary.unlink(missing_ok=True)
                        except OSError as cleanup_exc:
                            logger.warning("PDF MERGE TEMPORARY FILE CLEANUP FAILED: %s", cleanup_exc)
            else:
                self.emit(
                    "LOG",
                    message=(
                        "PDF EXPORT SKIPPED | PDF ATTACHMENT WAS IDENTIFIED, "
                        "BUT NO VERIFIED LOCAL PDF IS AVAILABLE | "
                        + "; ".join(name for name in attachment_names
                                   if Path(name).suffix.lower() == ".pdf")
                    )
                )
            return

        if has_csv_or_excel:
            return

        markdown_path = None
        try:
            export_folder = self.ensure_output_directory(
                self.output_directory / "Correos MDs"
            )
            markdown_path = self.fit_output_path(
                export_folder / f"{stem}.md"
            )
            self._write_email_markdown(
                mail,
                sender=sender,
                display_name=display_name,
                subject=subject,
                received=received,
                folder_name=folder_name,
                attachment_names=attachment_names,
                destination=markdown_path
            )
            self._record_email_export(
                sender=sender,
                display_name=display_name,
                subject=subject,
                received=received,
                export_type="MARKDOWN EMAIL",
                source_pdf_count=0,
                exported_file=markdown_path,
                folder_name=folder_name
            )
        except Exception as exc:
            self.record_error(
                "EMAIL MARKDOWN EXPORT", exc, row=row,
                subject=subject, received=received,
                folder=folder_name, output_path=markdown_path
            )

    # =================================================================
    # -- ATTACHMENT DOWNLOAD --
    # =================================================================

    def _attachment_kind(self, attachment) -> str:
        """Best-effort Outlook attachment classification without failing inventory."""
        try:
            method = int(getattr(attachment, "Type", 0) or 0)
        except Exception:
            method = 0
        try:
            position = int(getattr(attachment, "Position", 0) or 0)
        except Exception:
            position = 0
        if method == 5:
            return "EMBEDDED_ITEM"
        if method == 6:
            return "OLE_OBJECT"
        if position > 0:
            return "INLINE_OR_EMBEDDED"
        return "NORMAL" if method in (0, 1) else f"OUTLOOK_TYPE_{method}"

    def _validate_saved_attachment(self, path: Path, extension: str):
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"SaveAsFile returned without creating the file: {path}")
        if not os.access(path, os.R_OK):
            raise PermissionError(f"Downloaded attachment is not readable: {path}")
        if path.stat().st_size <= 0:
            raise OSError(f"Downloaded attachment is empty: {path}")
        if extension.lower() == ".pdf":
            with path.open("rb") as stream:
                if stream.read(5) != b"%PDF-":
                    raise ValueError(f"Downloaded PDF has an invalid signature: {path}")
            reader = PdfReader(str(path), strict=False)
            if len(reader.pages) < 1:
                raise ValueError(f"Downloaded PDF contains no readable pages: {path}")

    def download_attachments(
        self, mail, row: SearchRow, received: datetime, sender: str,
        display_name: str, subject: str, folder_name: str
    ):
        attachments = mail.Attachments
        attachment_count = int(attachments.Count)
        self.total_emails += 1
        row.emails_found += 1
        self.emit("EMAIL", row=row.row_number, subject=subject, attachments=attachment_count)
        sender_folder, domain_folder = self.get_sender_folder(received, sender, display_name)
        report_path = self.fit_output_path(domain_folder / "ATTACHMENT_REPORT.xlsx")
        try:
            entry_id = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_id = ""
        email_key = hashlib.sha256("|".join((self.selected_store_id, entry_id, sender, received.isoformat(), subject)).encode("utf-8", errors="replace")).hexdigest()
        attachment_names: list[str] = []
        pdf_paths: list[Path] = []
        reserved_destinations = set()
        has_pdf_attachment = False
        has_csv_or_excel = False
        excel_exts = {".csv", ".xls", ".xlsx", ".xlsm", ".xlsb", ".xlt", ".xltx", ".xltm", ".ods"}
        inventory = []

        # PHASE 1: enumerate and persist every attachment record before SaveAsFile.
        for index in range(1, attachment_count + 1):
            try:
                attachment = attachments.Item(index)
                original_name = str(getattr(attachment, "FileName", "") or f"ATTACHMENT_{index}")
                attachment_names.append(original_name)
                extension = Path(original_name).suffix.lower()
                document_type = classify_document(original_name)
                kind = self._attachment_kind(attachment)
                has_pdf_attachment = has_pdf_attachment or extension == ".pdf"
                has_csv_or_excel = has_csv_or_excel or extension in excel_exts
                key = DownloadManifest.make_key(self.selected_store_id, entry_id, sender, received, subject, index, original_name)
                previous = self.manifest.connection.execute(
                    "SELECT saved_file, download_status FROM downloads WHERE attachment_key=?", (key,)
                ).fetchone()
                allow_existing = False
                path_planning_error = ""
                try:
                    planned_path = self.build_attachment_path(original_name, sender_folder)
                except Exception as path_exc:
                    # Inventory must survive a path-generation failure. Keep a
                    # deterministic raw destination and persist the diagnosis.
                    safe_leaf = safe_filename(Path(original_name.replace("\\", "/")).name or f"ATTACHMENT_{index}")
                    planned_path = sender_folder / safe_leaf
                    path_planning_error = f"{type(path_exc).__name__}: {path_exc}"
                existing_path = self.manifest.exists(key) if previous and previous[0] else None
                if existing_path:
                    existing_path = Path(existing_path)
                    if existing_path.parent.resolve() == sender_folder.resolve():
                        planned_path = existing_path
                        allow_existing = True
                    else:
                        try:
                            planned_path = self.migrate_existing_attachment(
                                existing_path, planned_path, extension
                            )
                            allow_existing = True
                            self.emit("LOG", message=(
                                f"EXISTING ATTACHMENT COPIED TO APPROVED LAYOUT | "
                                f"{existing_path} -> {planned_path}"
                            ))
                        except Exception as migration_exc:
                            diagnostic = f"{type(migration_exc).__name__}: {migration_exc}"
                            self.record_error(
                                "ATTACHMENT LAYOUT MIGRATION", migration_exc, row=row,
                                subject=subject, received=received, attachment=original_name,
                                folder=folder_name, output_path=planned_path,
                            )
                            self.manifest.update_download(
                                key, status="FAILED", saved_file=str(planned_path),
                                edited_file="", diagnostic=diagnostic,
                            )
                planned_path = self.reserve_attachment_path(
                    planned_path, reserved_destinations, allow_existing=allow_existing
                )
                record = {
                    "attachment_key": key, "received": received.isoformat(sep=" "),
                    "sender": sender, "display_name": display_name, "subject": subject,
                    "attachment_name": original_name, "document_type": document_type,
                    "file_type": extension or "NO EXTENSION", "saved_file": str(planned_path),
                    "edited_file": "", "report_path": str(report_path), "folder_name": folder_name,
                    "download_status": "NOT ATTEMPTED", "diagnostic": path_planning_error,
                    "attachment_index": index, "attachment_kind": kind, "email_key": email_key
                }
                self.manifest.add(record)
                inventory.append((attachment, record, planned_path, extension, path_planning_error))
            except Exception as exc:
                # Preserve an index-level audit row even when Outlook cannot expose
                # the corresponding Attachment object or its FileName property.
                placeholder = f"UNREADABLE_ATTACHMENT_{index}"
                diagnostic = f"{type(exc).__name__}: {exc}"
                key = DownloadManifest.make_key(self.selected_store_id, entry_id, sender,
                                                received, subject, index, placeholder)
                self.manifest.add({
                    "attachment_key": key, "received": received.isoformat(sep=" "),
                    "sender": sender, "display_name": display_name, "subject": subject,
                    "attachment_name": placeholder, "document_type": "UNKNOWN",
                    "file_type": "NO EXTENSION", "saved_file": "", "edited_file": "",
                    "report_path": str(report_path), "folder_name": folder_name,
                    "download_status": "NOT ATTEMPTED", "diagnostic": diagnostic,
                    "attachment_index": index, "attachment_kind": "UNREADABLE",
                    "email_key": email_key, "identified": 0
                })
                self.record_error("ATTACHMENT IDENTIFICATION", exc, row=row, subject=subject,
                                  received=received, attachment=placeholder, folder=folder_name)
                self.emit("LOG", message=f"ATTACHMENT IDENTIFICATION ERROR | INDEX {index} | {exc}")

        # PHASE 2: process each persisted inventory item independently.
        for attachment, record, destination, extension, path_planning_error in inventory:
            if path_planning_error:
                self.manifest.update_download(record["attachment_key"], status="FAILED",
                                              saved_file=str(destination), diagnostic=path_planning_error)
                self.record_error("ATTACHMENT PATH GENERATION", OSError(path_planning_error),
                                  row=row, subject=subject, received=received,
                                  attachment=record["attachment_name"], folder=folder_name,
                                  output_path=destination)
                continue
            if self.stop_event.is_set():
                self.manifest.update_download(record["attachment_key"], status="NOT ATTEMPTED",
                                              saved_file=str(destination), diagnostic="Stopped by user before download attempt.")
                continue
            key = record["attachment_key"]
            original_name = record["attachment_name"]
            try:
                existing = self.manifest.exists(key)
                if existing:
                    existing_path = Path(existing)
                    if extension == ".pdf":
                        self._validate_saved_attachment(existing_path, extension)
                        pdf_paths.append(existing_path)
                    if self.is_excel_attachment(existing_path):
                        try:
                            edited_path = self.build_metadata_copy_path(existing_path)
                            try:
                                self.validate_excel_metadata_copy(edited_path)
                            except Exception as validation_exc:
                                self.emit(
                                    "LOG",
                                    message=f"EXISTING EXCEL METADATA COPY INVALID | {edited_path} | {validation_exc}"
                                )
                                edited_path = self.create_excel_metadata_copy(
                                    existing_path, subject, sender, received
                                )
                            self.manifest.update_edited_file(key, str(edited_path))
                        except Exception as metadata_exc:
                            self.record_error(
                                "EXCEL METADATA COPY", metadata_exc, row=row,
                                subject=subject, received=received, attachment=original_name,
                                folder=folder_name, output_path=existing_path
                            )
                    self.manifest.update_download(key, status="SUCCESS", saved_file=str(existing_path),
                                                   diagnostic="Existing verified download reused.")
                    continue

                destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.parent.is_dir():
                    raise NotADirectoryError(str(destination.parent))
                if not os.access(destination.parent, os.W_OK):
                    raise PermissionError(f"Destination directory is not writable: {destination.parent}")
                destination = self.fit_output_path(destination)
                attachment.SaveAsFile(str(destination))
                self._validate_saved_attachment(destination, extension)

                edited_file = ""
                if self.is_excel_attachment(destination):
                    try:
                        edited_path = self.create_excel_metadata_copy(destination, subject, sender, received)
                        edited_file = str(edited_path)
                    except Exception as metadata_exc:
                        self.record_error("EXCEL METADATA COPY", metadata_exc, row=row, subject=subject,
                                           received=received, attachment=original_name, folder=folder_name,
                                           output_path=destination)
                self.manifest.update_download(key, status="SUCCESS", saved_file=str(destination),
                                              edited_file=edited_file, diagnostic="")
                if extension == ".pdf":
                    pdf_paths.append(destination)
                row.attachments_downloaded += 1
                self.total_attachments += 1
                self.emit("ATTACHMENT", row=row.row_number, filename=destination.name,
                          saved=str(destination), attachments=row.attachments_downloaded)
            except Exception as exc:
                diagnostic = f"{type(exc).__name__}: {exc}"
                self.manifest.update_download(key, status="FAILED", saved_file=str(destination),
                                              diagnostic=diagnostic)
                self.record_error("ATTACHMENT DOWNLOAD / SAVE", exc, row=row, subject=subject,
                                  received=received, attachment=original_name, folder=folder_name,
                                  output_path=destination)
                self.emit("LOG", message=f"DOWNLOAD ERROR | ROW {row.row_number} | {original_name} | {diagnostic}")

        # Export policy is based on the complete identified inventory, not download outcomes.
        self.create_email_exports(
            mail, row=row, received=received, sender=sender, display_name=display_name,
            subject=subject, folder_name=folder_name, sender_folder=sender_folder,
            attachment_names=attachment_names, pdf_paths=pdf_paths,
            has_csv_or_excel=has_csv_or_excel, has_pdf_attachment=has_pdf_attachment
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

            mail = record.mail
            received = record.received
            sender = ""
            subject = ""

            try:
                sender = get_sender_smtp(mail)

                if not sender:
                    continue

                matching_rows = self.sender_index.get(
                    sender.lower(),
                    []
                )

                if not matching_rows:
                    continue

                subject = str(
                    getattr(mail, "Subject", "") or ""
                )

                display_name = get_sender_display_name(mail)

            except Exception as exc:
                self.record_error(
                    "MESSAGE IDENTIFICATION / SENDER RESOLUTION",
                    exc,
                    sender=sender,
                    subject=subject,
                    received=received,
                    folder=record.folder_name
                )
                self.emit(
                    "LOG",
                    message=f"MESSAGE ERROR | {exc}"
                )
                continue

            for row in matching_rows:
                if self.stop_event.is_set():
                    break

                try:
                    if not self.matches_date(received, row):
                        continue

                    self.emit(
                        "MATCH",
                        row=row.row_number,
                        sender=sender,
                        subject=subject,
                        received=received.strftime("%Y-%m-%d %H:%M:%S")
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

                except Exception as exc:
                    self.record_error(
                        "MESSAGE MATCH / PROCESSING",
                        exc,
                        row=row,
                        sender=sender,
                        subject=subject,
                        received=received,
                        folder=record.folder_name
                    )
                    self.emit(
                        "LOG",
                        message=(
                            f"MESSAGE ERROR | ROW {row.row_number} | "
                            f"{sender} | {exc}"
                        )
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

    # =================================================================
    # -- MASTER MARKDOWN CONSOLIDATION --
    # =================================================================

    EMAIL_MASTER_SEPARATOR = "\\=======================================================\\\n" \
        "\\#######################################################\\\n" \
        "\\#######################################################\\\n" \
        "\\=======================================================\\"

    def create_email_master_markdown(self) -> Path | None:
        """Combine this scan's successful individual Markdown email exports."""
        markdown_exports = [
            item for item in self.email_exports
            if item.get("export_type") == "MARKDOWN EMAIL"
        ]

        # A stable secondary ordering prevents Outlook enumeration order from
        # changing the master when received timestamps are identical.
        markdown_exports.sort(
            key=lambda item: (
                str(item.get("received", "")),
                str(item.get("sender", "")).casefold(),
                str(item.get("subject", "")).casefold(),
                str(item.get("folder", "")).casefold(),
                str(item.get("exported_file", "")).casefold(),
            ),
            reverse=True,
        )

        if not markdown_exports:
            self.emit(
                "LOG",
                message="EMAIL MASTER MARKDOWN SKIPPED | NO INDIVIDUAL MARKDOWN EXPORTS.",
            )
            return None

        chunks: list[str] = []
        included = 0
        failed = 0

        for export in markdown_exports:
            source = Path(str(export.get("exported_file", "")))
            try:
                if not source.is_file():
                    raise FileNotFoundError(
                        f"Individual Markdown export does not exist: {source}"
                    )
                content = source.read_bytes().decode("utf-8-sig")
                if included:
                    chunks.append(self.EMAIL_MASTER_SEPARATOR)
                chunks.append(content)
                included += 1
            except Exception as exc:
                failed += 1
                self.record_error(
                    "EMAIL MASTER MARKDOWN SOURCE READ",
                    exc,
                    sender=str(export.get("sender", "")),
                    subject=str(export.get("subject", "")),
                    folder=str(export.get("folder", "")),
                    output_path=source,
                    increment_row=False,
                )

        if not included:
            self.emit(
                "LOG",
                message=(
                    "EMAIL MASTER MARKDOWN NOT CREATED | "
                    f"ALL {failed} INDIVIDUAL SOURCE FILE(S) FAILED TO READ."
                ),
            )
            return None

        destination = self.fit_output_path(
            self.output_directory / "Correos MDs" / "EMAIL-MASTER.md"
        )
        temporary = self.fit_output_path(
            destination.with_name("EMAIL-MASTER.tmp.md")
        )
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.parent.is_dir():
                raise NotADirectoryError(str(destination.parent))

            master_content = "\n".join(chunks)
            if not master_content.endswith(("\n", "\r")):
                master_content += "\n"

            temporary.write_text(
                master_content,
                encoding="utf-8-sig",
                newline="\n",
            )
            if not temporary.is_file() or temporary.stat().st_size == 0:
                raise OSError("EMAIL-MASTER.md temporary output is missing or empty.")
            temporary.replace(destination)

            self.emit(
                "LOG",
                message=(
                    f"EMAIL MASTER MARKDOWN CREATED | {destination} | "
                    f"EMAILS INCLUDED: {included} | SOURCE READ ERRORS: {failed}"
                ),
            )
            return destination
        except Exception as exc:
            try:
                temporary.unlink(missing_ok=True)
            except Exception:
                pass
            self.record_error(
                "EMAIL MASTER MARKDOWN WRITE",
                exc,
                output_path=destination,
                increment_row=False,
            )
            return None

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

            self.manifest = DownloadManifest(
                self.output_directory
            )

            self.emit(
                "LOG",
                message="GLOBAL STORE SEARCH INITIALIZED."
            )

            self.connect()

            records = self.collect_messages()

            if not self.stop_event.is_set():

                self.process_messages(records)

            else:

                self.emit(
                    "LOG",
                    message="SEARCH STOPPED DURING COLLECTION."
                )

            self.finalize_rows()

            # Consolidate all successful individual Markdown email exports
            # from this scan before diagnostics are written to the master XLSX.
            self.create_email_master_markdown()

            # Rebuild per-domain and consolidated monthly reports
            # from SQLite, preserving previous successful downloads.

            DomainReportManager.save_all(
                self.manifest,
                self.events,
                self.rows,
                self.errors,
                self.email_exports
            )

            inventory_totals = self.manifest.inventory_summary()
            self.emit("LOG", message=(
                "ATTACHMENT INVENTORY RECONCILIATION | "
                + " | ".join(f"{key.upper()}={value}" for key, value in inventory_totals.items())
            ))

            self.emit(
                "FINISHED",
                emails=self.total_emails,
                attachments=self.total_attachments,
                scanned=self.total_messages_scanned,
                folders=self.total_folders_scanned,
                stopped=self.stop_event.is_set()
            )

        except Exception as exc:

            self.record_error(
                "GLOBAL SCAN PIPELINE",
                exc
            )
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

    def __init__(self, root: tk.Tk):

        self.root = root

        self.root.title(
            f"{APP_NAME} | v{APP_VERSION}"
        )

        self.root.geometry("1350x850")
        self.root.minsize(1050, 680)

        self.events = queue.Queue()
        self.stop_event = threading.Event()

        self.worker = None

        self.running = False
        self.closing = False

        self.stores = []
        self.store_display_map = {}

        self.selected_store = tk.StringVar()
        self.store_status = tk.StringVar(
            value="LOADING STORES"
        )

        self.output_directory = tk.StringVar(
            value=str(DEFAULT_OUTPUT)
        )

        self.global_from_date = tk.StringVar(value="")
        self.global_to_date = tk.StringVar(value="")

        self.status_text = tk.StringVar(
            value="READY"
        )

        self.progress_text = tk.StringVar(
            value="0 / 0"
        )

        self.email_text = tk.StringVar(value="0")
        self.attachment_text = tk.StringVar(value="0")
        self.scanned_text = tk.StringVar(value="0")
        self.folders_text = tk.StringVar(value="0")

        self.total_messages = 0

        self._build_style()
        self._build_interface()

        self.root.after(
            100,
            self._process_events
        )

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._on_close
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

        self.root.configure(
            background="#F0F2F5"
        )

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

        main = tk.Frame(
            self.root,
            bg="#F0F2F5",
            padx=16,
            pady=12
        )

        main.pack(
            fill="both",
            expand=True
        )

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

        global_date_frame = tk.Frame(
            store_panel,
            bg="#EEF3F7",
            padx=10,
            pady=8
        )
        global_date_frame.pack(fill="x", pady=(10, 0))

        tk.Label(
            global_date_frame,
            text="GLOBAL RECEIVED DATE RANGE",
            font=("Segoe UI", 9, "bold"),
            fg="#193F5C",
            bg="#EEF3F7"
        ).pack(side="left", padx=(0, 12))

        tk.Label(
            global_date_frame, text="FROM DATE",
            font=("Segoe UI", 9, "bold"),
            fg="#193F5C", bg="#EEF3F7"
        ).pack(side="left", padx=(0, 5))

        self.global_from_entry = tk.Entry(
            global_date_frame,
            textvariable=self.global_from_date,
            width=13,
            font=("Segoe UI", 10),
            relief="solid", bd=1,
            state="readonly",
            readonlybackground="white"
        )
        self.global_from_entry.pack(side="left", ipady=4, padx=(0, 5))

        self.global_from_button = self._button(
            global_date_frame,
            "▼",
            lambda: self._open_global_date_picker("from"),
            background="#D7E5F0"
        )

        tk.Label(
            global_date_frame, text="TO DATE",
            font=("Segoe UI", 9, "bold"),
            fg="#193F5C", bg="#EEF3F7"
        ).pack(side="left", padx=(8, 5))

        self.global_to_entry = tk.Entry(
            global_date_frame,
            textvariable=self.global_to_date,
            width=13,
            font=("Segoe UI", 10),
            relief="solid", bd=1,
            state="readonly",
            readonlybackground="white"
        )
        self.global_to_entry.pack(side="left", ipady=4, padx=(0, 5))

        self.global_to_button = self._button(
            global_date_frame,
            "▼",
            lambda: self._open_global_date_picker("to"),
            background="#D7E5F0"
        )

        self._button(
            global_date_frame,
            "CLEAR RANGE",
            self._clear_global_date_range,
            background="#E7EAED",
            foreground="#536575"
        )

        tk.Label(
            global_date_frame,
            text="BLANK = NO LIMIT",
            font=("Segoe UI", 8),
            fg="#687888",
            bg="#EEF3F7"
        ).pack(side="left", padx=(4, 0))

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
            "START DOWNLOAD",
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
            headers=HEADERS,
            show_x_scrollbar=True,
            show_y_scrollbar=True,
            height=320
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

        self.sheet.set_column_widths([
            310, 120, 120, 190, 110, 110
        ])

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
            height=6,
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

        self._log(
            f"{APP_NAME} v{APP_VERSION} READY."
        )

        self._log(
            "SELECT AN OUTLOOK STORE BEFORE STARTING."
        )

        self._log(
            "ALL STORE FOLDERS WILL BE SCANNED WITH OPTIONAL GLOBAL DATE RESTRICTION."
        )

        self._log(
            "EXCEL ATTACHMENTS: ORIGINAL + METADATA-ENRICHED COPY."
        )

        self._log(
            "REPORTS: PER-DOMAIN + STANDALONE MASTER + MONTHLY EXCEL."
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

            while len(row) < len(HEADERS):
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
    # -- GLOBAL DATE PICKERS --
    # =================================================================

    def _open_global_date_picker(self, endpoint: str):

        if endpoint not in {"from", "to"}:
            raise ValueError("UNKNOWN DATE ENDPOINT.")

        variable = (
            self.global_from_date
            if endpoint == "from"
            else self.global_to_date
        )
        anchor = (
            self.global_from_button
            if endpoint == "from"
            else self.global_to_button
        )

        # Reuse an open picker rather than creating duplicate popups.
        existing = getattr(self, "_date_picker_popup", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.destroy()
            except tk.TclError:
                pass

        selected_date = parse_date(variable.get()) or date.today()
        view_year, view_month = selected_date.year, selected_date.month

        # Lazy construction: no popup widgets exist until this trigger is used.
        popup = tk.Toplevel(self.root)
        self._date_picker_popup = popup
        popup.withdraw()
        popup.overrideredirect(True)
        popup.transient(self.root)
        popup.configure(bg="white")

        shell = tk.Frame(
            popup, bg="white", bd=1, relief="solid",
            highlightthickness=1, highlightbackground="#AAB8C4"
        )
        shell.pack(fill="both", expand=True)

        top = tk.Frame(shell, bg="white", padx=7, pady=6)
        top.pack(fill="x")

        prev_button = tk.Button(
            top, text="‹", width=2, font=("Segoe UI", 12),
            bg="white", fg="#245A81", relief="flat", bd=0,
            cursor="hand2", command=lambda: move_month(-1)
        )
        prev_button.pack(side="left")
        next_button = tk.Button(
            top, text="›", width=2, font=("Segoe UI", 12),
            bg="white", fg="#245A81", relief="flat", bd=0,
            cursor="hand2", command=lambda: move_month(1)
        )
        next_button.pack(side="right")
        month_label = tk.Label(
            top, text="", font=("Segoe UI", 9, "bold"),
            fg="#193F5C", bg="white", width=15
        )
        month_label.pack(side="left", expand=True)

        grid_frame = tk.Frame(shell, bg="white", padx=6, pady=0)
        grid_frame.pack()

        day_headers = ("Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")
        for col, label in enumerate(day_headers):
            tk.Label(
                grid_frame, text=label, width=3,
                font=("Segoe UI", 8, "bold"),
                fg="#687888", bg="white", pady=3
            ).grid(row=0, column=col, padx=1, pady=1)

        day_buttons = []
        outside_binding_id = None
        escape_binding_id = None

        def close_picker(_event=None):
            try:
                popup.destroy()
            except tk.TclError:
                pass
            if getattr(self, "_date_picker_popup", None) is popup:
                self._date_picker_popup = None
            if outside_binding_id:
                try:
                    self.root._unbind(
                        ("bind", "all", "<Button-1>"), outside_binding_id
                    )
                except (tk.TclError, AttributeError):
                    pass
            if escape_binding_id:
                try:
                    self.root._unbind(
                        ("bind", "all", "<Escape>"), escape_binding_id
                    )
                except (tk.TclError, AttributeError):
                    pass

        def choose_day(day):
            variable.set(date(view_year, view_month, day).strftime("%m/%d/%Y"))
            close_picker()

        def render_month():
            month_label.configure(
                text=date(view_year, view_month, 1).strftime("%B %Y")
            )
            for button in day_buttons:
                button.destroy()
            day_buttons.clear()

            first_weekday, days_in_month = monthrange(view_year, view_month)
            # Python Monday=0; calendar grid Sunday=0.
            start_col = (first_weekday + 1) % 7
            today = date.today()
            selected = parse_date(variable.get())

            for day in range(1, days_in_month + 1):
                offset = start_col + day - 1
                row, col = divmod(offset, 7)
                current = date(view_year, view_month, day)
                is_selected = current == selected
                is_today = current == today
                bg = "#245A81" if is_selected else ("#EAF0F5" if is_today else "white")
                fg = "white" if is_selected else "#193F5C"
                button = tk.Button(
                    grid_frame, text=str(day), width=3,
                    font=("Segoe UI", 8, "bold" if is_selected or is_today else "normal"),
                    bg=bg, fg=fg, activebackground="#245A81",
                    activeforeground="white", relief="flat", bd=0,
                    cursor="hand2", padx=0, pady=3,
                    command=lambda value=day: choose_day(value)
                )
                button.grid(row=row + 1, column=col, padx=1, pady=1)
                day_buttons.append(button)

        def move_month(delta):
            nonlocal view_year, view_month
            absolute = view_year * 12 + (view_month - 1) + delta
            view_year, month_zero = divmod(absolute, 12)
            view_month = month_zero + 1
            render_month()

        footer = tk.Frame(shell, bg="white", padx=7, pady=0)
        footer.pack(fill="x")
        tk.Button(
            footer, text="CLEAR", font=("Segoe UI", 8, "bold"),
            bg="#EEF2F5", fg="#536575", relief="flat", bd=0,
            padx=8, pady=3, cursor="hand2",
            command=lambda: (variable.set(""), close_picker())
        ).pack(side="left")
        tk.Button(
            footer, text="TODAY", font=("Segoe UI", 8, "bold"),
            bg="white", fg="#245A81", relief="flat", bd=0,
            padx=8, pady=3, cursor="hand2",
            command=lambda: choose_day(date.today().day) if (view_year, view_month) == (date.today().year, date.today().month) else self._set_picker_today(variable, close_picker)
        ).pack(side="right")

        render_month()
        popup.update_idletasks()
        anchor.update_idletasks()
        width = popup.winfo_reqwidth()
        height = popup.winfo_reqheight()
        x = anchor.winfo_rootx() + anchor.winfo_width() - width
        y = anchor.winfo_rooty() - height - 2
        if y < 0:
            y = anchor.winfo_rooty() + anchor.winfo_height() + 2
        screen_w, screen_h = popup.winfo_screenwidth(), popup.winfo_screenheight()
        x = max(0, min(x, screen_w - width))
        y = max(0, min(y, screen_h - height))
        popup.geometry(f"+{x}+{y}")
        popup.deiconify()
        popup.lift()
        popup.focus_force()

        def outside_click(event):
            widget = event.widget
            if widget is popup or str(widget).startswith(str(popup)):
                return
            close_picker()

        def install_popup_bindings():
            nonlocal outside_binding_id, escape_binding_id
            if popup.winfo_exists():
                outside_binding_id = self.root.bind_all(
                    "<Button-1>", outside_click, add="+"
                )
                escape_binding_id = self.root.bind_all(
                    "<Escape>", close_picker, add="+"
                )

        popup.after_idle(install_popup_bindings)

    def _set_picker_today(self, variable, close_picker):
        variable.set(date.today().strftime("%m/%d/%Y"))
        close_picker()

    def _clear_global_date_range(self):
        self.global_from_date.set("")
        self.global_to_date.set("")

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

        try:

            rows = self._collect_rows()

            global_from_date = parse_date(
                self.global_from_date.get()
            )
            global_to_date = parse_date(
                self.global_to_date.get()
            )

            if (
                global_from_date
                and global_to_date
                and global_from_date > global_to_date
            ):
                raise ValueError(
                    "GLOBAL FROM DATE CANNOT BE AFTER GLOBAL TO DATE."
                )

            store_id = self._get_selected_store_id()

        except Exception as exc:

            messagebox.showerror(
                "INPUT VALIDATION",
                str(exc)
            )

            return

        if not rows:

            messagebox.showwarning(
                "EMPTY QUEUE",
                "ADD AT LEAST ONE VALID EMAIL ADDRESS."
            )

            return

        output_text = self.output_directory.get().strip()

        if not output_text:

            messagebox.showerror(
                "OUTPUT DIRECTORY",
                "SELECT A DOWNLOAD DIRECTORY."
            )

            return

        output = Path(output_text)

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
        self.scanned_text.set("0")
        self.folders_text.set("0")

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
            f"STARTING SEARCH | ROWS: {len(rows)}"
        )

        self._log(
            f"SELECTED STORE | {self.selected_store.get()}"
        )

        self._log(
            "SEARCH SCOPE | ALL STORE FOLDERS WITH GLOBAL RECEIVED-TIME RESTRICTION."
        )

        self._log(
            "GLOBAL DATE RANGE | "
            f"{global_from_date or 'NO LOWER LIMIT'} TO "
            f"{global_to_date or 'NO UPPER LIMIT'}"
        )

        self._log(
            "SEARCH ORDER | NEWEST TO OLDEST."
        )

        self._log(
            "OUTPUT | YYYY - MM / @DOMAIN / SENDER."
        )

        self._log(
            "REPORT | ATTACHMENT_REPORT.XLSX PER DOMAIN."
        )

        engine = OutlookDownloader(
            output_directory=output,
            events=self.events,
            stop_event=self.stop_event,
            rows=rows,
            selected_store_id=store_id,
            global_from_date=global_from_date,
            global_to_date=global_to_date
        )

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

        if not 0 <= index < len(data):
            return

        while len(data[index]) < len(HEADERS):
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
                        f"EMAIL FOUND | ROW {event['row']} | "
                        f"{event['subject']} | "
                        f"ATTACHMENTS: {event['attachments']}"
                    )

                elif name == "MATCH":

                    self._update_row(
                        event["row"],
                        "MATCH FOUND"
                    )

                    self._log(
                        f"MATCH | ROW {event['row']} | "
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
                        f"DOWNLOADED | ROW {event['row']} | "
                        f"{event['filename']} | "
                        f"{event['saved']}"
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

                    self._log(
                        f"FINISHED | EMAILS: {event['emails']} | "
                        f"NEW ATTACHMENTS: {event['attachments']} | "
                        f"FOLDERS: {event['folders']} | "
                        f"MESSAGES: {event['scanned']}"
                    )

                    self._log(
                        "PER-DOMAIN, STANDALONE MASTER, AND MONTHLY REPORTS UPDATED."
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


# =====================================================================
# -- ENTRY POINT --
# =====================================================================

def main():

    logger.info(
        "================================================"
    )

    logger.info(
        "%s v%s STARTING",
        APP_NAME,
        APP_VERSION
    )

    root = tk.Tk()

    app = EmailLookupApp(root)

    root.mainloop()


# BEGIN V2 EXTENSIONS (generated from extensions_v2.py)
# EMAIL-LOOKUP v2.0.3 — final master consolidation and approved output layout
import os
import tempfile
import uuid
from contextlib import closing
from pathlib import PureWindowsPath


class V2Paths:
    def __init__(self, protected):
        self.protected = Path(protected).resolve()

    def check(self, path, root=None, limit=None):
        original = Path(path)
        resolved = original.resolve()
        if (resolved == self.protected or self.protected in resolved.parents
                or any(p.casefold() == ".bak" for p in resolved.parts)):
            raise PermissionError(f"Protected backup path: {original}")
        if root is not None and not resolved.is_relative_to(Path(root).resolve()):
            raise PermissionError(f"Path outside output root: {original}")
        if limit is not None and len(str(resolved)) > limit:
            raise OSError(f"Path exceeds {limit} characters: {original}")
        return resolved

    def output_root(self, path):
        root = self.check(path)
        root.mkdir(parents=True, exist_ok=True)
        # Reject redirected existing directories before passing paths to core code.
        for base, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if (Path(base) / name).absolute() != self.protected]
            for name in dirs + files:
                self.check(Path(base) / name, root)
        with tempfile.TemporaryFile(dir=root):
            pass
        return root

    def destination(self, root, candidate, identity, limit=230):
        try:
            p = self.check(candidate, root, limit)
            if PureWindowsPath(p.name).is_reserved():
                raise ValueError(f"Reserved filename: {p.name}")
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.parent.is_dir():
                raise NotADirectoryError(str(p.parent))
            with tempfile.TemporaryFile(dir=p.parent):
                pass
            return p, ""
        except (OSError, ValueError) as exc:
            # Preserve the requested path in diagnostics and the stable identity in the name.
            leaf = safe_filename(Path(str(candidate).replace("\\", "/")).name)
            suffix = Path(leaf).suffix[:16]
            fallback = self.check(Path(root) / "_RECOVERY" /
                                  (str(identity)[:32] + suffix), root, limit)
            fallback.parent.mkdir(parents=True, exist_ok=True)
            return fallback, f"{type(exc).__name__}: {exc}; original={candidate}"


class V2Settings:
    def __init__(self, directory, paths, log):
        self.directory = paths.check(directory)
        self.paths = paths
        self.log = log
        self.config = {"last_output_root": str(DEFAULT_OUTPUT),
                       "download_attachments": True, "download_mds": True}
        self.contacts = {}
        data = self.read("app_settings.json")
        if isinstance(data, dict):
            for key in self.config:
                value = data.get(key)
                if (key == "last_output_root" and isinstance(value, str) and value.strip()
                        or key != "last_output_root" and type(value) is bool):
                    self.config[key] = value
                elif key in data:
                    self.log("EXTENSION FAILURE", f"Invalid setting: {key}")
        data = self.read("contact_lists.json")
        if isinstance(data, dict):
            for name, addresses in data.items():
                try:
                    self.contacts[self.name(name)] = self.addresses(addresses)
                except (TypeError, ValueError) as exc:
                    self.log("EXTENSION FAILURE", f"Invalid contact list {name}: {exc}")
        data = self.read("domain_rosetta.json")
        try:
            self.domain_rosetta = self.domain_mappings(data)
        except (TypeError, ValueError) as exc:
            self.domain_rosetta = {}
            self.log("EXTENSION FAILURE", f"Invalid Domain Rosetta list: {exc}")

    @staticmethod
    def name(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("A list name is required.")
        return value.strip()

    @staticmethod
    def addresses(values):
        if not isinstance(values, list):
            raise ValueError("Contacts must be a list.")
        result = []
        seen = set()
        for value in values:
            address = str(value).strip().lower()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
                raise ValueError(f"Invalid email: {value}")
            if address not in seen:
                result.append(address)
                seen.add(address)
        return result

    @staticmethod
    def domain_key(value):
        domain = str(value).strip().lstrip("\ufeff").casefold()
        if "@" in domain:
            domain = domain.rsplit("@", 1)[1]
        return domain.lstrip("@")

    @classmethod
    def domain_mappings(cls, values):
        if not isinstance(values, dict):
            raise ValueError("Domain Rosetta entries must be a mapping.")
        result = {}
        for domain, match in values.items():
            key = cls.domain_key(domain)
            translation = str(match).strip()
            if not key or not translation:
                raise ValueError("Both List A (domain) and List Match are required.")
            if key in result:
                raise ValueError(f"Duplicate domain in List A: {domain}")
            result[key] = translation
        return result

    @classmethod
    def parse_domain_rosetta_table(cls, content):
        mappings = {}
        first_nonempty_row = True
        for line_number, line in enumerate(content.splitlines(), 1):
            if not line.strip():
                continue
            cells = line.split("\t")
            if (first_nonempty_row and len(cells) >= 2
                    and cells[0].strip().lstrip("\ufeff").casefold() == "list a"
                    and cells[1].strip().casefold() == "list match"):
                first_nonempty_row = False
                continue
            first_nonempty_row = False
            if len(cells) < 2:
                raise ValueError(
                    f"Row {line_number} must contain List A and List Match separated by a tab."
                )
            domain, match = cells[0].strip(), cells[1].strip()
            if not domain and not match:
                continue
            if not domain or not match:
                raise ValueError(f"Row {line_number} needs both List A and List Match values.")
            key = cls.domain_key(domain)
            if key in mappings:
                raise ValueError(f"Duplicate domain in List A at row {line_number}: {domain}")
            mappings[key] = match
        return mappings

    def read(self, filename):
        try:
            path = self.paths.check(self.directory / filename)
            if not path.exists():
                return {}
            value = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(value, dict):
                raise ValueError("Expected a JSON object")
            return value
        except (OSError, ValueError) as exc:
            self.log("EXTENSION FAILURE", f"Read {filename}: {exc}")
            return {}

    def write(self, filename, value):
        temporary = None
        try:
            path = self.paths.check(self.directory / filename)
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.paths.check(path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp"))
            temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(path)
            return True
        except (OSError, ValueError) as exc:
            self.log("EXTENSION FAILURE", f"Write {filename}: {exc}")
            return False
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass

    def save_contacts(self):
        return self.write("contact_lists.json", self.contacts)

    def save_domain_rosetta(self):
        return self.write("domain_rosetta.json", self.domain_rosetta)


class V2Events:
    """Forward every worker event to the original queue and an independent activity feed."""
    def __init__(self, original, activity):
        self.original = original
        self.activity = activity

    def put(self, event):
        self.original.put(event)
        self.activity.put(dict(event))

    def status(self, state, message):
        self.put({"event": "LOG", "message": f"{state} | {message}"})
        self.activity.put({"event": state, "message": str(message)})


class V2Artifacts:
    def __init__(self, paths, events):
        self.paths = paths
        self.events = events
        self.items = []

    def add(self, path, kind, status, diagnostic="", original=""):
        self.items.append(dict(path=str(path), kind=kind, status=status,
                               diagnostic=str(diagnostic), original=str(original)))

    def masters(self, root, messages):
        separator = ["\\" + "=" * 55 + "\\", "\\" + "#" * 55 + "\\",
                     "\\" + "#" * 55 + "\\", "\\" + "=" * 55 + "\\"]
        subsets = [
            ("EMAIL-MASTER-ALL.md", lambda m: True),
            ("EMAIL-MASTER-PDF-EXCEL.md", lambda m: m["pdf"] or m["excel"]),
            ("EMAIL-MASTER-NO-PDF-EXCEL.md", lambda m: not (m["pdf"] or m["excel"])),
            ("EMAIL-MASTER-UNREAD.md", lambda m: m["unread"] is True),
        ]
        ordered = sorted(messages, key=lambda m: (m["received"], m["identity"]), reverse=True)
        for filename, predicate in subsets:
            destination = Path(root) / "Correos MDs" / filename
            temporary = None
            chunks = []
            try:
                for message in ordered:
                    if predicate(message):
                        chunks.extend(separator)
                        chunks.extend([f"Sender Name: {message['display_name']}",
                                       f"Subject: {message['subject']}",
                                       f"Date: {message['received']}",
                                       f"Category: {message['category']}",
                                       f"Read: {message['read']}",
                                       f"Response: {message['response']}",
                                       f"Sender Domain: {message['domain']}",
                                       "", message["content"].rstrip()])
                if not chunks:
                    chunks.append("NO MATCHING EMAILS.")
                destination = self.paths.check(destination, root, 230)
                temporary, _ = self.paths.destination(
                    root,
                    destination.with_name(
                        ".tmp_" + hashlib.sha256(filename.encode("utf-8")).hexdigest()[:16] + ".md"
                    ),
                    filename
                )
                temporary.write_text("\n".join(chunks) + "\n", encoding="utf-8-sig", newline="\n")
                temporary.replace(destination)
                self.add(destination, "MARKDOWN MASTER", "SUCCESS")
                self.events.status("EXTENSION SUCCESS", destination)
            except Exception as exc:
                diagnostic = f"{type(exc).__name__}: {exc}"
                self.add(destination, "MARKDOWN MASTER", "EXTENSION FAILURE", diagnostic)
                self.events.status("EXTENSION FAILURE", f"{destination}: {diagnostic}")
                if temporary is not None:
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError:
                        pass
                try:
                    identity = hashlib.sha256(filename.encode()).hexdigest()
                    fallback, _ = self.paths.destination(
                        root,
                        Path(root) / "Correos MDs" / "_RECOVERY" / filename,
                        identity
                    )
                    temporary, _ = self.paths.destination(
                        root,
                        fallback.with_name(".tmp_" + identity[:16] + ".md"),
                        identity
                    )
                    temporary.write_text("\n".join(chunks) + "\n", encoding="utf-8-sig", newline="\n")
                    temporary.replace(fallback)
                    self.add(fallback, "MARKDOWN MASTER", "RECOVERY SUCCESS", diagnostic, destination)
                    self.events.status("RECOVERY SUCCESS", f"{destination} -> {fallback}; {diagnostic}")
                except Exception as recovery_exc:
                    self.add(destination, "MARKDOWN MASTER", "RECOVERY FAILED", f"{diagnostic}; {recovery_exc}")
                    self.events.status("RECOVERY FAILED", f"{destination}: {recovery_exc}")
            finally:
                if temporary is not None:
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError:
                        pass

    def workbook(self, path, root):
        path = self.paths.check(path, root)
        book = load_workbook(path)
        temporary, _ = self.paths.destination(
            root,
            path.with_name(".tmp_" + hashlib.sha256(path.name.encode("utf-8")).hexdigest()[:16] + ".xlsx"),
            path.stem
        )
        try:
            if "MASTER FILES" in book.sheetnames:
                del book["MASTER FILES"]
            sheet = book.create_sheet("MASTER FILES")
            sheet.append(["PATH", "TYPE", "STATUS", "DIAGNOSTIC", "ORIGINAL PATH"])
            for item in self.items:
                sheet.append([item[k] for k in ("path", "kind", "status", "diagnostic", "original")])
            # Treat externally supplied text as text, including leading formula characters.
            for row in sheet.iter_rows():
                for cell in row:
                    if isinstance(cell.value, str):
                        cell.data_type = "s"
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="193F5C")
            for column, width in zip("ABCDE", (85, 24, 24, 65, 85)):
                sheet.column_dimensions[column].width = width
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            book.save(temporary)
            book.close()
            temporary.replace(path)
        finally:
            book.close()
            temporary.unlink(missing_ok=True)


V2_EXCEL = {".csv", ".xls", ".xlsx", ".xlsm", ".xlsb", ".xlt", ".xltx", ".xltm", ".ods"}


def v2_value(obj, name, default=""):
    try:
        return getattr(obj, name, default)
    except Exception:
        return default


def v2_identity(store, mail, sender, received, subject):
    return hashlib.sha256("|".join((store, str(v2_value(mail, "EntryID")),
                                    sender, received.isoformat(), subject)).encode(
                                        "utf-8", errors="replace")).hexdigest()


def v2_sent_index(engine, events):
    """Return conversation -> latest sent time; None means the query was unavailable."""
    try:
        folder = engine.selected_store.GetDefaultFolder(5)
        items = folder.Items
        index = {}
        complete = True
        for position in range(1, int(items.Count) + 1):
            if engine.stop_event.is_set():
                return None
            try:
                item = items.Item(position)
                if int(v2_value(item, "Class", 0)) != OL_MAIL_ITEM:
                    continue
                conversation = str(v2_value(item, "ConversationID")).strip()
                if conversation:
                    sent = normalize_received(item.SentOn)
                    if conversation not in index or sent > index[conversation]:
                        index[conversation] = sent
            except Exception as exc:
                complete = False
                events.status("EXTENSION FAILURE", f"Sent Items item {position}: {exc}")
        return index, complete
    except Exception as exc:
        events.status("EXTENSION FAILURE", f"Sent Items unavailable: {exc}")
        return None


def v2_message(
    engine,
    mail,
    received,
    sender,
    display,
    subject,
    folder,
    identity,
    sent,
    events,
    outlook_folder_path="",
):
    names = []
    complete = True
    try:
        attachments = mail.Attachments
        for i in range(1, int(attachments.Count) + 1):
            try:
                names.append(str(attachments.Item(i).FileName))
            except Exception as exc:
                complete = False
                names.append(f"UNREADABLE_ATTACHMENT_{i}")
                events.status("EXTENSION FAILURE", f"Attachment {identity}/{i}: {exc}")
    except Exception as exc:
        complete = False
        events.status("EXTENSION FAILURE", f"Attachment collection {identity}: {exc}")
    extensions = {Path(n.replace("\\", "/")).suffix.lower() for n in names}
    unread_value = v2_value(mail, "UnRead", None)
    unread = bool(unread_value) if unread_value is not None else None
    conversation = str(v2_value(mail, "ConversationID")).strip()
    response = "Unknown"
    if sent is not None and conversation:
        index, complete = sent
        if conversation in index and index[conversation] > received:
            response = "Yes"
        elif complete:
            response = "No"
    category = str(v2_value(mail, "Categories") or "None")
    try:
        body = engine._email_body_text(mail)
    except Exception as exc:
        body = ""
        events.status("EXTENSION FAILURE", f"Message body {identity}: {exc}")
    metadata = [("sender", sender), ("display_name", display), ("subject", subject),
                ("received_date", received.strftime("%Y-%m-%d %H:%M:%S")),
                ("to", v2_value(mail, "To")), ("cc", v2_value(mail, "CC")),
                ("bcc", v2_value(mail, "BCC")), ("outlook_folder", folder),
                ("outlook_entry_id", v2_value(mail, "EntryID")),
                ("conversation_id", conversation), ("response", response),
                ("category", category), ("read", "Unknown" if unread is None else str(not unread))]
    lines = ["---"] + [f"{k}: {json.dumps(str(v or ''), ensure_ascii=False)}" for k, v in metadata]
    lines += ["attachments:"] + [f"  - {json.dumps(n, ensure_ascii=False)}" for n in names] if names else ["attachments: []"]
    lines += ["---", "", f"# {subject or '(NO SUBJECT)'}", "", body, ""]
    return dict(identity=identity, received=received, sender=sender, display_name=display,
                subject=subject, folder=folder, names=names, complete=complete,
                pdf=".pdf" in extensions, excel=bool(extensions & V2_EXCEL), unread=unread,
                read="Unknown" if unread is None else ("No" if unread else "Yes"),
                response=response, category=category, domain=get_domain(sender),
                outlook_folders=[outlook_folder_path] if outlook_folder_path else [],
                content="\n".join(lines))


def v2_recover_attachment(engine, attachment, key, requested, diagnostic, paths, artifacts, row):
    """Retry an unfinished attachment at an identity-based path, retaining the first error."""
    try:
        existing = engine.manifest.exists(key)
        if existing:
            existing_path = Path(existing)
            try:
                engine._validate_saved_attachment(existing_path, existing_path.suffix)
                artifacts.add(existing_path, "ATTACHMENT", "REUSED", diagnostic, requested)
                if engine.is_excel_attachment(existing_path):
                    v2_recover_excel_metadata(engine, key, existing_path, row, artifacts)
                return existing_path
            except Exception as validation_exc:
                artifacts.events.status(
                    "RECOVERY RETRY", f"Successful manifest file is invalid {existing_path}: {validation_exc}"
                )
        fallback, path_diagnostic = paths.destination(
            engine.output_directory,
            Path(requested).with_name(
                key + Path(str(requested)).suffix[:16]
            ),
            key
        )
        fallback.parent.mkdir(parents=True, exist_ok=True)
        if fallback.is_file():
            try:
                engine._validate_saved_attachment(fallback, fallback.suffix)
                engine.manifest.update_download(
                    key, status="SUCCESS", saved_file=str(fallback),
                    diagnostic=f"SECONDARY RECOVERY REUSED; original={requested}; {diagnostic}"
                )
                artifacts.add(fallback, "ATTACHMENT", "REUSED", diagnostic, requested)
                if engine.is_excel_attachment(fallback):
                    v2_recover_excel_metadata(engine, key, fallback, row, artifacts)
                return fallback
            except Exception as validation_exc:
                artifacts.events.status(
                    "RECOVERY RETRY", f"Discarding invalid recovery file {fallback}: {validation_exc}"
                )
                fallback.unlink()
        attachment.SaveAsFile(str(fallback))
        engine._validate_saved_attachment(fallback, fallback.suffix)
        engine.manifest.update_download(key, status="SUCCESS", saved_file=str(fallback),
                                        diagnostic=f"SECONDARY RECOVERY; original={requested}; {diagnostic}; {path_diagnostic}")
        if engine.is_excel_attachment(fallback):
            v2_recover_excel_metadata(engine, key, fallback, row, artifacts)
        row.attachments_downloaded += 1
        engine.total_attachments += 1
        engine.emit("ATTACHMENT", row=row.row_number, filename=fallback.name,
                    saved=str(fallback), attachments=row.attachments_downloaded)
        artifacts.add(fallback, "ATTACHMENT", "RECOVERY SUCCESS", diagnostic, requested)
        artifacts.events.status("RECOVERY SUCCESS", f"{requested} -> {fallback}; {diagnostic}")
        return fallback
    except Exception as exc:
        artifacts.add(requested, "ATTACHMENT", "RECOVERY FAILED", f"{diagnostic}; {exc}", requested)
        artifacts.events.status("RECOVERY FAILED", f"{requested}: {diagnostic}; {exc}")
        return None


def v2_recover_excel_metadata(engine, key, original_path, row, artifacts):
    """Retry only the metadata copy while leaving the downloaded workbook untouched."""
    try:
        record = engine.manifest.connection.execute(
            "SELECT subject, sender, received, edited_file FROM downloads WHERE attachment_key=?",
            (key,)
        ).fetchone()
        if not record:
            raise LookupError(f"No manifest record exists for Excel attachment {key}.")
        subject, sender, received_text, edited_file = record
        if edited_file:
            try:
                engine.validate_excel_metadata_copy(Path(edited_file))
                artifacts.add(edited_file, "EXCEL METADATA", "REUSED")
                return Path(edited_file)
            except Exception as validation_exc:
                artifacts.events.status(
                    "RECOVERY RETRY", f"Existing Excel metadata copy is invalid {edited_file}: {validation_exc}"
                )
        edited = engine.create_excel_metadata_copy(
            Path(original_path), subject, sender, datetime.fromisoformat(received_text)
        )
        engine.manifest.update_edited_file(key, str(edited))
        artifacts.add(edited, "EXCEL METADATA", "RECOVERY SUCCESS", original=original_path)
        return edited
    except Exception as exc:
        engine.record_error("EXCEL METADATA COPY", exc, row=row, output_path=original_path)
        artifacts.add("", "EXCEL METADATA", "RECOVERY FAILED", exc, original_path)
        artifacts.events.status("RECOVERY FAILED", f"Excel metadata {original_path}: {exc}")
        return None


def v2_controlled_attachments(engine, mail, row, received, sender, display, subject, folder,
                              message, options, paths, artifacts):
    """Independent inventory and optional download when either output switch is off."""
    engine.total_emails += 1
    row.emails_found += 1
    engine.emit("EMAIL", row=row.row_number, subject=subject, attachments=len(message["names"]))
    try:
        sender_folder, domain_folder = engine.get_sender_folder(received, sender, display)
    except Exception as exc:
        original = str(engine.output_directory / "Domains" / get_domain(sender))
        domain_folder = paths.check(engine.output_directory / "Domains" / "_RECOVERY" /
                                    message["identity"][:20],
                                    engine.output_directory, 230)
        domain_folder.mkdir(parents=True, exist_ok=True)
        sender_folder = domain_folder
        artifacts.add(domain_folder, "OUTPUT DIRECTORY", "RECOVERY SUCCESS", exc, original)
        artifacts.events.status("RECOVERY SUCCESS", f"Directory {original} -> {domain_folder}: {exc}")
    report_path = engine.fit_output_path(domain_folder / "ATTACHMENT_REPORT.xlsx")
    entry = str(v2_value(mail, "EntryID"))
    inventory = []
    reserved_destinations = set()
    for index, name in enumerate(message["names"], 1):
        key = DownloadManifest.make_key(engine.selected_store_id, entry, sender, received, subject, index, name)
        extension = Path(name.replace("\\", "/")).suffix.lower()
        original = sender_folder / safe_filename(Path(name.replace("\\", "/")).name)
        diagnostic = ""
        try:
            planned = engine.build_attachment_path(name, sender_folder)
            planned = paths.check(planned, engine.output_directory, 230)
        except Exception as exc:
            planned, diagnostic = paths.destination(engine.output_directory, original, key)
            diagnostic = f"PATH PLANNING: {exc}; {diagnostic}; original={original}"
        previous = engine.manifest.connection.execute(
            "SELECT saved_file, download_status FROM downloads WHERE attachment_key=?", (key,)).fetchone()
        allow_existing = False
        existing_path = engine.manifest.exists(key) if previous and previous[0] else None
        if existing_path:
            existing_path = Path(existing_path)
            if existing_path.parent.resolve() == sender_folder.resolve():
                planned = existing_path
                allow_existing = True
            else:
                try:
                    planned = engine.migrate_existing_attachment(
                        existing_path, planned, extension
                    )
                    allow_existing = True
                    artifacts.events.status(
                        "LAYOUT MIGRATION",
                        f"Existing attachment copied: {existing_path} -> {planned}",
                    )
                except Exception as migration_exc:
                    engine.record_error(
                        "ATTACHMENT LAYOUT MIGRATION", migration_exc, row=row,
                        sender=sender, subject=subject, received=received,
                        attachment=name, folder=folder, output_path=planned,
                    )
                    engine.manifest.update_download(
                        key, status="FAILED", saved_file=str(planned), edited_file="",
                        diagnostic=f"{type(migration_exc).__name__}: {migration_exc}",
                    )
        planned = engine.reserve_attachment_path(
            planned, reserved_destinations, allow_existing=allow_existing
        )
        record = dict(attachment_key=key, received=received.isoformat(sep=" "), sender=sender,
                      display_name=display, subject=subject, attachment_name=name,
                      document_type=classify_document(name), file_type=extension or "NO EXTENSION",
                      saved_file=str(planned), edited_file="", report_path=str(report_path),
                      folder_name=folder, download_status="NOT ATTEMPTED", diagnostic=diagnostic,
                      attachment_index=index, attachment_kind="UNKNOWN", email_key=message["identity"],
                      identified=int(not name.startswith("UNREADABLE_ATTACHMENT_")))
        try:
            attachment = mail.Attachments.Item(index)
            record["attachment_kind"] = engine._attachment_kind(attachment)
        except Exception as exc:
            attachment = None
            record["diagnostic"] = f"Identification: {exc}"
        engine.manifest.add(record)
        inventory.append((key, attachment, planned, extension, diagnostic))
    pdf_paths = []
    for key, attachment, planned, extension, diagnostic in inventory:
        if not options["download_attachments"] or engine.stop_event.is_set() or attachment is None:
            # Preserve a prior verified success when downloads are disabled.
            if not engine.manifest.exists(key):
                engine.manifest.update_download(key, status="NOT ATTEMPTED", saved_file=str(planned),
                                                diagnostic=diagnostic or "Download disabled or stopped.")
            continue
        existing = engine.manifest.exists(key)
        if existing:
            if extension == ".pdf":
                try:
                    engine._validate_saved_attachment(Path(existing), extension)
                    pdf_paths.append(Path(existing))
                except Exception as exc:
                    artifacts.events.status("EXTENSION FAILURE", f"Existing PDF {existing}: {exc}")
            if engine.is_excel_attachment(Path(existing)):
                try:
                    edited_path = engine.build_metadata_copy_path(Path(existing))
                    try:
                        engine.validate_excel_metadata_copy(edited_path)
                    except Exception:
                        edited_path = engine.create_excel_metadata_copy(
                            Path(existing), subject, sender, received
                        )
                    engine.manifest.update_edited_file(key, str(edited_path))
                    artifacts.add(edited_path, "EXCEL METADATA", "REUSED")
                except Exception as exc:
                    engine.record_error(
                        "EXCEL METADATA COPY", exc, row=row,
                        subject=subject, received=received, attachment=name,
                        folder=folder, output_path=existing,
                    )
            artifacts.add(existing, "ATTACHMENT", "REUSED")
            continue
        try:
            planned.parent.mkdir(parents=True, exist_ok=True)
            attachment.SaveAsFile(str(planned))
            engine._validate_saved_attachment(planned, extension)
            edited = ""
            if engine.is_excel_attachment(planned):
                try:
                    edited = str(engine.create_excel_metadata_copy(planned, subject, sender, received))
                except Exception as exc:
                    engine.record_error("EXCEL METADATA COPY", exc, row=row, output_path=planned)
                    recovered_metadata = v2_recover_excel_metadata(
                        engine, key, planned, row, artifacts
                    )
                    edited = str(recovered_metadata) if recovered_metadata else ""
            engine.manifest.update_download(key, status="SUCCESS", saved_file=str(planned),
                                            edited_file=edited, diagnostic=diagnostic)
            row.attachments_downloaded += 1
            engine.total_attachments += 1
            engine.emit("ATTACHMENT", row=row.row_number, filename=planned.name,
                        saved=str(planned), attachments=row.attachments_downloaded)
            artifacts.add(planned, "ATTACHMENT", "SUCCESS", diagnostic)
            if edited:
                artifacts.add(edited, "EXCEL METADATA", "SUCCESS")
            if extension == ".pdf":
                pdf_paths.append(planned)
        except Exception as exc:
            original = f"{type(exc).__name__}: {exc}"
            engine.manifest.update_download(key, status="FAILED", saved_file=str(planned), diagnostic=original)
            engine.record_error("ATTACHMENT DOWNLOAD / SAVE", exc, row=row, output_path=planned)
            recovered = v2_recover_attachment(engine, attachment, key, planned, original, paths, artifacts, row)
            if recovered and extension == ".pdf":
                pdf_paths.append(recovered)
    if options["download_mds"] or message["pdf"] or message["excel"]:
        engine.create_email_exports(mail, row=row, received=received, sender=sender, display_name=display,
                                    subject=subject, folder_name=folder, sender_folder=sender_folder,
                                    attachment_names=message["names"], pdf_paths=pdf_paths,
                                    has_csv_or_excel=message["excel"], has_pdf_attachment=message["pdf"])


def v2_recover_original_failures(engine, mail, row, message, paths, artifacts):
    """Inspect persisted results from the original operation before attempting recovery."""
    entry = str(v2_value(mail, "EntryID"))
    pdfs = []
    recovered_pdf = False
    for index, name in enumerate(message["names"], 1):
        key = DownloadManifest.make_key(engine.selected_store_id, entry, message["sender"],
                                        message["received"], message["subject"], index, name)
        found = engine.manifest.connection.execute(
            "SELECT saved_file, download_status, diagnostic, edited_file FROM downloads WHERE attachment_key=?",
            (key,)).fetchone()
        if not found:
            continue  # No safe evidence that the original operation reached this attachment.
        requested, status, diagnostic, edited = found
        if status == "SUCCESS":
            original_path = Path(requested) if requested else Path()
            if requested and original_path.is_file():
                try:
                    engine._validate_saved_attachment(original_path, original_path.suffix)
                except Exception as exc:
                    artifacts.events.status("RECOVERY RETRY", f"Invalid successful attachment {requested}: {exc}")
                    status = "FAILED"
            else:
                status = "FAILED"
            if status == "SUCCESS":
                artifacts.add(requested, "ATTACHMENT", "SUCCESS", diagnostic)
            if status == "SUCCESS" and engine.is_excel_attachment(original_path):
                valid_metadata = False
                if edited:
                    try:
                        engine.validate_excel_metadata_copy(Path(edited))
                        artifacts.add(edited, "EXCEL METADATA", "SUCCESS")
                        valid_metadata = True
                    except Exception as validation_exc:
                        artifacts.events.status(
                            "RECOVERY RETRY",
                            f"Existing Excel metadata copy is invalid {edited}: {validation_exc}"
                        )
                if not valid_metadata:
                    v2_recover_excel_metadata(engine, key, original_path, row, artifacts)
            if status == "SUCCESS" and Path(name).suffix.lower() == ".pdf":
                pdfs.append(original_path)
        if status == "FAILED" and not engine.stop_event.is_set():
            artifacts.add(requested, "ATTACHMENT", "ORIGINAL FAILURE", diagnostic)
            try:
                attachment = mail.Attachments.Item(index)
                recovered = v2_recover_attachment(engine, attachment, key, requested, diagnostic, paths, artifacts, row)
                if recovered and Path(name).suffix.lower() == ".pdf":
                    pdfs.append(recovered)
                    recovered_pdf = True
            except Exception as exc:
                artifacts.add(requested, "ATTACHMENT", "RECOVERY FAILED", f"{diagnostic}; {exc}", requested)
        else:
            artifacts.add(requested, "ATTACHMENT", status, diagnostic)
    relevant_errors = [
        error for error in engine.errors
        if error.get("sender") == message["sender"]
        and error.get("subject") == message["subject"]
        and error.get("received") == message["received"].strftime("%Y-%m-%d %H:%M:%S")
        and error.get("stage") in {"EMAIL PDF ZIP CREATION", "EMAIL PDF MERGE"}
    ]
    failed_pdf_operations = set()
    for error in relevant_errors:
        if error["stage"] == "EMAIL PDF ZIP CREATION":
            failed_pdf_operations.add("PDF RECOVERY ZIP")
        elif error["stage"] == "EMAIL PDF MERGE":
            failed_pdf_operations.add("PDF RECOVERY MERGE")
    if recovered_pdf:
        v2_bundle_recovered_pdfs(engine, message, pdfs, paths, artifacts)
    elif failed_pdf_operations and pdfs:
        v2_bundle_recovered_pdfs(
            engine, message, pdfs, paths, artifacts, operations=failed_pdf_operations
        )


def v2_bundle_recovered_pdfs(engine, message, pdfs, paths, artifacts, operations=None):
    # Keep ZIP and merge recovery independent from one another.
    for kind, suffix in (("PDF RECOVERY ZIP", ".zip"), ("PDF RECOVERY MERGE", ".pdf")):
        if operations is not None and kind not in operations:
            continue
        destination = None
        temporary = None
        try:
            if suffix == ".zip":
                sender_folder, _ = engine.get_sender_folder(
                    message["received"], message["sender"], message["display_name"]
                )
                zip_destination_folder = sender_folder
                zip_filename = message["identity"] + "_PDF_ATTACHMENTS.zip"
            else:
                zip_destination_folder = engine.output_directory / "PDFs merge"
                zip_filename = message["identity"] + "_PDF_MASTER.pdf"
            destination, destination_diagnostic = paths.destination(
                engine.output_directory,
                zip_destination_folder / zip_filename,
                message["identity"]
            )
            temporary, _ = paths.destination(
                engine.output_directory,
                destination.parent / (".tmp_" + hashlib.sha256(
                    (message["identity"] + kind).encode("utf-8")
                ).hexdigest()[:16] + suffix + ".tmp"),
                message["identity"] + suffix
            )
            destination.parent.mkdir(parents=True, exist_ok=True)
            valid_pdfs = []
            expected_pages = 0
            for pdf in pdfs:
                engine._validate_saved_attachment(pdf, ".pdf")
                valid_pdfs.append(pdf)
                expected_pages += len(PdfReader(str(pdf), strict=False).pages)
            if not valid_pdfs:
                raise ValueError("No verified PDF inputs are available for recovery.")
            if destination.is_file():
                try:
                    if suffix == ".zip":
                        with zipfile.ZipFile(destination, "r") as archive:
                            if archive.testzip() is None and len(archive.namelist()) == len(valid_pdfs):
                                artifacts.add(destination, kind, "REUSED", destination_diagnostic,
                                              message["identity"])
                                continue
                    else:
                        engine._validate_saved_attachment(destination, ".pdf")
                        if len(PdfReader(str(destination), strict=False).pages) == expected_pages:
                            artifacts.add(destination, kind, "REUSED", destination_diagnostic,
                                          message["identity"])
                            continue
                except Exception as validation_exc:
                    artifacts.events.status(
                        "RECOVERY RETRY",
                        f"Existing {kind} is invalid and will be rebuilt: {validation_exc}"
                    )
            if suffix == ".zip":
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
                    for pdf in valid_pdfs:
                        archive.write(pdf, arcname=pdf.name)
                with zipfile.ZipFile(temporary, "r") as archive:
                    if archive.testzip() is not None or len(archive.namelist()) != len(valid_pdfs):
                        raise zipfile.BadZipFile("Recovered ZIP failed integrity validation.")
            else:
                writer = PdfWriter()
                try:
                    for pdf in valid_pdfs:
                        writer.append(str(pdf))
                    with temporary.open("wb") as stream:
                        writer.write(stream)
                finally:
                    writer.close()
                engine._validate_saved_attachment(temporary, ".pdf")
                if len(PdfReader(str(temporary), strict=False).pages) != expected_pages:
                    raise ValueError("Recovered PDF merge failed page count validation.")
            temporary.replace(destination)
            artifacts.add(destination, kind, "RECOVERY SUCCESS", destination_diagnostic,
                          message["identity"])
        except Exception as exc:
            artifacts.add("", kind, "RECOVERY FAILED", exc, message["identity"])
            artifacts.events.status("RECOVERY FAILED", f"{kind}: {exc}")
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as cleanup_exc:
                    artifacts.events.status(
                        "RECOVERY FAILURE",
                        f"Temporary PDF artifact cleanup {temporary}: {cleanup_exc}"
                    )


def v2_recover_interrupted(engine, mail, row, message, paths, artifacts, counted, diagnostic):
    """Recover only attachments absent from the original manifest after an interruption."""
    if not counted:
        engine.total_emails += 1
        row.emails_found += 1
    entry = str(v2_value(mail, "EntryID"))
    sender_folder, domain_folder = engine.get_sender_folder(
        message["received"], message["sender"], message["display_name"]
    )
    report = paths.check(domain_folder / "ATTACHMENT_REPORT.xlsx", engine.output_directory)
    recovered_pdf = False
    for index, name in enumerate(message["names"], 1):
        key = DownloadManifest.make_key(engine.selected_store_id, entry, message["sender"],
                                        message["received"], message["subject"], index, name)
        exists = engine.manifest.connection.execute(
            "SELECT 1 FROM downloads WHERE attachment_key=?", (key,)).fetchone()
        if exists:
            continue
        extension = Path(name.replace("\\", "/")).suffix.lower()
        planned = engine.build_attachment_path(name, sender_folder)
        requested, path_diagnostic = paths.destination(
            engine.output_directory, planned, key
        )
        engine.manifest.add(dict(attachment_key=key, received=message["received"].isoformat(sep=" "),
            sender=message["sender"], display_name=message["display_name"], subject=message["subject"],
            attachment_name=name, document_type=classify_document(name), file_type=extension or "NO EXTENSION",
            saved_file=str(requested), report_path=str(report), folder_name=message["folder"],
            download_status="NOT ATTEMPTED",
            diagnostic=f"Original interrupted: {diagnostic}; {path_diagnostic}",
            attachment_index=index, attachment_kind="UNKNOWN", email_key=message["identity"],
            identified=int(not name.startswith("UNREADABLE_ATTACHMENT_"))))
        try:
            attachment = mail.Attachments.Item(index)
            recovered = v2_recover_attachment(engine, attachment, key, requested, diagnostic, paths, artifacts, row)
            if recovered and extension == ".pdf":
                recovered_pdf = True
            if not recovered:
                engine.manifest.update_download(key, status="FAILED", saved_file=str(requested),
                                                diagnostic=f"Original interrupted: {diagnostic}; recovery failed")
        except Exception as exc:
            engine.manifest.update_download(key, status="FAILED", saved_file=str(requested), diagnostic=str(exc))
            artifacts.add(requested, "ATTACHMENT", "RECOVERY FAILED", f"{diagnostic}; {exc}")
    if recovered_pdf:
        pdfs = []
        for index, name in enumerate(message["names"], 1):
            if Path(name).suffix.lower() == ".pdf":
                key = DownloadManifest.make_key(engine.selected_store_id, entry, message["sender"],
                                                message["received"], message["subject"], index, name)
                saved = engine.manifest.exists(key)
                if saved:
                    pdfs.append(Path(saved))
        v2_bundle_recovered_pdfs(engine, message, pdfs, paths, artifacts)


def v2_recover_markdown(engine, message, paths, artifacts, diagnostic):
    if message["pdf"] or message["excel"] or not message["complete"]:
        return
    if any(item.get("export_type") == "MARKDOWN EMAIL" and item.get("sender") == message["sender"]
           and item.get("subject") == message["subject"]
           and item.get("received") == message["received"].strftime("%Y-%m-%d %H:%M:%S")
           for item in engine.email_exports):
        return
    try:
        destination, path_diagnostic = paths.destination(
            engine.output_directory,
            engine.output_directory / "Correos MDs" / (message["identity"] + ".md"),
            message["identity"]
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_file() and destination.read_text(encoding="utf-8-sig") == message["content"]:
            engine._record_email_export(sender=message["sender"], display_name=message["display_name"],
                                       subject=message["subject"], received=message["received"],
                                       export_type="MARKDOWN EMAIL", source_pdf_count=0,
                                       exported_file=destination, folder_name=message["folder"])
            artifacts.add(destination, "MARKDOWN EMAIL", "REUSED", path_diagnostic)
            return
        temporary, _ = paths.destination(
            engine.output_directory,
            destination.with_name(".tmp_" + message["identity"][:20] + ".md"),
            message["identity"] + "md"
        )
        try:
            temporary.write_text(message["content"], encoding="utf-8-sig")
            temporary.replace(destination)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as cleanup_exc:
                artifacts.events.status("RECOVERY FAILURE", f"Markdown temporary cleanup {temporary}: {cleanup_exc}")
        engine._record_email_export(sender=message["sender"], display_name=message["display_name"],
                                   subject=message["subject"], received=message["received"],
                                   export_type="MARKDOWN EMAIL", source_pdf_count=0,
                                   exported_file=destination, folder_name=message["folder"])
        artifacts.add(destination, "MARKDOWN EMAIL", "RECOVERY SUCCESS",
                      f"{diagnostic}; {path_diagnostic}")
        artifacts.events.status("RECOVERY SUCCESS", f"Markdown {destination}: {diagnostic}")
    except Exception as exc:
        artifacts.add("", "MARKDOWN EMAIL", "RECOVERY FAILED", f"{diagnostic}; {exc}", message["identity"])
        artifacts.events.status("RECOVERY FAILED", f"Markdown {message['identity']}: {exc}")


def v2_process(engine, records, options, paths, artifacts, sent):
    messages = []
    seen = set()
    messages_by_identity = {}
    total = len(records)
    engine.emit("SEARCH_START", total=total)
    for position, record in enumerate(records, 1):
        if engine.stop_event.is_set():
            break
        mail, received = record.mail, record.received
        try:
            sender = get_sender_smtp(mail)
            rows = [r for r in engine.sender_index.get(sender.lower(), [])
                    if engine.matches_date(received, r)] if sender else []
            if rows:
                subject = str(v2_value(mail, "Subject"))
                display = get_sender_display_name(mail)
                identity = v2_identity(engine.selected_store_id, mail, sender, received, subject)
                if identity not in seen:
                    seen.add(identity)
                    message = v2_message(engine, mail, received, sender, display, subject,
                                         record.folder_name, identity, sent, artifacts.events,
                                         record.outlook_folder_path)
                    messages.append(message)
                    messages_by_identity[identity] = message
                    row = rows[0]
                    engine.emit("MATCH", row=row.row_number, sender=sender, subject=subject,
                                received=received.strftime("%Y-%m-%d %H:%M:%S"))
                    original_mode = options["download_attachments"] and options["download_mds"]
                    counted_before = row.emails_found
                    try:
                        if original_mode:
                            previous_errors = len(engine.errors)
                            engine.download_attachments(mail=mail, row=row, received=received, sender=sender,
                                                      display_name=display, subject=subject,
                                                      folder_name=record.folder_name)
                            if len(engine.errors) > previous_errors:
                                artifacts.events.status("ORIGINAL PARTIAL", f"{identity}: "
                                                        f"{len(engine.errors) - previous_errors} errors")
                            else:
                                artifacts.events.status("ORIGINAL SUCCESS", identity)
                            v2_recover_original_failures(engine, mail, row, message, paths, artifacts)
                            failures = engine.errors[previous_errors:]
                            if any(e["stage"] == "EMAIL MARKDOWN EXPORT" for e in failures):
                                v2_recover_markdown(engine, message, paths, artifacts, "Original Markdown export failed")
                        else:
                            v2_controlled_attachments(engine, mail, row, received, sender, display, subject,
                                                      record.folder_name, message, options, paths, artifacts)
                            if not engine.stop_event.is_set():
                                v2_recover_original_failures(engine, mail, row, message, paths, artifacts)
                    except Exception as exc:
                        engine.record_error("V2 MESSAGE PROCESSING / ORIGINAL OR CONTROLLED", exc,
                                            row=row, sender=sender, subject=subject, received=received,
                                            folder=record.folder_name)
                        artifacts.events.status("ORIGINAL FAILURE" if original_mode else "EXTENSION FAILURE",
                                                f"{identity}: {exc}")
                        if original_mode and not engine.stop_event.is_set():
                            try:
                                diagnostic = f"{type(exc).__name__}: {exc}"
                                v2_recover_original_failures(engine, mail, row, message, paths, artifacts)
                                v2_recover_interrupted(engine, mail, row, message, paths, artifacts,
                                                       row.emails_found > counted_before, diagnostic)
                                v2_recover_markdown(engine, message, paths, artifacts, diagnostic)
                            except Exception as recovery_exc:
                                artifacts.events.status("RECOVERY FAILED", f"{identity}: {recovery_exc}")
                    # Multiple queue rows may match one message. Count each row without
                    # repeating file writes or incrementing the global message total.
                    for duplicate in rows[1:]:
                        duplicate.emails_found += 1
                        engine.emit("MATCH", row=duplicate.row_number, sender=sender, subject=subject,
                                    received=received.strftime("%Y-%m-%d %H:%M:%S"))
                else:
                    existing_message = messages_by_identity.get(identity)
                    duplicate_path = record.outlook_folder_path
                    if (
                        existing_message is not None
                        and duplicate_path
                        and duplicate_path not in existing_message["outlook_folders"]
                    ):
                        existing_message["outlook_folders"].append(duplicate_path)
                    artifacts.events.status("DUPLICATE SKIPPED", identity)
        except Exception as exc:
            engine.record_error("V2 MESSAGE IDENTIFICATION", exc, received=received, folder=record.folder_name)
            artifacts.events.status("EXTENSION FAILURE", f"Message {position}: {exc}")
        if position % 25 == 0 or position == total:
            engine.emit("SEARCH_PROGRESS", position=position, total=total, emails=engine.total_emails,
                        attachments=engine.total_attachments)
    engine.emit("SEARCH_COMPLETE", emails=engine.total_emails, attachments=engine.total_attachments)
    return messages


def v2_fingerprint(path):
    try:
        stat = Path(path).stat()
        return (stat.st_mtime_ns, stat.st_size) if Path(path).is_file() else None
    except OSError:
        return None


def v2_recover_reports(
    engine,
    groups,
    prior,
    artifacts,
    paths,
    only_paths=None,
    include_master=True,
    emails_found=None,
):
    """Write only unfinished reports to separate recovery destinations."""
    root = engine.output_directory
    monthly = defaultdict(list)
    reports = []
    for report, records in groups.items():
        path = Path(report)
        reports.append((path, DomainReportManager.HEADERS, records, DomainReportManager.DOMAIN_WIDTHS))
        for record in records:
            month_folder = DomainReportManager.monthly_report_folder(root, record[0])
            monthly[month_folder].append([path.parent.name, *record])
    for month, records in monthly.items():
        path = month / f"{month.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
        reports.append((path, DomainReportManager.MONTHLY_HEADERS, records, DomainReportManager.MONTHLY_WIDTHS))
    for original, headers, rows, widths in reports:
        if only_paths is not None and str(original) not in only_paths:
            continue
        if v2_fingerprint(original) is not None and v2_fingerprint(original) != prior.get(str(original)):
            artifacts.add(original, "EXCEL REPORT", "ORIGINAL SUCCESS")
            continue
        try:
            identity = hashlib.sha256(str(original).encode("utf-8")).hexdigest()[:24]
            target, path_diagnostic = paths.destination(
                root, original.parent / "_RECOVERY" / (identity + ".xlsx"), identity
            )
            DomainReportManager._write_workbook(target, headers, rows, widths)
            artifacts.add(target, "EXCEL REPORT", "RECOVERY SUCCESS",
                          f"Original report incomplete; {path_diagnostic}", original)
            artifacts.events.status("RECOVERY SUCCESS", f"Report {original} -> {target}")
        except Exception as exc:
            artifacts.add(original, "EXCEL REPORT", "RECOVERY FAILED", exc, original)
            artifacts.events.status("RECOVERY FAILED", f"Report {original}: {exc}")
    if not include_master:
        return
    try:
        target = paths.check(root / "MASTER_ATTACHMENT_REPORT_RECOVERY.xlsx", root)
        rows = [[Path(report).parent.name, *record] for report, records in groups.items() for record in records]
        rows.sort(key=lambda item: str(item[1]), reverse=True)
        DomainReportManager._write_workbook(target, ["DOMAIN", *DomainReportManager.HEADERS], rows,
                                            [22, *DomainReportManager.DOMAIN_WIDTHS])
        book = load_workbook(target)
        try:
            queue_sheet = book.create_sheet("EMAIL SEARCH QUEUE")
            queue_sheet.append([
                "EMAIL / SENDER",
                "FROM DATE",
                "TO DATE",
                "STATUS",
                "EMAILS FOUND",
                "ATTACHMENTS",
                "SEARCH DATE",
                "DATE RANGE START",
                "DATE RANGE END",
            ])
            for row in engine.rows:
                status = "COMPLETED WITH ERRORS" if row.errors else ("COMPLETED" if row.emails_found else "NO EMAILS FOUND")
                queue_sheet.append([row.sender, row.from_date, row.to_date, status, row.emails_found,
                                    row.attachments_downloaded, row.search_date,
                                    row.date_range_start, row.date_range_end])
            error_sheet = book.create_sheet("ERRORS")
            error_sheet.append(DomainReportManager.ERROR_HEADERS)
            for error in engine.errors:
                error_sheet.append([error.get(k, "") for k in ("timestamp", "sender", "row_number", "stage",
                    "error_type", "message", "root_cause", "subject", "received", "attachment", "folder", "details")])
            exports = book.create_sheet("EMAIL EXPORTS")
            exports.append(DomainReportManager.EMAIL_EXPORT_HEADERS)
            for item in engine.email_exports:
                exports.append([item.get(k, "") for k in ("sender", "display_name", "subject", "received",
                               "export_type", "source_pdf_count", "exported_file", "folder")])
            DomainReportManager._add_emails_found_sheet(book, emails_found)
            book.save(target)
        finally:
            book.close()
        artifacts.add(target, "MASTER EXCEL", "RECOVERY SUCCESS", "Original report pipeline failed")
        artifacts.events.status("RECOVERY SUCCESS", f"Master Excel: {target}")
    except Exception as exc:
        artifacts.add("", "MASTER EXCEL", "RECOVERY FAILED", exc)
        artifacts.events.status("RECOVERY FAILED", f"Master Excel: {exc}")


def v2_report(engine, artifacts, paths, emails_found):
    """Write existing reports, the matched-email inventory, and artifact worksheet."""
    root = engine.output_directory
    before = {p: p.stat().st_mtime_ns for p in root.glob("MASTER_ATTACHMENT_REPORT_*.xlsx")}
    groups = {}
    prior = {}
    report_failures = []
    failed = False
    ready = False

    def record_report_error(stage, destination, exc):
        report_failures.append(str(destination))
        engine.record_error(stage, exc, output_path=destination, increment_row=False)

    try:
        groups = engine.manifest.get_all_report_groups()
        for report in groups:
            paths.check(report, root)
            path = Path(report)
            prior[str(path)] = v2_fingerprint(path)
            for record in groups[report]:
                month_folder = DomainReportManager.monthly_report_folder(
                    root, record[0]
                )
                monthly = month_folder / (
                    f"{month_folder.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
                )
                prior[str(monthly)] = v2_fingerprint(monthly)
        ready = True
        DomainReportManager.save_all(
            engine.manifest, engine.events, engine.rows, engine.errors,
            engine.email_exports,
            report_error_callback=record_report_error,
            emails_found=emails_found,
        )
    except Exception as exc:
        engine.record_error("ORIGINAL REPORT GENERATION", exc)
        artifacts.events.status("ORIGINAL FAILURE", f"Report generation: {exc}")
        failed = True
    else:
        artifacts.events.status("ORIGINAL SUCCESS", "Excel reports")
    if failed and ready:
        v2_recover_reports(
            engine, groups, prior, artifacts, paths, emails_found=emails_found
        )
    elif report_failures and ready:
        v2_recover_reports(
            engine, groups, prior, artifacts, paths,
            only_paths=set(report_failures), include_master=False
        )
    months = set()
    for report in groups if not failed else ():
        path = Path(report)
        for record in groups[report]:
            months.add(DomainReportManager.monthly_report_folder(root, record[0]))
        artifacts.add(path, "DOMAIN REPORT", "SUCCESS" if path.is_file() else "MISSING")
    for month in months:
        path = month / f"{month.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
        artifacts.add(path, "MONTHLY REPORT", "SUCCESS" if path.is_file() else "MISSING")
    for item in engine.email_exports:
        path = Path(item["exported_file"])
        artifacts.add(path, item["export_type"], "SUCCESS" if path.is_file() else "MISSING")
    artifacts.add(engine.manifest.path, "SQLITE MANIFEST", "SUCCESS")
    masters = [p for p in root.glob("MASTER_ATTACHMENT_REPORT_*.xlsx")
               if p not in before or p.stat().st_mtime_ns != before[p]]
    for master in masters:
        if failed and not master.name.startswith("MASTER_ATTACHMENT_REPORT_RECOVERY_"):
            continue
        if not failed:
            artifacts.add(master, "MASTER EXCEL", "SUCCESS")
        try:
            artifacts.workbook(master, root)
        except Exception as exc:
            artifacts.events.status("EXTENSION FAILURE", f"MASTER FILES in {master}: {exc}")


def v2_normalize_header(value):
    return re.sub(r"[^0-9a-z]+", "", str(value or "").casefold())


def v2_master_date_range(engine):
    start = engine.global_from_date
    end = engine.global_to_date
    if start and end:
        return f"{start.strftime('%Y%m%d')}-{end.strftime('%Y%m%d')}"
    if start:
        return f"{start.strftime('%Y%m%d')}-OPEN"
    if end:
        return f"OPEN-{end.strftime('%Y%m%d')}"
    return "ALL-DATES"


def v2_master_excel(engine, maestro: Path, timestamp: str):
    result = {
        "kind": "EXCEL",
        "input_discovered": 0,
        "processed": 0,
        "excluded": 0,
        "failed": 0,
        "output_path": "",
        "output_size": 0,
        "validation": "FAILED",
        "diagnostic": "",
    }
    date_range = v2_master_date_range(engine)
    destination = maestro / f"maestro-{date_range}-{timestamp}.xlsx"
    temporary = destination.with_name(destination.stem + ".tmp.xlsx")
    seen_keys = set()
    source_records = []

    try:
        cursor = engine.manifest.connection.execute(
            """
            SELECT attachment_key, received, sender, display_name, subject,
                   attachment_name, file_type, saved_file, edited_file,
                   download_status
            FROM downloads
            WHERE identified=1
            ORDER BY received ASC, attachment_index ASC
            """
        )
        for record in cursor.fetchall():
            key, received, sender, display_name, subject, name, file_type, saved, edited, status = record
            if key in seen_keys:
                continue
            seen_keys.add(key)
            if status != "SUCCESS":
                continue
            preferred = Path(edited) if edited else None
            original = Path(saved) if saved else None
            candidate = preferred if preferred and preferred.is_file() else original
            if not candidate or not candidate.is_file():
                result["excluded"] += 1
                continue
            suffix = candidate.suffix.lower()
            if suffix not in V2_EXCEL:
                continue
            result["input_discovered"] += 1
            source_records.append({
                "key": key,
                "received": received,
                "sender": sender,
                "display_name": display_name,
                "subject": subject,
                "attachment_name": name,
                "path": candidate,
            })

        parsed_sources = []
        canonical_headers = []
        metadata_headers = []
        normalized_headers = {}
        metadata_header_keys = {
            v2_normalize_header(header)
            for header in (
                "SUBJECT", "SENDER", "RECEIVED DATE", "TIME",
                "SENDER DOMAIN", "DOMAIN ROSETTA",
            )
        }

        for source in source_records:
            path = source["path"]
            sheets = []
            try:
                suffix = path.suffix.lower()
                if suffix == ".csv":
                    with path.open("r", encoding="utf-8-sig", newline="") as stream:
                        rows = list(csv.reader(stream))
                    if rows:
                        sheets.append(("CSV", rows))
                elif suffix in {".xlsx", ".xlsm", ".xltx", ".xltm"}:
                    book = load_workbook(path, read_only=False, data_only=False)
                    try:
                        for sheet in book.worksheets:
                            rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
                            sheets.append((sheet.title, rows))
                    finally:
                        book.close()
                else:
                    raise ValueError(f"Workbook format is not supported by the offline Excel reader: {suffix}")

                for sheet_name, rows in sheets:
                    metadata_order = (
                        "SUBJECT", "SENDER", "RECEIVED DATE", "TIME",
                        "SENDER DOMAIN", "DOMAIN ROSETTA",
                    )
                    normalized_metadata_order = tuple(
                        v2_normalize_header(header) for header in metadata_order
                    )
                    metadata_columns = {}
                    for row in rows:
                        for start in range(max(0, len(row) - len(metadata_order) + 1)):
                            candidate = tuple(
                                v2_normalize_header(value or "")
                                for value in row[start:start + len(metadata_order)]
                            )
                            if candidate == normalized_metadata_order:
                                metadata_columns.update({
                                    start + offset: header
                                    for offset, header in enumerate(metadata_order)
                                })

                    header_row = None
                    best_header_score = 0
                    for index, row in enumerate(rows[:50]):
                        source_header_cells = [
                            value for column, value in enumerate(row)
                            if column not in metadata_columns and value not in (None, "")
                        ]
                        score = len(source_header_cells)
                        if score > best_header_score:
                            header_row = index
                            best_header_score = score
                    if header_row is None:
                        continue
                    headers = list(rows[header_row])
                    if metadata_columns:
                        headers.extend([None] * (max(metadata_columns) + 1 - len(headers)))
                        for column, header in metadata_columns.items():
                            headers[column] = header
                    data_rows = rows[header_row + 1:]
                    if not any(str(value).strip() for value in headers if value is not None):
                        continue
                    source_copy = dict(source)
                    source_copy["sheet"] = sheet_name
                    source_copy["header_row"] = header_row + 1
                    source_copy["headers"] = headers
                    source_copy["data_rows"] = data_rows
                    parsed_sources.append(source_copy)
                    for header in headers:
                        if header is None or str(header).strip() == "":
                            continue
                        header_text = str(header).strip()
                        normalized = v2_normalize_header(header_text) or header_text.casefold()
                        if normalized not in normalized_headers:
                            normalized_headers[normalized] = header_text
                            if normalized in metadata_header_keys:
                                metadata_headers.append(header_text)
                            else:
                                canonical_headers.append(header_text)
            except Exception as exc:
                result["failed"] += 1
                engine.record_error(
                    "EXCEL MASTER SOURCE", exc, sender=source["sender"],
                    subject=source["subject"], attachment=source["attachment_name"],
                    output_path=path, increment_row=False,
                )

        canonical_headers.extend(metadata_headers)
        workbook = Workbook()
        consolidated = workbook.active
        consolidated.title = "CONSOLIDATED"
        traceability_headers = [
            "SOURCE FILE", "SOURCE SHEET", "SOURCE ROW", "SOURCE ATTACHMENT", "SOURCE EMAIL",
        ]
        consolidated_headers = [
            "Read", *canonical_headers, *traceability_headers,
        ]
        consolidated.append(consolidated_headers)

        for source in parsed_sources:
            header_map = {}
            for column_index, header in enumerate(source["headers"], 1):
                if header is None or str(header).strip() == "":
                    continue
                header_text = str(header).strip()
                normalized = v2_normalize_header(header_text) or header_text.casefold()
                header_map[column_index - 1] = normalized_headers[normalized]

            for offset, data_row in enumerate(source["data_rows"], start=source["header_row"] + 1):
                if not any(value not in (None, "") for value in data_row):
                    continue
                values = {header: "" for header in canonical_headers}
                for column_index, value in enumerate(data_row):
                    matched_header = header_map.get(column_index)
                    if matched_header:
                        values[matched_header] = value
                consolidated.append([
                    result["processed"] + 1,
                    *[values.get(header, "") for header in canonical_headers],
                    str(source["path"]), source["sheet"], offset, source["attachment_name"],
                    source["sender"],
                ])
                result["processed"] += 1

        consolidated.freeze_panes = "A2"
        consolidated.auto_filter.ref = consolidated.dimensions
        if "RECEIVED DATE" in consolidated_headers and "TIME" in consolidated_headers:
            date_column = consolidated_headers.index("RECEIVED DATE") + 1
            time_column = consolidated_headers.index("TIME") + 1
            for row_index in range(2, consolidated.max_row + 1):
                consolidated.cell(row_index, date_column).number_format = "mm/dd/yyyy"
                consolidated.cell(row_index, time_column).number_format = "h:mm:ss AM/PM"
        traceability_start = len(canonical_headers) + 2
        for cell in consolidated[1][:len(canonical_headers) + 1]:
            cell.font = Font(bold=True, color="000000")
            cell.fill = PatternFill("solid", fgColor="FFFF00")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for cell in consolidated[1][len(canonical_headers):]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="193F5C")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for column_index in range(1, len(consolidated_headers) + 1):
            if column_index >= traceability_start:
                trace_index = column_index - traceability_start
                width = [32, 24, 14, 32, 38][trace_index]
            elif column_index == 1:
                width = 10
            else:
                width = 20
            consolidated.column_dimensions[get_column_letter(column_index)].width = width

        workbook.save(temporary)
        workbook.close()
        temporary.replace(destination)
        if not destination.is_file() or destination.stat().st_size <= 0:
            raise IOError("Excel master was not created or is empty")
        load_workbook(destination).close()
        result["output_path"] = str(destination)
        result["output_size"] = destination.stat().st_size
        result["validation"] = "VALID"
    except Exception as exc:
        result["failed"] += 1
        result["diagnostic"] = f"{type(exc).__name__}: {exc}"
        engine.record_error("EXCEL MASTER CONSOLIDATION", exc, output_path=destination, increment_row=False)
        temporary.unlink(missing_ok=True)
    return result


def v2_master_pdf(engine, maestro: Path, timestamp: str):
    result = {
        "kind": "PDF",
        "input_discovered": 0,
        "processed": 0,
        "excluded": 0,
        "failed": 0,
        "output_path": "",
        "output_size": 0,
        "validation": "FAILED",
        "diagnostic": "",
    }
    destination = maestro / f"maestro-{v2_master_date_range(engine)}-{timestamp}.pdf"
    temporary = destination.with_name(destination.stem + ".tmp.pdf")
    writer = None
    seen_keys = set()
    expected_pages = 0
    try:
        cursor = engine.manifest.connection.execute(
            """
            SELECT attachment_key, received, attachment_index, saved_file,
                   download_status, attachment_name
            FROM downloads
            WHERE identified=1
            ORDER BY received ASC, attachment_index ASC
            """
        )
        records = cursor.fetchall()
        valid_sources = []
        for key, received, index, saved, status, name in records:
            if key in seen_keys:
                continue
            seen_keys.add(key)
            if status != "SUCCESS":
                continue
            path = Path(saved) if saved else None
            if not path or not path.is_file() or path.suffix.lower() != ".pdf":
                continue
            result["input_discovered"] += 1
            try:
                PdfReader(str(path), strict=False).pages
                valid_sources.append((received or "", int(index or 0), path, name))
            except Exception as exc:
                result["failed"] += 1
                engine.record_error("PDF MASTER SOURCE", exc, attachment=name,
                                    output_path=path, increment_row=False)

        valid_sources.sort(key=lambda item: (str(item[0]), int(item[1]), str(item[2]).casefold()))
        writer = PdfWriter()
        for _, _, path, name in valid_sources:
            try:
                reader = PdfReader(str(path), strict=False)
                page_count = len(reader.pages)
                if page_count <= 0:
                    raise ValueError("PDF contains no pages")
                for page in reader.pages:
                    writer.add_page(page)
                expected_pages += page_count
                result["processed"] += 1
            except Exception as exc:
                result["failed"] += 1
                engine.record_error("PDF MASTER SOURCE", exc, attachment=name,
                                    output_path=path, increment_row=False)

        if result["processed"] == 0:
            raise ValueError("No valid PDF attachments are available")
        with temporary.open("wb") as stream:
            writer.write(stream)
        writer.close()
        writer = None
        actual_pages = len(PdfReader(str(temporary), strict=False).pages)
        if actual_pages != expected_pages:
            raise ValueError(f"PDF master page count mismatch: expected {expected_pages}, got {actual_pages}")
        temporary.replace(destination)
        if not destination.is_file() or destination.stat().st_size <= 0:
            raise IOError("PDF master was not created or is empty")
        result["output_path"] = str(destination)
        result["output_size"] = destination.stat().st_size
        result["validation"] = "VALID"
    except Exception as exc:
        result["failed"] += 1
        result["diagnostic"] = f"{type(exc).__name__}: {exc}"
        engine.record_error("PDF MASTER CONSOLIDATION", exc, output_path=destination, increment_row=False)
        temporary.unlink(missing_ok=True)
    finally:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
    return result


def v2_master_markdown(engine, maestro: Path, timestamp: str):
    result = {
        "kind": "MARKDOWN",
        "input_discovered": 0,
        "processed": 0,
        "excluded": 0,
        "failed": 0,
        "output_path": "",
        "output_size": 0,
        "validation": "FAILED",
        "diagnostic": "",
    }
    destination = maestro / f"maestro-{v2_master_date_range(engine)}-{timestamp}.md"
    temporary = destination.with_name(destination.stem + ".tmp.md")
    source_paths = {}
    for export in getattr(engine, "email_exports", []):
        if export.get("export_type") != "MARKDOWN EMAIL":
            continue
        path = Path(str(export.get("exported_file", "")))
        if path.is_file():
            source_paths[str(path)] = (str(export.get("received", "")), path)
    if not source_paths:
        for path in (engine.output_directory / "Correos MDs").glob("*.md"):
            if not path.name.startswith("EMAIL-MASTER"):
                source_paths[str(path)] = (path.stat().st_mtime_ns, path)

    ordered = sorted(source_paths.values(), key=lambda item: (str(item[0]), str(item[1]).casefold()))
    result["input_discovered"] = len(ordered)
    chunks = []
    for _, path in ordered:
        try:
            content = path.read_bytes().decode("utf-8-sig").rstrip()
            if not content:
                raise ValueError("Individual Markdown export is empty")
            if chunks:
                chunks.append("\\=======================================================\\")
                chunks.append("\\#######################################################\\")
                chunks.append("\\#######################################################\\")
                chunks.append("\\=======================================================\\")
            chunks.append(content)
            result["processed"] += 1
        except Exception as exc:
            result["failed"] += 1
            engine.record_error("MARKDOWN MASTER SOURCE", exc, output_path=path, increment_row=False)

    try:
        if result["processed"] == 0:
            chunks.append("NO INDIVIDUAL MARKDOWN EXPORTS.")
        temporary.write_text("\n".join(chunks) + "\n", encoding="utf-8-sig", newline="\n")
        temporary.replace(destination)
        if not destination.is_file() or destination.stat().st_size <= 0:
            raise IOError("Markdown master was not created or is empty")
        result["output_path"] = str(destination)
        result["output_size"] = destination.stat().st_size
        result["validation"] = "VALID"
    except Exception as exc:
        result["failed"] += 1
        result["diagnostic"] = f"{type(exc).__name__}: {exc}"
        engine.record_error("MARKDOWN MASTER CONSOLIDATION", exc, output_path=destination, increment_row=False)
        temporary.unlink(missing_ok=True)
    return result


def v2_final_consolidation(engine):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    maestro = engine.output_directory / "Maestro"
    maestro.mkdir(parents=True, exist_ok=True)
    engine.master_consolidation_results = []
    for consolidator in (v2_master_excel, v2_master_pdf, v2_master_markdown):
        try:
            result = consolidator(engine, maestro, timestamp)
        except Exception as exc:
            result = {
                "kind": consolidator.__name__, "input_discovered": 0, "processed": 0,
                "excluded": 0, "failed": 1, "output_path": "", "output_size": 0,
                "validation": "FAILED", "diagnostic": f"{type(exc).__name__}: {exc}",
            }
            engine.record_error("FINAL MASTER CONSOLIDATION", exc, increment_row=False)
        engine.master_consolidation_results.append(result)
        engine.emit("LOG", message=(
            f"{result['kind']} MASTER | VALIDATION={result['validation']} | "
            f"INPUTS={result['input_discovered']} | PROCESSED={result['processed']} | "
            f"FAILED={result['failed']} | OUTPUT={result['output_path']}"
        ))


def v2_update_master_consolidation_report(engine):
    masters = sorted(engine.output_directory.glob("MASTER_ATTACHMENT_REPORT_*.xlsx"), key=lambda p: p.stat().st_mtime_ns)
    if not masters:
        return
    master = masters[-1]
    try:
        book = load_workbook(master)
        if "MASTER CONSOLIDATION" in book.sheetnames:
            del book["MASTER CONSOLIDATION"]
        sheet = book.create_sheet("MASTER CONSOLIDATION")
        headers = ["MASTER", "INPUTS DISCOVERED", "INPUTS PROCESSED", "INPUTS EXCLUDED",
                   "INPUTS FAILED", "OUTPUT PATH", "OUTPUT SIZE", "VALIDATION",
                   "DIAGNOSTIC", "UPDATED"]
        sheet.append(headers)
        for result in getattr(engine, "master_consolidation_results", []):
            sheet.append([
                result["kind"], result["input_discovered"], result["processed"],
                result["excluded"], result["failed"], result["output_path"],
                result["output_size"], result["validation"], result["diagnostic"],
                datetime.now().isoformat(),
            ])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="193F5C")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        widths = [16, 18, 18, 18, 16, 85, 16, 16, 65, 24]
        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        temporary = master.with_name(master.stem + ".tmp.xlsx")
        book.save(temporary)
        book.close()
        temporary.replace(master)
    except Exception as exc:
        engine.record_error("FINAL EXECUTION REPORT UPDATE", exc, output_path=master, increment_row=False)


def v2_run(engine, options, paths, events):
    artifacts = V2Artifacts(paths, events)
    initialized = False
    try:
        pythoncom.CoInitialize()
        initialized = True
        engine.output_directory = paths.output_root(engine.output_directory)
        # Existing manifest paths are inputs to the original writer. Validate them first.
        manifest_path = paths.check(engine.output_directory / MANIFEST_NAME, engine.output_directory)
        if manifest_path.exists():
            with closing(sqlite3.connect(manifest_path.as_uri() + "?mode=ro", uri=True)) as connection:
                columns = {row[1] for row in connection.execute("PRAGMA table_info(downloads)")}
                if columns:
                    fields = [f for f in ("saved_file", "edited_file", "report_path") if f in columns]
                    for values in connection.execute("SELECT " + ", ".join(fields) + " FROM downloads"):
                        for value in values:
                            if value:
                                paths.check(value, engine.output_directory)
        engine.manifest = DownloadManifest(engine.output_directory)
        engine.emit("LOG", message="GLOBAL STORE SEARCH INITIALIZED.")
        engine.connect()
        events.status("PREPARATION", "Checking Sent Items conversation metadata.")
        sent = v2_sent_index(engine, events)
        records = engine.collect_messages()
        messages = v2_process(engine, records, options, paths, artifacts, sent) if not engine.stop_event.is_set() else []
        engine.finalize_rows()
        if options["download_mds"]:
            try:
                legacy = engine.create_email_master_markdown()
                if legacy:
                    artifacts.add(legacy, "ORIGINAL MARKDOWN MASTER", "SUCCESS")
            except Exception as exc:
                engine.record_error("ORIGINAL MARKDOWN MASTER", exc)
                events.status("ORIGINAL FAILURE", f"Original Markdown master: {exc}")
        artifacts.masters(engine.output_directory, messages)
        v2_final_consolidation(engine)
        v2_report(engine, artifacts, paths, messages)
        v2_update_master_consolidation_report(engine)
        engine.emit("FINISHED", emails=engine.total_emails, attachments=engine.total_attachments,
                    scanned=engine.total_messages_scanned, folders=engine.total_folders_scanned,
                    stopped=engine.stop_event.is_set())
    except Exception as exc:
        engine.record_error("V2 PIPELINE", exc)
        events.status("ORIGINAL FAILURE", f"Pipeline: {exc}")
        engine.emit("FATAL", message=str(exc))
    finally:
        if engine.manifest:
            try:
                engine.manifest.close()
            except Exception as exc:
                events.status("EXTENSION FAILURE", f"Manifest close: {exc}")
        engine.selected_store = None
        engine.namespace = None
        engine.outlook = None
        if initialized:
            pythoncom.CoUninitialize()


class V2Interface:
    """Compose controls around the original application and its event consumer."""
    def __init__(self, app):
        self.app = app
        self.root = app.root
        self.paths = V2Paths(BASE_DIR / ".bak")
        self.feed = queue.Queue()
        self.events = V2Events(app.events, self.feed)
        self.settings = V2Settings(BASE_DIR / "settings", self.paths, self.events.status)
        self.window = None
        self.listbox = None
        self.activity = None
        self.contacts_text = None
        self.domain_rosetta_text = None
        self.name = tk.StringVar()
        self.download = tk.BooleanVar(value=self.settings.config["download_attachments"])
        self.markdown = tk.BooleanVar(value=self.settings.config["download_mds"])
        app.output_directory.set(self.settings.config["last_output_root"])
        self.root.title("EMAIL-LOOKUP | v2.0.3")
        main = next(iter(self.root.winfo_children()))
        bar = ttk.Frame(self.root, padding=(12, 5))
        bar.pack(fill="x", before=main)
        ttk.Label(bar, text="EMAIL-LOOKUP v2.0.3").pack(side="left", padx=8)
        ttk.Button(bar, text="Contactos, opciones y actividad", command=self.open_panel).pack(side="left")
        self._wire_start(main)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        # Mirror the original UI log, which also contains messages produced on the UI thread.
        self.log_position = "1.0"
        app.log_text.bind("<<Modified>>", self.mirror_log, add="+")
        app.log_text.edit_modified(False)
        self.history = []
        self.root.after(100, self.pump)

    def _wire_start(self, parent):
        for widget in parent.winfo_children():
            if isinstance(widget, tk.Button) and widget.cget("text") == "START DOWNLOAD":
                widget.configure(command=self.start)
            self._wire_start(widget)

    def mirror_log(self, _event=None):
        widget = self.app.log_text
        if not widget.edit_modified():
            return
        content = widget.get(self.log_position, "end-1c")
        self.log_position = widget.index("end-1c")
        widget.edit_modified(False)
        if content:
            self.feed.put({"event": "UI LOG", "message": content.rstrip()})

    def pump(self):
        try:
            while True:
                event = self.feed.get_nowait()
                text = f"{datetime.now():%H:%M:%S} | {event.get('event', '')} | "
                text += str(event.get("message") or json.dumps(event, ensure_ascii=False, default=str))
                self.history.append(text)
                if len(self.history) > 10000:
                    self.history = self.history[-10000:]
                if self.activity is not None and self.activity.winfo_exists():
                    self.activity.configure(state="normal")
                    self.activity.insert("end", text + "\n")
                    self.activity.see("end")
                    self.activity.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self.pump)

    def persist(self):
        config = dict(last_output_root=self.app.output_directory.get().strip(),
                      download_attachments=bool(self.download.get()), download_mds=bool(self.markdown.get()))
        if self.settings.write("app_settings.json", config):
            self.settings.config = config

    def open_panel(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
            return
        self.window = tk.Toplevel(self.root)
        self.window.title("EMAIL-LOOKUP v2.0.3 | Herramientas")
        self.window.geometry("760x540")
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        contacts, rosetta, options, activity = [
            ttk.Frame(notebook, padding=10) for _ in range(4)
        ]
        for tab, title in ((contacts, "Listas de contactos"), (options, "Opciones"),
                           (rosetta, "Domain Rosetta"), (activity, "Activity Log")):
            notebook.add(tab, text=title)
        ttk.Label(contacts, text="Nombre de lista").pack(anchor="w")
        ttk.Entry(contacts, textvariable=self.name).pack(fill="x", pady=4)
        split = ttk.Panedwindow(contacts, orient="horizontal")
        split.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(split, exportselection=False, width=22)
        self.contacts_text = tk.Text(split, width=45, height=12)
        split.add(self.listbox, weight=1)
        split.add(self.contacts_text, weight=3)
        self.listbox.bind("<<ListboxSelect>>", self.select_contact)
        controls = ttk.Frame(contacts)
        controls.pack(fill="x", pady=6)
        for title, action in (("Nueva", self.new_contact), ("Guardar", self.save_contact),
                              ("Eliminar", self.delete_contact), ("Añadir a cola", self.queue_contact)):
            ttk.Button(controls, text=title, command=action).pack(side="left", padx=3)
        ttk.Label(contacts, text="Un correo por línea. Guardar actualiza la lista con el nombre indicado.").pack(anchor="w")
        ttk.Label(
            rosetta,
            text="Pegue desde Excel dos columnas: List A (domain) y List Match (traducción).",
        ).pack(anchor="w", pady=(0, 5))
        ttk.Label(
            rosetta,
            text="Al generar Excel metadata, Domain Rosetta mostrará List Match para el domain del remitente.",
        ).pack(anchor="w", pady=(0, 5))
        rosetta_controls = ttk.Frame(rosetta)
        rosetta_controls.pack(fill="x", pady=(0, 5))
        ttk.Button(
            rosetta_controls, text="Pegar del portapapeles",
            command=self.paste_domain_rosetta,
        ).pack(side="left", padx=(0, 5))
        ttk.Button(
            rosetta_controls, text="Guardar lista",
            command=self.save_domain_rosetta,
        ).pack(side="left", padx=5)
        rosetta_editor = ttk.Frame(rosetta)
        rosetta_editor.pack(fill="both", expand=True)
        self.domain_rosetta_text = tk.Text(rosetta_editor, wrap="none", undo=True)
        rosetta_y_scroll = ttk.Scrollbar(
            rosetta_editor, orient="vertical", command=self.domain_rosetta_text.yview
        )
        rosetta_x_scroll = ttk.Scrollbar(
            rosetta, orient="horizontal", command=self.domain_rosetta_text.xview
        )
        self.domain_rosetta_text.configure(
            yscrollcommand=rosetta_y_scroll.set, xscrollcommand=rosetta_x_scroll.set
        )
        self.domain_rosetta_text.pack(side="left", fill="both", expand=True)
        rosetta_y_scroll.pack(side="right", fill="y")
        rosetta_x_scroll.pack(fill="x")
        self.render_domain_rosetta()
        ttk.Checkbutton(options, text="Descargar adjuntos físicamente", variable=self.download,
                        command=self.persist).pack(anchor="w", pady=6)
        ttk.Checkbutton(options, text="Generar Markdown individuales", variable=self.markdown,
                        command=self.persist).pack(anchor="w", pady=6)
        ttk.Label(options, text="La carpeta de salida se selecciona en la ventana principal.").pack(anchor="w")
        self.activity = tk.Text(activity, wrap="word", state="normal", font=("Consolas", 9))
        self.activity.pack(fill="both", expand=True)
        self.activity.insert("end", "\n".join(self.history) + ("\n" if self.history else ""))
        self.activity.see("end")
        self.activity.configure(state="disabled")
        self.refresh_contacts()

    def refresh_contacts(self):
        self.listbox.delete(0, "end")
        for name in sorted(self.settings.contacts, key=str.casefold):
            self.listbox.insert("end", name)

    def select_contact(self, _event=None):
        selected = self.listbox.curselection()
        if selected:
            name = self.listbox.get(selected[0])
            self.name.set(name)
            self.contacts_text.delete("1.0", "end")
            self.contacts_text.insert("1.0", "\n".join(self.settings.contacts[name]))

    def new_contact(self):
        self.name.set("")
        self.contacts_text.delete("1.0", "end")
        self.listbox.selection_clear(0, "end")

    def save_contact(self):
        try:
            name = self.settings.name(self.name.get())
            addresses = self.settings.addresses([s for s in re.split(r"[\s,;]+",
                self.contacts_text.get("1.0", "end").strip()) if s])
            previous = dict(self.settings.contacts)
            self.settings.contacts[name] = addresses
            if not self.settings.save_contacts():
                self.settings.contacts = previous
                raise OSError("No se pudo guardar la lista.")
            self.refresh_contacts()
            self.events.status("EXTENSION SUCCESS", f"Lista guardada: {name}")
        except (ValueError, OSError) as exc:
            messagebox.showerror("Contactos", str(exc))

    def render_domain_rosetta(self):
        if self.domain_rosetta_text is None:
            return
        self.domain_rosetta_text.delete("1.0", "end")
        self.domain_rosetta_text.insert("1.0", "List A\tList Match\n")
        for domain, translation in sorted(
            self.settings.domain_rosetta.items(), key=lambda item: item[0].casefold()
        ):
            self.domain_rosetta_text.insert("end", f"{domain}\t{translation}\n")

    def paste_domain_rosetta(self):
        try:
            content = self.window.clipboard_get()
        except tk.TclError as exc:
            messagebox.showerror("Domain Rosetta", f"No se pudo leer el portapapeles: {exc}")
            return
        self.domain_rosetta_text.delete("1.0", "end")
        self.domain_rosetta_text.insert("1.0", content)

    def save_domain_rosetta(self):
        try:
            mappings = self.settings.parse_domain_rosetta_table(
                self.domain_rosetta_text.get("1.0", "end-1c")
            )
            previous = self.settings.domain_rosetta
            self.settings.domain_rosetta = mappings
            if not self.settings.save_domain_rosetta():
                self.settings.domain_rosetta = previous
                raise OSError("No se pudo guardar la lista Domain Rosetta.")
            self.render_domain_rosetta()
            self.events.status("EXTENSION SUCCESS", f"Domain Rosetta guardado: {len(mappings)} domains")
        except (ValueError, OSError) as exc:
            messagebox.showerror("Domain Rosetta", str(exc))

    def delete_contact(self):
        name = self.name.get().strip()
        if name not in self.settings.contacts:
            return
        if not messagebox.askyesno("Contactos", f"¿Eliminar la lista {name}?"):
            return
        previous = self.settings.contacts.pop(name)
        if not self.settings.save_contacts():
            self.settings.contacts[name] = previous
            messagebox.showerror("Contactos", "No se pudo eliminar la lista.")
            return
        self.new_contact()
        self.refresh_contacts()

    def queue_contact(self):
        if self.app.running:
            return
        name = self.name.get().strip()
        if name not in self.settings.contacts:
            messagebox.showwarning("Contactos", "Seleccione una lista guardada.")
            return
        data = self.app._get_sheet_data()
        existing = {str(row[0]).strip().lower() for row in data if row}
        additions = [a for a in self.settings.contacts[name] if a not in existing]
        empty = [i for i, row in enumerate(data) if not row or not str(row[0]).strip()]
        for address in additions:
            row = [address, "", "", "READY", "", ""]
            if empty:
                data[empty.pop(0)] = row
            else:
                data.append(row)
        self.app._set_sheet_data(data)
        self.events.status("EXTENSION SUCCESS", f"Contactos añadidos a la cola: {len(additions)}")

    def start(self):
        app = self.app
        if app.running:
            return
        try:
            rows = app._collect_rows()
            start = parse_date(app.global_from_date.get())
            end = parse_date(app.global_to_date.get())
            if start and end and start > end:
                raise ValueError("La fecha inicial debe ser anterior a la final.")
            store = app._get_selected_store_id()
            if not rows:
                raise ValueError("Añada al menos un correo a la cola.")
            output = app.output_directory.get().strip()
            if not output:
                raise ValueError("Seleccione una carpeta de salida.")
            output = self.paths.output_root(output)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Validación", str(exc))
            return
        self.persist()
        options = dict(download_attachments=bool(self.download.get()), download_mds=bool(self.markdown.get()))
        engine = OutlookDownloader(output, self.events, app.stop_event, rows, store, start, end)
        engine.domain_rosetta = dict(self.settings.domain_rosetta)
        app.stop_event.clear()
        app.running = True
        app.total_messages = 0
        app.progress.configure(value=0)
        app.progress_text.set("0 / 0")
        for variable in (app.email_text, app.attachment_text, app.scanned_text, app.folders_text):
            variable.set("0")
        data = app._get_sheet_data()
        for row in rows:
            while len(data[row.row_number - 1]) < 6:
                data[row.row_number - 1].append("")
            data[row.row_number - 1][3:6] = ["QUEUED", "", ""]
        app._set_sheet_data(data)
        app.status_text.set("CONNECTING TO OUTLOOK")
        app._log(f"V2 SEARCH STARTING | ROWS: {len(rows)}")
        app._log(f"EXECUTION OUTPUT | {output}")
        app.worker = threading.Thread(target=v2_run, args=(engine, options, self.paths, self.events),
                                      name="EMAIL-LOOKUP-V2-WORKER", daemon=True)
        app.worker.start()

    def close(self):
        self.persist()
        self.app._on_close()
        if self.app.closing:
            self.wait_close()

    def wait_close(self):
        if self.app.worker is None or not self.app.worker.is_alive():
            self.root.destroy()
        else:
            self.root.after(100, self.wait_close)


def v2_main():
    logger.info("%s v2.0.3 STARTING", APP_NAME)
    root = tk.Tk()
    app = EmailLookupApp(root)
    extension = V2Interface(app)
    root.mainloop()


if __name__ == "__main__":
    v2_main()
    raise SystemExit(0)

# END V2 EXTENSIONS
if __name__ == "__main__":
    main()


# =====================================================================
# END OF FILE
# EMAIL-LOOKUP.py | VERSION 1.5.1
# =====================================================================
