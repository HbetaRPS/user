
# =============================================================================
# GASPAR OS | EXCEL CASE VLOOKUP
# SCRIPT NAME: excel-case-vlookup.py
# SCRIPT VERSION: v1.2.0
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PYTHON: 3.10+
# UPDATE: v1.2.0 FAST ENGINE | single-pass Regex + lean report writer
# =============================================================================


# =============================================================================
# -- IMPORTS
# =============================================================================

import os
import sys
import re
import json
import time
import queue
import zipfile
import threading
import tkinter as tk

from pathlib import Path
from datetime import datetime
from numbers import Integral, Real
from tkinter import filedialog, messagebox


# =============================================================================
# -- CONFIGURATION
# =============================================================================

SCRIPT_NAME = "excel-case-vlookup.py"
SCRIPT_VERSION = "v1.2.0"

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

GRID_ROWS = 100

EXCEL_EXTENSIONS = {
    ".xlsx",
    ".xlsm",
    ".xls",
}

HEADER_ALIASES = {
    "case id",
    "case id*",
    "case id**",
    "caso id",
    "caso id*",
    "caso id**",
    "encontrar",
}

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_ROOT = BASE_DIR / "excel-case-vlookup-cache"

PREFERENCE_FILE = (
    OUTPUT_ROOT / "excel-case-vlookup.preferences.json"
)

OUTPUT_ROOT.mkdir(
    parents=True,
    exist_ok=True
)


# =============================================================================
# -- DEPENDENCIES
# =============================================================================

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10 or newer is required.")

try:
    import customtkinter as ctk

    from openpyxl import Workbook, load_workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    import xlrd

except Exception as error:
    error_root = tk.Tk()
    error_root.withdraw()
    messagebox.showerror(
        "Initialization Error",
        f"{SCRIPT_NAME} | {SCRIPT_VERSION}\n\n{error}\n\n"
        "Install dependencies with:\n"
        "py -3.13 -m pip install customtkinter openpyxl xlrd",
        parent=error_root
    )
    error_root.destroy()
    raise SystemExit(1)


# =============================================================================
# -- REPORT STYLES
# =============================================================================

REPORT_HEADER_FONT = Font(
    name="Segoe UI",
    bold=True,
    color="FFFFFF",
    size=10
)

REPORT_HEADER_FILL = PatternFill(
    "solid",
    fgColor="193F5C"
)

REPORT_HEADER_ALIGNMENT = Alignment(
    horizontal="center",
    vertical="center"
)


# =============================================================================
# -- PREFERENCES
# =============================================================================

def load_preferences():

    defaults = {
        "appearance_mode": "System",
        "search_folder": "",
        "unique_files_only": False,
        "partial_search": False,
    }

    try:

        if PREFERENCE_FILE.exists():

            with open(
                PREFERENCE_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                saved = json.load(file)

            for key in defaults:
                if key in saved:
                    defaults[key] = saved[key]

    except Exception:
        pass

    if defaults["appearance_mode"] not in (
        "System", "Light", "Dark"
    ):
        defaults["appearance_mode"] = "System"

    return defaults


preferences = load_preferences()


def save_preferences():

    try:

        data = {
            "appearance_mode": appearance_mode_var.get(),
            "search_folder": search_folder_var.get(),
            "unique_files_only": unique_files_var.get(),
            "partial_search": partial_search_var.get(),
        }

        temporary = PREFERENCE_FILE.with_suffix(".tmp")

        with open(
            temporary,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(data, file, indent=4)

        temporary.replace(PREFERENCE_FILE)

    except Exception:
        pass


# =============================================================================
# -- APPLICATION STATE
# =============================================================================

ctk.set_appearance_mode(
    preferences["appearance_mode"]
)

ctk.set_default_color_theme("blue")

root = ctk.CTk()

screen_width = root.winfo_screenwidth()
screen_height = root.winfo_screenheight()

window_width = min(1050, int(screen_width * 0.94))
window_height = min(900, int(screen_height * 0.92))

root.title(
    f"GASPAR OS | EXCEL CASE VLOOKUP | {SCRIPT_VERSION}"
)

root.geometry(
    f"{window_width}x{window_height}"
)

root.minsize(760, 620)

appearance_mode_var = tk.StringVar(
    master=root,
    value=preferences["appearance_mode"]
)

search_folder_var = tk.StringVar(
    master=root,
    value=preferences["search_folder"]
)

unique_files_var = tk.BooleanVar(
    master=root,
    value=preferences["unique_files_only"]
)

partial_search_var = tk.BooleanVar(
    master=root,
    value=preferences["partial_search"]
)

status_var = tk.StringVar(
    master=root,
    value="Ready."
)

progress_var = tk.DoubleVar(
    master=root,
    value=0
)

grid_entries = []
grid_row_frames = []
grid_row_labels = []
entry_to_index = {}

selection_start = None
selection_end = None
selection_active = False
drag_selecting = False

processing = False
worker_thread = None

event_queue = queue.Queue()
cancel_event = threading.Event()


# =============================================================================
# -- THEME
# =============================================================================

FONT_FAMILY = "Segoe UI"

TITLE_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=11,
    weight="bold"
)

SECTION_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=12,
    weight="bold"
)

BODY_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=11
)

SMALL_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=10
)

BUTTON_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=13,
    weight="bold"
)


# =============================================================================
# -- GENERAL UTILITIES
# =============================================================================

def update_status(text):
    status_var.set(text)


def set_controls_enabled(enabled):

    state = "normal" if enabled else "disabled"

    for widget in (
        run_button,
        browse_button,
        unique_checkbox,
        partial_checkbox
    ):
        widget.configure(state=state)

    for entry in grid_entries:
        entry.configure(state=state)


def on_appearance_changed(mode):

    ctk.set_appearance_mode(mode)

    refresh_grid_appearance()
    save_preferences()


def on_preference_changed():
    save_preferences()


# =============================================================================
# -- GRID DATA AND APPEARANCE
# =============================================================================

def get_grid_values():

    return [
        entry.get().strip()
        for entry in grid_entries
    ]


def grid_colors():

    if ctk.get_appearance_mode() == "Dark":

        return {
            "even": "#202B38",
            "odd": "#263342",
            "selected": "#254B70",
            "muted": "#A5B3C0",
        }

    return {
        "even": "#FFFFFF",
        "odd": "#F3F6FA",
        "selected": "#DCEBFA",
        "muted": "#718292",
    }


def refresh_grid_appearance():

    colors = grid_colors()

    for index, frame in enumerate(grid_row_frames):

        selected = (
            selection_active
            and selection_start is not None
            and min(selection_start, selection_end)
            <= index
            <= max(selection_start, selection_end)
        )

        background = (
            colors["selected"]
            if selected
            else colors["odd"] if index % 2 else colors["even"]
        )

        frame.configure(fg_color=background)

        grid_row_labels[index].configure(
            text_color=colors["muted"]
        )


