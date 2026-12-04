
# -*- coding: utf-8 -*-
# =============================================================================
# SCRIPT NAME:        batch_sanitizer.py
# SCRIPT VERSION:     3.0.1
# PROJECT:            GASPAR OS
# PURPOSE:            GUI-based batch PDF sanitization and SSN redaction.
# REGRESSION GUARD:   Never instantiate CTkFont / tkinter.font.Font at module
#                     scope. Create the root window first, then initialize
#                     fonts inside the application instance.
#
# INPUT:              User-selected PDF folder.
# OUTPUT:             User-selected output folder.
# SETTINGS:           batch_sanitizer.preferences.json
#
# REQUIREMENTS:
#   Python 3.10+
#   customtkinter
#   pymupdf
#
# EXECUTION:
#   py batch_sanitizer.py
# =============================================================================


# === IMPORTS =================================================================

import json
import logging
import re
import sys
import tempfile
import threading

from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import pymupdf


# === APPLICATION CONSTANTS ===================================================

APP_NAME = "BATCH SANITIZER"
APP_VERSION = "3.0.1"
SCRIPT_NAME = "batch_sanitizer.py"

FONT_FAMILY = "Segoe UI"

# -- Window / panels ----------------------------------------------------------

WINDOW_BG = ("#EBEBEB", "#242424")
PANEL_BG = ("#DBDBDB", "#2B2B2B")
GRID_CONTAINER = ("#F5F5F5", "#242424")

# -- Text ---------------------------------------------------------------------

TEXT = ("#1A1A1A", "#DCE4EE")
TEXT_MUTED = ("#737373", "#A6A6A6")
TEXT_FOOTER = ("#8C8C8C", "#8C8C8C")

# -- Brand --------------------------------------------------------------------

BRAND = "#245A81"
BRAND_HOVER = "#193F5C"
BRAND_TEXT = "#FFFFFF"

STATUS_OK = "#269B68"

# -- Standard buttons ---------------------------------------------------------

BTN = ("#3B8ED0", "#1F6AA5")
BTN_HOVER = ("#36719F", "#144870")
BTN_TEXT = ("#DCE4EE", "#DCE4EE")
BTN_BORDER = ("#3E454A", "#949A9F")
BTN_TEXT_DIS = ("#BDBDBD", "#999999")

# -- Outline buttons ----------------------------------------------------------

OUTLINE_TEXT = ("#333333", "#D9D9D9")
OUTLINE_HOVER = ("#E0E0E0", "#404040")

# -- Entries ------------------------------------------------------------------

ENTRY_BG = ("#F9F9FA", "#343638")
ENTRY_BORDER = ("#979DA2", "#565B5E")
ENTRY_PLACEHOLDER = ("#858585", "#9E9E9E")

# -- Checkbox -----------------------------------------------------------------

CHECK_MARK = ("#DCE4EE", "#E5E5E5")

# -- OptionMenu ----------------------------------------------------------------

MENU_BTN = ("#36719F", "#144870")
MENU_BTN_HOVER = ("#27577D", "#203A4F")
MENU_DROP_BG = ("#E5E5E5", "#333333")
MENU_DROP_HOVER = ("#BFBFBF", "#474747")
MENU_DROP_TEXT = ("#1A1A1A", "#E5E5E5")

# -- Scrollbar -----------------------------------------------------------------

SCROLL_BTN = ("#B3B3B3", "#595959")
SCROLL_HOVER = ("#8C8C8C", "#7F7F7F")

# -- Queue rows ---------------------------------------------------------------

ROW = {
    "Light": {
        "even": "#FFFFFF",
        "odd": "#F3F6FA",
        "selected": "#DCEBFA",
        "text": "#263746",
        "muted": "#718292",
    },
    "Dark": {
        "even": "#202B38",
        "odd": "#263342",
        "selected": "#254B70",
        "text": "#E6EDF4",
        "muted": "#A5B3C0",
    },
}

# -- PDF engine ---------------------------------------------------------------

RENDER_DPI = 300

REDACTION_FILL = (1, 1, 1)

OUTPUT_FOLDER_DEFAULT = "SANITIZED"

# -- Preferences --------------------------------------------------------------

DEBUG_LOG_FILE = Path(__file__).resolve().with_name("batch_sanitizer_debug.log")

PREFERENCES_FILE = (
    Path(__file__).resolve().with_name(
        "batch_sanitizer.preferences.json"
    )
)


# === REGULAR EXPRESSIONS =====================================================

# Detect nine-digit SSNs:
#
#   582-81-8727
#   582 81 8727
#   582818727
#
# Also permits whitespace and line breaks between individual digits.

SSN_RE = re.compile(
    r"(?<!\d)"
    r"\d"
    r"(?:[ \t\r\n\u00a0]{0,3}-?[ \t\r\n\u00a0]{0,3}\d){8}"
    r"(?!\d)"
)

WHITESPACE = set(" \t\r\n\u00a0")


# === LOGGING =================================================================

