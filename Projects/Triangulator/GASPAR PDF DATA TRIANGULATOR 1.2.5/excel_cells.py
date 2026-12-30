"""Excel presentation boundary. Source values remain unchanged."""
import re
import json
from pathlib import Path

EXCEL_CELL_MAX_CHARS = 500
ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sanitize_excel_cell(value, diagnostics=None, *, document=None, worksheet=None, field=None,
                        max_chars=EXCEL_CELL_MAX_CHARS):
    if not isinstance(value, str):
        return value
    max_chars=min(EXCEL_CELL_MAX_CHARS,max(3,int(max_chars)))
    cleaned = ILLEGAL.sub("\ufffd", value)
    truncated = len(value) > max_chars
    rendered = cleaned[:max_chars-3] + "..." if truncated else cleaned
    if diagnostics is not None and truncated:
        diagnostics.append(dict(document=document, worksheet=worksheet, field=field,
                                original_length=len(value), rendered_length=len(rendered), truncated=True))
    return rendered


def write_diagnostics(destination, records):
    if records:
        Path(str(destination)+".truncation.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