# =============================================================================
# -- GRID SELECTION
# =============================================================================

def select_grid_range(first, last):

    global selection_start, selection_end, selection_active

    selection_start = max(0, min(first, GRID_ROWS - 1))
    selection_end = max(0, min(last, GRID_ROWS - 1))

    selection_active = True

    refresh_grid_appearance()

    update_status(
        f"Selected rows "
        f"{min(first, last) + 1:02d} - "
        f"{max(first, last) + 1:02d}"
    )


def start_grid_drag(event, index):

    global selection_start, selection_end
    global selection_active, drag_selecting

    selection_start = index
    selection_end = index

    selection_active = False
    drag_selecting = False

    refresh_grid_appearance()


def global_drag_motion(event):

    global drag_selecting

    if selection_start is None:
        return

    if not event.state & 0x0100:
        return

    try:

        top = grid_scroll.winfo_rooty()
        bottom = top + grid_scroll.winfo_height()

        if not top <= event.y_root <= bottom:
            return

    except Exception:
        return

    candidates = []

    for index, entry in enumerate(grid_entries):

        center_y = (
            entry.winfo_rooty()
            + entry.winfo_height() / 2
        )

        candidates.append(
            (abs(event.y_root - center_y), index)
        )

    if not candidates:
        return

    target = min(candidates)[1]

    if target != selection_start:

        drag_selecting = True

        select_grid_range(
            selection_start,
            target
        )


def global_drag_release(event):

    global selection_active, drag_selecting

    if drag_selecting:
        selection_active = True
    else:
        selection_active = False

    drag_selecting = False

    refresh_grid_appearance()


def clear_grid_selection():

    global selection_start, selection_end
    global selection_active, drag_selecting

    selection_start = None
    selection_end = None

    selection_active = False
    drag_selecting = False

    refresh_grid_appearance()


# =============================================================================
# -- GRID COPY / PASTE
# =============================================================================

def get_selected_grid_text():

    if not selection_active:
        return None

    if selection_start is None or selection_end is None:
        return None

    low = min(selection_start, selection_end)
    high = max(selection_start, selection_end)

    return "\r\n".join(
        grid_entries[index].get()
        for index in range(low, high + 1)
    )


def copy_selected(event=None):

    selected = get_selected_grid_text()

    if selected is None:

        widget = root.focus_get()

        try:
            selected = widget.selection_get()
        except Exception:
            return "break"

    root.clipboard_clear()
    root.clipboard_append(selected)

    update_status("Copied to clipboard.")

    return "break"


def copy_all():

    root.clipboard_clear()

    root.clipboard_append(
        "\r\n".join(get_grid_values())
    )

    update_status("Entire grid copied.")


def paste_grid(event=None):

    try:
        clipboard = root.clipboard_get()
    except Exception:
        return "break"

    clipboard = (
        clipboard
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )

    lines = clipboard.split("\n")

    widget = root.focus_get()

    start_index = entry_to_index.get(widget, 0)

    if selection_active and selection_start is not None:
        start_index = min(selection_start, selection_end)

    clear_grid_selection()

    for offset, line in enumerate(lines):

        row = start_index + offset

        if row >= GRID_ROWS:
            break

        value = line.split("\t")[0].strip()

        entry = grid_entries[row]

        entry.delete(0, tk.END)
        entry.insert(0, value)

    update_status("Clipboard data pasted.")

    return "break"


def clear_selected_rows():

    if not selection_active:
        return

    low = min(selection_start, selection_end)
    high = max(selection_start, selection_end)

    for index in range(low, high + 1):
        grid_entries[index].delete(0, tk.END)

    clear_grid_selection()

    update_status("Selected rows cleared.")


def clear_grid():

    for entry in grid_entries:
        entry.delete(0, tk.END)

    clear_grid_selection()

    update_status("Grid cleared.")


# =============================================================================
# -- GRID CONTEXT MENU
# =============================================================================

context_menu = tk.Menu(
    root,
    tearoff=0,
    font=("Segoe UI", 9)
)

context_menu.add_command(
    label="Copy Selected Rows",
    command=copy_selected
)

context_menu.add_command(
    label="Copy Entire Grid",
    command=copy_all
)

context_menu.add_command(
    label="Paste",
    command=paste_grid
)

context_menu.add_separator()

context_menu.add_command(
    label="Clear Selected Rows",
    command=clear_selected_rows
)

context_menu.add_command(
    label="Clear Grid",
    command=clear_grid
)


def show_context_menu(event):

    try:
        event.widget.focus_set()
        context_menu.tk_popup(event.x_root, event.y_root)
    finally:
        context_menu.grab_release()



context_menu.add_command(
    label="Copy Entire Grid",
    command=copy_all
)

context_menu.add_command(
    label="Paste",
    command=paste_grid
)

context_menu.add_separator()

context_menu.add_command(
    label="Clear Selected Rows",
    command=clear_selected_rows
)

context_menu.add_command(
    label="Clear Grid",
    command=clear_grid
)


def show_context_menu(event):

    try:
        event.widget.focus_set()
        context_menu.tk_popup(event.x_root, event.y_root)
    finally:
        context_menu.grab_release()


# =============================================================================
# -- CASE ID NORMALIZATION
# =============================================================================

def cell_key(value):
    """Return (normalized_key, is_integral_numeric_cell)."""
    value_type = type(value)

    if value is None or value_type is bool:
        return None, False

    # Fast paths for the common Excel value types.
    if value_type is str:
        key = value.strip()
        return (key or None), False

    if value_type is int:
        return str(value), True

    if value_type is float:
        if value != value or value in (float("inf"), float("-inf")):
            return None, False
        if value.is_integer():
            return str(int(value)), True
        text = str(value).strip()
        return (text or None), False

    # Compatibility path for Decimal-like and numeric subclasses.
    if isinstance(value, bool):
        return None, False

    if isinstance(value, Integral):
        return str(int(value)), True

    if isinstance(value, Real):
        try:
            if value != value or value in (float("inf"), float("-inf")):
                return None, False
            if value.is_integer():
                return str(int(value)), True
        except (AttributeError, TypeError, ValueError, OverflowError):
            pass

    text = str(value).strip()
    return (text or None), False


def normalize_header(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().casefold())


def find_header_column(values):
    for index, value in enumerate(values):
        normalized = normalize_header(value)
        if normalized in HEADER_ALIASES:
            return index
        # Retain the permissive legacy recognition for descriptive headers.
        if "case id" in normalized or "caso id" in normalized:
            return index
        if "encontrar" in normalized:
            return index
    return None


# =============================================================================
# -- QUERY INDEX AND PARTIAL MATCHING
# =============================================================================

