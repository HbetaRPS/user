"""Core template and workbook handling for the EMRPS mail merge sender."""

from __future__ import annotations

import csv
import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parseaddr
from pathlib import Path
from typing import Any, Iterable, Protocol

MERGE_FIELD = re.compile(r"(?<![#\{])\{([^{}]*)\}(?!\})")


@dataclass
class Template:
    subject: str
    html_body: str
    categories: str = ""

    @classmethod
    def load(cls, path: Path) -> "Template":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(str(data.get("subject", "")), str(data.get("html_body", "")), str(data.get("categories", "")))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"subject": self.subject, "html_body": self.html_body, "categories": self.categories}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


@dataclass
class MergeRow:
    eligible_number: int
    excel_row: int
    values: dict[str, Any]


@dataclass
class WorkbookData:
    headers: list[str]
    eligible_rows: list[MergeRow]
    sheet_name: str


@dataclass
class RenderedMessage:
    row: MergeRow
    to_recipients: list[str]
    cc_recipients: list[str]
    bcc_recipients: list[str]
    subject: str
    html_body: str
    errors: list[str]
    warnings: list[str] = field(default_factory=list)
    categories: str = ""

    @property
    def recipients(self) -> list[str]:
        """All envelope recipients, retained as a convenience for result logs."""
        return [*self.to_recipients, *self.cc_recipients, *self.bcc_recipients]


def load_workbook(path: Path, sheet_name: str) -> WorkbookData:
    """Read every nonblank data row from a worksheet without modifying it."""
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("Excel support requires openpyxl. Install the dependencies from requirements.txt.") from exc

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"Worksheet '{sheet_name}' was not found in the selected workbook.")
        sheet = workbook[sheet_name]
        iterator = sheet.iter_rows(values_only=True)
        first = next(iterator, None)
        if first is None or not any(value is not None for value in first):
            raise ValueError("The selected worksheet is blank. Put column headers in the first row and merge records below.")
        headers = [str(value).strip() if value is not None else "" for value in first]
        if any(not header for header in headers):
            raise ValueError("Every used column in the header row must have a column name.")
        if len({header.casefold() for header in headers}) != len(headers):
            raise ValueError("Column headers must be unique, ignoring capitalization.")
        eligible: list[MergeRow] = []
        for excel_row, values in enumerate(iterator, start=2):
            if not any(value is not None and str(value).strip() for value in values):
                continue
            record = {header: values[index] if index < len(values) else None for index, header in enumerate(headers)}
            eligible.append(MergeRow(len(eligible) + 1, excel_row, record))
        return WorkbookData(headers, eligible, sheet_name)
    finally:
        workbook.close()


def create_merge_workbook(path: Path, template: Template) -> list[str]:
    """Create a blank recipient workbook with the columns used by a template."""
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("Excel support requires openpyxl. Install the dependencies from requirements.txt.") from exc

    headers = ["TO:", "CC:", "BCC:", "Subject:"]
    for field in merge_fields(template.subject, template.html_body):
        if field.casefold() not in {header.casefold() for header in headers}:
            headers.append(field)

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Merge"
    sheet.append(headers)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(headers))}1"
    for index, header in enumerate(headers, start=1):
        sheet.column_dimensions[openpyxl.utils.get_column_letter(index)].width = max(16, min(len(header) + 4, 36))
    workbook.save(path)
    return headers


def recipient_addresses(value: Any) -> list[str]:
    """Parse one recipient field; semicolon-separated addresses stay on one message."""
    if value is None:
        return []
    addresses = [part.strip() for part in str(value).split(";") if part.strip()]
    return addresses


