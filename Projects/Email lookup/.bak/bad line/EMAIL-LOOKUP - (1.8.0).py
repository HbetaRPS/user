
# =====================================================================
# EMAIL-LOOKUP.py
# VERSION: 1.7.0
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
# VERSION 1.8.0:
#   - FIXES UNDEFINED EXCEL ATTACHMENT FLAG IN EMAIL MASTER METADATA
#   - CREATES FINAL NORMALIZED ATTACHMENT DIRECTORY BEFORE OUTLOOK SAVEASFILE
#   - LOWERS GENERATED PATH LIMIT FROM 230 TO 200 FOR OUTLOOK COM SAVEASFILE
#   - PERSISTS THE MOST RECENT DOWNLOAD ROOT AND RUN OPTIONS
#   - FIRST DOWNLOAD PROMPTS FOR ROOT; NO ROOT IS PRESELECTED AT INITIALIZATION
#   - ADDS INDEPENDENT YES/NO CONTROLS FOR ATTACHMENTS AND INDIVIDUAL MDS
#   - ALWAYS CREATES ALL FOUR MASTER MARKDOWN FILES IN OUTPUT ROOT
#
# VERSION 1.7.0:
#   - GENERATES FOUR EMAIL MASTER MARKDOWN FILES: ALL, PDF/EXCEL,
#     NO PDF/EXCEL, AND UNREAD
#   - ADDS SENDER, SUBJECT, DATE, CATEGORY, READ, RESPONSE AND DOMAIN
#     METADATA TO EACH MASTER EMAIL ENTRY
#   - RESPONSE STATUS IS MATCHED AGAINST SENT-ITEM CONVERSATION IDS
#
# VERSION 1.6.0:
#   - PERSISTENT CONTACT LISTS WITH DIRECT SEARCH-QUEUE LOADING
#   - ACTIVITY LOG MOVED TO A DEDICATED NOTEBOOK TAB
#   - PATH CREATION HARDENED AFTER FINAL PATH-LENGTH NORMALIZATION
#   - MASTER REPORT REPLACES EMAIL EXPORTS SHEET WITH MASTER FILES
#   - MASTER FILES TRACKS MODIFIED EXCEL, PDF/ZIP/MD MASTERS AND REPORTS
#   - EXPORTS EVERY MATCHED EMAIL AS MARKDOWN, WITH OR WITHOUT ATTACHMENTS
#
# VERSION 1.5.1:
#   - CONSOLIDATES ALL SUCCESSFUL INDIVIDUAL EMAIL MARKDOWN EXPORTS
#     INTO ONE EMAIL-MASTER.MD WITH A FIXED FOUR-LINE SEPARATOR
#   - USES DETERMINISTIC NEWEST-TO-OLDEST ORDER AND ATOMIC OUTPUT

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
#   - SUBJECT / SENDER / RECEIVED DATE / SENDER DOMAIN FIELDS
#   - MANIFEST TRACKS ORIGINAL AND EDITED FILE PATHS
#
# OUTPUT:
#   SELECTED ROOT/
#       MASTER_ATTACHMENT_REPORT_YYYYMMDD_HHMMSS.xlsx
#       EMAIL-MASTER-ALL.md
#       EMAIL-MASTER-PDF-EXCEL.md
#       EMAIL-MASTER-NO-PDF-EXCEL.md
#       EMAIL-MASTER-UNREAD.md
#           ATTACHMENTS / EMAIL SEARCH QUEUE / ERRORS / MASTER FILES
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
import shutil
import threading
import traceback
import tkinter as tk
import zipfile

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
APP_VERSION = "1.8.0"

BASE_DIR = Path(__file__).resolve().parent