def build_query_index(queries):
    """Preserve repeated input rows: {CASE_ID: [input row numbers]}"""
    query_rows = {}
    for row_number, query in queries:
        query_rows.setdefault(query, []).append(row_number)
    return query_rows


def build_partial_patterns(query_rows):
    """Build one native Regex scanner plus a prefix index.

    Alternatives are ordered longest-first. At any text position the Regex
    engine therefore returns the longest matching query. Any other query that
    also matches at that exact position must be a prefix of that result; those
    prefixes are precomputed once and emitted as additional overlapping hits.
    This preserves all nested IDs while scanning the cell only once.
    """
    if not query_rows:
        return None, {}

    alternatives = sorted(query_rows, key=lambda item: (-len(item), item))
    expression = "(?=(" + "|".join(
        re.escape(item) for item in alternatives
    ) + "))"
    pattern = re.compile(expression)

    prefixes = {}
    for query in alternatives:
        found = []
        for end in range(1, len(query)):
            candidate = query[:end]
            if candidate in query_rows:
                found.append(candidate)
        prefixes[query] = tuple(found)

    return pattern, prefixes


def partial_hits(key, partial_engine):
    """Return all distinct partial hits, including nested and shifted IDs.

    Uses the compiled Regex scanner (not finditer) once per cell. Prefix
    overlaps are restored from the startup-built index. Result ordering
    remains compatible with the previous length-first matcher.
    """
    pattern, prefix_index = partial_engine
    if pattern is None:
        return ()

    scanner = pattern.scanner(key)
    positions = {}
    while True:
        match = scanner.search()
        if match is None:
            break
        query = match.group(1)
        position = match.start()
        previous = positions.get(query)
        if previous is None or position < previous:
            positions[query] = position
        for prefix in prefix_index[query]:
            previous = positions.get(prefix)
            if previous is None or position < previous:
                positions[prefix] = position

    if not positions:
        return ()
    return tuple(sorted(positions, key=lambda item: (len(item), positions[item])))


def is_canonical_numeric_query(query):
    """Preserve legacy numeric-cell partial-search semantics."""
    return bool(re.fullmatch(r"(0|[1-9]\d*)", query))


# =============================================================================
# -- EXCEL FILE DISCOVERY
# =============================================================================

def _is_windows_hidden(item):
    if os.name != "nt":
        return False
    try:
        return bool(item.stat(follow_symlinks=False).st_file_attributes & 2)
    except (OSError, AttributeError):
        return False


def discover_excel_files(search_folder):
    """Recursive scandir discovery; excludes hidden/temp/output items."""
    root_path = os.path.abspath(os.path.normpath(search_folder))
    output_path = os.path.normcase(os.path.abspath(str(OUTPUT_ROOT)))
    files = []
    stack = [root_path]

    while stack:
        if cancel_event.is_set():
            break
        current = stack.pop()
        try:
            with os.scandir(current) as iterator:
                for item in iterator:
                    if cancel_event.is_set():
                        break
                    name = item.name
                    if name.startswith((".", "~$")) or _is_windows_hidden(item):
                        continue
                    try:
                        if item.is_dir(follow_symlinks=False):
                            child_path = os.path.abspath(item.path)
                            normalized_child = os.path.normcase(child_path)
                            if (
                                normalized_child == output_path
                                or normalized_child.startswith(output_path + os.sep)
                            ):
                                continue
                            stack.append(child_path)
                        elif item.is_file(follow_symlinks=False):
                            if Path(name).suffix.lower() in EXCEL_EXTENSIONS:
                                files.append(Path(item.path))
                    except OSError:
                        continue
        except OSError:
            continue

    return sorted(files, key=lambda item: str(item).casefold())


# =============================================================================
# -- ZIP PREFILTER
# =============================================================================

def prefilter_safe_identifiers(query_rows):
    """Only enable byte prefiltering when literal UTF-8 matching is safe."""
    for query in query_rows:
        if not query or not query.isascii() or not query.isprintable():
            return False
        if any(character in query for character in '&<>"\''):
            return False
    return True


def build_zip_prefilter(query_rows):
    """Encode identifiers once and reuse them across all workbook scans."""
    if not query_rows or not prefilter_safe_identifiers(query_rows):
        return None
    encoded = tuple(query.encode("ascii") for query in query_rows)
    return encoded, max(map(len, encoded))


RICH_TEXT_RUN_PATTERN = re.compile(rb"<(?:[A-Za-z_][A-Za-z0-9_.-]*:)?r(?:\s|>)")
ZIP_PREFILTER_MIN_SIZE = 1024 * 1024
ZIP_PREFILTER_MAX_QUERIES = 100


def zip_member_contains_any(archive, member_name, prefilter):
    """Chunked ZIP scan; None requests safe fallback to workbook parsing."""
    needles, max_query_length = prefilter
    overlap = max(16, max_query_length - 1)
    tail = b""
    with archive.open(member_name, "r") as stream:
        first_chunk = True
        while True:
            if cancel_event.is_set():
                return None
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            if first_chunk:
                first_chunk = False
                # UTF-16 XML cannot be safely searched using ASCII byte needles.
                if chunk.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in chunk[:256]:
                    return None
            data = tail + chunk
            # Rich strings may split a cell's visible text across XML runs.
            # Namespaced XML is conservatively delegated to openpyxl as well.
            if (
                RICH_TEXT_RUN_PATTERN.search(data)
                or b"xmlns:" in data
            ):
                return None
            # bytes containment runs in C and benchmarks faster than a large
            # alternation Regex for this many short identifiers.
            if any(needle in data for needle in needles):
                return True
            tail = data[-overlap:] if overlap else b""
    return False


def zip_prefilter_file(file_path, query_rows, prefilter=None):
    """True=possible hit, False=no hit, None=unsafe/error/cancelled fallback."""
    if prefilter is None:
        prefilter = build_zip_prefilter(query_rows)
    if prefilter is None:
        return None
    try:
        with zipfile.ZipFile(file_path, "r") as archive:
            members = [
                item.filename for item in archive.infolist()
                if (
                    item.filename == "xl/sharedStrings.xml"
                    or (
                        item.filename.startswith("xl/worksheets/")
                        and item.filename.endswith(".xml")
                    )
                )
            ]
            for member in members:
                if cancel_event.is_set():
                    return None
                result = zip_member_contains_any(archive, member, prefilter)
                if result is None:
                    return None
                if result:
                    return True
        return False
    except Exception:
        return None


# =============================================================================
# -- HEADER DETECTION
# =============================================================================

def find_openpyxl_header(worksheet, limit=50):
    """Reset read-only row bounds while retaining the declared column span."""
    declared_max_column = worksheet.max_column or 1
    worksheet.reset_dimensions()
    max_column = max(1, min(declared_max_column, 16384))
    for row_number, values in enumerate(
        worksheet.iter_rows(
            min_row=1, max_row=limit, max_col=max_column, values_only=True
        ),
        start=1
    ):
        column = find_header_column(values)
        if column is not None:
            return row_number, column + 1
    return None, None


