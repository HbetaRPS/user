
# === GASPAR LINK MANAGER ===
# VERSION: 1.0.0
# DATE: 2026-12-04
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PYTHON: 3.13+
# PLATFORM: Windows 10 / 11

# -- IMPORTS --

import os
import sys
import stat
import queue
import threading
import subprocess
from pathlib import Path
from datetime import datetime

import customtkinter as ctk
from tkinter import filedialog, messagebox


# -- APPLICATION CONFIGURATION --

APP_NAME = "GASPAR LINK MANAGER"
VERSION = "1.0.0"

COLOR_PRIMARY = "#245A81"
COLOR_DARK = "#193F5C"

FONT_TITLE = ("Segoe UI", 11, "bold")
FONT_SECTION = ("Segoe UI", 12, "bold")
FONT_BODY = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 10)
FONT_BUTTON = ("Segoe UI", 13, "bold")

WINDOW_WIDTH = 1040
WINDOW_HEIGHT = 790

OPERATIONS = {
    "JUNCTION": "JUNCTION",
    "SYMLINK": "SYMLINK",
    "HARDLINK": "HARDLINK",
    "SHORTCUT": "SHORTCUT",
}


# -- WINDOWS VALIDATION --

def is_windows():
    return sys.platform == "win32"


def is_reparse_point(path):
    """Detect symbolic links and Windows reparse points."""
    try:
        info = os.lstat(path)

        if stat.S_ISLNK(info.st_mode):
            return True

        attributes = getattr(info, "st_file_attributes", 0)

        return bool(
            attributes & getattr(
                stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
            )
        )

    except OSError:
        return False


def safe_path(path):
    return Path(path).expanduser().resolve()


def path_is_inside(child, parent):
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def get_source_name(source):
    return source.name or source.drive.rstrip("\\/:") or "ROOT"


# -- LINK ENGINES --

def create_junction(source, destination):
    """
    Create a Windows directory Junction.
    Uses mklink /J without requesting elevation.
    """

    command = (
        f'mklink /J "{destination}" "{source}"'
    )

    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip()
            or result.stdout.strip()
            or "Windows could not create the Junction."
        )

    if not destination.exists():
        raise RuntimeError(
            "Junction command completed but destination "
            "could not be verified."
        )

    return "Junction created successfully."


def create_symlink(source, destination):
    """
    Create a directory symbolic link.
    Developer Mode or appropriate privilege may be required.
    """

    try:
        os.symlink(
            str(source),
            str(destination),
            target_is_directory=True
        )

    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            raise RuntimeError(
                "Windows denied symbolic-link creation.\n\n"
                "Enable Developer Mode in Windows Settings "
                "or run with the required privilege."
            ) from exc

        raise

    return "Symbolic link created successfully."


def create_hardlink_tree(source, destination, progress=None):
    """
    Recreate directory structure and create a Hard Link
    for each regular file.

    Directory Junctions and Symlinks found inside the
    source tree are deliberately not traversed.
    """

    source_device = os.stat(source).st_dev
    destination_device = os.stat(destination.parent).st_dev

    if source_device != destination_device:
        raise RuntimeError(
            "Hard Links require source and destination "
            "to be on the same filesystem volume."
        )

    destination.mkdir()

    created = 0
    skipped = 0
    errors = []

    def report(message):
        if progress:
            progress(message)

    def walk(source_dir, destination_dir):
        nonlocal created, skipped

        destination_dir.mkdir(exist_ok=True)

        try:
            entries = list(os.scandir(source_dir))
        except OSError as exc:
            errors.append(
                f"Cannot read {source_dir}: {exc}"
            )
            return

        for entry in entries:

            src = Path(entry.path)
            dst = destination_dir / entry.name

            try:
                if is_reparse_point(src):
                    skipped += 1
                    report(
                        f"SKIPPED REPARSE POINT: {src}"
                    )
                    continue

                if entry.is_dir(follow_symlinks=False):
                    walk(src, dst)
                    continue

                if entry.is_file(follow_symlinks=False):
                    os.link(src, dst)
                    created += 1

                    if created % 100 == 0:
                        report(
                            f"Hard Links created: {created}"
                        )

                else:
                    skipped += 1

            except OSError as exc:
                errors.append(
                    f"{src}: {exc}"
                )

    walk(source, destination)

    return {
        "created": created,
        "skipped": skipped,
        "errors": errors,
    }


