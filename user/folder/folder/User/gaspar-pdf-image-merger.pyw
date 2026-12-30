
# =============================================================================
# SCRIPT NAME:        gaspar-pdf-image-merger.py
# SCRIPT VERSION:     1.2.0
# PROJECT:            GASPAR OS
#
# PURPOSE:
#   Combine PDF documents and images into one PDF.
#
# FEATURES:
#   - Drag & Drop files into DOCUMENT QUEUE.
#   - Add individual files or entire folders.
#   - Reorder documents before combining.
#   - Preserve original JPEG and PNG image data.
#   - Convert BMP and WEBP to lossless PNG internally.
#   - Process multipage TIFF files.
#   - Use only the first frame of animated WEBP files.
#   - Preserve original PDF pages without rasterization.
#   - Atomic output creation.
#
# IMAGE QUALITY:
#   JPEG and PNG files are inserted without Pillow PDF conversion.
#   No image downsampling or JPEG recompression is performed.
#
# OUTPUT:
#   User-selected combined PDF.
#
# DEPENDENCIES:
#   py -m pip install pymupdf Pillow pypdf tkinterdnd2
# =============================================================================


# === IMPORTS ===

import io
import os
import sys
import tempfile
import traceback

from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pymupdf
from PIL import Image, ImageSequence
from pypdf import PdfWriter
from tkinterdnd2 import DND_FILES, TkinterDnD


# === CONFIGURATION ===

SCRIPT_NAME = "gaspar-pdf-image-merger.py"
SCRIPT_VERSION = "1.2.0"

WINDOW_TITLE = "GASPAR OS | PDF & IMAGE MERGER"

WINDOW_WIDTH = 900
WINDOW_HEIGHT = 650

BACKGROUND = "#F2F4F7"
BLUE = "#245A81"
BLUE_HOVER = "#193F5C"
WHITE = "#FFFFFF"
TEXT = "#263238"
MUTED = "#687782"
BORDER = "#D8DEE5"

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
    ".webp",
}

IMAGE_DPI = 300