def find_xlrd_header(worksheet, limit=50):
    maximum = min(worksheet.nrows, limit)
    for row_number in range(maximum):
        column = find_header_column(worksheet.row_values(row_number))
        if column is not None:
            return row_number, column
    return None, None


# =============================================================================
# -- EXCEL CELL ADDRESS
# =============================================================================

def get_xls_cell_address(row_number, column_number):

    number = column_number + 1
    letters = ""

    while number:

        number, remainder = divmod(number - 1, 26)

        letters = chr(65 + remainder) + letters

    return f"{letters}{row_number + 1}"


def get_xlsx_cell_address(row_number, column_number):

    return (
        get_column_letter(column_number)
        + str(row_number)
    )


# =============================================================================
# -- REPORT CONFIGURATION
# =============================================================================

REPORT_HEADERS = [
    "SEARCH ROW",
    "CASE ID",
    "FILE NAME",
    "FILE PATH",
    "WORKSHEET",
    "CELL ADDRESS",
    "CELL VALUE",
    "MATCH TYPE",
    "ROW",
    "COLUMN",
    "STATUS",
    "DETAILS",
]

REPORT_WIDTHS = [
    13,
    22,
    38,
    75,
    28,
    16,
    28,
    18,
    12,
    12,
    16,
    55,
]


def styled_write_only_cell(worksheet, value, header=False):

    cell = WriteOnlyCell(
        worksheet,
        value=value
    )

    if header:

        cell.font = REPORT_HEADER_FONT
        cell.fill = REPORT_HEADER_FILL
        cell.alignment = REPORT_HEADER_ALIGNMENT


    return cell


REPORT_RECORD_COUNT = 0


def append_report_header(worksheet):
    worksheet.append([
        styled_write_only_cell(worksheet, value, True)
        for value in REPORT_HEADERS
    ])


def append_report_record(worksheet, record):
    """Append raw values; style only the header to avoid per-cell objects."""
    global REPORT_RECORD_COUNT
    worksheet.append(record)
    REPORT_RECORD_COUNT += 1


# =============================================================================
# -- SUMMARY WORKSHEET
# =============================================================================

def create_summary_sheet(
    workbook,
    settings,
    statistics,
    processing_time
):

    sheet = workbook.create_sheet(
        title="SUMMARY"
    )

    sheet.column_dimensions["A"].width = 32
    sheet.column_dimensions["B"].width = 85

    sheet.append([
        styled_write_only_cell(
            sheet,
            "GASPAR OS | CASE SEARCH SUMMARY",
            True
        )
    ])

    summary = [
        ("SCRIPT NAME", SCRIPT_NAME),
        ("SCRIPT VERSION", SCRIPT_VERSION),
        (
            "GENERATED DATETIME",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ),
        ("SEARCH FOLDER", settings["search_folder"]),
        ("TOTAL CASE IDS", statistics["total_case_ids"]),
        ("TOTAL MATCHES", statistics["total_matches"]),
        ("FILES SCANNED", statistics["files_scanned"]),
        (
            "FILES SKIPPED (PREFILTER)",
            statistics["files_skipped_prefilter"]
        ),
        (
            "WORKSHEETS SCANNED",
            statistics["worksheets_scanned"]
        ),
        ("ERRORS", statistics["errors"]),
        (
            "PROCESSING TIME",
            f"{processing_time:.2f} seconds"
        ),
        (
            "UNIQUE FILES ONLY",
            "ON" if settings["unique_files_only"] else "OFF"
        ),
        (
            "PARTIAL SEARCH",
            "ON" if settings["partial_search"] else "OFF"
        ),
        (
            "PREFILTER NOTE",
            "Only XLSX/XLSM files >= 1 MiB are prefiltered; uncertain cases fall back to workbook parsing."
        ),
        ("TIME | FILE DISCOVERY", f"{statistics.get('stage_times', {}).get('discovery', 0.0):.3f} seconds"),
        ("TIME | ZIP PREFILTER", f"{statistics.get('stage_times', {}).get('prefilter', 0.0):.3f} seconds"),
        ("TIME | WORKBOOK PROCESSING", f"{statistics.get('stage_times', {}).get('workbook_processing', 0.0):.3f} seconds"),
    ]

    for label, value in summary:

        sheet.append([label, value])

    return sheet


# =============================================================================
# -- REPORT RECORDS
# =============================================================================

def build_match_record(
    search_row,
    case_id,
    file_path,
    worksheet_name,
    cell_address,
    cell_value,
    match_type,
    row_number,
    column_number
):

    return [
        search_row,
        case_id,
        file_path.name,
        str(file_path),
        worksheet_name,
        cell_address,
        str(cell_value),
        match_type,
        row_number,
        column_number,
        "FOUND",
        "",
    ]


def build_not_found_record(search_row, case_id):

    return [
        search_row,
        case_id,
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "NOT FOUND",
        "No matching CASE ID found.",
    ]


def build_error_record(
    search_row,
    case_id,
    file_path,
    worksheet_name,
    details
):

    return [
        search_row,
        case_id,
        file_path.name if file_path else "",
        str(file_path) if file_path else "",
        worksheet_name or "",
        "",
        "",
        "",
        "",
        "",
        "ERROR",
        str(details)[:1000],
    ]


# =============================================================================
# -- MATCH RECORD EMISSION
# =============================================================================

def emit_matches(
    case_ids,
    numeric_cell,
    value,
    row_number,
    column_number,
    cell_address,
    file_path,
    worksheet_name,
    query_rows,
    settings,
    statistics,
    matched_ids,
    file_found_ids,
    report_sheet
):
    match_type = "EXACT NUMBER" if numeric_cell else "EXACT TEXT"
    for case_id in case_ids:
        if settings["unique_files_only"] and case_id in file_found_ids:
            continue
        file_found_ids.add(case_id)
        matched_ids.add(case_id)
        for search_row in query_rows[case_id]:
            append_report_record(
                report_sheet,
                build_match_record(
                    search_row, case_id, file_path, worksheet_name,
                    cell_address, value, match_type, row_number, column_number
                )
            )
            statistics["total_matches"] += 1


def _append_incident_error(report_sheet, query_rows, file_path, worksheet_name, error):
    case_id, search_rows = next(iter(query_rows.items()))
    append_report_record(
        report_sheet,
        build_error_record(
            search_rows[0], case_id, file_path, worksheet_name,
            f"{type(error).__name__}: {error}"
        )
    )


# =============================================================================
# -- OPENPYXL WORKBOOK PROCESSOR
# =============================================================================

