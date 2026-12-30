
# =============================================================================
# GASPAR OS | FILETREE INDEX GENERATOR
# FILE: GASPAR FILETREE INDEX GENERATOR - (1.0.0).pyw
# VERSION: 1.0.0
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PLATFORM: Windows | Python 3.13+
# DEPENDENCIES: Python Standard Library
# =============================================================================
# PURPOSE:
#   Generate a complete recursive directory index in plain TXT format.
#
# OUTPUT:
#   Saved directly beside this script.
#
# FEATURES:
#   - User-selected ROOT directory.
#   - Recursive directory traversal.
#   - Unicode tree structure.
#   - Hidden files and folders identified.
#   - File sizes.
#   - Full root path.
#   - Access errors recorded without stopping the scan.
#   - Symbolic links excluded.
#   - Summary with files, folders, bytes and errors.
#
# SAFETY:
#   Read-only filesystem inspection.
#   No source files are modified, moved or deleted.
# =============================================================================

# === IMPORTS ===

import os
import sys
import stat
import tkinter as tk

from pathlib import Path
from datetime import datetime
from tkinter import filedialog, messagebox


# === CONFIGURATION ===

SCRIPT_NAME = Path(__file__).name
SCRIPT_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_PREFIX = "FILETREE"

ENCODING = "utf-8"

EXCLUDE_SYMLINKS = True

# === STATISTICS ===

total_files = 0
total_folders = 0
total_bytes = 0
total_symlinks = 0

scan_errors = []


# === FORMATTING ===

def format_size(size):

    units = ("B", "KB", "MB", "GB", "TB")

    value = float(size)

    for unit in units:

        if value < 1024 or unit == "TB":
            return f"{value:,.2f} {unit}"

        value /= 1024

    return f"{value:.2f} TB"


def is_hidden(entry):

    if entry.name.startswith("."):
        return True

    try:

        attributes = entry.stat(
            follow_symlinks=False
        ).st_file_attributes

        return bool(
            attributes & stat.FILE_ATTRIBUTE_HIDDEN
        )

    except (OSError, AttributeError):
        return False


def record_error(path, error):

    scan_errors.append(
        (
            str(path),
            str(error)
        )
    )


# === DIRECTORY SCANNER ===

def scan_directory(directory, prefix="", is_root=False):

    global total_files
    global total_folders
    global total_bytes
    global total_symlinks

    output = []

    try:

        with os.scandir(directory) as iterator:

            entries = sorted(
                iterator,
                key=lambda item: (
                    not item.is_dir(follow_symlinks=False),
                    item.name.casefold()
                )
            )

    except OSError as error:

        record_error(directory, error)

        output.append(
            prefix + "└── [ACCESS ERROR]"
        )

        return output

    # === PROCESS ENTRIES ===

    for index, entry in enumerate(entries):

        is_last = index == len(entries) - 1

        connector = "└── " if is_last else "├── "

        child_prefix = (
            prefix + ("    " if is_last else "│   ")
        )

        name = entry.name

        hidden = is_hidden(entry)

        display_name = name + (" [HIDDEN]" if hidden else "")

        try:

            if entry.is_symlink():

                total_symlinks += 1

                if EXCLUDE_SYMLINKS:

                    output.append(
                        prefix + connector +
                        display_name + " [SYMLINK - SKIPPED]"
                    )

                    continue

            if entry.is_dir(follow_symlinks=False):

                total_folders += 1

                output.append(
                    prefix + connector +
                    display_name + "/"
                )

                output.extend(
                    scan_directory(
                        entry.path,
                        child_prefix
                    )
                )

            elif entry.is_file(follow_symlinks=False):

                file_stat = entry.stat(
                    follow_symlinks=False
                )

                size = file_stat.st_size

                total_files += 1
                total_bytes += size

                output.append(
                    prefix + connector +
                    display_name +
                    f" [{format_size(size)}]"
                )

            else:

                output.append(
                    prefix + connector +
                    display_name + " [SPECIAL FILE]"
                )

        except OSError as error:

            record_error(entry.path, error)

            output.append(
                prefix + connector +
                display_name + " [ERROR]"
            )

    return output