logging.basicConfig(
    level=logging.DEBUG,
    format=(
        "%(asctime)s | "
        "batch_sanitizer.py | "
        "%(levelname)s | "
        "%(message)s"
    ),
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            Path(__file__).resolve().with_name("batch_sanitizer_debug.log"),
            mode="a",
            encoding="utf-8",
        ),
    ],
    force=True,
)

LOGGER = logging.getLogger(SCRIPT_NAME)

LOGGER.debug(
    "DEBUG LOG INITIALIZED | SCRIPT=%s | VERSION=%s",
    SCRIPT_NAME,
    APP_VERSION,
)
LOGGER.debug(
    "REGRESSION RULE: NEVER CREATE CTKFONT OR TK FONT AT MODULE SCOPE; "
    "INITIALIZE ONLY AFTER ROOT WINDOW CREATION."
)


# =============================================================================
# PDF ENGINE
# =============================================================================


# === TEXT EXTRACTION =========================================================

def extract_page_characters(page):
    """
    Extract individual characters and their bounding boxes.

    Preserves line boundaries so fragmented SSNs can be detected.
    """

    raw = page.get_text("rawdict", sort=True)

    characters = []
    previous_line = False

    for block in raw.get("blocks", []):

        if "lines" not in block:
            continue

        for line in block["lines"]:

            if previous_line:

                characters.append({
                    "c": "\n",
                    "bbox": None,
                })

            previous_line = True

            for span in line.get("spans", []):

                for char in span.get("chars", []):

                    value = char.get("c", "")

                    if not value:
                        continue

                    characters.append({
                        "c": value,
                        "bbox": char.get("bbox"),
                    })

    return characters


# === SSN DETECTION ===========================================================

def find_ssn_matches(characters):

    page_text = "".join(
        item["c"] for item in characters
    )

    return list(
        SSN_RE.finditer(page_text)
    )


# === SSN REDACTION ===========================================================

def redact_ssn(page, characters, matches):
    """
    Redact the first five digits and their separators.

    Preserve the last four digits.

    Never print or log the actual SSN.
    """

    redacted_count = 0

    for match in matches:

        digit_count = 0
        sensitive_positions = []

        for position in range(
            match.start(),
            match.end()
        ):

            character = characters[position]["c"]

            sensitive_positions.append(position)

            if character.isdigit():

                digit_count += 1

                if digit_count == 5:
                    break

        if digit_count != 5:
            continue

        rectangles = []

        for position in sensitive_positions:

            bbox = characters[position]["bbox"]

            if not bbox:
                continue

            rect = pymupdf.Rect(bbox)

            if rect.is_empty or rect.is_infinite:
                continue

            # Expand slightly to avoid residual glyph pixels.

            rect.x0 -= 0.5
            rect.y0 -= 0.5
            rect.x1 += 0.5
            rect.y1 += 0.5

            rectangles.append(rect)

        if not rectangles:
            continue

        for rect in rectangles:

            page.add_redact_annot(
                rect,
                fill=REDACTION_FILL,
                cross_out=False,
            )

        redacted_count += 1

    if redacted_count:

        # Remove intersecting text, cover image pixels,
        # and remove intersecting vector graphics.

        page.apply_redactions(
            images=2,
            graphics=1,
            text=0,
        )

    return redacted_count


# === IMAGE-ONLY PAGE DETECTION ===============================================

def page_requires_ocr(page, characters):
    """
    Fail closed when a page contains images but no extractable text.

    Image-only pages cannot be certified without OCR.
    """

    has_text = any(
        item["c"].strip()
        for item in characters
    )

    if has_text:
        return False

    return bool(
        page.get_images(full=True)
    )


# === METADATA SANITIZATION ===================================================

def clear_metadata(document):

    document.set_metadata({
        "title": "",
        "author": "",
        "subject": "",
        "keywords": "",
        "creator": "",
        "producer": "",
    })

    document.set_xml_metadata("")


# === PDF RECONSTRUCTION ======================================================

def rebuild_pdf(source, destination):
    """
    Rebuild the document as rasterized pages.

    Original text layers, annotations, forms, links and
    document structure are not carried into the new PDF.
    """

    rebuilt = pymupdf.open()

    scale = RENDER_DPI / 72

    matrix = pymupdf.Matrix(
        scale,
        scale
    )

    try:

        for page_number, page in enumerate(
            source,
            start=1
        ):

            pixmap = page.get_pixmap(
                matrix=matrix,
                alpha=False,
                colorspace=pymupdf.csRGB,
                annots=True,
            )

            new_page = rebuilt.new_page(
                width=page.rect.width,
                height=page.rect.height,
            )

            new_page.insert_image(
                new_page.rect,
                pixmap=pixmap,
            )

            if not new_page.get_images(full=True):

                raise RuntimeError(
                    f"PAGE {page_number}: IMAGE RECONSTRUCTION FAILED"
                )

        clear_metadata(rebuilt)

        rebuilt.save(
            str(destination),
            garbage=4,
            clean=True,
            deflate=True,
        )

    finally:

        rebuilt.close()