def process_openpyxl_file(


    file_path,
    query_rows,
    partial_engine,
    report_sheet,
    settings,
    statistics,
    matched_ids
):
    workbook = None
    file_found_ids = set()  # One set per workbook, shared by all worksheets.
    total_queries = len(query_rows)
    try:
        workbook = load_workbook(
            file_path, read_only=True, data_only=True, keep_links=False
        )
        for worksheet in workbook.worksheets:
            if cancel_event.is_set():
                return
            if settings["unique_files_only"] and len(file_found_ids) == total_queries:
                break
            statistics["worksheets_scanned"] += 1
            sheet_name = worksheet.title
            try:
                header_row, target_column = find_openpyxl_header(worksheet)
                if target_column is None:
                    continue
                column_letter = get_column_letter(target_column)
                row_counter = 0
                for row_number, values in enumerate(
                    worksheet.iter_rows(
                        min_row=header_row + 1,
                        min_col=target_column,
                        max_col=target_column,
                        values_only=True
                    ),
                    start=header_row + 1
                ):
                    row_counter += 1
                    if row_counter % 1000 == 0 and cancel_event.is_set():
                        return
                    value = values[0]
                    key, numeric_cell = cell_key(value)
                    if key is None:
                        continue
                    if settings["partial_search"]:
                        hits = partial_hits(key, partial_engine)
                        if numeric_cell:
                            hits = tuple(
                                case_id for case_id in hits
                                if is_canonical_numeric_query(case_id)
                            )
                        if not hits:
                            continue
                    else:
                        if key not in query_rows:
                            continue
                        hits = (key,)
                    address = f"{column_letter}{row_number}"
                    emit_matches(
                        hits, numeric_cell, value, row_number, target_column,
                        address, file_path, sheet_name, query_rows, settings,
                        statistics, matched_ids, file_found_ids, report_sheet
                    )
                    if settings["unique_files_only"] and len(file_found_ids) == total_queries:
                        break
            except Exception as error:
                statistics["errors"] += 1
                _append_incident_error(report_sheet, query_rows, file_path, sheet_name, error)
    finally:
        if workbook is not None:
            try:
                workbook.close()
            except Exception:
                pass


# =============================================================================
# -- XLRD WORKBOOK PROCESSOR
# =============================================================================

def process_xlrd_file(
    file_path,
    query_rows,
    partial_engine,
    report_sheet,
    settings,
    statistics,
    matched_ids
):
    workbook = None
    file_found_ids = set()  # One set per workbook, shared by all worksheets.
    total_queries = len(query_rows)
    try:
        workbook = xlrd.open_workbook(str(file_path), on_demand=True)
        for worksheet in workbook.sheets():
            if cancel_event.is_set():
                return
            if settings["unique_files_only"] and len(file_found_ids) == total_queries:
                break
            statistics["worksheets_scanned"] += 1
            sheet_name = worksheet.name
            try:
                header_row, target_column = find_xlrd_header(worksheet)
                if target_column is None:
                    continue
                row_counter = 0
                column_letter = get_xls_cell_address(0, target_column)[:-1]
                for row_number in range(header_row + 1, worksheet.nrows):
                    row_counter += 1
                    if row_counter % 1000 == 0 and cancel_event.is_set():
                        return
                    cell_type = worksheet.cell_type(row_number, target_column)
                    if cell_type in (
                        xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR
                    ):
                        continue
                    value = worksheet.cell_value(row_number, target_column)
                    key, numeric_cell = cell_key(value)
                    if key is None:
                        continue
                    if settings["partial_search"]:
                        hits = partial_hits(key, partial_engine)
                        if numeric_cell:
                            hits = tuple(
                                case_id for case_id in hits
                                if is_canonical_numeric_query(case_id)
                            )
                        if not hits:
                            continue
                    else:
                        if key not in query_rows:
                            continue
                        hits = (key,)
                    address = f"{column_letter}{row_number + 1}"
                    emit_matches(
                        hits, numeric_cell, value, row_number + 1,
                        target_column + 1, address, file_path, sheet_name,
                        query_rows, settings, statistics, matched_ids,
                        file_found_ids, report_sheet
                    )
                    if settings["unique_files_only"] and len(file_found_ids) == total_queries:
                        break
            except Exception as error:
                statistics["errors"] += 1
                _append_incident_error(report_sheet, query_rows, file_path, sheet_name, error)
    finally:
        if workbook is not None:
            try:
                workbook.release_resources()
            except Exception:
                pass


# =============================================================================
# -- REPORT FINALIZATION
# =============================================================================

def finalize_report(
    workbook,
    report_sheet,
    output_folder,
    settings,
    statistics,
    processing_time,
    report_record_count
):
    report_sheet.auto_filter.ref = f"A1:L{max(1, report_record_count + 1)}"
    report_sheet.sheet_view.showGridLines = False
    create_summary_sheet(workbook, settings, statistics, processing_time)
    report_path = output_folder / (
        "case-search-report_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".xlsx"
    )
    temporary_path = report_path.with_name(report_path.stem + ".tmp.xlsx")
    workbook.save(temporary_path)
    verification = load_workbook(temporary_path, read_only=True, data_only=True)
    try:
        if "CASE SEARCH REPORT" not in verification.sheetnames or "SUMMARY" not in verification.sheetnames:
            raise RuntimeError("Report validation failed.")
    finally:
        verification.close()
    temporary_path.replace(report_path)
    return report_path


# =============================================================================
# -- MAIN SEARCH ENGINE
# =============================================================================