def valid_email(address: str) -> bool:
    parsed = parseaddr(address)[1]
    return parsed == address and bool(re.fullmatch(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+", address))


def merge_fields(*texts: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for text in texts:
        for token in MERGE_FIELD.findall(text):
            name = merge_field_name(token)
            if name is None:
                continue
            normalized = name.casefold()
            if normalized not in seen:
                found.append(name)
                seen.add(normalized)
    return found


def merge_field_name(token: str) -> str | None:
    """Return the field name for a valid placeholder, or None for literal brace text."""
    if token == "":
        return "subject"
    if token != token.strip() or any(char in token for char in "{}\\/\"'"):
        return None
    if not any(char.isalnum() for char in token):
        return None
    if any(ord(char) < 32 for char in token):
        return None
    return token


def render_message(template: Template, row: MergeRow) -> RenderedMessage:
    errors: list[str] = []
    warnings: list[str] = []
    values = row.values
    normalized_headers = {name.strip().casefold(): name for name in values}
    subject_header = normalized_headers.get("subject:")
    row_subject = values.get(subject_header) if subject_header else None
    subject_source = str(row_subject).strip() if row_subject is not None and str(row_subject).strip() else template.subject
    all_fields = merge_fields(subject_source, template.html_body)
    for field in all_fields:
        actual_header = normalized_headers.get(field.strip().casefold())
        if actual_header is not None and (values[actual_header] is None or not str(values[actual_header]).strip()):
            warnings.append(f"Mergefield {{{field}}} is blank")

    recipient_lists: dict[str, list[str]] = {}
    for header in ("TO:", "CC:", "BCC:"):
        actual_header = normalized_headers.get(header.casefold())
        if actual_header is None:
            errors.append(f"Required recipient header '{header}' is missing from the worksheet.")
            recipient_lists[header] = []
            continue
        addresses = recipient_addresses(values.get(actual_header))
        recipient_lists[header] = addresses
        if header == "TO:" and not addresses:
            errors.append("Recipient header 'TO:' must contain at least one email address.")
        for address in addresses:
            if not valid_email(address):
                warnings.append(f"Invalid {header} recipient address: {address}")

    def substitute(text: str, escape_values: bool) -> str:
        def replace(match: re.Match[str]) -> str:
            field = merge_field_name(match.group(1))
            if field is None:
                return match.group(0)
            actual_header = normalized_headers.get(field.strip().casefold())
            value = values.get(actual_header) if actual_header is not None else None
            if value is None or not str(value).strip():
                return ""
            rendered = str(value)
            return html.escape(rendered, quote=True) if escape_values else rendered
        return MERGE_FIELD.sub(replace, text)

    categories = ", ".join(category.strip() for category in template.categories.split(",") if category.strip())
    return RenderedMessage(
        row,
        recipient_lists["TO:"],
        recipient_lists["CC:"],
        recipient_lists["BCC:"],
        substitute(subject_source, False),
        substitute(template.html_body, True),
        errors,
        warnings,
        categories,
    )


def select_rows(rows: list[MergeRow], mode: str, start: int | None = None, end: int | None = None) -> list[MergeRow]:
    count = len(rows)
    mode = mode.casefold()
    if mode == "all":
        return list(rows)
    if mode == "one":
        if start is None or start < 1 or start > count:
            raise ValueError(f"Recipient number must be between 1 and {count}.")
        return [rows[start - 1]]
    if mode == "range":
        if start is None or end is None or start < 1 or end < 1 or start > count or end > count:
            raise ValueError(f"Range numbers must be between 1 and {count}.")
        if start > end:
            raise ValueError("Range start cannot be greater than range end.")
        return rows[start - 1:end]
    raise ValueError("Choose One, Range, or All recipients.")


def validate_attachments(paths: Iterable[Path]) -> list[str]:
    errors = []
    for path in paths:
        if not path.is_file():
            errors.append(f"Attachment does not exist or is not a file: {path}")
            continue
        try:
            with path.open("rb") as handle:
                handle.read(1)
        except OSError as exc:
            errors.append(f"Attachment cannot be accessed: {path} ({exc})")
    return errors


class Sender(Protocol):
    def send(self, account_name: str, message: RenderedMessage, attachments: list[Path]) -> str: ...


class OutlookSender:
    def send(self, account_name: str, message: RenderedMessage, attachments: list[Path], save_sent_folder: Any = None) -> str:
        """Submit one message; the return is SEND_ATTEMPTED, not delivery confirmation."""
        try:
            import win32com.client
        except ImportError as exc:
            raise RuntimeError("Outlook Classic sending requires pywin32. Install the dependencies from requirements.txt.") from exc

        outlook = win32com.client.Dispatch("Outlook.Application")
        session = outlook.Session
        account = next((item for index, item in enumerate(session.Accounts, start=1) if outlook_account_label(session, index) == account_name), None)
        if account is None:
            raise RuntimeError(f"The selected Outlook account '{account_name}' is not available.")
        mail = outlook.CreateItem(0)
        mail.SendUsingAccount = account
        if save_sent_folder is not None:
            mail.SaveSentMessageFolder = save_sent_folder
        mail.To = "; ".join(message.to_recipients)
        mail.CC = "; ".join(message.cc_recipients)
        mail.BCC = "; ".join(message.bcc_recipients)
        mail.Subject = message.subject
        mail.HTMLBody = message.html_body
        if message.categories:
            categories = [category.strip() for category in message.categories.split(",") if category.strip()]
            delimiter = ","
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                    delimiter = str(winreg.QueryValueEx(key, "sList")[0]) or ","
            except (ImportError, OSError):
                pass
            mail.Categories = delimiter.join(categories)
        for path in attachments:
            mail.Attachments.Add(str(path.resolve()))
        try:
            mail.Send()
        except Exception as exc:
            raise PendingSendError(str(exc)) from exc
        return "SEND_ATTEMPTED"


class PendingSendError(RuntimeError):
    """Outlook errored during Send; the message may still have been submitted."""


def submit_message(sender: Sender, account_name: str, message: RenderedMessage, attachments: list[Path], save_sent_folder: Any = None) -> tuple[str, str]:
    """Submit a valid message once and return an evidence-based outcome and detail."""
    if message.errors:
        return "BLOCKED_VALIDATION", "; ".join(message.errors)
    try:
        if save_sent_folder is None:
            outcome = sender.send(account_name, message, attachments)
        else:
            outcome = sender.send(account_name, message, attachments, save_sent_folder)
        return outcome, "Outlook Send method returned; delivery is not confirmed."
    except PendingSendError as exc:
        return "PENDING_RECONCILIATION", str(exc)
    except Exception as exc:
        return "FAILED_SEND", str(exc)


def outlook_account_label(session: Any, selected_index: int) -> str:
    """Return a stable, disambiguated label for an account in this Outlook session."""
    accounts = list(session.Accounts)
    bases = []
    for account in accounts:
        name = str(account.DisplayName)
        try:
            address = str(account.SmtpAddress).strip()
        except Exception:
            address = ""
        bases.append(f"{name} <{address}>" if address else name)
    label = bases[selected_index - 1]
    if bases.count(label) > 1:
        return f"{label} [account {selected_index}]"
    return label


def write_results(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["timestamp", "eligible_record", "excel_row", "template", "recipient", "outcome", "details"]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)



def write_outbound_record(path: Path, record: dict[str, Any]) -> None:
    """Append one row immediately for one individual Outlook send attempt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "timestamp",
        "eligible_record",
        "excel_row",
        "template",
        "recipient",
        "outcome",
        "details",
        "outlook_folder",
        "subject",
    ]
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8-sig" if needs_header else "utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        if needs_header:
            writer.writeheader()
        writer.writerow(record)




def result_record(
    eligible_number: int | str,
    excel_row: int,
    template_name: str,
    recipient: str,
    outcome: str,
    details: str = "",
    subject: str = "",
) -> dict[str, Any]:
    return {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "eligible_record": eligible_number,
        "excel_row": excel_row,
        "template": template_name,
        "recipient": recipient,
        "outcome": outcome,
        "details": details,
        "subject": subject,
    }