# === REPORT GENERATOR ===

def generate_report(root_directory):

    global total_files
    global total_folders
    global total_bytes
    global total_symlinks

    total_files = 0
    total_folders = 0
    total_bytes = 0
    total_symlinks = 0

    scan_errors.clear()

    now = datetime.now()

    lines = [

        "=" * 90,

        "GASPAR OS | FILETREE INDEX",

        "=" * 90,

        "",

        f"ROOT: {root_directory}",

        f"SCAN DATE: {now.strftime('%Y-%m-%d')}",

        f"SCAN TIME: {now.strftime('%H:%M:%S')}",

        f"SCRIPT: {SCRIPT_NAME}",

        f"VERSION: {SCRIPT_VERSION}",

        "",

        "-" * 90,

        "DIRECTORY STRUCTURE",

        "-" * 90,

        "",

        root_directory.name + "/"

    ]

    lines.extend(
        scan_directory(root_directory)
    )

    # === SUMMARY ===

    lines.extend([

        "",

        "=" * 90,

        "INVENTORY SUMMARY",

        "=" * 90,

        "",

        f"ROOT: {root_directory}",

        f"FOLDERS: {total_folders:,}",

        f"FILES: {total_files:,}",

        f"TOTAL FILE SIZE: {format_size(total_bytes)}",

        f"SYMLINKS SKIPPED: {total_symlinks:,}",

        f"ACCESS ERRORS: {len(scan_errors):,}",

        "",

        "-" * 90,

        "SCAN ERRORS",

        "-" * 90,

        ""

    ])

    if scan_errors:

        for index, (path, error) in enumerate(
            scan_errors,
            start=1
        ):

            lines.append(
                f"{index}. PATH: {path}"
            )

            lines.append(
                f"   ERROR: {error}"
            )

            lines.append("")

    else:

        lines.append("No access errors detected.")

    lines.extend([

        "",

        "=" * 90,

        "END OF FILETREE INDEX",

        "=" * 90

    ])

    return "\n".join(lines)


# === OUTPUT ===

def export_report(root_directory, content):

    timestamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )

    safe_root_name = "".join(
        char if char.isalnum() or char in "-_ "
        else "_"
        for char in root_directory.name
    ).strip()

    if not safe_root_name:
        safe_root_name = "ROOT"

    filename = (
        f"{OUTPUT_PREFIX} - "
        f"({safe_root_name} - {timestamp}).txt"
    )

    output_path = BASE_DIR / filename

    with output_path.open(
        "w",
        encoding=ENCODING,
        newline="\n"
    ) as file:

        file.write(content)

    return output_path


# === MAIN ===

def main():

    app = tk.Tk()

    app.withdraw()

    app.update()

    try:

        selected = filedialog.askdirectory(
            title="GASPAR FILETREE | SELECT ROOT DIRECTORY",
            mustexist=True
        )

        if not selected:

            return

        root_directory = Path(selected).resolve()

        if not root_directory.is_dir():

            raise NotADirectoryError(
                f"Invalid ROOT directory: {root_directory}"
            )

        content = generate_report(root_directory)

        output_path = export_report(
            root_directory,
            content
        )

        messagebox.showinfo(

            "FILETREE EXPORT COMPLETE",

            f"INVENTORY GENERATED SUCCESSFULLY\n\n"

            f"ROOT:\n{root_directory}\n\n"

            f"FILES: {total_files:,}\n"

            f"FOLDERS: {total_folders:,}\n"

            f"SIZE: {format_size(total_bytes)}\n"

            f"ERRORS: {len(scan_errors):,}\n\n"

            f"OUTPUT:\n{output_path}"

        )

    except Exception as error:

        messagebox.showerror(

            "FILETREE ERROR",

            f"{SCRIPT_NAME} | v{SCRIPT_VERSION}\n\n"

            f"{type(error).__name__}:\n{error}"

        )

    finally:

        app.destroy()


# === ENTRY POINT ===

if __name__ == "__main__":

    main()