def execute_search(search_folder, queries, unique_files_only, partial_search):
    start_time = time.perf_counter()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_folder = OUTPUT_ROOT / f"CASE_SEARCH_{timestamp}"
    output_folder.mkdir(parents=True, exist_ok=False)
    settings = {
        "search_folder": str(search_folder),
        "unique_files_only": unique_files_only,
        "partial_search": partial_search,
    }
    statistics = {
        "total_case_ids": len(queries),
        "total_matches": 0,
        "files_scanned": 0,
        "files_skipped_prefilter": 0,
        "worksheets_scanned": 0,
        "errors": 0,
    }
    query_rows = build_query_index(queries)
    partial_engine = build_partial_patterns(query_rows) if partial_search else (None, {})
    zip_prefilter = build_zip_prefilter(query_rows)
    global REPORT_RECORD_COUNT
    REPORT_RECORD_COUNT = 0
    stage_times = {
        "discovery": 0.0,
        "prefilter": 0.0,
        "workbook_processing": 0.0,
        "report_save": 0.0,
    }
    matched_ids = set()
    workbook = Workbook(write_only=True)
    report_sheet = workbook.create_sheet(title="CASE SEARCH REPORT")
    # Write-only sheet settings must be established before the first append.
    for index, width in enumerate(REPORT_WIDTHS, start=1):
        report_sheet.column_dimensions[get_column_letter(index)].width = width
    report_sheet.freeze_panes = "A2"
    append_report_header(report_sheet)

    try:
        event_queue.put(("status", "Indexing Excel files..."))
        stage_start = time.perf_counter()
        excel_files = discover_excel_files(search_folder)
        stage_times["discovery"] = time.perf_counter() - stage_start
        total_files = len(excel_files)
        if total_files == 0:
            if cancel_event.is_set():
                total_files = 0
            else:
                raise RuntimeError("No compatible Excel files were found.")
        event_queue.put(("status", f"Found {total_files:,} Excel files."))

        for file_number, file_path in enumerate(excel_files, start=1):
            if cancel_event.is_set():
                break
            statistics["files_scanned"] += 1
            skipped = False
            suffix = file_path.suffix.lower()
            if (
                suffix in (".xlsx", ".xlsm")
                and zip_prefilter is not None
                and len(query_rows) <= ZIP_PREFILTER_MAX_QUERIES
            ):
                try:
                    file_size = file_path.stat().st_size
                except OSError:
                    file_size = 0
                if file_size >= ZIP_PREFILTER_MIN_SIZE:
                    stage_start = time.perf_counter()
                    prefilter_result = zip_prefilter_file(
                        file_path, query_rows, zip_prefilter
                    )
                    stage_times["prefilter"] += time.perf_counter() - stage_start
                    if prefilter_result is False:
                        statistics["files_skipped_prefilter"] += 1
                        skipped = True
            if not cancel_event.is_set() and not skipped:
                try:
                    stage_start = time.perf_counter()
                    if suffix in (".xlsx", ".xlsm"):
                        process_openpyxl_file(
                            file_path, query_rows, partial_engine, report_sheet,
                            settings, statistics, matched_ids
                        )
                    elif suffix == ".xls":
                        process_xlrd_file(
                            file_path, query_rows, partial_engine, report_sheet,
                            settings, statistics, matched_ids
                        )
                    stage_times["workbook_processing"] += time.perf_counter() - stage_start
                except Exception as error:
                    statistics["errors"] += 1
                    _append_incident_error(report_sheet, query_rows, file_path, "", error)

            # Progress is emitted after each file, including prefilter skips.
            event_queue.put((
                "progress",
                (file_number, max(1, total_files),
                 f"Scanned workbook {file_number:,} of {total_files:,}...")
            ))
            if file_number % 10 == 0 or file_number == total_files:
                event_queue.put(("status", f"Scanned {file_number:,} of {total_files:,} files."))

        # NOT FOUND is intentionally omitted for interrupted searches.
        if not cancel_event.is_set():
            for case_id, search_rows in query_rows.items():
                if case_id not in matched_ids:
                    for search_row in search_rows:
                        append_report_record(
                            report_sheet, build_not_found_record(search_row, case_id)
                        )

        event_queue.put(("status", "Generating report..."))


        processing_time = time.perf_counter() - start_time
        report_record_count = REPORT_RECORD_COUNT
        statistics["stage_times"] = stage_times
        stage_start = time.perf_counter()
        report_path = finalize_report(
            workbook, report_sheet, output_folder, settings, statistics,
            processing_time, report_record_count
        )
        stage_times["report_save"] = time.perf_counter() - stage_start
        event_queue.put((
            "completed",
            {
                "report_path": str(report_path),
                "output_folder": str(output_folder),
                "statistics": statistics,
                "processing_time": processing_time,
                "cancelled": cancel_event.is_set(),
            }
        ))
    except Exception as error:
        try:
            workbook.close()
        except Exception:
            pass
        event_queue.put(("error", str(error)))
    finally:
        try:
            workbook.close()
        except Exception:
            pass


# =============================================================================
# -- START SEARCH
# =============================================================================

def process_search():

    global processing, worker_thread

    if processing:
        return

    search_folder = search_folder_var.get().strip()

    if not search_folder:

        messagebox.showwarning(
            "Missing Folder",
            "Select an Excel search folder first.",
            parent=root
        )

        return

    search_path = Path(search_folder)

    if not search_path.is_dir():

        messagebox.showerror(
            "Invalid Folder",
            "The selected folder does not exist.",
            parent=root
        )

        return

    grid_values = get_grid_values()

    queries = [
        (row_number, value)
        for row_number, value in enumerate(
            grid_values,
            start=1
        )
        if value
    ]

    if not queries:

        messagebox.showwarning(
            "Empty Grid",
            "Enter at least one CASE ID.",
            parent=root
        )

        return

    if not messagebox.askyesno(
        "Confirm Search",
        (
            f"CASE IDs: {len(queries)}\n\n"
            f"Search folder:\n{search_path}\n\n"
            "Start the search?"
        ),
        parent=root
    ):
        return

    save_preferences()

    cancel_event.clear()

    while not event_queue.empty():

        try:
            event_queue.get_nowait()
        except queue.Empty:
            break

    processing = True

    progress_var.set(0)

    set_controls_enabled(False)

    cancel_button.configure(
        state="normal"
    )

    update_status("Preparing search...")

    worker_thread = threading.Thread(
        target=execute_search,
        args=(
            search_path,
            queries,
            unique_files_var.get(),
            partial_search_var.get(),
        ),
        daemon=True
    )

    worker_thread.start()

    root.after(
        150,
        poll_worker_events
    )


# =============================================================================
# -- CANCEL SEARCH
# =============================================================================

def cancel_search():

    if not processing:
        return

    cancel_event.set()

    cancel_button.configure(
        state="disabled"
    )

    update_status(
        "Cancellation requested. Finishing current operation..."
    )


# =============================================================================
# -- WORKER EVENT MONITOR
# =============================================================================