# === OUTPUT VERIFICATION =====================================================

def verify_pdf(destination, expected_pages):
    """
    Verify that the rebuilt PDF opens correctly,
    has the expected page count, contains raster images,
    has no selectable text and has no standard metadata.
    """

    check = pymupdf.open(str(destination))

    try:

        if check.page_count != expected_pages:

            raise RuntimeError(
                "PAGE COUNT VERIFICATION FAILED"
            )

        for page_number, page in enumerate(
            check,
            start=1
        ):

            if not page.get_images(full=True):

                raise RuntimeError(
                    f"PAGE {page_number}: MISSING RASTER IMAGE"
                )

            if page.get_text().strip():

                raise RuntimeError(
                    f"PAGE {page_number}: UNEXPECTED TEXT LAYER"
                )

        metadata = check.metadata or {}

        fields = [
            "title",
            "author",
            "subject",
            "keywords",
            "creator",
            "producer",
        ]

        remaining = {
            key: metadata.get(key, "")
            for key in fields
            if metadata.get(key, "")
        }

        if remaining:

            raise RuntimeError(
                "STANDARD METADATA VERIFICATION FAILED"
            )

        xml_metadata = check.get_xml_metadata()

        if xml_metadata and xml_metadata.strip():

            raise RuntimeError(
                "XML METADATA VERIFICATION FAILED"
            )

        return True

    finally:

        check.close()


# === SINGLE PDF PROCESSOR ====================================================

def process_pdf(source_path, output_dir):
    """
    Process one PDF.

    Output is replaced only after successful verification.
    Existing outputs are preserved if processing fails.
    """

    destination = output_dir / source_path.name

    temporary_path = None

    ssn_count = 0

    LOGGER.info(
        "PROCESSING: %s",
        source_path.name
    )

    try:

        with pymupdf.open(str(source_path)) as source:

            if source.needs_pass:

                raise RuntimeError(
                    "ENCRYPTED PDF REQUIRES A PASSWORD"
                )

            if source.page_count == 0:

                raise RuntimeError(
                    "PDF CONTAINS NO PAGES"
                )

            expected_pages = source.page_count

            # ------------------------------------------------
            # SCAN ALL PAGES
            # ------------------------------------------------

            for page_number, page in enumerate(
                source,
                start=1
            ):

                characters = extract_page_characters(page)

                if page_requires_ocr(page, characters):

                    raise RuntimeError(
                        f"PAGE {page_number} REQUIRES OCR. "
                        "IMAGE-ONLY CONTENT CANNOT BE VERIFIED."
                    )

                matches = find_ssn_matches(characters)

                if matches:

                    count = redact_ssn(
                        page,
                        characters,
                        matches,
                    )

                    if count != len(matches):

                        raise RuntimeError(
                            f"PAGE {page_number}: "
                            "NOT ALL SSN REFERENCES COULD BE REDACTED"
                        )

                    ssn_count += count

                    LOGGER.info(
                        "PAGE %s: %s SSN REFERENCE(S) DETECTED",
                        page_number,
                        count,
                    )

            # ------------------------------------------------
            # TEMPORARY OUTPUT
            # ------------------------------------------------

            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                prefix="sanitizer_",
                dir=output_dir,
                delete=False,
            ) as temp_file:

                temporary_path = Path(temp_file.name)

            # ------------------------------------------------
            # REBUILD
            # ------------------------------------------------

            rebuild_pdf(
                source,
                temporary_path,
            )

        # ----------------------------------------------------
        # VERIFY
        # ----------------------------------------------------

        if not temporary_path.exists():

            raise RuntimeError(
                "TEMPORARY OUTPUT WAS NOT CREATED"
            )

        if temporary_path.stat().st_size == 0:

            raise RuntimeError(
                "OUTPUT FILE IS EMPTY"
            )

        verify_pdf(
            temporary_path,
            expected_pages,
        )

        # ----------------------------------------------------
        # ATOMIC OUTPUT
        # ----------------------------------------------------

        temporary_path.replace(destination)

        LOGGER.info(
            "PASS: %s | SSN REFERENCES: %s",
            source_path.name,
            ssn_count,
        )

        LOGGER.info(
            "OUTPUT: %s",
            destination,
        )

        return True, ssn_count, None

    except Exception as error:

        LOGGER.exception(
            "FAIL: %s | %s",
            source_path.name,
            error,
        )

        return False, ssn_count, str(error)

    finally:

        if temporary_path and temporary_path.exists():

            try:

                temporary_path.unlink()

            except OSError:

                LOGGER.warning(
                    "TEMPORARY FILE COULD NOT BE REMOVED: %s",
                    temporary_path.name,
                )


# =============================================================================
# GUI APPLICATION
# =============================================================================


# === FONT FACTORY ============================================================