def create_shortcut(source, destination):
    """
    Create a traditional Windows .lnk shortcut
    using Windows Script Host COM.
    """

    try:
        import pythoncom
        import win32com.client

    except ImportError as exc:
        raise RuntimeError(
            "pywin32 is required for Windows shortcuts.\n"
            "Install with:\n"
            "py -3.13 -m pip install pywin32"
        ) from exc

    initialized = False

    try:
        pythoncom.CoInitialize()
        initialized = True

        shell = win32com.client.Dispatch(
            "WScript.Shell"
        )

        shortcut = shell.CreateShortcut(
            str(destination)
        )

        shortcut.TargetPath = str(source)
        shortcut.WorkingDirectory = str(source)
        shortcut.Description = (
            f"Shortcut to {source}"
        )

        shortcut.IconLocation = "explorer.exe,0"
        shortcut.Save()

    finally:
        if initialized:
            pythoncom.CoUninitialize()

    if not destination.is_file():
        raise RuntimeError(
            "Shortcut could not be verified."
        )

    return "Windows Shortcut created successfully."


# -- OPERATION CONTROLLER --

def execute_operation(
    operation,
    source,
    output,
    progress=None
):
    name = get_source_name(source)

    if operation == "JUNCTION":
        destination = output / (
            f"{name} [JUNCTION]"
        )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                f"Destination already exists: {destination}"
            )

        result = create_junction(
            source,
            destination
        )

        return destination, result

    if operation == "SYMLINK":
        destination = output / (
            f"{name} [SYMLINK]"
        )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                f"Destination already exists: {destination}"
            )

        result = create_symlink(
            source,
            destination
        )

        return destination, result

    if operation == "HARDLINK":
        destination = output / (
            f"{name} [HARDLINK]"
        )

        if destination.exists() or destination.is_symlink():
            raise FileExistsError(
                f"Destination already exists: {destination}"
            )

        result = create_hardlink_tree(
            source,
            destination,
            progress
        )

        summary = (
            f"Hard Links created: {result['created']}\n"
            f"Skipped entries: {result['skipped']}\n"
            f"Errors: {len(result['errors'])}"
        )

        if result["errors"]:
            summary += "\n\n" + "\n".join(
                result["errors"][:20]
            )

        if result["errors"]:
            raise RuntimeError(summary)

        return destination, summary

    if operation == "SHORTCUT":
        destination = output / (
            f"{name} [SHORTCUT].lnk"
        )

        if destination.exists():
            raise FileExistsError(
                f"Destination already exists: {destination}"
            )

        result = create_shortcut(
            source,
            destination
        )

        return destination, result

    raise ValueError(
        f"Unknown operation: {operation}"
    )


# === MAIN GUI ===