def poll_worker_events():

    global processing

    try:

        while True:

            event_type, payload = event_queue.get_nowait()

            if event_type == "status":

                update_status(payload)

            elif event_type == "progress":

                current, total, message = payload

                progress_var.set(current / total if total else 0)

                update_status(message)

            elif event_type == "completed":

                processing = False

                set_controls_enabled(True)

                cancel_button.configure(
                    state="disabled"
                )

                statistics = payload["statistics"]

                if payload["cancelled"]:

                    update_status(
                        "Search cancelled. Partial report generated."
                    )

                else:

                    progress_var.set(1)

                    update_status("Completed.")

                summary = (
                    f"{SCRIPT_NAME} | {SCRIPT_VERSION}\n\n"
                    f"CASE IDs: {statistics['total_case_ids']}\n"
                    f"Matches: {statistics['total_matches']:,}\n"
                    f"Files scanned: {statistics['files_scanned']:,}\n"
                    f"Files skipped (prefilter): "
                    f"{statistics['files_skipped_prefilter']:,}\n"
                    f"Worksheets scanned: "
                    f"{statistics['worksheets_scanned']:,}\n"
                    f"Errors: {statistics['errors']:,}\n"
                    f"Processing time: "
                    f"{payload['processing_time']:.2f} seconds\n"
                    f"Discovery: {statistics.get('stage_times', {}).get('discovery', 0.0):.2f}s | "
                    f"Prefilter: {statistics.get('stage_times', {}).get('prefilter', 0.0):.2f}s | "
                    f"Workbook processing: {statistics.get('stage_times', {}).get('workbook_processing', 0.0):.2f}s | "
                    f"Report save: {statistics.get('stage_times', {}).get('report_save', 0.0):.2f}s\n\n"
                    f"OUTPUT FOLDER:\n{payload['output_folder']}\n\n"
                    f"EXCEL REPORT:\n{payload['report_path']}"
                )

                messagebox.showinfo(
                    "Search Complete",
                    summary,
                    parent=root
                )

                try:
                    os.startfile(payload["output_folder"])
                except Exception:
                    pass

            elif event_type == "error":

                processing = False

                set_controls_enabled(True)

                cancel_button.configure(
                    state="disabled"
                )

                update_status("Search failed.")

                messagebox.showerror(
                    "CASE VLOOKUP Error",
                    payload,
                    parent=root
                )

    except queue.Empty:
        pass

    if processing:

        root.after(
            150,
            poll_worker_events
        )


# =============================================================================
# -- GRID EVENT BINDINGS
# =============================================================================

def bind_grid_events(entry, index):

    entry_to_index[entry] = index

    entry.bind(
        "<Button-1>",
        lambda event, i=index: start_grid_drag(event, i),
        add="+"
    )

    entry.bind(
        "<Button-3>",
        show_context_menu,
        add="+"
    )


# =============================================================================
# -- MAIN INTERFACE
# =============================================================================

main_frame = ctk.CTkFrame(


    root,
    fg_color="transparent"
)

main_frame.pack(
    fill="both",
    expand=True,
    padx=14,
    pady=9
)

main_frame.grid_columnconfigure(0, weight=1)
main_frame.grid_rowconfigure(3, weight=1)


# =============================================================================
# -- HEADER
# =============================================================================

header = ctk.CTkFrame(
    main_frame,
    fg_color="transparent"
)

header.grid(
    row=0,
    column=0,
    sticky="ew",
    pady=(0, 8)
)

header.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(
    header,
    text="EXCEL CASE VLOOKUP",
    font=TITLE_FONT,
    anchor="w"
).grid(
    row=0,
    column=0,
    sticky="w"
)

ctk.CTkLabel(
    header,
    text=f"GASPAR OS  |  {SCRIPT_VERSION}",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).grid(
    row=0,
    column=1,
    padx=(8, 12)
)

appearance_menu = ctk.CTkOptionMenu(
    header,
    variable=appearance_mode_var,
    values=["System", "Light", "Dark"],
    command=on_appearance_changed,
    width=105,
    height=27,
    font=SMALL_FONT
)

appearance_menu.grid(
    row=0,
    column=2
)


# =============================================================================
# -- SEARCH FOLDER PANEL
# =============================================================================

folder_panel = ctk.CTkFrame(
    main_frame,
    corner_radius=9
)

folder_panel.grid(
    row=1,
    column=0,
    sticky="ew",
    pady=(0, 8)
)

folder_row = ctk.CTkFrame(
    folder_panel,
    fg_color="transparent"
)

folder_row.pack(
    fill="x",
    padx=11,
    pady=9
)

ctk.CTkLabel(
    folder_row,
    text="SEARCH FOLDER",
    font=SMALL_FONT,
    width=105,
    anchor="w"
).pack(
    side="left",
    padx=(0, 7)
)

folder_entry = ctk.CTkEntry(
    folder_row,
    textvariable=search_folder_var,
    placeholder_text="Select the folder containing Excel workbooks...",
    height=32,
    font=BODY_FONT
)

folder_entry.pack(
    side="left",
    fill="x",
    expand=True,
    padx=(0, 7)
)


def browse_folder():

    folder = filedialog.askdirectory(
        title="Select Excel Search Folder",
        parent=root
    )

    if folder:

        search_folder_var.set(folder)

        save_preferences()

        update_status("Search folder selected.")


browse_button = ctk.CTkButton(
    folder_row,
    text="BROWSE",
    command=browse_folder,
    width=95,
    height=32,
    font=SMALL_FONT,
    fg_color="#245A81",
    hover_color="#193F5C"
)

browse_button.pack(
    side="right"
)


# =============================================================================
# -- SEARCH OPTIONS
# =============================================================================

options_panel = ctk.CTkFrame(
    main_frame,
    corner_radius=9
)

options_panel.grid(
    row=2,
    column=0,
    sticky="ew",
    pady=(0, 8)
)

options_row = ctk.CTkFrame(
    options_panel,
    fg_color="transparent"
)

options_row.pack(
    fill="x",
    padx=11,
    pady=8
)

unique_checkbox = ctk.CTkCheckBox(
    options_row,
    text="UNIQUE FILES ONLY",
    variable=unique_files_var,
    command=on_preference_changed,
    font=SMALL_FONT,
    checkbox_width=17,
    checkbox_height=17
)

unique_checkbox.pack(
    side="left",
    padx=(0, 24)
)

partial_checkbox = ctk.CTkCheckBox(
    options_row,
    text="PARTIAL SEARCH",
    variable=partial_search_var,
    command=on_preference_changed,
    font=SMALL_FONT,
    checkbox_width=17,
    checkbox_height=17
)

partial_checkbox.pack(
    side="left",
    padx=(0, 18)
)

ctk.CTkLabel(
    options_row,
    text="UNIQUE: First match per file  |  PARTIAL: ID contained in text",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).pack(
    side="right"
)


# =============================================================================
# -- INPUT GRID PANEL
# =============================================================================

grid_panel = ctk.CTkFrame(
    main_frame,
    corner_radius=9
)

grid_panel.grid(
    row=3,
    column=0,
    sticky="nsew",
    pady=(0, 8)
)

grid_panel.grid_columnconfigure(0, weight=1)
grid_panel.grid_rowconfigure(1, weight=1)

grid_header = ctk.CTkFrame(
    grid_panel,
    fg_color="transparent"
)

grid_header.grid(
    row=0,
    column=0,
    sticky="ew",
    padx=11,
    pady=(8, 5)
)

grid_header.grid_columnconfigure(1, weight=1)

ctk.CTkLabel(
    grid_header,
    text="ROW",
    font=SMALL_FONT,
    width=45
).grid(
    row=0,
    column=0
)

ctk.CTkLabel(
    grid_header,
    text="CASE ID",
    font=SMALL_FONT,
    anchor="w"
).grid(
    row=0,
    column=1,
    sticky="w"
)

ctk.CTkLabel(
    grid_header,
    text="INPUT  |  100 ROWS",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).grid(
    row=0,
    column=2,
    sticky="e"
)