def make_font(size, weight="normal"):
    """
    Create a CustomTkinter font.

    IMPORTANT REGRESSION RULE:
    This function may only be called AFTER the root window exists.
    Never call make_font() at module/global scope.
    """

    return ctk.CTkFont(
        family=FONT_FAMILY,
        size=size,
        weight=weight,
    )


# === GUI APPLICATION =========================================================

class BatchSanitizerApp:

    def __init__(self, root):

        self.root = root

        # -- Fonts: initialize only AFTER the root window exists -------------
        # Regression guard against:
        # RuntimeError: Too early to use font: no default root window
        self.initialize_fonts()

        self.root.title(
            f"GASPAR OS | {APP_NAME} | v{APP_VERSION}"
        )

        self.root.configure(
            fg_color=WINDOW_BG
        )

        self.root.resizable(True, True)

        self.configure_window()

        # -- Runtime state -----------------------------------

        self.is_processing = False

        self.pdf_files = []

        self.queue_rows = []

        self.preferences = self.load_preferences()

        self.appearance = self.preferences.get(
            "appearance",
            "SYSTEM"
        )

        self.input_var = ctk.StringVar(
            value=self.preferences.get("input_folder", "")
        )

        self.output_var = ctk.StringVar(
            value=self.preferences.get("output_folder", "")
        )

        ctk.set_appearance_mode(
            self.appearance.title()
        )

        # -- Build interface ---------------------------------

        self.build_interface()

        # -- Initial queue -----------------------------------

        if self.input_var.get():

            self.refresh_queue()

        self.set_status("READY.")

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.on_close,
        )

    # === FONT INITIALIZATION =================================================

    def initialize_fonts(self):
        """
        Create all application fonts after CTk() has created the root window.

        Do not move these declarations to module scope.
        """

        self.FONT_TITLE = make_font(11, "bold")
        self.FONT_SECTION = make_font(12, "bold")
        self.FONT_BODY = make_font(11)
        self.FONT_SMALL = make_font(10)
        self.FONT_BUTTON = make_font(13, "bold")
        self.FONT_MENU = make_font(9)

        LOGGER.info(
            "FONT INITIALIZATION PASS | ROOT WINDOW EXISTS | "
            "6 APPLICATION FONTS CREATED"
        )

    # === WINDOW =============================================================

    def configure_window(self):

        screen_width = self.root.winfo_screenwidth()

        screen_height = self.root.winfo_screenheight()

        width = min(
            1040,
            int(screen_width * 0.94)
        )

        height = min(
            960,
            int(screen_height * 0.94)
        )

        self.root.geometry(
            f"{width}x{height}"
        )

        self.root.minsize(
            800,
            650
        )

    # === PREFERENCES ========================================================

    def load_preferences(self):

        if not PREFERENCES_FILE.exists():

            return {}

        try:

            with open(
                PREFERENCES_FILE,
                "r",
                encoding="utf-8",
            ) as file:

                data = json.load(file)

            if not isinstance(data, dict):
                return {}

            return data

        except Exception as error:

            LOGGER.warning(
                "PREFERENCES COULD NOT BE LOADED: %s",
                error,
            )

            return {}

    def save_preferences(self):

        data = {
            "input_folder": self.input_var.get(),
            "output_folder": self.output_var.get(),
            "appearance": self.appearance,
        }

        try:

            temporary = PREFERENCES_FILE.with_suffix(
                ".tmp"
            )

            with open(
                temporary,
                "w",
                encoding="utf-8",
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4,
                )

            temporary.replace(
                PREFERENCES_FILE
            )

        except Exception as error:

            LOGGER.warning(
                "PREFERENCES COULD NOT BE SAVED: %s",
                error,
            )

    # === PANEL FACTORY ======================================================

    def make_panel(self, parent):

        return ctk.CTkFrame(
            parent,
            fg_color=PANEL_BG,
            corner_radius=9,
            border_width=0,
        )

    # === PRIMARY BUTTON FACTORY =============================================

    def make_primary_button(
        self,
        parent,
        text,
        command,
        **kwargs,
    ):

        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            height=43,
            corner_radius=8,
            border_width=0,
            fg_color=BRAND,
            hover_color=BRAND_HOVER,
            text_color=BRAND_TEXT,
            font=self.FONT_BUTTON,
            **kwargs,
        )

    # === OUTLINE BUTTON FACTORY =============================================

    def make_outline_button(
        self,
        parent,
        text,
        command,
        width=90,
    ):

        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            width=width,
            height=25,
            corner_radius=6,
            border_width=1,
            border_color=BTN_BORDER,
            fg_color="transparent",
            hover_color=OUTLINE_HOVER,
            text_color=OUTLINE_TEXT,
            font=self.FONT_SMALL,
        )

    # === INTERFACE ==========================================================

    def build_interface(self):

        self.main_frame = ctk.CTkFrame(
            self.root,
            fg_color="transparent",
        )

        self.main_frame.pack(
            fill="both",
            expand=True,
            padx=14,
            pady=9,
        )

        self.main_frame.grid_columnconfigure(
            0,
            weight=1,
        )

        self.main_frame.grid_rowconfigure(
            2,
            weight=1,
        )

        self.build_header()

        self.build_folder_panel()

        self.build_queue_panel()

        self.build_primary_action()

        self.build_status_bar()

    # === HEADER =============================================================

    def build_header(self):

        header = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent",
            height=22,
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(0, 6),
        )

        header.grid_columnconfigure(
            0,
            weight=1,
        )

        self.title_label = ctk.CTkLabel(
            header,
            text=APP_NAME,
            font=self.FONT_TITLE,
            text_color=TEXT,
        )

        self.title_label.grid(
            row=0,
            column=0,
            sticky="w",
        )

        self.version_label = ctk.CTkLabel(
            header,
            text=f"v{APP_VERSION}",
            font=self.FONT_SMALL,
            text_color=TEXT_MUTED,
        )

        self.version_label.grid(
            row=0,
            column=1,
            padx=(8, 12),
        )

        appearance_label = ctk.CTkLabel(
            header,
            text="APPEARANCE",
            font=self.FONT_SMALL,
            text_color=TEXT_MUTED,
        )

        appearance_label.grid(
            row=0,
            column=2,
            padx=(0, 6),
        )

        self.appearance_menu = ctk.CTkOptionMenu(
            header,
            values=["SYSTEM", "LIGHT", "DARK"],
            variable=ctk.StringVar(
                value=self.appearance
            ),
            command=self.change_appearance,
            width=105,
            height=25,
            corner_radius=6,
            fg_color=BTN,
            button_color=MENU_BTN,
            button_hover_color=MENU_BTN_HOVER,
            text_color=BTN_TEXT,
            dropdown_fg_color=MENU_DROP_BG,
            dropdown_hover_color=MENU_DROP_HOVER,
            dropdown_text_color=MENU_DROP_TEXT,
            font=self.FONT_SMALL,
            dropdown_font=self.FONT_MENU,
        )

        self.appearance_menu.grid(
            row=0,
            column=3,
        )

    # === FOLDER PANEL =======================================================

    def build_folder_panel(self):

        panel = self.make_panel(
            self.main_frame
        )

        panel.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(0, 7),
        )

        panel.grid_columnconfigure(
            1,
            weight=1,
        )

        # -- Input -----------------------------------------------------------

        input_label = ctk.CTkLabel(
            panel,
            text="INPUT FOLDER",
            width=105,
            anchor="w",
            font=self.FONT_SMALL,
            text_color=TEXT,
        )

        input_label.grid(
            row=0,
            column=0,
            padx=(10, 7),
            pady=(8, 4),
        )

        self.input_entry = ctk.CTkEntry(
            panel,
            textvariable=self.input_var,
            height=31,
            corner_radius=6,
            border_width=2,
            border_color=ENTRY_BORDER,
            fg_color=ENTRY_BG,
            text_color=TEXT,
            placeholder_text="SELECT SOURCE FOLDER",
            placeholder_text_color=ENTRY_PLACEHOLDER,
            font=self.FONT_BODY,
        )

        self.input_entry.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(0, 7),
            pady=(8, 4),
        )

        self.input_browse = ctk.CTkButton(
            panel,
            text="BROWSE",
            command=self.browse_input,
            width=95,
            height=31,
            corner_radius=6,
            fg_color=BTN,
            hover_color=BTN_HOVER,
            text_color=BTN_TEXT,
            font=self.FONT_SMALL,
        )

        self.input_browse.grid(
            row=0,
            column=2,
            padx=(0, 10),
            pady=(8, 4),
        )

        # -- Output ----------------------------------------------------------

        output_label = ctk.CTkLabel(
            panel,
            text="OUTPUT FOLDER",
            width=105,
            anchor="w",
            font=self.FONT_SMALL,
            text_color=TEXT,
        )

        output_label.grid(
            row=1,
            column=0,
            padx=(10, 7),
            pady=(4, 8),
        )

        self.output_entry = ctk.CTkEntry(
            panel,
            textvariable=self.output_var,
            height=31,
            corner_radius=6,
            border_width=2,
            border_color=ENTRY_BORDER,
            fg_color=ENTRY_BG,
            text_color=TEXT,
            placeholder_text="SELECT DESTINATION FOLDER",
            placeholder_text_color=ENTRY_PLACEHOLDER,
            font=self.FONT_BODY,
        )

        self.output_entry.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=(0, 7),
            pady=(4, 8),
        )

        self.output_browse = ctk.CTkButton(
            panel,
            text="BROWSE",
            command=self.browse_output,
            width=95,
            height=31,
            corner_radius=6,
            fg_color=BTN,
            hover_color=BTN_HOVER,
            text_color=BTN_TEXT,
            font=self.FONT_SMALL,
        )

        self.output_browse.grid(
            row=1,
            column=2,
            padx=(0, 10),
            pady=(4, 8),
        )

    # === QUEUE PANEL ========================================================

    def build_queue_panel(self):

        self.queue_panel = self.make_panel(
            self.main_frame
        )

        self.queue_panel.grid(
            row=2,
            column=0,
            sticky="nsew",
            pady=(0, 7),
        )

        self.queue_panel.grid_columnconfigure(
            0,
            weight=1,
        )

        self.queue_panel.grid_rowconfigure(
            1,
            weight=1,
        )

        # -- Queue header ----------------------------------------------------

        queue_header = ctk.CTkFrame(
            self.queue_panel,
            fg_color="transparent",
        )

        queue_header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=11,
            pady=(8, 5),
        )

        queue_header.grid_columnconfigure(
            0,
            weight=1,
        )

        self.queue_title = ctk.CTkLabel(
            queue_header,
            text="DOCUMENT QUEUE",
            font=self.FONT_SECTION,
            text_color=TEXT,
        )

        self.queue_title.grid(
            row=0,
            column=0,
            sticky="w",
        )

        self.queue_count_label = ctk.CTkLabel(
            queue_header,
            text="0 PDF FILES",
            font=self.FONT_SMALL,
            text_color=TEXT_MUTED,
        )

        self.queue_count_label.grid(
            row=0,
            column=1,
        )

        # -- Scroll frame ----------------------------------------------------

        self.scroll_frame = ctk.CTkScrollableFrame(
            self.queue_panel,
            fg_color=GRID_CONTAINER,
            corner_radius=6,
            scrollbar_button_color=SCROLL_BTN,
            scrollbar_button_hover_color=SCROLL_HOVER,
        )

        self.scroll_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
            pady=(0, 7),
        )

        self.scroll_frame.grid_columnconfigure(
            1,
            weight=1,
        )

        # -- Footer ----------------------------------------------------------

        footer = ctk.CTkFrame(
            self.queue_panel,
            fg_color="transparent",
        )

        footer.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=10,
            pady=(0, 8),
        )

        self.refresh_button = self.make_outline_button(
            footer,
            "REFRESH",
            self.refresh_queue,
            width=82,
        )

        self.refresh_button.pack(
            side="left",
            padx=(0, 5),
        )

        self.clear_button = self.make_outline_button(
            footer,
            "CLEAR QUEUE",
            self.clear_queue,
            width=90,
        )

        self.clear_button.pack(
            side="left",
            padx=(0, 5),
        )

    # === PRIMARY ACTION =====================================================

    def build_primary_action(self):

        self.sanitize_button = self.make_primary_button(
            self.main_frame,
            "SANITIZE PDFS",
            self.start_processing,
        )

        self.sanitize_button.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(0, 5),
        )

    # === STATUS BAR =========================================================

    def build_status_bar(self):

        status_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent",
            height=18,
        )

        status_frame.grid(
            row=4,
            column=0,
            sticky="ew",
        )

        status_frame.grid_columnconfigure(
            1,
            weight=1,
        )

        self.status_dot = ctk.CTkLabel(
            status_frame,
            text="●",
            font=self.FONT_SMALL,
            text_color=STATUS_OK,
        )

        self.status_dot.grid(
            row=0,
            column=0,
            padx=(2, 5),
        )

        self.status_label = ctk.CTkLabel(
            status_frame,
            text="READY.",
            font=self.FONT_SMALL,
            text_color=TEXT_MUTED,
            anchor="w",
        )

        self.status_label.grid(
            row=0,
            column=1,
            sticky="w",
        )

        self.script_label = ctk.CTkLabel(
            status_frame,
            text=SCRIPT_NAME,
            font=self.FONT_SMALL,
            text_color=TEXT_FOOTER,
        )

        self.script_label.grid(
            row=0,
            column=2,
            sticky="e",
        )

    # === STATUS UPDATE ======================================================

    def set_status(self, message):

        self.status_label.configure(
            text=message.upper()
        )

    # === APPEARANCE =========================================================

    def change_appearance(self, value):

        self.appearance = value.upper()

        ctk.set_appearance_mode(
            self.appearance.title()
        )

        self.refresh_row_appearance()

        self.save_preferences()

        self.set_status(
            f"APPEARANCE: {self.appearance}"
        )

    def refresh_row_appearance(self):

        mode = ctk.get_appearance_mode()

        colors = ROW.get(
            mode,
            ROW["Light"]
        )

        for index, item in enumerate(self.queue_rows):

            background = (
                colors["even"]
                if index % 2 == 0
                else colors["odd"]
            )

            item["frame"].configure(
                fg_color=background
            )

            item["number"].configure(
                text_color=colors["muted"]
            )

            item["filename"].configure(
                text_color=colors["text"]
            )

    # === INPUT PICKER =======================================================

    def browse_input(self):

        selected = filedialog.askdirectory(
            parent=self.root,
            title="SELECT INPUT FOLDER",
            initialdir=self.input_var.get() or None,
        )

        if not selected:
            return

        self.input_var.set(selected)

        if not self.output_var.get():

            self.output_var.set(
                str(Path(selected) / OUTPUT_FOLDER_DEFAULT)
            )

        self.save_preferences()

        self.refresh_queue()

    # === OUTPUT PICKER ======================================================

    def browse_output(self):

        selected = filedialog.askdirectory(
            parent=self.root,
            title="SELECT OUTPUT FOLDER",
            initialdir=self.output_var.get() or None,
        )

        if not selected:
            return

        self.output_var.set(selected)

        self.save_preferences()

        self.set_status(
            "OUTPUT FOLDER UPDATED."
        )

    # === QUEUE REFRESH ======================================================

    def refresh_queue(self):

        if self.is_processing:
            return

        input_text = self.input_var.get().strip()

        if not input_text:

            self.pdf_files = []

            self.render_queue()

            self.set_status(
                "SELECT AN INPUT FOLDER."
            )

            return

        input_dir = Path(
            input_text
        ).expanduser()

        if not input_dir.exists() or not input_dir.is_dir():

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "INPUT FOLDER DOES NOT EXIST.",
                parent=self.root,
            )

            self.pdf_files = []

            self.render_queue()

            return

        self.set_status(
            "INDEXING PDF FILES..."
        )

        self.pdf_files = sorted(
            (
                path
                for path in input_dir.iterdir()
                if path.is_file()
                and path.suffix.lower() == ".pdf"
            ),
            key=lambda path: path.name.lower(),
        )

        self.render_queue()

        self.save_preferences()

        self.set_status(
            f"READY. | {len(self.pdf_files)} PDF FILES FOUND."
        )

    # === QUEUE RENDER =======================================================

    def render_queue(self):

        for widget in self.scroll_frame.winfo_children():

            widget.destroy()

        self.queue_rows = []

        mode = ctk.get_appearance_mode()

        colors = ROW.get(
            mode,
            ROW["Light"]
        )

        for index, pdf in enumerate(self.pdf_files):

            background = (
                colors["even"]
                if index % 2 == 0
                else colors["odd"]
            )

            row = ctk.CTkFrame(
                self.scroll_frame,
                fg_color=background,
                corner_radius=4,
                height=30,
            )

            row.grid(
                row=index,
                column=0,
                sticky="ew",
                padx=1,
                pady=1,
            )

            row.grid_columnconfigure(
                1,
                weight=1,
            )

            number = ctk.CTkLabel(
                row,
                text=f"{index + 1:03d}",
                width=43,
                font=self.FONT_SMALL,
                text_color=colors["muted"],
            )

            number.grid(
                row=0,
                column=0,
                padx=(3, 6),
                pady=1,
            )

            filename = ctk.CTkLabel(
                row,
                text=pdf.name,
                anchor="w",
                font=self.FONT_BODY,
                text_color=colors["text"],
            )

            filename.grid(
                row=0,
                column=1,
                sticky="ew",
                padx=(0, 5),
                pady=1,
            )

            status = ctk.CTkLabel(
                row,
                text="WAITING",
                width=85,
                anchor="e",
                font=self.FONT_SMALL,
                text_color=colors["muted"],
            )

            status.grid(
                row=0,
                column=2,
                padx=(0, 8),
                pady=1,
            )

            self.queue_rows.append({
                "frame": row,
                "number": number,
                "filename": filename,
                "status": status,
            })

        self.queue_count_label.configure(
            text=f"{len(self.pdf_files)} PDF FILES"
        )

    # === QUEUE CLEAR ========================================================

    def clear_queue(self):

        if self.is_processing:
            return

        self.pdf_files = []

        self.render_queue()

        self.set_status(
            "QUEUE CLEARED."
        )

    # === PROCESSING STATE ===================================================

    def set_processing_state(self, enabled):

        state = "disabled" if enabled else "normal"

        self.is_processing = enabled

        self.sanitize_button.configure(
            state=state,
            text=(
                "PROCESSING..."
                if enabled
                else "SANITIZE PDFS"
            ),
            text_color=(
                BTN_TEXT_DIS
                if enabled
                else BRAND_TEXT
            ),
        )

        self.input_browse.configure(
            state=state,
        )

        self.output_browse.configure(
            state=state,
        )

        self.refresh_button.configure(
            state=state,
        )

        self.clear_button.configure(
            state=state,
        )

    # === START PROCESSING ===================================================

    def start_processing(self):

        if self.is_processing:
            return

        input_text = self.input_var.get().strip()

        output_text = self.output_var.get().strip()

        if not input_text:

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "SELECT AN INPUT FOLDER.",
                parent=self.root,
            )

            return

        if not output_text:

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "SELECT AN OUTPUT FOLDER.",
                parent=self.root,
            )

            return

        input_dir = Path(
            input_text
        ).expanduser().resolve()

        output_dir = Path(
            output_text
        ).expanduser().resolve()

        if not input_dir.exists() or not input_dir.is_dir():

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "INVALID INPUT FOLDER.",
                parent=self.root,
            )

            return

        if input_dir == output_dir:

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "INPUT AND OUTPUT FOLDERS MUST BE DIFFERENT.",
                parent=self.root,
            )

            return

        if not self.pdf_files:

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "NO PDF FILES FOUND.",
                parent=self.root,
            )

            return

        if not messagebox.askyesno(
            APP_NAME,
            f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
            f"PDF FILES: {len(self.pdf_files)}\n\n"
            f"START SANITIZATION?",
            parent=self.root,
        ):

            return

        try:

            output_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

        except Exception as error:

            messagebox.showerror(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                f"OUTPUT FOLDER ERROR:\n{error}",
                parent=self.root,
            )

            return

        self.save_preferences()

        self.set_processing_state(True)

        self.set_status(
            "PROCESSING PDF FILES..."
        )

        # Freeze the queue for this processing session.

        files = list(self.pdf_files)

        worker = threading.Thread(
            target=self.processing_worker,
            args=(files, output_dir),
            daemon=True,
        )

        worker.start()

    # === BACKGROUND PROCESSING ==============================================

    def processing_worker(self, files, output_dir):

        passed = 0
        failed = 0
        total_ssn = 0

        errors = []

        total = len(files)

        for index, source_path in enumerate(files):

            self.root.after(
                0,
                self.update_queue_status,
                index,
                "PROCESSING",
                TEXT_MUTED,
            )

            self.root.after(
                0,
                self.set_status,
                f"PROCESSING {index + 1} OF {total}..."
            )

            success, count, error = process_pdf(
                source_path,
                output_dir,
            )

            total_ssn += count

            if success:

                passed += 1

                self.root.after(
                    0,
                    self.update_queue_status,
                    index,
                    "PASS",
                    STATUS_OK,
                )

            else:

                failed += 1

                errors.append(
                    f"{source_path.name}: {error}"
                )

                self.root.after(
                    0,
                    self.update_queue_status,
                    index,
                    "FAILED",
                    "#C05050",
                )

        self.root.after(
            0,
            self.finish_processing,
            total,
            passed,
            failed,
            total_ssn,
            output_dir,
            errors,
        )

    # === QUEUE STATUS UPDATE ================================================

    def update_queue_status(
        self,
        index,
        status,
        color,
    ):

        if index >= len(self.queue_rows):
            return

        self.queue_rows[index]["status"].configure(
            text=status,
            text_color=color,
        )

    # === FINISH PROCESSING ==================================================

    def finish_processing(
        self,
        total,
        passed,
        failed,
        total_ssn,
        output_dir,
        errors,
    ):

        try:

            self.set_status(
                f"COMPLETED | {passed} PASSED | {failed} FAILED."
            )

            summary = (
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                f"FILES FOUND: {total}\n"
                f"PASSED: {passed}\n"
                f"FAILED: {failed}\n"
                f"SSN REFERENCES DETECTED: {total_ssn}\n\n"
                f"OUTPUT FOLDER:\n{output_dir}"
            )

            if errors:

                summary += (
                    "\n\nFAILED DOCUMENTS:\n"
                    + "\n".join(errors[:10])
                )

                if len(errors) > 10:

                    summary += (
                        f"\n... AND {len(errors) - 10} MORE."
                    )

                messagebox.showwarning(
                    APP_NAME,
                    summary,
                    parent=self.root,
                )

            else:

                messagebox.showinfo(
                    APP_NAME,
                    summary,
                    parent=self.root,
                )

        finally:

            self.set_processing_state(False)

    # === CLOSE ===============================================================

    def on_close(self):

        if self.is_processing:

            messagebox.showwarning(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                "PROCESSING IS IN PROGRESS.\n"
                "WAIT UNTIL THE CURRENT BATCH FINISHES.",
                parent=self.root,
            )

            return

        self.save_preferences()

        self.root.destroy()


# =============================================================================
# MAIN
# =============================================================================

def main():

    try:

        ctk.set_default_color_theme("blue")

        LOGGER.info(
            "REGRESSION GUARD ACTIVE | CTKFONT MUST BE CREATED "
            "ONLY AFTER CTK ROOT INITIALIZATION"
        )

        root = ctk.CTk()
        LOGGER.info("ROOT WINDOW INITIALIZED | FONT CREATION IS NOW SAFE")

        app = BatchSanitizerApp(root)

        LOGGER.debug(
            "APPLICATION INITIALIZED | VERSION %s | "
            "FONT REFERENCES ARE INSTANCE-BOUND",
            APP_VERSION,
        )

        root.mainloop()

        return 0

    except Exception as error:

        LOGGER.exception(
            "APPLICATION STARTUP FAILED: %s",
            error,
        )

        try:

            messagebox.showerror(
                APP_NAME,
                f"{SCRIPT_NAME} | VERSION {APP_VERSION}\n\n"
                f"APPLICATION STARTUP FAILED:\n{error}",
            )

        except Exception:

            pass

        return 1


if __name__ == "__main__":

    raise SystemExit(main())


# =============================================================================
# END OF SCRIPT: batch_sanitizer.py
# =============================================================================