class GasparLinkManager(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title(
            f"{APP_NAME} | v{VERSION}"
        )

        self.configure(
            fg_color=("gray95", "#15191E")
        )

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        width = min(
            WINDOW_WIDTH,
            screen_width - 60
        )

        height = min(
            WINDOW_HEIGHT,
            screen_height - 80
        )

        self.geometry(
            f"{width}x{height}"
        )

        self.minsize(850, 620)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self.source_var = ctk.StringVar()
        self.output_var = ctk.StringVar()

        self.operation_vars = {
            key: ctk.BooleanVar(value=False)
            for key in OPERATIONS
        }

        self.events = queue.Queue()
        self.running = False

        self.build_interface()

        self.after(
            100,
            self.process_events
        )

    # -- GENERAL UI --

    def build_interface(self):

        header = ctk.CTkFrame(
            self,
            corner_radius=10
        )

        header.pack(
            fill="x",
            padx=16,
            pady=(14, 8)
        )

        title = ctk.CTkLabel(
            header,
            text=APP_NAME,
            font=("Segoe UI", 20, "bold")
        )

        title.pack(
            side="left",
            padx=16,
            pady=14
        )

        version = ctk.CTkLabel(
            header,
            text=f"VERSION {VERSION}",
            font=FONT_SMALL,
            text_color="gray"
        )

        version.pack(
            side="right",
            padx=16
        )

        self.tabs = ctk.CTkTabview(
            self,
            corner_radius=10,
            segmented_button_selected_color=COLOR_PRIMARY,
            segmented_button_selected_hover_color=COLOR_DARK
        )

        self.tabs.pack(
            fill="both",
            expand=True,
            padx=16,
            pady=8
        )

        self.links_tab = self.tabs.add("LINKS")
        self.info_tab = self.tabs.add("INFO")

        self.build_links_tab()
        self.build_info_tab()

        footer = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )

        footer.pack(
            fill="x",
            padx=16,
            pady=(4, 12)
        )

        self.status_label = ctk.CTkLabel(
            footer,
            text="READY",
            font=FONT_SMALL,
            anchor="w"
        )

        self.status_label.pack(
            side="left"
        )

        self.theme_button = ctk.CTkOptionMenu(
            footer,
            values=["System", "Light", "Dark"],
            width=110,
            command=ctk.set_appearance_mode
        )

        self.theme_button.set("System")

        self.theme_button.pack(
            side="right"
        )

    # -- LINKS TAB --

    def build_links_tab(self):

        frame = self.links_tab

        frame.grid_columnconfigure(
            0,
            weight=1
        )

        # PATHS

        paths = ctk.CTkFrame(
            frame,
            corner_radius=10
        )

        paths.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=10
        )

        paths.grid_columnconfigure(
            1,
            weight=1
        )

        ctk.CTkLabel(
            paths,
            text="SOURCE / INPUT FOLDER",
            font=FONT_SECTION
        ).grid(
            row=0,
            column=0,
            columnspan=3,
            sticky="w",
            padx=12,
            pady=(12, 4)
        )

        self.source_entry = ctk.CTkEntry(
            paths,
            textvariable=self.source_var,
            height=36,
            placeholder_text="Select source folder..."
        )

        self.source_entry.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=(12, 6),
            pady=6
        )

        self.source_button = ctk.CTkButton(
            paths,
            text="BROWSE",
            width=100,
            command=self.browse_source
        )

        self.source_button.grid(
            row=1,
            column=2,
            padx=(4, 12),
            pady=6
        )

        ctk.CTkLabel(
            paths,
            text="DESTINATION / OUTPUT FOLDER",
            font=FONT_SECTION
        ).grid(
            row=2,
            column=0,
            columnspan=3,
            sticky="w",
            padx=12,
            pady=(10, 4)
        )

        self.output_entry = ctk.CTkEntry(
            paths,
            textvariable=self.output_var,
            height=36,
            placeholder_text="Select output folder..."
        )

        self.output_entry.grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=(12, 6),
            pady=(6, 14)
        )

        self.output_button = ctk.CTkButton(
            paths,
            text="BROWSE",
            width=100,
            command=self.browse_output
        )

        self.output_button.grid(
            row=3,
            column=2,
            padx=(4, 12),
            pady=(6, 14)
        )

        # OPERATIONS

        operations = ctk.CTkFrame(
            frame,
            corner_radius=10
        )

        operations.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=10,
            pady=6
        )

        ctk.CTkLabel(
            operations,
            text="SELECT OPERATIONS",
            font=FONT_SECTION
        ).pack(
            anchor="w",
            padx=14,
            pady=(12, 8)
        )

        descriptions = {
            "JUNCTION": "Directory Junction | Local folders",
            "SYMLINK": "Symbolic Link | Directory reference",
            "HARDLINK": "Hard Links | Individual files",
            "SHORTCUT": "Windows Shortcut | .lnk file",
        }

        grid = ctk.CTkFrame(
            operations,
            fg_color="transparent"
        )

        grid.pack(
            fill="x",
            padx=10,
            pady=(0, 12)
        )

        grid.grid_columnconfigure(
            (0, 1),
            weight=1
        )

        for index, operation in enumerate(
            OPERATIONS
        ):

            row = index // 2
            column = index % 2

            card = ctk.CTkFrame(
                grid,
                corner_radius=8
            )

            card.grid(
                row=row,
                column=column,
                sticky="ew",
                padx=5,
                pady=5
            )

            checkbox = ctk.CTkCheckBox(
                card,
                text=operation,
                variable=self.operation_vars[operation],
                font=FONT_TITLE,
                checkbox_width=20,
                checkbox_height=20
            )

            checkbox.pack(
                anchor="w",
                padx=12,
                pady=(10, 3)
            )

            ctk.CTkLabel(
                card,
                text=descriptions[operation],
                font=FONT_SMALL,
                text_color="gray"
            ).pack(
                anchor="w",
                padx=12,
                pady=(0, 10)
            )

        # OUTPUT INFORMATION

        info = ctk.CTkFrame(
            frame,
            corner_radius=8,
            fg_color=("gray90", "#202A34")
        )

        info.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=10,
            pady=6
        )

        ctk.CTkLabel(
            info,
            text=(
                "OUTPUT NAMING:  "
                "SOURCE NAME + OPERATION"
            ),
            font=FONT_TITLE
        ).pack(
            anchor="w",
            padx=12,
            pady=(10, 3)
        )

        ctk.CTkLabel(
            info,
            text=(
                "JUNCTION | SYMLINK | HARDLINK | SHORTCUT\n"
                "Existing destinations are never overwritten.\n"
                "Hard Links require source and output on the same volume."
            ),
            font=FONT_SMALL,
            justify="left",
            text_color="gray"
        ).pack(
            anchor="w",
            padx=12,
            pady=(0, 10)
        )

        # EXECUTION

        self.create_button = ctk.CTkButton(
            frame,
            text="CREATE SELECTED LINKS",
            font=FONT_BUTTON,
            height=46,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_DARK,
            command=self.start_operations
        )

        self.create_button.grid(
            row=3,
            column=0,
            sticky="ew",
            padx=10,
            pady=(12, 8)
        )

        # LOG

        log_frame = ctk.CTkFrame(
            frame,
            corner_radius=8
        )

        log_frame.grid(
            row=4,
            column=0,
            sticky="nsew",
            padx=10,
            pady=(4, 8)
        )

        frame.grid_rowconfigure(
            4,
            weight=1
        )

        ctk.CTkLabel(
            log_frame,
            text="OPERATION LOG",
            font=FONT_TITLE
        ).pack(
            anchor="w",
            padx=10,
            pady=(8, 4)
        )

        self.log_box = ctk.CTkTextbox(
            log_frame,
            height=110,
            font=("Consolas", 10),
            wrap="word"
        )

        self.log_box.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=(0, 8)
        )

        self.log(
            "GASPAR LINK MANAGER initialized."
        )

    # -- BROWSE --

    def browse_source(self):

        folder = filedialog.askdirectory(
            title="Select INPUT folder"
        )

        if folder:
            self.source_var.set(folder)

    def browse_output(self):

        folder = filedialog.askdirectory(
            title="Select OUTPUT folder"
        )

        if folder:
            self.output_var.set(folder)

    # -- LOGGING --

    def log(self, message):

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        self.log_box.configure(
            state="normal"
        )

        self.log_box.insert(
            "end",
            f"[{timestamp}] {message}\n"
        )

        self.log_box.see("end")

        self.log_box.configure(
            state="disabled"
        )

    # -- EXECUTION --

    def start_operations(self):

        if self.running:
            return

        if not is_windows():
            messagebox.showerror(
                APP_NAME,
                "This application requires Windows."
            )
            return

        source_text = self.source_var.get().strip()
        output_text = self.output_var.get().strip()

        if not source_text or not output_text:
            messagebox.showwarning(
                APP_NAME,
                "Select both INPUT and OUTPUT folders."
            )
            return

        source = safe_path(source_text)
        output = safe_path(output_text)

        if not source.is_dir():
            messagebox.showerror(
                APP_NAME,
                "The INPUT folder does not exist."
            )
            return

        selected = [
            name
            for name, variable
            in self.operation_vars.items()
            if variable.get()
        ]

        if not selected:
            messagebox.showwarning(
                APP_NAME,
                "Select at least one operation."
            )
            return

        if output == source or path_is_inside(
            output, source
        ):
            messagebox.showerror(
                APP_NAME,
                "OUTPUT cannot be inside INPUT.\n\n"
                "This prevents recursive processing."
            )
            return

        try:
            output.mkdir(
                parents=True,
                exist_ok=True
            )

        except OSError as exc:
            messagebox.showerror(
                APP_NAME,
                f"Cannot create OUTPUT folder:\n{exc}"
            )
            return

        if not messagebox.askyesno(
            APP_NAME,
            (
                f"INPUT:\n{source}\n\n"
                f"OUTPUT:\n{output}\n\n"
                f"OPERATIONS:\n{', '.join(selected)}\n\n"
                "Continue?"
            )
        ):
            return

        self.running = True

        self.create_button.configure(
            state="disabled",
            text="PROCESSING..."
        )

        self.log("STARTING OPERATIONS")

        worker = threading.Thread(
            target=self.operation_worker,
            args=(selected, source, output),
            daemon=True
        )

        worker.start()

    def operation_worker(
        self,
        selected,
        source,
        output
    ):

        successful = 0
        failed = 0

        for operation in selected:

            self.events.put(
                ("log", f"STARTING {operation}")
            )

            def progress(message):
                self.events.put(
                    ("log", message)
                )

            try:
                destination, result = execute_operation(
                    operation,
                    source,
                    output,
                    progress
                )

                successful += 1

                self.events.put(
                    (
                        "log",
                        f"SUCCESS: {operation}\n"
                        f"DESTINATION: {destination}\n"
                        f"{result}"
                    )
                )

            except Exception as exc:

                failed += 1

                self.events.put(
                    (
                        "log",
                        f"FAILED: {operation}\n"
                        f"REASON: {exc}"
                    )
                )

        self.events.put(
            (
                "complete",
                {
                    "successful": successful,
                    "failed": failed,
                }
            )
        )

    def process_events(self):

        try:
            while True:

                event, payload = self.events.get_nowait()

                if event == "log":
                    self.log(payload)

                elif event == "complete":

                    self.running = False

                    self.create_button.configure(
                        state="normal",
                        text="CREATE SELECTED LINKS"
                    )

                    successful = payload["successful"]
                    failed = payload["failed"]

                    self.status_label.configure(
                        text=(
                            f"COMPLETED | SUCCESS: {successful} "
                            f"| FAILED: {failed}"
                        )
                    )

                    self.log(
                        f"OPERATIONS FINISHED | "
                        f"SUCCESS: {successful} | "
                        f"FAILED: {failed}"
                    )

                    if failed:
                        messagebox.showwarning(
                            APP_NAME,
                            (
                                f"Completed with errors.\n\n"
                                f"Successful: {successful}\n"
                                f"Failed: {failed}\n\n"
                                "See Operation Log."
                            )
                        )
                    else:
                        messagebox.showinfo(
                            APP_NAME,
                            (
                                f"All operations completed.\n\n"
                                f"Successful: {successful}"
                            )
                        )

        except queue.Empty:
            pass

        self.after(
            100,
            self.process_events
        )

    # -- INFO TAB --

    def build_info_tab(self):

        frame = self.info_tab

        frame.grid_columnconfigure(
            0,
            weight=1
        )

        frame.grid_rowconfigure(
            0,
            weight=1
        )

        scroll = ctk.CTkScrollableFrame(
            frame,
            corner_radius=8
        )

        scroll.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=8,
            pady=8
        )

        ctk.CTkLabel(
            scroll,
            text="COMPRESSION BEHAVIOR MATRIX",
            font=("Segoe UI", 17, "bold")
        ).pack(
            anchor="w",
            padx=8,
            pady=(10, 4)
        )

        ctk.CTkLabel(
            scroll,
            text=(
                "Windows Explorer | Compress to | ZIP / 7z / TAR"
            ),
            font=FONT_SMALL,
            text_color="gray"
        ).pack(
            anchor="w",
            padx=8,
            pady=(0, 12)
        )

        warning = ctk.CTkFrame(
            scroll,
            corner_radius=8,
            fg_color=("gray90", "#252F3A")
        )

        warning.pack(
            fill="x",
            padx=6,
            pady=(0, 12)
        )

        ctk.CTkLabel(
            warning,
            text="IMPORTANT: QUICK ACTION VS ADDITIONAL OPTIONS",
            font=FONT_TITLE
        ).pack(
            anchor="w",
            padx=12,
            pady=(10, 4)
        )

        ctk.CTkLabel(
            warning,
            text=(
                "The one-click ZIP / 7z / TAR actions use Windows "
                "default settings. They do not expose the link-retention "
                "controls. Use Additional options to configure link "
                "preservation explicitly.\n\n"
                "The matrix below describes documented retention "
                "capabilities. It does not claim that every Windows "
                "build uses identical default behavior."
            ),
            font=FONT_SMALL,
            justify="left",
            wraplength=850
        ).pack(
            anchor="w",
            padx=12,
            pady=(0, 10)
        )

        # MATRIX DATA

        matrix = [
            {
                "name": "JUNCTION",
                "cells": [
                    (
                        "NO PRESERVATION GUARANTEE",
                        "Windows Explorer does not expose a "
                        "Junction-retention option. A Junction "
                        "may be traversed as a directory. Do not "
                        "expect the original NTFS Junction to "
                        "be reconstructed."
                    ),
                    (
                        "NO PRESERVATION GUARANTEE",
                        "The native wizard exposes symbolic-link "
                        "retention, not a dedicated NTFS Junction "
                        "retention control. Do not assume the "
                        "Junction itself survives."
                    ),
                    (
                        "NO PRESERVATION GUARANTEE",
                        "TAR can represent symbolic and hard links, "
                        "but a Windows Junction is an NTFS reparse "
                        "point, not a portable TAR link. Its "
                        "original identity is not guaranteed."
                    ),
                ],
            },
            {
                "name": "SYMLINK",
                "cells": [
                    (
                        "LINK RETENTION OPTION",
                        "Additional options provides Retain "
                        "symbolic links. When enabled, the archive "
                        "stores the symbolic link rather than "
                        "replacing it with its target content."
                    ),
                    (
                        "LINK RETENTION OPTION",
                        "Additional options provides Retain "
                        "symbolic links. When enabled, the link "
                        "is stored as a symbolic link."
                    ),
                    (
                        "LINK RETENTION OPTION",
                        "Additional options provides Retain "
                        "symbolic links. When enabled, TAR stores "
                        "the symbolic-link entry instead of "
                        "dereferencing it."
                    ),
                ],
            },
            {
                "name": "HARD LINK",
                "cells": [
                    (
                        "RELATIONSHIP NOT PRESERVED",
                        "The native ZIP wizard does not expose "
                        "a Retain hard links option. Treat "
                        "the archived files as independent "
                        "entries, not as a preserved NTFS "
                        "Hard Link group."
                    ),
                    (
                        "RELATIONSHIP NOT PRESERVED",
                        "The native 7z wizard documents symbolic "
                        "link retention, but does not expose "
                        "a Hard Link retention option. Do not "
                        "expect the original file identity "
                        "relationship to survive."
                    ),
                    (
                        "HARD LINK RETENTION OPTION",
                        "Additional options provides Retain "
                        "hard links. When enabled, TAR can "
                        "represent the relationship between "
                        "linked filenames. The extractor must "
                        "also support it."
                    ),
                ],
            },
            {
                "name": "SHORTCUT (.LNK)",
                "cells": [
                    (
                        "NORMAL FILE",
                        "The .lnk file is stored as an ordinary "
                        "file. Its target path is not converted "
                        "into archive contents automatically."
                    ),
                    (
                        "NORMAL FILE",
                        "The .lnk file is stored as an ordinary "
                        "file. The shortcut remains a Windows "
                        "shortcut, not a filesystem link."
                    ),
                    (
                        "NORMAL FILE",
                        "The .lnk file is stored as an ordinary "
                        "file. TAR does not interpret its "
                        "Windows shortcut target."
                    ),
                ],
            },
        ]

        # TABLE HEADER

        table = ctk.CTkFrame(
            scroll,
            corner_radius=8
        )

        table.pack(
            fill="x",
            padx=5,
            pady=5
        )

        table.grid_columnconfigure(
            (1, 2, 3),
            weight=1,
            uniform="compression"
        )

        headers = [
            "LINK TYPE",
            "ZIP",
            "7z",
            "TAR",
        ]

        for column, header in enumerate(headers):

            ctk.CTkLabel(
                table,
                text=header,
                font=FONT_TITLE,
                fg_color=COLOR_DARK,
                text_color="white",
                corner_radius=5,
                height=38
            ).grid(
                row=0,
                column=column,
                sticky="ew",
                padx=3,
                pady=3
            )

        # MATRIX CELLS

        status_colors = {
            "LINK RETENTION OPTION": "#245A81",
            "HARD LINK RETENTION OPTION": "#245A81",
            "NORMAL FILE": "#64748B",
            "RELATIONSHIP NOT PRESERVED": "#A16207",
            "NO PRESERVATION GUARANTEE": "#A16207",
        }

        for row_index, item in enumerate(matrix, start=1):

            name_frame = ctk.CTkFrame(
                table,
                corner_radius=6
            )

            name_frame.grid(
                row=row_index,
                column=0,
                sticky="nsew",
                padx=3,
                pady=3
            )

            ctk.CTkLabel(
                name_frame,
                text=item["name"],
                font=FONT_TITLE,
                justify="left",
                wraplength=110
            ).pack(
                expand=True,
                padx=8,
                pady=10
            )

            for column_index, cell in enumerate(
                item["cells"],
                start=1
            ):

                status, explanation = cell

                card = ctk.CTkFrame(
                    table,
                    corner_radius=6
                )

                card.grid(
                    row=row_index,
                    column=column_index,
                    sticky="nsew",
                    padx=3,
                    pady=3
                )

                badge = ctk.CTkLabel(
                    card,
                    text=status,
                    font=("Segoe UI", 9, "bold"),
                    text_color="white",
                    fg_color=status_colors[status],
                    corner_radius=5,
                    wraplength=190
                )

                badge.pack(
                    anchor="w",
                    padx=8,
                    pady=(9, 6)
                )

                ctk.CTkLabel(
                    card,
                    text=explanation,
                    font=("Segoe UI", 10),
                    justify="left",
                    anchor="nw",
                    wraplength=205
                ).pack(
                    fill="both",
                    expand=True,
                    padx=8,
                    pady=(0, 10)
                )

        # LEGEND

        ctk.CTkLabel(
            scroll,
            text="LEGEND",
            font=FONT_SECTION
        ).pack(
            anchor="w",
            padx=8,
            pady=(18, 8)
        )

        legend_items = [
            (
                "CONTENIDO INCLUIDO",
                "El destino se recorre y su contenido se incorpora."
            ),
            (
                "ENLACE CONSERVADO",
                "Se guarda la referencia al destino."
            ),
            (
                "RELACIÓN PERDIDA",
                "Se conserva el contenido, pero se pierde el vínculo."
            ),
            (
                "DESTINO OMITIDO",
                "El destino no se incorpora al archivo."
            ),
            (
                "ARCHIVO NORMAL",
                "Se almacena como un archivo ordinario."
            ),
        ]

        for label, description in legend_items:

            row = ctk.CTkFrame(
                scroll,
                fg_color="transparent"
            )

            row.pack(
                fill="x",
                padx=8,
                pady=3
            )

            ctk.CTkLabel(
                row,
                text=label,
                font=FONT_TITLE,
                width=195,
                anchor="w"
            ).pack(
                side="left"
            )

            ctk.CTkLabel(
                row,
                text=description,
                font=FONT_SMALL,
                text_color="gray",
                anchor="w"
            ).pack(
                side="left",
                padx=8
            )

        # ADDITIONAL NOTES

        notes = ctk.CTkFrame(
            scroll,
            corner_radius=8
        )

        notes.pack(
            fill="x",
            padx=6,
            pady=(18, 10)
        )

        ctk.CTkLabel(
            notes,
            text="TECHNICAL NOTES",
            font=FONT_TITLE
        ).pack(
            anchor="w",
            padx=12,
            pady=(10, 4)
        )

        ctk.CTkLabel(
            notes,
            text=(
                "1. ZIP does not provide a standard portable "
                "NTFS Hard Link representation.\n\n"
                "2. TAR supports symbolic and hard-link entries. "
                "Retention must be enabled and supported by the extractor.\n\n"
                "3. A Windows Junction is an NTFS reparse point. "
                "It must not be confused with a POSIX symbolic link.\n\n"
                "4. A Windows .lnk is a separate shortcut file.\n\n"
                "5. Archive contents and extracted filesystem behavior "
                "are two different things.\n\n"
                "6. The quick Compress to actions use defaults. "
                "Use Additional options when you need explicit "
                "link-retention settings."
            ),
            font=FONT_SMALL,
            justify="left",
            wraplength=850
        ).pack(
            anchor="w",
            padx=12,
            pady=(0, 12)
        )


# === APPLICATION ENTRY POINT ===

def main():

    if not is_windows():
        print(
            "GASPAR LINK MANAGER requires Windows."
        )
        return

    try:
        app = GasparLinkManager()
        app.mainloop()

    except Exception as exc:

        message = (
            f"\n{APP_NAME} encountered an error:\n\n"
            f"{exc}\n"
        )

        try:
            root = ctk.CTk()
            root.withdraw()

            messagebox.showerror(
                APP_NAME,
                message
            )

            root.destroy()

        except Exception:
            print(message)

        input(
            "\nPress ENTER to close..."
        )


if __name__ == "__main__":
    main()
