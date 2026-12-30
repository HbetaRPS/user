
# =============================================================================
# SCRIPT NAME: file-vlookup.py
# SCRIPT VERSION: v1.3.1
# PROJECT: GASPAR OS
#
# PURPOSE:
#   Find PDF files by filename and merge selected files into one master PDF.
#
# MODES:
#   COPY INDIVIDUAL PDFs:
#       OFF = Master PDF only.
#       ON  = Individual PDFs + Master PDF.
#
#   KEYWORD SEARCH:
#       OFF = Exact filename match, including extension.
#       ON  = Partial filename match.
#
# FEATURES:
#   - Modern CustomTkinter interface.
#   - Light / Dark / System appearance.
#   - 100-row Excel-compatible input grid.
#   - Mouse drag selection across rows.
#   - Copy, paste and clear operations.
#   - Recursive PDF discovery.
#   - Row-order PDF merging.
#   - Filename bookmarks.
#   - Excel processing report.
#   - Automatic dependency installation.
#   - Preferences stored beside this script.
#
# OUTPUT:
#   MASTER_COMBINED.pdf
#   Individual PDFs (optional)
#   file-vlookup-report.xlsx
#
# DEPENDENCIES:
#   customtkinter
#   pypdf
#   openpyxl
#
# =============================================================================


# =============================================================================
# -- IMPORTS
# =============================================================================

import os
import sys
import json
import shutil
import subprocess
import importlib.util
import tkinter as tk

from pathlib import Path
from datetime import datetime
from tkinter import filedialog, messagebox


# =============================================================================
# -- CONFIGURATION
# =============================================================================

SCRIPT_NAME = "file-vlookup.py"
SCRIPT_VERSION = "v1.3.1"

GRID_ROWS = 500


# =============================================================================
# -- DIRECTORY CONFIGURATION
# =============================================================================

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_ROOT = BASE_DIR / "file-vlookup-cache"

PREFERENCE_FILE = (
    OUTPUT_ROOT
    / "file-vlookup.preferences.json"
)

CUSTOMTKINTER_SOURCE = (
    BASE_DIR.parent
    / "03_SYSTEM"
    / "CustomTkinter-master"
)


# =============================================================================
# -- DIRECTORY INITIALIZATION
# =============================================================================

OUTPUT_ROOT.mkdir(
    parents=True,
    exist_ok=True
)


# =============================================================================
# -- DEPENDENCY CONFIGURATION
# =============================================================================

REQUIRED_PACKAGES = {
    "customtkinter": "customtkinter",
    "pypdf": "pypdf",
    "openpyxl": "openpyxl",
}

# =============================================================================
# -- DEPENDENCY INSTALLATION
# =============================================================================

def install_dependencies():

    if sys.version_info < (3, 9):

        raise RuntimeError(
            "Python 3.9 or newer is required."
        )

    if CUSTOMTKINTER_SOURCE.is_dir():

        sys.path.insert(
            0,
            str(CUSTOMTKINTER_SOURCE)
        )

    missing = []

    for module_name, package_name in REQUIRED_PACKAGES.items():

        if module_name == "customtkinter":

            try:
                import customtkinter
                continue
            except ImportError:
                pass

        if importlib.util.find_spec(module_name) is None:
            missing.append(package_name)

    if not missing:
        return

    # -------------------------------------------------------------------------
    # -- VERIFY PIP
    # -------------------------------------------------------------------------

    pip_check = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "--version",
        ],
        capture_output=True,
        text=True,
        creationflags=getattr(
            subprocess,
            "CREATE_NO_WINDOW",
            0
        ),
    )

    if pip_check.returncode != 0:

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "ensurepip",
                "--upgrade",
            ],
            capture_output=True,
            text=True,
            creationflags=getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0
            ),
        )

        if result.returncode != 0:

            raise RuntimeError(
                "Unable to initialize pip.\n\n"
                + result.stderr
            )

    # -------------------------------------------------------------------------
    # -- INSTALL
    # -------------------------------------------------------------------------

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--user",
            *missing,
        ],
        capture_output=True,
        text=True,
        creationflags=getattr(
            subprocess,
            "CREATE_NO_WINDOW",
            0
        ),
    )

    if result.returncode != 0:

        raise RuntimeError(
            "Dependency installation failed.\n\n"
            f"Packages: {', '.join(missing)}\n\n"
            f"{result.stderr[-3000:]}"
        )

    # -------------------------------------------------------------------------
    # -- VERIFY
    # -------------------------------------------------------------------------

    for module_name in REQUIRED_PACKAGES:

        if module_name == "customtkinter":

            try:
                import customtkinter
                continue
            except ImportError:
                pass

        if importlib.util.find_spec(module_name) is None:

            raise RuntimeError(
                f"Package verification failed: {module_name}"
            )