LOG_FILE = BASE_DIR / "EMAIL-LOOKUP.log"
CONTACTS_FILE = BASE_DIR / "settings" / "contact_lists.json"
APP_SETTINGS_FILE = BASE_DIR / "settings" / "app_settings.json"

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

    MASTER_FILE_HEADERS = [
        "ARTIFACT TYPE", "RECEIVED DATE", "SENDER", "DISPLAY NAME",
        "EMAIL SUBJECT", "SOURCE FILE", "OUTPUT FILE", "STATUS",
        "OUTLOOK FOLDER", "DETAILS",
    ]

    MASTER_FILE_WIDTHS = [24, 22, 38, 28, 55, 72, 90, 18, 55, 65]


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
    def save_all(
        cls,
        manifest: DownloadManifest,
        events: queue.Queue,
        search_rows: list[SearchRow] | None = None,
        errors: list[dict[str, Any]] | None = None,
        email_exports: list[dict[str, Any]] | None = None
    ):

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
                headers=cls.HEADERS,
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
                row.attachments_downloaded
            ])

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
            queue_sheet.append(HEADERS)

            for cell in queue_sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="193F5C")
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center"
                )

            for queue_row in queue_rows:
                queue_sheet.append(queue_row)

            for index, width in enumerate([38, 16, 16, 25, 16, 16], 1):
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

            master_files_sheet = workbook.create_sheet("MASTER FILES")
            master_files_sheet.append(cls.MASTER_FILE_HEADERS)
            for cell in master_files_sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF", name="Segoe UI")
                cell.fill = PatternFill("solid", fgColor="193F5C")
                cell.alignment = Alignment(
                    horizontal="center", vertical="center", wrap_text=True
                )

            artifact_rows = []
            seen_artifacts = set()

            def add_artifact(kind, received, sender, display_name, subject,
                             source_file, output_file, status, folder, details=""):
                output_text = str(output_file or "")
                identity = (kind, output_text.casefold())
                if not output_text or identity in seen_artifacts:
                    return
                seen_artifacts.add(identity)
                artifact_rows.append([
                    kind, received, sender, display_name, subject,
                    str(source_file or ""), output_text, status, folder, details
                ])

            # Original attachments and their metadata-enriched Excel copies.
            edited_files = {
                str(saved_file): str(edited_file)
                for saved_file, edited_file in manifest.connection.execute(
                    "SELECT saved_file, edited_file FROM downloads WHERE edited_file<>''"
                ).fetchall()
                if saved_file and edited_file
            }
            for report_name, records in domain_groups.items():
                for record in records:
                    (received, sender, display_name, subject, attachment_name,
                     document_type, file_type, saved_file, download_status,
                     diagnostic, attachment_index, attachment_kind, email_key,
                     email_attachment_count) = record
                    add_artifact(
                        "ATTACHMENT", received, sender, display_name, subject,
                        attachment_name, saved_file, download_status,
                        str(Path(report_name).parent), diagnostic
                    )
                    if str(download_status).upper() == "SUCCESS" and saved_file:
                        saved_path = Path(str(saved_file))
                        edited_text = edited_files.get(str(saved_file), "")
                        edited = Path(edited_text) if edited_text else None
                        if edited and edited.is_file():
                                add_artifact(
                                    "MODIFIED EXCEL", received, sender, display_name,
                                    subject, saved_file, edited, "SUCCESS",
                                    str(edited.parent), "METADATA-ENRICHED COPY"
                                )

            # Per-email ZIP/PDF/Markdown outputs. In-memory Markdown sources
            # support the mandatory masters but are not downloadable artifacts.
            for export in email_exports or []:
                if export.get("export_type") == "MASTER MARKDOWN SOURCE":
                    continue
                add_artifact(
                    str(export.get("export_type", "EMAIL EXPORT")),
                    export.get("received", ""), export.get("sender", ""),
                    export.get("display_name", ""), export.get("subject", ""),
                    "", export.get("exported_file", ""), "SUCCESS",
                    export.get("folder", ""),
                    f"SOURCE PDF COUNT={export.get('source_pdf_count', 0)}"
                )

            # Per-domain attachment reports.
            for report_name in domain_groups:
                report_path = Path(report_name)
                if report_path.is_file():
                    add_artifact(
                        "ATTACHMENT REPORT", "", "", "", "", "", report_path,
                        "SUCCESS", str(report_path.parent), "PER-DOMAIN REPORT"
                    )

            # Consolidated monthly reports are registered after creation below.
            for artifact_row in artifact_rows:
                master_files_sheet.append(artifact_row)

            for index, width in enumerate(cls.MASTER_FILE_WIDTHS, 1):
                master_files_sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width
            master_files_sheet.freeze_panes = "A2"
            master_files_sheet.auto_filter.ref = master_files_sheet.dimensions
            master_files_sheet.row_dimensions[1].height = 32
            for row_cells in master_files_sheet.iter_rows(min_row=2):
                for cell in row_cells:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)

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
                f"MASTER FILES: {len(artifact_rows)}"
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
                headers=cls.MONTHLY_HEADERS,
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
        # Add monthly reports and the standalone report itself to MASTER FILES.
        # Reopen only after every monthly report exists, then replace atomically.
        try:
            report_workbook = load_workbook(master_path)
            try:
                files_sheet = report_workbook["MASTER FILES"]
                known_paths = {
                    str(row[6]).casefold()
                    for row in files_sheet.iter_rows(min_row=2, values_only=True)
                    if len(row) > 6 and row[6]
                }
                for month_folder in monthly_groups:
                    monthly_path = (
                        month_folder
                        / f"{month_folder.name.replace(' - ', '-')}_MONTHLY_ATTACHMENT_REPORT.xlsx"
                    )
                    if monthly_path.is_file() and str(monthly_path).casefold() not in known_paths:
                        files_sheet.append([
                            "MONTHLY ATTACHMENT REPORT", "", "", "", "", "",
                            str(monthly_path), "SUCCESS", str(month_folder),
                            "CONSOLIDATED MONTHLY REPORT"
                        ])
                        known_paths.add(str(monthly_path).casefold())
                if str(master_path).casefold() not in known_paths:
                    files_sheet.append([
                        "MASTER ATTACHMENT REPORT", "", "", "", "", "",
                        str(master_path), "SUCCESS", str(master_path.parent),
                        "STANDALONE SCAN REPORT"
                    ])
                temp_report = master_path.with_name(master_path.stem + ".registry.tmp.xlsx")
                report_workbook.save(temp_report)
                temp_report.replace(master_path)
            finally:
                report_workbook.close()
        except Exception as exc:
            events.put({
                "event": "LOG",
                "message": f"MASTER FILES REGISTRY UPDATE FAILED | {type(exc).__name__}: {exc}"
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
        global_to_date: date | None,
        download_attachments: bool = True,
        download_mds: bool = True
    ):

        self.output_directory = output_directory

        self.events = events
        self.stop_event = stop_event

        self.rows = rows
        self.selected_store_id = selected_store_id
        self.global_from_date = global_from_date
        self.global_to_date = global_to_date
        self.download_attachments_enabled = bool(download_attachments)
        self.download_mds_enabled = bool(download_mds)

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
        self.processed_email_keys: set[str] = set()
        self.sent_conversation_dates: dict[str, datetime] = {}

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

    MAX_OUTPUT_PATH_CHARS = 200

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
        """Return a deterministic path within the conservative 200-char Outlook limit."""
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

        month_folder = (
            self.output_directory
            / received.strftime("%Y - %m")
        )

        domain_folder = self.fit_output_path(
            month_folder / safe_filename(get_domain(sender))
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

        sender_folder = self.fit_output_path(
            domain_folder / sender_folder_name
        )

        sender_folder.parent.mkdir(parents=True, exist_ok=True)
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

        destination_folder = self.fit_output_path(destination_folder)
        destination_folder.mkdir(parents=True, exist_ok=True)
        destination = self.fit_output_path(destination_folder / filename)
        destination.parent.mkdir(parents=True, exist_ok=True)
        return unique_path(destination)

    # =================================================================
    # -- EXCEL METADATA COPY --
    # =================================================================

    @staticmethod
    def is_excel_attachment(path: Path) -> bool:
        return path.suffix.lower() in {".xlsx", ".xlsm", ".xls", ".xlsb"}

    def build_metadata_copy_path(self, original_path: Path) -> Path:
        # Deterministic companion path prevents duplicate edited copies on reruns.
        candidate = original_path.with_name(
            f"{original_path.stem} - EMAIL METADATA{original_path.suffix}"
        )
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
        edited_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original_path, edited_path)

        sender_domain = (
            sender.rsplit("@", 1)[1].lower()
            if "@" in sender else ""
        )

        metadata_headers = [
            "SUBJECT",
            "SENDER",
            "RECEIVED DATE",
            "SENDER DOMAIN",
        ]

        metadata_values = [
            subject,
            sender,
            received,
            sender_domain,
        ]

        excel = None
        workbook = None

        try:
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False
            excel.ScreenUpdating = False
            excel.EnableEvents = False

            workbook = excel.Workbooks.Open(
                str(edited_path.resolve()),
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
                sheet.Cells(1, first_metadata_col + 3)
            )
            header_range.Value = (tuple(metadata_headers),)
            header_range.Font.Bold = True
            header_range.Interior.Color = 0x5C3F19
            header_range.Font.Color = 0xFFFFFF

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
                    sheet.Cells(row_index, first_metadata_col + 3)
                )
                target_range.Value = (tuple(metadata_values),)
                target_range.Cells(1, 3).NumberFormat = "m/d/yyyy"

            for offset, width in enumerate((42, 32, 18, 28)):
                sheet.Columns(first_metadata_col + offset).ColumnWidth = width

            workbook.Save()
            workbook.Close(SaveChanges=True)
            workbook = None

            return edited_path

        except Exception:
            try:
                if workbook is not None:
                    workbook.Close(SaveChanges=False)
            except Exception:
                pass
            try:
                edited_path.unlink(missing_ok=True)
            except Exception:
                pass
            raise

        finally:
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:
                    pass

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
        destination: Path | None
    ) -> str | Path:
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
        content = "\n".join(lines)
        if destination is None:
            return content
        destination = self.fit_output_path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.parent.is_dir():
            raise NotADirectoryError(str(destination.parent))
        destination.write_text(content, encoding="utf-8-sig")
        return destination

    @staticmethod
    def _safe_mail_value(mail, attribute: str, default: str = "") -> str:
        try:
            value = getattr(mail, attribute, default)
            if value is None:
                return default
            return str(value).strip()
        except Exception:
            return default

    def _email_master_metadata(self, mail, sender: str, received: datetime, has_pdf: bool, has_excel: bool) -> dict[str, str]:
        categories = self._safe_mail_value(mail, "Categories")
        try:
            unread = bool(getattr(mail, "UnRead", False))
        except Exception:
            unread = False
        conversation_id = self._safe_mail_value(mail, "ConversationID")
        sent_date = self.sent_conversation_dates.get(conversation_id) if conversation_id else None
        response = "Yes" if sent_date and sent_date >= received else "No"
        domain = sender.rsplit("@", 1)[1].lower() if "@" in sender else "UNKNOWN"
        return {
            "category": categories or "None",
            "read": "No" if unread else "Yes",
            "response": response,
            "sender_domain": domain,
            "has_pdf": "Yes" if has_pdf else "No",
            "has_excel": "Yes" if has_excel else "No",
            "unread": "Yes" if unread else "No",
        }

    def _collect_sent_conversation_ids(self):
        """Build a best-effort index of conversations with a sent response."""
        sent_folder = None
        try:
            sent_folder = self.selected_store.GetDefaultFolder(5)
        except Exception:
            try:
                sent_folder = self.namespace.GetDefaultFolder(5)
            except Exception as exc:
                self.emit("LOG", message=f"SENT ITEMS RESPONSE CHECK UNAVAILABLE | {exc}")
                return
        try:
            items = sent_folder.Items
            try:
                items.Sort("[SentOn]", True)
            except Exception:
                pass
            count = int(items.Count)
            for index in range(1, count + 1):
                if self.stop_event.is_set():
                    break
                try:
                    sent = items.Item(index)
                    if int(getattr(sent, "Class", 0) or 0) != OL_MAIL_ITEM:
                        continue
                    conversation_id = str(getattr(sent, "ConversationID", "") or "").strip()
                    if conversation_id:
                        sent_on = normalize_received(getattr(sent, "SentOn"))
                        previous = self.sent_conversation_dates.get(conversation_id)
                        if previous is None or sent_on > previous:
                            self.sent_conversation_dates[conversation_id] = sent_on
                except Exception:
                    continue
            self.emit("LOG", message=f"SENT ITEMS RESPONSE INDEX READY | CONVERSATIONS: {len(self.sent_conversation_dates)}")
        except Exception as exc:
            self.record_error("SENT ITEMS RESPONSE INDEX", exc, increment_row=False)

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
        folder_name: str,
        master_metadata: dict[str, str] | None = None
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
            **(master_metadata or {}),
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
        has_pdf_attachment: bool,
        has_excel_attachment: bool
    ):
        token, stem = self._email_export_identity(
            mail, sender, received, subject
        )
        if token in self.email_export_keys:
            return
        self.email_export_keys.add(token)

        export_folder = self.ensure_output_directory(
            sender_folder / "EMAIL EXPORTS"
        )

        if has_pdf_attachment:
            valid_pdfs = [path for path in pdf_paths if path.is_file()]
            if valid_pdfs:
                zip_path = self.fit_output_path(
                    export_folder / f"{stem}_PDF_ATTACHMENTS.zip"
                )
                try:
                    zip_path.parent.mkdir(parents=True, exist_ok=True)
                    with zipfile.ZipFile(
                        zip_path,
                        mode="w",
                        compression=zipfile.ZIP_DEFLATED
                    ) as archive:
                        for pdf_path in valid_pdfs:
                            archive.write(pdf_path, arcname=pdf_path.name)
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

                merged_path = self.fit_output_path(
                    export_folder / f"{stem}_PDF_MASTER.pdf"
                )
                writer = None
                try:
                    merged_path.parent.mkdir(parents=True, exist_ok=True)
                    writer = PdfWriter()
                    for pdf_path in valid_pdfs:
                        writer.append(str(pdf_path))
                    with merged_path.open("wb") as output_stream:
                        writer.write(output_stream)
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
                    try:
                        merged_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                finally:
                    if writer is not None:
                        try:
                            writer.close()
                        except Exception:
                            pass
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

        # Master Markdown is mandatory even when individual MD downloads are disabled.
        master_metadata = self._email_master_metadata(
            mail, sender, received, bool(has_pdf_attachment), bool(has_excel_attachment)
        )
        markdown_path = self.fit_output_path(export_folder / f"{stem}.md")
        try:
            if self.download_mds_enabled:
                self._write_email_markdown(
                    mail, sender=sender, display_name=display_name, subject=subject,
                    received=received, folder_name=folder_name,
                    attachment_names=attachment_names, destination=markdown_path
                )
                markdown_content = markdown_path.read_text(encoding="utf-8-sig")
                export_type = "MARKDOWN EMAIL"
                exported_file = markdown_path
            else:
                markdown_content = self._write_email_markdown(
                    mail, sender=sender, display_name=display_name, subject=subject,
                    received=received, folder_name=folder_name,
                    attachment_names=attachment_names, destination=None
                )
                export_type = "MASTER MARKDOWN SOURCE"
                exported_file = self.output_directory / "EMAIL-MASTER-SOURCE-IN-MEMORY.md"
            self._record_email_export(
                sender=sender, display_name=display_name, subject=subject,
                received=received, export_type=export_type, source_pdf_count=0,
                exported_file=exported_file, folder_name=folder_name,
                master_metadata={**master_metadata, "markdown_content": str(markdown_content)}
            )
        except Exception as exc:
            self.record_error(
                "EMAIL MARKDOWN EXPORT", exc, row=row, subject=subject,
                received=received, folder=folder_name, output_path=markdown_path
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
        try:
            entry_identity = str(getattr(mail, "EntryID", "") or "")
        except Exception:
            entry_identity = ""
        email_identity = hashlib.sha256("|".join((
            self.selected_store_id, entry_identity, sender,
            received.isoformat(), subject
        )).encode("utf-8", errors="replace")).hexdigest()
        if email_identity not in self.processed_email_keys:
            self.processed_email_keys.add(email_identity)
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
        has_pdf_attachment = False
        has_csv_or_excel = False
        has_excel_attachment = False
        excel_exts = {".csv", ".xls", ".xlsx", ".xlsm", ".xlsb", ".xlt", ".xltx", ".xltm", ".ods"}
        true_excel_exts = excel_exts - {".csv"}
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
                has_excel_attachment = has_excel_attachment or extension in true_excel_exts
                key = DownloadManifest.make_key(self.selected_store_id, entry_id, sender, received, subject, index, original_name)
                previous = self.manifest.connection.execute(
                    "SELECT saved_file, download_status FROM downloads WHERE attachment_key=?", (key,)
                ).fetchone()
                path_planning_error = ""
                if previous and previous[0]:
                    planned_path = Path(previous[0])
                else:
                    try:
                        planned_path = self.build_attachment_path(original_name, sender_folder)
                    except Exception as path_exc:
                        # Inventory must survive a path-generation failure. Keep a
                        # deterministic raw destination and persist the diagnosis.
                        safe_leaf = safe_filename(Path(original_name.replace("\\", "/")).name or f"ATTACHMENT_{index}")
                        planned_path = sender_folder / safe_leaf
                        path_planning_error = f"{type(path_exc).__name__}: {path_exc}"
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
        # Inventory is retained even when physical downloads are disabled.
        if not self.download_attachments_enabled:
            for _attachment, record, destination, _extension, _path_error in inventory:
                self.manifest.update_download(
                    record["attachment_key"], status="NOT ATTEMPTED",
                    saved_file=str(destination),
                    diagnostic="Attachment download disabled by user for this run."
                )
            inventory_to_process = []
        else:
            inventory_to_process = inventory

        for attachment, record, destination, extension, path_planning_error in inventory_to_process:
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
                        edited_path = self.build_metadata_copy_path(existing_path)
                        if not edited_path.exists():
                            edited_path = self.create_excel_metadata_copy(existing_path, subject, sender, received)
                        self.manifest.update_edited_file(key, str(edited_path))
                    self.manifest.update_download(key, status="SUCCESS", saved_file=str(existing_path),
                                                   diagnostic="Existing verified download reused.")
                    continue

                # fit_output_path can rewrite parent components; normalize first,
                # then create and validate the exact directory Outlook will use.
                destination = self.fit_output_path(destination)
                destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.parent.is_dir():
                    raise NotADirectoryError(str(destination.parent))
                if not os.access(destination.parent, os.W_OK):
                    raise PermissionError(f"Destination directory is not writable: {destination.parent}")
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
            has_csv_or_excel=has_csv_or_excel, has_pdf_attachment=has_pdf_attachment,
            has_excel_attachment=has_excel_attachment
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
    # -- FOUR EMAIL MASTER MARKDOWN FILES --
    # =================================================================

    EMAIL_MASTER_TOP = "\\=====================================================\\"
    EMAIL_MASTER_HASH = "\\#######################################################"

    def create_email_master_markdown(self) -> list[Path]:
        """Create the four mandatory master files from every matched email."""
        records = [item for item in self.email_exports
                   if item.get("export_type") in ("MARKDOWN EMAIL", "MASTER MARKDOWN SOURCE")]
        records.sort(key=lambda item: (
            str(item.get("received", "")), str(item.get("sender", "")).casefold(),
            str(item.get("subject", "")).casefold(), str(item.get("folder", "")).casefold(),
            str(item.get("exported_file", "")).casefold(),
        ), reverse=True)

        subsets = [
            ("EMAIL-MASTER-ALL.md", lambda item: True),
            ("EMAIL-MASTER-PDF-EXCEL.md", lambda item: item.get("has_pdf") == "Yes" or item.get("has_excel") == "Yes"),
            ("EMAIL-MASTER-NO-PDF-EXCEL.md", lambda item: item.get("has_pdf") != "Yes" and item.get("has_excel") != "Yes"),
            ("EMAIL-MASTER-UNREAD.md", lambda item: item.get("unread") == "Yes"),
        ]
        created: list[Path] = []
        for filename, predicate in subsets:
            selected = [item for item in records if predicate(item)]
            chunks: list[str] = []
            included = 0
            failed = 0
            for item in selected:
                source = Path(str(item.get("exported_file", "")))
                try:
                    content = item.get("markdown_content")
                    if content is None:
                        if not source.is_file():
                            raise FileNotFoundError(f"Individual Markdown export does not exist: {source}")
                        content = source.read_text(encoding="utf-8-sig")
                    chunks.extend([self.EMAIL_MASTER_TOP, self.EMAIL_MASTER_HASH])
                    chunks.extend([
                        f"Sender Name: {item.get('display_name') or 'UNKNOWN'}",
                        f"Subject: {item.get('subject') or '(NO SUBJECT)'}",
                        f"Date: {item.get('received') or ''}",
                        f"Category: {item.get('category') or 'None'}",
                        f"Read: {item.get('read') or 'No'}",
                        f"Response: {item.get('response') or 'No'}",
                        f"Sender Domain: {item.get('sender_domain') or 'UNKNOWN'} \\",
                        self.EMAIL_MASTER_HASH,
                        content.rstrip(),
                    ])
                    included += 1
                except Exception as exc:
                    failed += 1
                    self.record_error("EMAIL MASTER SOURCE READ", exc, sender=str(item.get("sender", "")),
                                      subject=str(item.get("subject", "")), folder=str(item.get("folder", "")),
                                      output_path=source, increment_row=False)
            # All four master files are mandatory in the selected output root,
            # including valid empty files when no messages qualify.
            if not included:
                chunks.extend([self.EMAIL_MASTER_TOP, "NO MATCHING EMAILS."])
            chunks.append(self.EMAIL_MASTER_TOP)
            destination = self.fit_output_path(self.output_directory / filename)
            temporary = self.fit_output_path(destination.with_name(destination.stem + ".tmp" + destination.suffix))
            try:
                destination.parent.mkdir(parents=True, exist_ok=True)
                temporary.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8-sig", newline="\n")
                if not temporary.is_file() or temporary.stat().st_size == 0:
                    raise OSError(f"Temporary master file is missing or empty: {temporary}")
                temporary.replace(destination)
                self._record_email_export(sender="", display_name="", subject=filename,
                    received=datetime.now(), export_type="EMAIL MASTER MARKDOWN", source_pdf_count=included,
                    exported_file=destination, folder_name="MASTER OUTPUT")
                created.append(destination)
                self.emit("LOG", message=f"EMAIL MASTER CREATED | {destination} | EMAILS: {included} | SOURCE ERRORS: {failed}")
            except Exception as exc:
                try:
                    temporary.unlink(missing_ok=True)
                except Exception:
                    pass
                self.record_error("EMAIL MASTER WRITE", exc, output_path=destination, increment_row=False)
        return created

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
            self._collect_sent_conversation_ids()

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

        self.app_settings = self._load_app_settings()
        self.output_directory = tk.StringVar(
            value=str(self.app_settings.get("last_output_root", "") or "")
        )
        self.download_attachments_var = tk.BooleanVar(
            value=bool(self.app_settings.get("download_attachments", True))
        )
        self.download_mds_var = tk.BooleanVar(
            value=bool(self.app_settings.get("download_mds", True))
        )
        self.download_attachments_label = tk.StringVar()
        self.download_mds_label = tk.StringVar()
        self._update_download_option_labels()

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

    @staticmethod
    def _load_app_settings() -> dict[str, Any]:
        try:
            if APP_SETTINGS_FILE.is_file():
                data = json.loads(APP_SETTINGS_FILE.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
        except Exception:
            logger.exception("APPLICATION SETTINGS COULD NOT BE READ")
        return {}

    def _update_download_option_labels(self):
        if hasattr(self, "download_attachments_label"):
            self.download_attachments_label.set(
                f"DOWNLOAD ATTACHMENTS: {'YES' if self.download_attachments_var.get() else 'NO'}"
            )
        if hasattr(self, "download_mds_label"):
            self.download_mds_label.set(
                f"DOWNLOAD MDS: {'YES' if self.download_mds_var.get() else 'NO'}"
            )

    def _on_download_option_change(self):
        self._update_download_option_labels()
        self._save_app_settings()

    def _save_app_settings(self):
        payload = {
            "last_output_root": self.output_directory.get().strip(),
            "download_attachments": bool(self.download_attachments_var.get()),
            "download_mds": bool(self.download_mds_var.get()),
        }
        try:
            APP_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            temporary = APP_SETTINGS_FILE.with_suffix(".tmp")
            temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(APP_SETTINGS_FILE)
            self.app_settings = payload
        except Exception as exc:
            logger.exception("APPLICATION SETTINGS COULD NOT BE SAVED")
            messagebox.showwarning("SETTINGS", f"Could not save preferences: {exc}")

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

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        main = tk.Frame(
            self.notebook,
            bg="#F0F2F5",
            padx=16,
            pady=12
        )
        self.notebook.add(main, text="EMAIL SEARCH")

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

        options_frame = tk.Frame(main, bg="#F0F2F5")
        options_frame.pack(fill="x", pady=(0, 8))
        tk.Checkbutton(
            options_frame, textvariable=self.download_attachments_label,
            variable=self.download_attachments_var, onvalue=True, offvalue=False,
            command=self._on_download_option_change, font=("Segoe UI", 9, "bold"),
            bg="#F0F2F5", fg="#193F5C", activebackground="#F0F2F5"
        ).pack(side="left", padx=(0, 18))
        tk.Checkbutton(
            options_frame, textvariable=self.download_mds_label,
            variable=self.download_mds_var, onvalue=True, offvalue=False,
            command=self._on_download_option_change, font=("Segoe UI", 9, "bold"),
            bg="#F0F2F5", fg="#193F5C", activebackground="#F0F2F5"
        ).pack(side="left")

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

        activity_tab = tk.Frame(self.notebook, bg="#F0F2F5", padx=14, pady=12)
        self.notebook.add(activity_tab, text="ACTIVITY LOG")

        log_panel = tk.Frame(
            activity_tab,
            bg="white",
            padx=10,
            pady=8
        )
        log_panel.pack(fill="both", expand=True)

        tk.Label(
            log_panel,
            text="ACTIVITY LOG",
            font=("Segoe UI", 11, "bold"),
            bg="white",
            fg="#193F5C"
        ).pack(anchor="w")

        self.log_text = tk.Text(
            log_panel,
            height=24,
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

        contacts_tab = tk.Frame(self.notebook, bg="#F0F2F5", padx=14, pady=12)
        self.notebook.add(contacts_tab, text="CONTACT LISTS")

        contacts_header = tk.Label(
            contacts_tab, text="SAVED CONTACT LISTS", font=("Segoe UI", 12, "bold"),
            fg="#193F5C", bg="#F0F2F5"
        )
        contacts_header.pack(anchor="w", pady=(0, 8))

        contacts_body = tk.Frame(contacts_tab, bg="#F0F2F5")
        contacts_body.pack(fill="both", expand=True)

        list_panel = tk.Frame(contacts_body, bg="white", padx=10, pady=10)
        list_panel.pack(side="left", fill="y", padx=(0, 10))
        tk.Label(list_panel, text="CONTACT GROUPS", bg="white", fg="#193F5C",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.contact_listbox = tk.Listbox(list_panel, width=30, height=24,
                                          font=("Segoe UI", 10), exportselection=False)
        self.contact_listbox.pack(fill="y", expand=True, pady=6)
        self.contact_listbox.bind("<<ListboxSelect>>", self._on_contact_list_selected)

        editor = tk.Frame(contacts_body, bg="white", padx=12, pady=10)
        editor.pack(side="left", fill="both", expand=True)
        tk.Label(editor, text="LIST NAME", bg="white", fg="#193F5C",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.contact_list_name = tk.StringVar()
        self.contact_list_name_entry = tk.Entry(
            editor, textvariable=self.contact_list_name, font=("Segoe UI", 10),
            relief="solid", bd=1
        )
        self.contact_list_name_entry.pack(fill="x", pady=(3, 10), ipady=5)
        tk.Label(editor, text="EMAIL ADDRESSES — ONE PER LINE", bg="white", fg="#193F5C",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.contact_addresses = tk.Text(editor, height=18, font=("Consolas", 10),
                                          relief="solid", bd=1, wrap="none")
        self.contact_addresses.pack(fill="both", expand=True, pady=(3, 10))
        contact_buttons = tk.Frame(editor, bg="white")
        contact_buttons.pack(fill="x")
        self._button(contact_buttons, "NEW LIST", self._new_contact_list)
        self._button(contact_buttons, "SAVE LIST", self._save_contact_list, "#245A81", "white")
        self._button(contact_buttons, "DELETE LIST", self._delete_contact_list, "#8B3434", "white")
        self._button(contact_buttons, "LOAD TO SEARCH QUEUE", self._load_contact_list_to_queue,
                     "#193F5C", "white")
        self.contact_lists = self._load_contact_lists()
        self._refresh_contact_listbox()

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
    # -- PERSISTENT CONTACT LISTS --
    # =================================================================

    @staticmethod
    def _load_contact_lists() -> dict[str, list[str]]:
        try:
            if CONTACTS_FILE.is_file():
                data = json.loads(CONTACTS_FILE.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {
                        str(name): sorted({str(email).strip().lower() for email in emails
                                           if "@" in str(email)})
                        for name, emails in data.items() if isinstance(emails, list)
                    }
        except Exception:
            logger.exception("CONTACT LIST CONFIGURATION COULD NOT BE READ")
        return {}

    def _persist_contact_lists(self):
        CONTACTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = CONTACTS_FILE.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.contact_lists, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        temporary.replace(CONTACTS_FILE)

    def _refresh_contact_listbox(self, selected=None):
        self.contact_listbox.delete(0, "end")
        for name in sorted(self.contact_lists, key=str.casefold):
            self.contact_listbox.insert("end", name)
        if selected in self.contact_lists:
            index = sorted(self.contact_lists, key=str.casefold).index(selected)
            self.contact_listbox.selection_set(index)
            self.contact_listbox.activate(index)

    def _selected_contact_list_name(self):
        selection = self.contact_listbox.curselection()
        return self.contact_listbox.get(selection[0]) if selection else ""

    def _on_contact_list_selected(self, _event=None):
        name = self._selected_contact_list_name()
        if not name:
            return
        self.contact_list_name.set(name)
        self.contact_addresses.delete("1.0", "end")
        self.contact_addresses.insert("1.0", "\n".join(self.contact_lists.get(name, [])))

    def _new_contact_list(self):
        self.contact_listbox.selection_clear(0, "end")
        self.contact_list_name.set("")
        self.contact_addresses.delete("1.0", "end")
        self.contact_list_name_entry_focus()

    def contact_list_name_entry_focus(self):
        try:
            self.contact_list_name_entry.focus_set()
        except AttributeError:
            pass

    def _save_contact_list(self):
        name = self.contact_list_name.get().strip()
        if not name:
            messagebox.showwarning("CONTACT LIST", "ENTER A LIST NAME.")
            return
        raw = self.contact_addresses.get("1.0", "end").splitlines()
        emails = sorted({item.strip().lower() for item in raw if item.strip()})
        invalid = [item for item in emails if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", item)]
        if invalid:
            messagebox.showerror("CONTACT LIST", "INVALID EMAIL ADDRESS(ES):\n" + "\n".join(invalid))
            return
        old_name = self._selected_contact_list_name()
        if old_name and old_name != name:
            self.contact_lists.pop(old_name, None)
        self.contact_lists[name] = emails
        self._persist_contact_lists()
        self._refresh_contact_listbox(name)
        self._log(f"CONTACT LIST SAVED | {name} | CONTACTS: {len(emails)}")

    def _delete_contact_list(self):
        name = self._selected_contact_list_name() or self.contact_list_name.get().strip()
        if not name or name not in self.contact_lists:
            return
        if not messagebox.askyesno("DELETE CONTACT LIST", f"DELETE '{name}'?"):
            return
        self.contact_lists.pop(name, None)
        self._persist_contact_lists()
        self._refresh_contact_listbox()
        self._new_contact_list()
        self._log(f"CONTACT LIST DELETED | {name}")

    def _load_contact_list_to_queue(self):
        name = self._selected_contact_list_name()
        if not name:
            messagebox.showwarning("CONTACT LIST", "SELECT A SAVED CONTACT LIST.")
            return
        emails = self.contact_lists.get(name, [])
        if not emails:
            messagebox.showwarning("CONTACT LIST", "THE SELECTED LIST IS EMPTY.")
            return
        data = self._get_sheet_data()
        for email in emails:
            empty_index = next((i for i, row in enumerate(data)
                                if not row or not str(row[0]).strip()), None)
            if empty_index is None:
                data.append(["", "", "", "READY", "", ""])
                empty_index = len(data) - 1
            while len(data[empty_index]) < len(HEADERS):
                data[empty_index].append("")
            data[empty_index][0] = email
            data[empty_index][1] = ""
            data[empty_index][2] = ""
            data[empty_index][3] = "READY"
            data[empty_index][4] = ""
            data[empty_index][5] = ""
        self._set_sheet_data(data)
        self.notebook.select(0)
        self._log(f"CONTACT LIST LOADED | {name} | CONTACTS: {len(emails)}")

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
            initialdir=self.output_directory.get() or str(BASE_DIR)
        )

        if selected:
            self.output_directory.set(selected)
            self._save_app_settings()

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
            selected_root = filedialog.askdirectory(
                title="SELECT DOWNLOAD ROOT FOR EMAIL-LOOKUP",
                mustexist=True
            )
            if not selected_root:
                self.status_text.set("READY | DOWNLOAD ROOT NOT SELECTED")
                return
            self.output_directory.set(selected_root)
            output_text = selected_root
            self._save_app_settings()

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

        self._save_app_settings()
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
            f"DOWNLOAD ATTACHMENTS | {'YES' if self.download_attachments_var.get() else 'NO'}"
        )
        self._log(
            f"DOWNLOAD INDIVIDUAL MDS | {'YES' if self.download_mds_var.get() else 'NO'}"
        )
        self._log(
            "FOUR MASTER MD FILES | ALWAYS CREATED IN OUTPUT ROOT."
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
            global_to_date=global_to_date,
            download_attachments=self.download_attachments_var.get(),
            download_mds=self.download_mds_var.get()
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


if __name__ == "__main__":
    main()


# =====================================================================
# END OF FILE
# EMAIL-LOOKUP.py | VERSION 1.8.0
# =====================================================================