grid_scroll = ctk.CTkScrollableFrame(
    grid_panel,
    corner_radius=5,
    fg_color="transparent"
)

grid_scroll.grid(
    row=1,
    column=0,
    sticky="nsew",
    padx=8,
    pady=(0, 7)
)

grid_scroll.grid_columnconfigure(1, weight=1)

for index in range(GRID_ROWS):

    row_frame = ctk.CTkFrame(
        grid_scroll,
        fg_color="transparent",
        corner_radius=3,
        height=29
    )

    row_frame.grid(
        row=index,
        column=0,
        columnspan=2,
        sticky="ew",
        pady=1
    )

    row_frame.grid_columnconfigure(1, weight=1)

    label = ctk.CTkLabel(
        row_frame,
        text=f"{index + 1:03d}",
        width=45,
        font=SMALL_FONT,
        text_color=("gray45", "gray65")
    )

    label.grid(
        row=0,
        column=0,
        padx=(4, 5)
    )

    entry = ctk.CTkEntry(
        row_frame,
        height=25,
        font=BODY_FONT,
        corner_radius=4,
        border_width=0,
        fg_color=("white", "#1E2935"),
        text_color=("gray15", "#E6EDF4")
    )

    entry.grid(
        row=0,
        column=1,
        sticky="ew",


        padx=(0, 4)
    )

    grid_entries.append(entry)
    grid_row_frames.append(row_frame)
    grid_row_labels.append(label)

    bind_grid_events(
        entry,
        index
    )


# =============================================================================
# -- GRID ACTIONS
# =============================================================================

grid_actions = ctk.CTkFrame(
    grid_panel,
    fg_color="transparent"
)

grid_actions.grid(
    row=2,
    column=0,
    sticky="ew",
    padx=11,
    pady=(0, 8)
)

ctk.CTkButton(
    grid_actions,
    text="COPY SELECTED",
    command=copy_selected,
    width=120,
    height=28,
    font=SMALL_FONT,
    fg_color="#526879",
    hover_color="#394D5D"
).pack(
    side="left",
    padx=(0, 5)
)

ctk.CTkButton(
    grid_actions,
    text="PASTE",
    command=paste_grid,
    width=85,
    height=28,
    font=SMALL_FONT
).pack(
    side="left",
    padx=5
)

ctk.CTkButton(
    grid_actions,
    text="CLEAR SELECTED",
    command=clear_selected_rows,
    width=120,
    height=28,
    font=SMALL_FONT,
    fg_color="#526879",
    hover_color="#394D5D"
).pack(
    side="left",
    padx=5
)

ctk.CTkButton(
    grid_actions,
    text="CLEAR GRID",
    command=clear_grid,
    width=95,
    height=28,
    font=SMALL_FONT,
    fg_color="#9B4D4D",
    hover_color="#773838"
).pack(
    side="right"
)


# =============================================================================
# -- EXECUTION CONTROLS
# =============================================================================

execution_panel = ctk.CTkFrame(
    main_frame,
    fg_color="transparent"
)

execution_panel.grid(
    row=4,
    column=0,
    sticky="ew",
    pady=(0, 6)
)

execution_panel.grid_columnconfigure(0, weight=1)

run_button = ctk.CTkButton(
    execution_panel,
    text="SEARCH CASE IDs",
    command=process_search,
    height=43,
    font=BUTTON_FONT,
    fg_color="#245A81",
    hover_color="#193F5C"
)

run_button.grid(
    row=0,
    column=0,
    sticky="ew",
    padx=(0, 5)
)

cancel_button = ctk.CTkButton(
    execution_panel,
    text="CANCEL",
    command=cancel_search,
    width=105,
    height=43,
    font=BUTTON_FONT,
    fg_color="#9B4D4D",
    hover_color="#773838",
    state="disabled"
)

cancel_button.grid(
    row=0,
    column=1,
    padx=(5, 0)
)


# =============================================================================
# -- PROGRESS BAR
# =============================================================================

progress_bar = ctk.CTkProgressBar(
    main_frame,
    variable=progress_var,
    height=7,
    progress_color="#245A81"
)

progress_bar.grid(
    row=5,
    column=0,
    sticky="ew",
    pady=(0, 6)
)


# =============================================================================
# -- STATUS BAR
# =============================================================================

status_frame = ctk.CTkFrame(
    main_frame,
    fg_color="transparent"
)

status_frame.grid(
    row=6,
    column=0,
    sticky="ew"
)

status_frame.grid_columnconfigure(1, weight=1)

ctk.CTkLabel(
    status_frame,
    text="●",
    text_color="#269B68",
    font=SMALL_FONT
).grid(
    row=0,
    column=0,
    padx=(2, 5)
)

ctk.CTkLabel(
    status_frame,
    textvariable=status_var,
    font=SMALL_FONT,
    text_color=("gray45", "gray65"),
    anchor="w"
).grid(
    row=0,
    column=1,
    sticky="ew"
)

ctk.CTkLabel(
    status_frame,
    text=SCRIPT_NAME,
    font=SMALL_FONT,
    text_color=("gray55", "gray55")
).grid(
    row=0,
    column=2,
    sticky="e"
)


# =============================================================================
# -- GLOBAL KEYBOARD EVENTS
# =============================================================================

root.bind_all(
    "<Control-c>",
    copy_selected,
    add="+"
)

root.bind_all(
    "<Control-C>",
    copy_selected,
    add="+"
)

root.bind_all(
    "<Control-v>",
    paste_grid,
    add="+"
)

root.bind_all(
    "<Control-V>",
    paste_grid,
    add="+"
)

root.bind_all(
    "<B1-Motion>",
    global_drag_motion,
    add="+"
)

root.bind_all(
    "<ButtonRelease-1>",
    global_drag_release,
    add="+"
)

root.bind_all(
    "<Control-a>",
    lambda event: copy_all(),
    add="+"
)


# =============================================================================
# -- SAFE CLOSE
# =============================================================================

def on_close():

    if processing:

        if not messagebox.askyesno(
            "Close Application",
            (
                "A search is currently running.\n\n"
                "Request cancellation and close the application?"
            ),
            parent=root
        ):
            return

        cancel_event.set()

        def wait_for_worker():

            if worker_thread and worker_thread.is_alive():

                root.after(
                    200,
                    wait_for_worker
                )

                return

            save_preferences()
            root.destroy()

        root.after(
            200,
            wait_for_worker
        )

        return

    save_preferences()

    root.destroy()


root.protocol(
    "WM_DELETE_WINDOW",
    on_close
)

root.after(
    100,
    lambda: update_status("Ready.")
)

root.mainloop()


# =============================================================================
# END OF SCRIPT
# GASPAR OS | EXCEL CASE VLOOKUP | v1.2.0
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# =============================================================================