# =============================================================================
# -- INITIALIZE DEPENDENCIES
# =============================================================================

try:

    install_dependencies()

    import customtkinter as ctk

    from pypdf import PdfReader, PdfWriter

    from openpyxl import Workbook

    from openpyxl.styles import (
        Font,
        PatternFill,
        Alignment,
    )

except Exception as error:

    error_root = tk.Tk()
    error_root.withdraw()

    messagebox.showerror(
        "Initialization Error",
        f"{SCRIPT_NAME} | {SCRIPT_VERSION}\n\n"
        f"Unable to initialize the application.\n\n{error}",
        parent=error_root,
    )

    error_root.destroy()
    raise SystemExit(1)


# =============================================================================
# -- PREFERENCES
# =============================================================================

def load_preferences():

    defaults = {
        "copy_individual_pdfs": False,
        "keyword_search": False,
        "appearance_mode": "System",
    }

    try:

        if PREFERENCE_FILE.exists():

            with open(
                PREFERENCE_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                saved = json.load(file)

            defaults.update({
                "copy_individual_pdfs": bool(
                    saved.get("copy_individual_pdfs", False)
                ),
                "keyword_search": bool(
                    saved.get("keyword_search", False)
                ),
                "appearance_mode": saved.get(
                    "appearance_mode",
                    "System"
                ),
            })

    except Exception:
        pass

    if defaults["appearance_mode"] not in (
        "System",
        "Light",
        "Dark",
    ):
        defaults["appearance_mode"] = "System"

    return defaults


def save_preferences():

    try:

        preferences = {
            "copy_individual_pdfs": copy_individual_var.get(),
            "keyword_search": keyword_search_var.get(),
            "appearance_mode": appearance_mode_var.get(),
        }

        with open(
            PREFERENCE_FILE,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                preferences,
                file,
                indent=4
            )

    except Exception:
        pass


# =============================================================================
# -- APPLICATION STATE
# =============================================================================

preferences = load_preferences()

ctk.set_appearance_mode(
    preferences["appearance_mode"]
)

ctk.set_default_color_theme("blue")

root = ctk.CTk()

root.title(
    f"GASPAR OS | FILE VLOOKUP | {SCRIPT_VERSION}"
)

screen_width = root.winfo_screenwidth()
screen_height = root.winfo_screenheight()

window_width = min(1040, int(screen_width * 0.94))
window_height = min(960, int(screen_height * 0.94))

root.geometry(
    f"{window_width}x{window_height}"
)

root.minsize(800, 650)

copy_individual_var = tk.BooleanVar(
    master=root,
    value=preferences["copy_individual_pdfs"]
)

keyword_search_var = tk.BooleanVar(
    master=root,
    value=preferences["keyword_search"]
)

appearance_mode_var = tk.StringVar(
    master=root,
    value=preferences["appearance_mode"]
)

search_folder_var = tk.StringVar(
    master=root
)

status_var = tk.StringVar(
    master=root,
    value="Ready."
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
# -- COLOR SYSTEM
# =============================================================================

def grid_colors():

    if ctk.get_appearance_mode() == "Dark":

        return {
            "even": "#202B38",
            "odd": "#263342",
            "selected": "#254B70",
            "text": "#E6EDF4",
            "muted": "#A5B3C0",
        }

    return {
        "even": "#FFFFFF",
        "odd": "#F3F6FA",
        "selected": "#DCEBFA",
        "text": "#263746",
        "muted": "#718292",
    }


# =============================================================================
# -- GENERAL UI UTILITIES
# =============================================================================

def update_status(text):

    status_var.set(text)
    root.update_idletasks()


def set_controls_enabled(enabled):

    state = "normal" if enabled else "disabled"

    run_button.configure(state=state)
    browse_button.configure(state=state)


def on_preference_changed():

    save_preferences()


def on_appearance_mode_changed(mode):

    ctk.set_appearance_mode(mode)

    refresh_grid_appearance()
    save_preferences()


# =============================================================================
# -- FOLDER SELECTION
# =============================================================================

def browse_folder():

    folder = filedialog.askdirectory(
        title="Select PDF Search Folder",
        parent=root
    )

    if folder:

        search_folder_var.set(folder)

        update_status(
            "Search folder selected."
        )


# =============================================================================
# -- GRID DATA
# =============================================================================

def get_grid_values():

    return [
        entry.get().strip()
        for entry in grid_entries
    ]


# =============================================================================
# -- GRID APPEARANCE
# =============================================================================

def refresh_grid_appearance():

    colors = grid_colors()

    for index, row_frame in enumerate(grid_row_frames):

        if selection_active and selection_start is not None:

            low = min(selection_start, selection_end)
            high = max(selection_start, selection_end)

            if low <= index <= high:
                background = colors["selected"]
            else:
                background = (
                    colors["odd"]
                    if index % 2
                    else colors["even"]
                )

        else:

            background = (
                colors["odd"]
                if index % 2
                else colors["even"]
            )

        row_frame.configure(
            fg_color=background
        )

        grid_row_labels[index].configure(
            text_color=colors["muted"]
        )


# =============================================================================
# -- GRID SELECTION
# =============================================================================

def get_entry_index(widget):

    if widget in entry_to_index:
        return entry_to_index[widget]

    return None


def select_grid_range(first, last):

    global selection_start
    global selection_end
    global selection_active

    first = max(
        0,
        min(first, GRID_ROWS - 1)
    )

    last = max(
        0,
        min(last, GRID_ROWS - 1)
    )

    selection_start = first
    selection_end = last
    selection_active = True

    refresh_grid_appearance()

    low = min(first, last)
    high = max(first, last)

    update_status(
        f"Selected rows {low + 1:02d} - {high + 1:02d}"
    )


def clear_grid_selection():

    global selection_active
    global selection_start
    global selection_end
    global drag_selecting

    selection_active = False
    selection_start = None
    selection_end = None
    drag_selecting = False

    refresh_grid_appearance()


def start_grid_drag(event, index):

    global selection_start
    global selection_end
    global selection_active
    global drag_selecting

    selection_start = index
    selection_end = index

    selection_active = False
    drag_selecting = False

    refresh_grid_appearance()

    return None


def get_row_at_screen_y(screen_y):

    """
    Find the closest visible grid row.

    This allows drag selection to continue across the gaps
    between entries and row containers.
    """

    candidates = []

    for index, entry in enumerate(grid_entries):

        try:

            center_y = (
                entry.winfo_rooty()
                + entry.winfo_height() / 2
            )

            candidates.append(
                (abs(screen_y - center_y), index)
            )

        except Exception:
            continue

    if not candidates:
        return None

    # Ignore mouse positions outside the visible grid.
    try:

        top = grid_scroll.winfo_rooty()
        bottom = top + grid_scroll.winfo_height()

        if screen_y < top or screen_y > bottom:
            return None

    except Exception:
        pass

    return min(candidates)[1]


def global_drag_motion(event):

    global drag_selecting

    if selection_start is None:
        return

    target_index = get_row_at_screen_y(
        event.y_root
    )

    if target_index is None:
        return

    if target_index != selection_start:

        drag_selecting = True

        select_grid_range(
            selection_start,
            target_index
        )


def global_drag_release(event):

    global selection_active
    global drag_selecting

    if drag_selecting:

        selection_active = True

        return

    selection_active = False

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

    selected_text = get_selected_grid_text()

    if selected_text is not None:

        root.clipboard_clear()
        root.clipboard_append(selected_text)

        update_status("Selected rows copied.")

        return "break"

    widget = root.focus_get()

    try:

        selected = widget.selection_get()

        root.clipboard_clear()
        root.clipboard_append(selected)

        update_status("Selected text copied.")

    except Exception:
        pass

    return "break"


def copy_all():

    values = [
        entry.get()
        for entry in grid_entries
    ]

    root.clipboard_clear()

    root.clipboard_append(
        "\r\n".join(values)
    )

    update_status("All rows copied.")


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

    try:

        start_index = entry_to_index[widget]

    except Exception:

        try:
            start_index = entry_to_index[widget.master]
        except Exception:
            start_index = 0

    clear_grid_selection()

    for offset, line in enumerate(lines):

        row = start_index + offset

        if row >= GRID_ROWS:
            break

        # Excel-compatible TSV paste.
        # This application uses one input column.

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

        context_menu.tk_popup(
            event.x_root,
            event.y_root
        )

    finally:

        context_menu.grab_release()


# =============================================================================
# -- PDF DISCOVERY
# =============================================================================

def discover_pdfs(search_folder):

    """Recursively index PDF files before creating the output folder."""

    pdf_files = []

    for current_root, directories, filenames in os.walk(search_folder):

        directories[:] = [
            directory
            for directory in directories
            if not directory.startswith(".")
        ]

        for filename in filenames:

            if filename.lower().endswith(".pdf"):

                pdf_files.append(
                    Path(current_root) / filename
                )

    return sorted(
        pdf_files,
        key=lambda path: str(path).casefold()
    )


# =============================================================================
# -- MATCHING ENGINE
# =============================================================================

def find_matches(query, pdf_index, keyword_mode):

    """
    Search only the filename.

    EXACT MODE:
        Complete filename must match, including extension.

    KEYWORD MODE:
        Search text must be contained in the filename.

    A valid full PDF path takes priority.
    """

    query = query.strip()

    if not query:
        return []

    direct_path = Path(query).expanduser()

    if (
        direct_path.is_file()
        and direct_path.suffix.lower() == ".pdf"
    ):

        return [direct_path.resolve()]

    query_normalized = query.casefold()

    matches = []

    for pdf_path in pdf_index:

        filename = pdf_path.name.casefold()

        if keyword_mode:

            if query_normalized in filename:
                matches.append(pdf_path)

        else:

            if filename == query_normalized:
                matches.append(pdf_path)

    return matches


# =============================================================================
# -- UNIQUE OUTPUT NAME
# =============================================================================

def unique_output_path(folder, filename):

    destination = folder / filename

    if not destination.exists():
        return destination

    stem = Path(filename).stem
    suffix = Path(filename).suffix

    counter = 2

    while True:

        candidate = folder / (
            f"{stem} ({counter}){suffix}"
        )

        if not candidate.exists():
            return candidate

        counter += 1


# =============================================================================
# -- EXCEL REPORT
# =============================================================================

def create_excel_report(output_folder, records, settings):

    report_path = (
        output_folder
        /  f"file-vlookup-report_{output_folder.name.replace('PDF_MASTER_', '')}.xlsx"
    )

    workbook = Workbook()

    sheet = workbook.active
    sheet.title = "PDF VLOOKUP"

    sheet.append([
        "SCRIPT",
        SCRIPT_NAME,
        "VERSION",
        SCRIPT_VERSION,
    ])

    sheet.append([
        "GENERATED",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ])

    sheet.append([
        "SEARCH FOLDER",
        settings["search_folder"],
    ])

    sheet.append([
        "COPY INDIVIDUAL PDFs",
        "ON" if settings["copy_individual_pdfs"] else "OFF",
    ])

    sheet.append([
        "KEYWORD SEARCH",
        "ON" if settings["keyword_search"] else "OFF",
    ])

    sheet.append([])

    headers = [
        "INPUT ROW",
        "SEARCH TEXT",
        "SOURCE FILE",
        "SOURCE PATH",
        "STATUS",
        "PAGES",
        "INDIVIDUAL COPY",
        "DETAILS",
    ]

    sheet.append(headers)

    header_row = sheet.max_row

    for cell in sheet[header_row]:

        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            "solid",
            fgColor="245A81"
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    for record in records:

        sheet.append([
            record["row"],
            record["query"],
            record["filename"],
            record["source"],
            record["status"],
            record["pages"],
            record["copy"],
            record["details"],
        ])

    widths = {
        "A": 12,
        "B": 30,
        "C": 38,
        "D": 75,
        "E": 18,
        "F": 12,
        "G": 65,
        "H": 55,
    }

    for column, width in widths.items():

        sheet.column_dimensions[column].width = width

    sheet.freeze_panes = "A8"

    sheet.auto_filter.ref = (
        f"A{header_row}:H{sheet.max_row}"
    )

    workbook.save(report_path)

    return report_path


# =============================================================================
# -- MAIN PDF PROCESSOR
# =============================================================================

def process_pdfs():

    global processing

    if processing:
        return

    search_folder = search_folder_var.get().strip()

    if not search_folder:

        messagebox.showwarning(
            "Missing Folder",
            "Select a PDF search folder first.",
            parent=root
        )

        return

    search_path = Path(search_folder)

    if not search_path.is_dir():

        messagebox.showerror(
            "Invalid Folder",
            "The selected search folder does not exist.",
            parent=root
        )

        return

    queries = get_grid_values()

    if not any(queries):

        messagebox.showwarning(
            "Empty Grid",
            "Enter at least one filename or keyword.",
            parent=root
        )

        return

    copy_individual = copy_individual_var.get()
    keyword_mode = keyword_search_var.get()

    save_preferences()

    processing = True

    set_controls_enabled(False)

    writer = PdfWriter()

    try:

        # ---------------------------------------------------------------------
        # -- DISCOVER PDF FILES
        # ---------------------------------------------------------------------

        update_status("Indexing PDF files...")

        pdf_index = discover_pdfs(search_path)

        # ---------------------------------------------------------------------
        # -- OUTPUT FOLDER
        # ---------------------------------------------------------------------

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        output_folder = (
            OUTPUT_ROOT
            / f"PDF_MASTER_{timestamp}"
        )

        output_folder.mkdir(
            parents=True,
            exist_ok=False
        )

        # ---------------------------------------------------------------------
        # -- PROCESS INPUT ROWS IN ORDER
        # ---------------------------------------------------------------------

        records = []

        total_matches = 0
        successful_appends = 0
        total_pages = 0

        for row_number, query in enumerate(
            queries,
            start=1
        ):

            if not query:
                continue

            update_status(
                f"Searching input row {row_number:02d} of {GRID_ROWS}..."
            )

            matches = find_matches(
                query,
                pdf_index,
                keyword_mode
            )

            if not matches:

                records.append({
                    "row": row_number,
                    "query": query,
                    "filename": "",
                    "source": "",
                    "status": "NOT FOUND",
                    "pages": 0,
                    "copy": "",
                    "details": "No matching PDF filename found.",
                })

                continue

            # -----------------------------------------------------------------
            # -- PROCESS EACH MATCH
            # -----------------------------------------------------------------

            for source in matches:

                total_matches += 1

                record = {
                    "row": row_number,
                    "query": query,
                    "filename": source.name,
                    "source": str(source),
                    "status": "PENDING",
                    "pages": 0,
                    "copy": "",
                    "details": "",
                }

                try:

                    reader = PdfReader(
                        str(source),
                        strict=False
                    )

                    if reader.is_encrypted:

                        result = reader.decrypt("")

                        if not result:

                            raise RuntimeError(
                                "Encrypted PDF requires a password."
                            )

                    page_count = len(reader.pages)

                    if page_count == 0:

                        raise RuntimeError(
                            "PDF contains no pages."
                        )

                    # ---------------------------------------------------------
                    # -- APPEND TO MASTER WITH BOOKMARK
                    # ---------------------------------------------------------

                    writer.append(
                        str(source),
                        outline_item=source.name
                    )

                    successful_appends += 1
                    total_pages += page_count

                    record["pages"] = page_count
                    record["status"] = "MERGED"

                    # ---------------------------------------------------------
                    # -- OPTIONAL INDIVIDUAL COPY
                    # ---------------------------------------------------------

                    if copy_individual:

                        individual_name = (
                            f"{row_number:02d}_{source.name}"
                        )

                        destination = unique_output_path(
                            output_folder,
                            individual_name
                        )

                        shutil.copy2(
                            source,
                            destination
                        )

                        record["copy"] = str(destination)

                    else:

                        record["copy"] = "NOT COPIED"

                except Exception as error:

                    record["status"] = "ERROR"
                    record["details"] = str(error)

                records.append(record)

        # ---------------------------------------------------------------------
        # -- WRITE MASTER PDF
        # ---------------------------------------------------------------------

        master_path = (
            output_folder
            / "MASTER_COMBINED.pdf"
        )

        if successful_appends > 0:

            try:

                writer.add_metadata({
                    "/Title": "MASTER COMBINED PDF",
                    "/Author": "GASPAR OS",
                    "/Subject": "Combined PDF files",
                    "/Creator": SCRIPT_NAME,
                })

                with open(
                    master_path,
                    "wb"
                ) as master_file:

                    writer.write(master_file)

            except Exception:

                if master_path.exists():

                    try:
                        master_path.unlink()
                    except Exception:
                        pass

                raise

        else:

            master_path = None

        # ---------------------------------------------------------------------
        # -- CREATE EXCEL REPORT
        # ---------------------------------------------------------------------

        settings = {
            "search_folder": str(search_path),
            "copy_individual_pdfs": copy_individual,
            "keyword_search": keyword_mode,
        }

        report_path = create_excel_report(
            output_folder,
            records,
            settings
        )

        # ---------------------------------------------------------------------
        # -- SUMMARY
        # ---------------------------------------------------------------------

        copied_count = sum(
            1
            for record in records
            if record["copy"]
            and record["copy"] != "NOT COPIED"
        )

        error_count = sum(
            1
            for record in records
            if record["status"] == "ERROR"
        )

        not_found_count = sum(
            1
            for record in records
            if record["status"] == "NOT FOUND"
        )

        summary = (
            f"{SCRIPT_NAME} | {SCRIPT_VERSION}\n\n"
            f"Input rows: {sum(bool(q) for q in queries)}\n"
            f"PDF matches: {total_matches}\n"
            f"Successfully merged: {successful_appends}\n"
            f"Total pages: {total_pages}\n"
            f"Individual PDFs copied: {copied_count}\n"
            f"Errors: {error_count}\n"
            f"Not found: {not_found_count}\n\n"
            f"OUTPUT FOLDER:\n{output_folder}\n\n"
            f"MASTER PDF:\n"
            f"{master_path if master_path else 'Not created'}\n\n"
            f"EXCEL REPORT:\n{report_path}"
        )

        update_status(
            f"Completed | {successful_appends} PDFs merged."
        )

        messagebox.showinfo(
            "Search Complete",
            summary,
            parent=root
        )

        try:
            os.startfile(str(output_folder))
        except Exception:
            pass

    except Exception as error:

        update_status("Processing failed.")

        messagebox.showerror(
            "PDF VLOOKUP Error",
            f"{SCRIPT_NAME} | {SCRIPT_VERSION}\n\n{error}",
            parent=root
        )

    finally:

        try:
            writer.close()
        except Exception:
            pass

        processing = False

        set_controls_enabled(True)


# =============================================================================
# -- MAIN LAYOUT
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
# -- COMPACT HEADER
# =============================================================================

header = ctk.CTkFrame(
    main_frame,
    fg_color="transparent",
    height=22
)

header.grid(
    row=0,
    column=0,
    sticky="ew",
    pady=(0, 6)
)

header.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(
    header,
    text="FILE-VLOOKUP",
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
    sticky="e",
    padx=(8, 12)
)

appearance_menu = ctk.CTkOptionMenu(
    header,
    variable=appearance_mode_var,
    values=["System", "Light", "Dark"],
    command=on_appearance_mode_changed,
    width=105,
    height=25,
    font=SMALL_FONT
)

appearance_menu.grid(
    row=0,
    column=2,
    sticky="e"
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
    pady=(0, 7)
)

folder_panel.grid_columnconfigure(0, weight=1)

folder_row = ctk.CTkFrame(
    folder_panel,
    fg_color="transparent"
)

folder_row.pack(
    fill="x",
    padx=10,
    pady=8
)

folder_label = ctk.CTkLabel(
    folder_row,
    text="SEARCH FOLDER",
    font=SMALL_FONT,
    width=105,
    anchor="w"
)

folder_label.pack(
    side="left",
    padx=(0, 7)
)

folder_entry = ctk.CTkEntry(
    folder_row,
    textvariable=search_folder_var,
    placeholder_text="Select the folder containing your PDFs...",
    height=31,
    font=BODY_FONT
)

folder_entry.pack(
    side="left",
    fill="x",
    expand=True,
    padx=(0, 7)
)

browse_button = ctk.CTkButton(
    folder_row,
    text="BROWSE",
    command=browse_folder,
    width=95,
    height=31,
    font=SMALL_FONT
)

browse_button.pack(side="right")


# =============================================================================
# -- PROCESSING OPTIONS
# =============================================================================

mode_panel = ctk.CTkFrame(
    main_frame,
    corner_radius=9
)

mode_panel.grid(
    row=2,
    column=0,
    sticky="ew",
    pady=(0, 7)
)

mode_row = ctk.CTkFrame(
    mode_panel,
    fg_color="transparent"
)

mode_row.pack(
    fill="x",
    padx=11,
    pady=7
)

mode_row.grid_columnconfigure(2, weight=1)

copy_checkbox = ctk.CTkCheckBox(
    mode_row,
    text="COPY INDIVIDUAL PDFs",
    variable=copy_individual_var,
    command=on_preference_changed,
    font=SMALL_FONT,
    checkbox_width=17,
    checkbox_height=17
)

copy_checkbox.grid(
    row=0,
    column=0,
    sticky="w",
    padx=(0, 18)
)

keyword_checkbox = ctk.CTkCheckBox(
    mode_row,
    text="KEYWORD SEARCH",
    variable=keyword_search_var,
    command=on_preference_changed,
    font=SMALL_FONT,
    checkbox_width=17,
    checkbox_height=17
)

keyword_checkbox.grid(
    row=0,
    column=1,
    sticky="w",
    padx=(0, 18)
)

mode_description = ctk.CTkLabel(
    mode_row,
    text=(
        "OFF: Exact filename match     "
        "ON: Partial filename match"
    ),
    font=SMALL_FONT,
    text_color=("gray45", "gray65"),
    anchor="e"
)

mode_description.grid(
    row=0,
    column=2,
    sticky="e"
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
    pady=(0, 7)
)

grid_panel.grid_columnconfigure(0, weight=1)
grid_panel.grid_rowconfigure(1, weight=1)


# =============================================================================
# -- GRID HEADER
# =============================================================================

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

grid_header.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(
    grid_header,
    text="INPUT GRID",
    font=SECTION_FONT,
    anchor="w"
).grid(
    row=0,
    column=0,
    sticky="w"
)

ctk.CTkLabel(
    grid_header,
    text="100 ROWS  |  EXCEL COPY / PASTE",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).grid(
    row=0,
    column=1,
    sticky="e"
)


# =============================================================================
# -- SCROLLABLE GRID
# =============================================================================

grid_scroll = ctk.CTkScrollableFrame(
    grid_panel,
    corner_radius=6,
    fg_color=("gray96", "gray14"),
    scrollbar_button_color=("gray70", "gray35"),
    scrollbar_button_hover_color=("gray55", "gray50")
)

grid_scroll.grid(
    row=1,
    column=0,
    sticky="nsew",
    padx=10,
    pady=(0, 7)
)

grid_scroll.grid_columnconfigure(1, weight=1)


# =============================================================================
# -- GRID COLUMN HEADER
# =============================================================================

ctk.CTkLabel(
    grid_scroll,
    text="ROW",
    width=43,
    font=SMALL_FONT,
    text_color=("gray45", "gray65"),
    anchor="center"
).grid(
    row=0,
    column=0,
    padx=(3, 6),
    pady=(1, 4)
)

ctk.CTkLabel(
    grid_scroll,
    text="FILENAME / KEYWORD / FULL PATH",
    font=SMALL_FONT,
    text_color=("gray45", "gray65"),
    anchor="w"
).grid(
    row=0,
    column=1,
    sticky="ew",
    padx=(3, 6),
    pady=(1, 4)
)


# =============================================================================
# -- GENERATE 100 GRID ROWS
# =============================================================================

colors = grid_colors()

for index in range(GRID_ROWS):

    row_number = index + 1

    background = (
        colors["odd"]
        if index % 2
        else colors["even"]
    )

    row_frame = ctk.CTkFrame(
        grid_scroll,
        corner_radius=4,
        fg_color=background
    )

    row_frame.grid(
        row=row_number,
        column=0,
        columnspan=2,
        sticky="ew",
        padx=1,
        pady=1
    )

    row_frame.grid_columnconfigure(
        1,
        weight=1
    )

    row_label = ctk.CTkLabel(
        row_frame,
        text=f"{row_number:02d}",
        width=43,
        font=SMALL_FONT,
        text_color=colors["muted"],
        anchor="center"
    )

    row_label.grid(
        row=0,
        column=0,
        padx=(3, 6),
        pady=1
    )

    entry = ctk.CTkEntry(
        row_frame,
        height=25,
        font=BODY_FONT,
        corner_radius=4,
        border_width=1,
        placeholder_text=""
    )

    entry.grid(
        row=0,
        column=1,
        sticky="ew",
        padx=(0, 5),
        pady=1
    )

    # -------------------------------------------------------------------------
    # -- INTERNAL TK ENTRY
    # -------------------------------------------------------------------------

    inner_entry = entry._entry

    entry_to_index[inner_entry] = index

    inner_entry.bind(
        "<Button-1>",
        lambda event, i=index: start_grid_drag(event, i),
        add="+"
    )

    inner_entry.bind(
        "<Button-3>",
        show_context_menu,
        add="+"
    )

    inner_entry.bind(
        "<Control-c>",
        copy_selected,
        add="+"
    )

    inner_entry.bind(
        "<Control-C>",
        copy_selected,
        add="+"
    )

    inner_entry.bind(
        "<Control-v>",
        paste_grid,
        add="+"
    )

    inner_entry.bind(
        "<Control-V>",
        paste_grid,
        add="+"
    )

    grid_entries.append(entry)
    grid_row_frames.append(row_frame)
    grid_row_labels.append(row_label)


# =============================================================================
# -- GLOBAL DRAG SELECTION
# =============================================================================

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


# =============================================================================
# -- GRID FOOTER ACTIONS
# =============================================================================

grid_footer = ctk.CTkFrame(
    grid_panel,
    fg_color="transparent"
)

grid_footer.grid(
    row=2,
    column=0,
    sticky="ew",
    padx=10,
    pady=(0, 8)
)

ctk.CTkButton(
    grid_footer,
    text="COPY ALL",
    command=copy_all,
    width=82,
    height=25,
    font=SMALL_FONT,
    fg_color="transparent",
    border_width=1,
    text_color=("gray20", "gray85"),
    hover_color=("gray88", "gray25")
).pack(
    side="left",
    padx=(0, 5)
)

ctk.CTkButton(
    grid_footer,
    text="CLEAR GRID",
    command=clear_grid,
    width=90,
    height=25,
    font=SMALL_FONT,
    fg_color="transparent",
    border_width=1,
    text_color=("gray20", "gray85"),
    hover_color=("gray88", "gray25")
).pack(
    side="left"
)

ctk.CTkLabel(
    grid_footer,
    text="Drag to highlight rows  |  CTRL+C to copy  |  CTRL+V to paste",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).pack(
    side="right"
)


# =============================================================================
# -- MAIN ACTION BUTTON
# =============================================================================

run_button = ctk.CTkButton(
    main_frame,
    text="BUSCAR Y GENERAR PDF",
    command=process_pdfs,
    height=43,
    corner_radius=8,
    font=BUTTON_FONT,
    fg_color="#245A81",
    hover_color="#193F5C",
    text_color="#FFFFFF"
)

run_button.grid(
    row=4,
    column=0,
    sticky="ew",
    pady=(0, 5)
)


# =============================================================================
# -- STATUS BAR
# =============================================================================

status_frame = ctk.CTkFrame(
    main_frame,
    fg_color="transparent",
    height=18
)

status_frame.grid(
    row=5,
    column=0,
    sticky="ew"
)

status_frame.grid_columnconfigure(
    1,
    weight=1
)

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
# -- KEYBOARD SHORTCUTS
# =============================================================================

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


# =============================================================================
# -- CLOSE EVENT
# =============================================================================

def on_close():

    save_preferences()
    root.destroy()


root.protocol(
    "WM_DELETE_WINDOW",
    on_close
)


# =============================================================================
# -- START APPLICATION
# =============================================================================

root.mainloop()


# =============================================================================
# END OF SCRIPT
# =============================================================================