FILE_TYPES = [
    (
        "Supported files",
        "*.pdf *.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp",
    ),
    ("PDF files", "*.pdf"),
    ("Image files", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp"),
    ("All files", "*.*"),
]


# === IMAGE CONVERSION ===

def image_to_pdf_bytes(image_path):
    """
    Convert one image source into a temporary PDF in memory.

    JPEG and PNG:
        Original image bytes are inserted directly.

    TIFF:
        Each TIFF frame is converted to a lossless PNG page.

    BMP and WEBP:
        First frame is converted to a lossless PNG page.

    Animated WEBP:
        Only the first frame is processed.
    """

    image_path = Path(image_path)
    extension = image_path.suffix.lower()

    pdf_document = pymupdf.open()

    try:

        # -- TIFF: process each actual TIFF page --

        if extension in {".tif", ".tiff"}:

            with Image.open(image_path) as source:

                for frame in ImageSequence.Iterator(source):

                    frame_image = frame.copy()

                    if frame_image.mode not in {
                        "RGB",
                        "RGBA",
                        "L",
                        "LA",
                        "P",
                    }:
                        frame_image = frame_image.convert("RGB")

                    image_buffer = io.BytesIO()

                    frame_image.save(
                        image_buffer,
                        format="PNG",
                        optimize=False,
                    )

                    png_bytes = image_buffer.getvalue()

                    width, height = frame_image.size

                    page_width = width * 72 / IMAGE_DPI
                    page_height = height * 72 / IMAGE_DPI

                    page = pdf_document.new_page(
                        width=page_width,
                        height=page_height,
                    )

                    page.insert_image(
                        page.rect,
                        stream=png_bytes,
                    )

                    frame_image.close()
                    image_buffer.close()

        # -- JPEG / PNG: insert original bytes directly --

        elif extension in {".jpg", ".jpeg", ".png"}:

            image_bytes = image_path.read_bytes()

            with Image.open(image_path) as source:
                width, height = source.size

            page_width = width * 72 / IMAGE_DPI
            page_height = height * 72 / IMAGE_DPI

            page = pdf_document.new_page(
                width=page_width,
                height=page_height,
            )

            page.insert_image(
                page.rect,
                stream=image_bytes,
            )

        # -- BMP / WEBP: lossless PNG conversion --

        elif extension in {".bmp", ".webp"}:

            with Image.open(image_path) as source:

                # Do not iterate animated WEBP frames.
                source.seek(0)

                frame_image = source.copy()

                if frame_image.mode not in {
                    "RGB",
                    "RGBA",
                    "L",
                    "LA",
                    "P",
                }:
                    frame_image = frame_image.convert("RGB")

                image_buffer = io.BytesIO()

                frame_image.save(
                    image_buffer,
                    format="PNG",
                    optimize=False,
                )

                png_bytes = image_buffer.getvalue()

                width, height = frame_image.size

                page_width = width * 72 / IMAGE_DPI
                page_height = height * 72 / IMAGE_DPI

                page = pdf_document.new_page(
                    width=page_width,
                    height=page_height,
                )

                page.insert_image(
                    page.rect,
                    stream=png_bytes,
                )

                frame_image.close()
                image_buffer.close()

        else:
            raise ValueError(
                f"Unsupported image format: {extension}"
            )

        return pdf_document.tobytes(
            garbage=4,
            deflate=True,
        )

    finally:
        pdf_document.close()


# === MAIN APPLICATION ===

class PDFImageMerger:

    def __init__(self, root):

        self.root = root
        self.files = []

        self.root.title(WINDOW_TITLE)
        self.root.geometry(
            f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}"
        )
        self.root.minsize(760, 540)
        self.root.configure(bg=BACKGROUND)

        self.configure_styles()
        self.build_interface()

    # -- STYLE --

    def configure_styles(self):

        style = ttk.Style()

        style.theme_use("clam")

        style.configure(
            "Queue.Vertical.TScrollbar",
            background=BACKGROUND,
            troughcolor=WHITE,
            bordercolor=WHITE,
            arrowcolor=TEXT,
        )

    # -- INTERFACE --

    def build_interface(self):

        # -- HEADER --

        header = tk.Frame(
            self.root,
            bg=WHITE,
            height=76,
        )
        header.pack(fill="x")

        header.pack_propagate(False)

        title_frame = tk.Frame(
            header,
            bg=WHITE,
        )
        title_frame.pack(
            side="left",
            padx=24,
            pady=14,
        )

        tk.Label(
            title_frame,
            text="GASPAR OS",
            font=("Segoe UI", 10, "bold"),
            fg=BLUE,
            bg=WHITE,
        ).pack(anchor="w")

        tk.Label(
            title_frame,
            text="PDF & IMAGE MERGER",
            font=("Segoe UI", 16, "bold"),
            fg=TEXT,
            bg=WHITE,
        ).pack(anchor="w")

        tk.Label(
            header,
            text=f"v{SCRIPT_VERSION}",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=WHITE,
        ).pack(
            side="right",
            padx=24,
        )

        # -- MAIN CONTAINER --

        main = tk.Frame(
            self.root,
            bg=BACKGROUND,
            padx=22,
            pady=18,
        )
        main.pack(
            fill="both",
            expand=True,
        )

        # -- ACTION BUTTONS --

        action_frame = tk.Frame(
            main,
            bg=BACKGROUND,
        )
        action_frame.pack(
            fill="x",
            pady=(0, 14),
        )

        self.create_button(
            action_frame,
            "ADD FILES",
            self.add_files,
        ).pack(side="left", padx=(0, 7))

        self.create_button(
            action_frame,
            "ADD FOLDER",
            self.add_folder,
        ).pack(side="left", padx=7)

        self.create_button(
            action_frame,
            "REMOVE",
            self.remove_selected,
            secondary=True,
        ).pack(side="left", padx=7)

        self.create_button(
            action_frame,
            "CLEAR",
            self.clear_queue,
            secondary=True,
        ).pack(side="left", padx=7)

        # -- QUEUE PANEL --

        queue_panel = tk.Frame(
            main,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        queue_panel.pack(
            fill="both",
            expand=True,
        )

        queue_header = tk.Frame(
            queue_panel,
            bg=WHITE,
            padx=16,
            pady=13,
        )
        queue_header.pack(fill="x")

        tk.Label(
            queue_header,
            text="DOCUMENT QUEUE",
            font=("Segoe UI", 11, "bold"),
            fg=TEXT,
            bg=WHITE,
        ).pack(side="left")

        self.counter_label = tk.Label(
            queue_header,
            text="0 FILES",
            font=("Segoe UI", 9, "bold"),
            fg=BLUE,
            bg=WHITE,
        )
        self.counter_label.pack(side="right")

        # -- DROP AREA --

        self.drop_label = tk.Label(
            queue_panel,
            text="DROP PDF FILES AND IMAGES HERE",
            font=("Segoe UI", 10, "bold"),
            fg=BLUE,
            bg="#EDF3F8",
            padx=12,
            pady=15,
            cursor="hand2",
        )
        self.drop_label.pack(
            fill="x",
            padx=14,
            pady=(0, 12),
        )

        # -- LISTBOX --

        list_frame = tk.Frame(
            queue_panel,
            bg=WHITE,
            padx=14,
            pady=0,
        )
        list_frame.pack(
            fill="both",
            expand=True,
        )

        self.listbox = tk.Listbox(
            list_frame,
            font=("Segoe UI", 10),
            bg=WHITE,
            fg=TEXT,
            selectbackground=BLUE,
            selectforeground=WHITE,
            activestyle="none",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            selectmode=tk.EXTENDED,
        )

        scrollbar = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.listbox.yview,
            style="Queue.Vertical.TScrollbar",
        )

        self.listbox.configure(
            yscrollcommand=scrollbar.set
        )

        self.listbox.pack(
            side="left",
            fill="both",
            expand=True,
        )

        scrollbar.pack(
            side="right",
            fill="y",
        )

        # -- DRAG AND DROP REGISTRATION --

        drop_targets = [
            self.listbox,
            self.drop_label,
            queue_panel,
            list_frame,
        ]

        for widget in drop_targets:

            widget.drop_target_register(DND_FILES)

            widget.dnd_bind(
                "<<Drop>>",
                self.on_drop,
            )

        # -- REORDER BUTTONS --

        reorder_frame = tk.Frame(
            main,
            bg=BACKGROUND,
        )
        reorder_frame.pack(
            fill="x",
            pady=(12, 12),
        )

        self.create_button(
            reorder_frame,
            "MOVE UP",
            self.move_up,
            secondary=True,
        ).pack(side="left", padx=(0, 7))

        self.create_button(
            reorder_frame,
            "MOVE DOWN",
            self.move_down,
            secondary=True,
        ).pack(side="left", padx=7)

        # -- FOOTER --

        footer = tk.Frame(
            main,
            bg=BACKGROUND,
        )
        footer.pack(fill="x")

        self.create_button(
            footer,
            "COMBINE PDF",
            self.combine_pdf,
            primary=True,
        ).pack(side="right")

        self.status_label = tk.Label(
            footer,
            text="Ready",
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=BACKGROUND,
        )
        self.status_label.pack(
            side="left",
            pady=10,
        )

    # -- BUTTON FACTORY --

    def create_button(
        self,
        parent,
        text,
        command,
        secondary=False,
        primary=False,
    ):

        if primary:
            background = BLUE
            foreground = WHITE
            active = BLUE_HOVER

        elif secondary:
            background = "#E7ECF1"
            foreground = TEXT
            active = "#D6DEE6"

        else:
            background = BLUE
            foreground = WHITE
            active = BLUE_HOVER

        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Segoe UI", 9, "bold"),
            bg=background,
            fg=foreground,
            activebackground=active,
            activeforeground=foreground,
            relief="flat",
            borderwidth=0,
            padx=16,
            pady=10,
            cursor="hand2",
        )

    # === QUEUE MANAGEMENT ===

    # -- ADD FILES --

    def add_files(self):

        paths = filedialog.askopenfilenames(
            title="Select PDF files and images",
            filetypes=FILE_TYPES,
        )

        if paths:
            self.add_paths(paths)

    # -- ADD FOLDER --

    def add_folder(self):

        folder = filedialog.askdirectory(
            title="Select folder"
        )

        if not folder:
            return

        folder_path = Path(folder)

        paths = sorted(
            (
                path
                for path in folder_path.rglob("*")
                if path.is_file()
                and path.suffix.lower() in SUPPORTED_EXTENSIONS
            ),
            key=lambda path: str(path).lower(),
        )

        self.add_paths(paths)

    # -- DRAG AND DROP --

    def on_drop(self, event):

        try:

            paths = self.root.tk.splitlist(event.data)

            self.add_paths(paths)

        except Exception as error:

            messagebox.showerror(
                "Drag & Drop Error",
                str(error),
            )

        return event.action

    # -- ADD PATHS --

    def add_paths(self, paths):

        existing = {
            str(Path(path).resolve()).casefold()
            for path in self.files
        }

        added = 0
        rejected = 0

        for raw_path in paths:

            path = Path(raw_path).expanduser()

            if not path.is_file():
                rejected += 1
                continue

            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                rejected += 1
                continue

            normalized = str(path.resolve()).casefold()

            if normalized in existing:
                continue

            self.files.append(path.resolve())
            existing.add(normalized)

            added += 1

        self.refresh_queue()

        if added:
            self.status_label.configure(
                text=f"{added} file(s) added"
            )

        if rejected:
            messagebox.showwarning(
                "Unsupported Files",
                f"{rejected} file(s) were skipped.",
            )

    # -- REFRESH QUEUE --

    def refresh_queue(self, selection=None):

        self.listbox.delete(0, tk.END)

        for index, path in enumerate(self.files, start=1):

            self.listbox.insert(
                tk.END,
                f"{index:03d}   {path.name}",
            )

        self.counter_label.configure(
            text=f"{len(self.files)} FILES"
        )

        if selection:
            for index in selection:
                if index < len(self.files):
                    self.listbox.selection_set(index)

    # -- REMOVE --

    def remove_selected(self):

        selected = list(
            self.listbox.curselection()
        )

        if not selected:
            return

        for index in reversed(selected):
            del self.files[index]

        self.refresh_queue()

        self.status_label.configure(
            text="Selected files removed"
        )

    # -- CLEAR --

    def clear_queue(self):

        if not self.files:
            return

        confirm = messagebox.askyesno(
            "Clear Queue",
            "Remove all files from DOCUMENT QUEUE?",
        )

        if not confirm:
            return

        self.files.clear()

        self.refresh_queue()

        self.status_label.configure(
            text="Queue cleared"
        )

    # -- MOVE UP --

    def move_up(self):

        selected = list(
            self.listbox.curselection()
        )

        if not selected or selected[0] == 0:
            return

        for index in selected:

            self.files[index - 1], self.files[index] = (
                self.files[index],
                self.files[index - 1],
            )

        new_selection = [
            index - 1
            for index in selected
        ]

        self.refresh_queue(new_selection)

    # -- MOVE DOWN --

    def move_down(self):

        selected = list(
            self.listbox.curselection()
        )

        if not selected or selected[-1] >= len(self.files) - 1:
            return

        for index in reversed(selected):

            self.files[index + 1], self.files[index] = (
                self.files[index],
                self.files[index + 1],
            )

        new_selection = [
            index + 1
            for index in selected
        ]

        self.refresh_queue(new_selection)

    # === PDF GENERATION ===

    # -- COMBINE --

    def combine_pdf(self):

        if not self.files:

            messagebox.showwarning(
                "Empty Queue",
                "Add PDF files or images first.",
            )
            return

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        output_path = filedialog.asksaveasfilename(
            title="Save Combined PDF",
            defaultextension=".pdf",
            initialfile=f"Combined_Documents_{timestamp}.pdf",
            filetypes=[("PDF files", "*.pdf")],
        )

        if not output_path:
            return

        output_path = Path(output_path).resolve()

        input_paths = {
            str(path.resolve()).casefold()
            for path in self.files
        }

        if str(output_path).casefold() in input_paths:

            messagebox.showerror(
                "Invalid Output",
                "The output PDF cannot overwrite a source file.",
            )
            return

        writer = PdfWriter()
        temporary_path = None

        try:

            total = len(self.files)

            for index, source_path in enumerate(
                self.files,
                start=1,
            ):

                self.status_label.configure(
                    text=f"Processing {index}/{total}: {source_path.name}"
                )

                self.root.update_idletasks()

                extension = source_path.suffix.lower()

                # -- ORIGINAL PDF: append without rasterization --

                if extension == ".pdf":

                    writer.append(str(source_path))

                # -- IMAGE: create PDF pages in memory --

                else:

                    image_pdf = image_to_pdf_bytes(
                        source_path
                    )

                    writer.append(
                        io.BytesIO(image_pdf)
                    )

            # -- TEMPORARY OUTPUT --

            output_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{output_path.stem}_",
                suffix=".tmp",
                dir=str(output_path.parent),
            )

            os.close(file_descriptor)

            temporary_path = Path(temporary_name)

            # -- WRITE PDF --

            with open(temporary_path, "wb") as output_file:

                writer.write(output_file)

            writer.close()

            # -- ATOMIC COMMIT --

            os.replace(
                temporary_path,
                output_path,
            )

            temporary_path = None

            self.status_label.configure(
                text="PDF created successfully"
            )

            messagebox.showinfo(
                "PDF Created",
                (
                    f"Combined PDF created successfully.\n\n"
                    f"FILE: {output_path.name}\n"
                    f"SCRIPT: {SCRIPT_NAME}\n"
                    f"VERSION: {SCRIPT_VERSION}\n"
                    f"DOCUMENTS: {total}\n\n"
                    f"LOCATION:\n{output_path}"
                ),
            )

        except Exception as error:

            try:
                writer.close()
            except Exception:
                pass

            if temporary_path and temporary_path.exists():

                try:
                    temporary_path.unlink()
                except OSError:
                    pass

            self.status_label.configure(
                text="PDF generation failed"
            )

            messagebox.showerror(
                "PDF Generation Error",
                (
                    f"An error occurred while creating the PDF.\n\n"
                    f"{error}\n\n"
                    f"SCRIPT: {SCRIPT_NAME}\n"
                    f"VERSION: {SCRIPT_VERSION}"
                ),
            )

            traceback.print_exc()


# === APPLICATION ENTRY POINT ===

def main():

    try:

        root = TkinterDnD.Tk()

        PDFImageMerger(root)

        root.mainloop()

    except Exception:

        error_text = traceback.format_exc()

        print(
            f"\nSCRIPT: {SCRIPT_NAME}"
            f"\nVERSION: {SCRIPT_VERSION}"
            f"\n\n{error_text}"
        )

        try:

            messagebox.showerror(
                "Application Error",
                error_text,
            )

        except Exception:
            pass

        raise SystemExit(1)


if __name__ == "__main__":
    main()


# =============================================================================
# END OF SCRIPT
# =============================================================================
