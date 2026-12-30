"""EMRPS APPLICATION — Windows GUI for the Excel-to-Outlook mail merge workflow.

AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
VERSION: 1.1.0
"""

from __future__ import annotations

import html.parser
import html
import ctypes
import json
import os
import re
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from .core import (
    merge_attachments,
    OutlookSender,
    Template,
    create_merge_workbook,
    load_workbook,
    outlook_account_label,
    render_message,
    result_record,
    select_rows,
    submit_message,
    validate_attachments,
    write_outbound_record,
    write_results,
)


APP_VERSION = "1.1.0"

PROJECT_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
APP_DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "EMRPS"
    if getattr(sys, "frozen", False)
    else PROJECT_DIR / "data"
)
TEMPLATE_DIR = APP_DATA_DIR / "templates"
APP_ICON_PATH = (Path(getattr(sys, "_MEIPASS", PROJECT_DIR)) / "EMRPS.ico") if getattr(sys, "frozen", False) else PROJECT_DIR / "assets" / "EMRPS.ico"


class HTMLPreviewParser(html.parser.HTMLParser):
    """Render common business HTML formatting with Tk's built-in text widget."""
    BLOCKS = {"address", "article", "blockquote", "div", "h1", "h2", "h3", "h4", "li", "p", "tr"}
    INLINE = {"b": "bold", "strong": "bold", "i": "italic", "em": "italic", "u": "underline"}
    HIDDEN = {"head", "style", "script"}

    def __init__(self, compact_blocks: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.compact_blocks = compact_blocks
        self.parts: list[tuple[str, tuple[str, ...]]] = []
        self.active: list[str] = []
        self.hidden_depth = 0
        self.css_classes: dict[str, str] = {}
        self._style_text: list[str] = []
        self._in_style = False
        self._tag_additions: dict[str, list[list[str]]] = {}

    def _append(self, text: str) -> None:
        if text:
            self.parts.append((text, tuple(self.active)))

    def _apply_css(self, style: str, added: list[str]) -> None:
        for declaration in style.split(";"):
            if ":" not in declaration:
                continue
            name, value = declaration.split(":", 1)
            name, value = name.strip().lower(), value.strip()
            normalized = value.lower()
            tag = None
            if name in {"color", "background-color"} and re.fullmatch(r"#[0-9a-f]{6}", normalized):
                tag = ("fg_" if name == "color" else "bg_") + normalized[1:]
            elif name == "font-weight" and normalized in {"bold", "700", "800", "900"}:
                tag = "bold"
            elif name == "font-style" and normalized == "italic":
                tag = "italic"
            elif name == "text-decoration" and "underline" in normalized:
                tag = "underline"
            elif name == "font-family":
                family = value.split(",", 1)[0].strip().strip("\"'")
                if family:
                    tag = "ff_" + family.encode("utf-8").hex()
            elif name == "font-size":
                size_match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(px|pt)?", normalized)
                if size_match:
                    size = float(size_match.group(1))
                    if size_match.group(2) != "pt":
                        size *= 0.75
                    tag = f"fs_{max(6, min(96, round(size)))}"
            if tag and tag not in self.active:
                self.active.append(tag)
                added.append(tag)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.hidden_depth += 1
            if tag == "style":
                self._in_style = True
            return
        if self.hidden_depth:
            return

        attr_map = {key.lower(): value or "" for key, value in attrs}
        added: list[str] = []
        for class_name in attr_map.get("class", "").split():
            self._apply_css(self.css_classes.get(class_name, ""), added)
        self._apply_css(attr_map.get("style", ""), added)
        if tag in self.INLINE:
            inline = self.INLINE[tag]
            if inline not in self.active:
                self.active.append(inline)
                added.append(inline)
        if tag == "a":
            if "link" not in self.active:
                self.active.append("link")
                added.append("link")
            href = attr_map.get("href", "").strip()
            if href:
                href_tag = "href_" + href.encode("utf-8").hex()
                self.active.append(href_tag)
                added.append(href_tag)
        self._tag_additions.setdefault(tag, []).append(added)
        if tag in self.BLOCKS or tag == "br":
            if not self.compact_blocks or (self.parts and not self.parts[-1][0].endswith("\n")):
                self._append("\n")
            if tag == "li":
                self._append("• ")
        elif tag == "img":
            alt = attr_map.get("alt")
            if alt:
                self._append(f"[{alt}]")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.HIDDEN and self.hidden_depth:
            if tag == "style":
                self._in_style = False
                css = "".join(self._style_text)
                self._style_text.clear()
                rule_pattern = r"(?:[a-zA-Z][\w-]*\s*)?\.([\w-]+)\s*\{([^}]*)\}"
                for match in re.finditer(rule_pattern, css, re.S):
                    self.css_classes[match.group(1)] = match.group(2)
            self.hidden_depth -= 1
            return
        if self.hidden_depth:
            return
        additions = self._tag_additions.get(tag)
        if additions:
            for name in additions.pop():
                if name in self.active:
                    self.active.remove(name)
        if tag in self.BLOCKS and (not self.compact_blocks or (self.parts and not self.parts[-1][0].endswith("\n"))):
            self._append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_text.append(data)
        elif not self.hidden_depth:
            if self.compact_blocks and "\n" in data and not data.strip():
                return
            self._append(data)


def parse_body_html(source: str) -> list[tuple[str, tuple[str, ...]]]:
    """Parse body HTML with one consistent, compact block-spacing rule."""
    parser = HTMLPreviewParser(compact_blocks=True)
    parser.feed(source)
    parts = list(parser.parts)
    while parts and not parts[0][0].strip("\n"):
        parts.pop(0)
    if parts:
        text, tags = parts[0]
        parts[0] = (text.lstrip("\n"), tags)
    while parts and not parts[-1][0].strip("\n"):
        parts.pop()
    if parts:
        text, tags = parts[-1]
        parts[-1] = (text.rstrip("\n"), tags)
    return [(text, tags) for text, tags in parts if text]


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"EMRPS Email Sender | v{APP_VERSION}")
        if APP_ICON_PATH.is_file():
            try:
                self.iconbitmap(default=str(APP_ICON_PATH))
            except tk.TclError:
                pass
        self.geometry("1050x850")
        self.minsize(850, 650)
        self.template_path: Path | None = None
        self.template = Template("", "")
        self._body_html_cache = ""
        self._active_body_editor = "visual"
        self._visual_body_dirty = False
        self.workbook_path: Path | None = None
        self.data = None
        self.attachments: list[Path] = []
        self.outlook_folders: dict[str, object] = {}
        self.messages = []
        self.preview_index = 0
        self.preview_signature = None
        self.settings_path = APP_DATA_DIR / "user_settings.json"
        self.preferences = {"last_account": "", "outlook_folder_by_account": {}, "recent_outlook_folders": {}}
        self._load_preferences()
        for data_dir in (TEMPLATE_DIR, APP_DATA_DIR / "workbooks", APP_DATA_DIR / "logs"):
            data_dir.mkdir(parents=True, exist_ok=True)
        self._build()
        self.after(250, lambda: self.load_accounts(quiet=True, full_folder_scan=False))

    def _build(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)

        self.main_tabs = ttk.Notebook(root)
        self.main_tabs.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        root.rowconfigure(0, weight=1)
        self.setup_tab = ttk.Frame(self.main_tabs, padding=4)
        self.template_tab = ttk.Frame(self.main_tabs, padding=4)
        self.full_preview_tab = ttk.Frame(self.main_tabs, padding=4)
        self.main_tabs.add(self.setup_tab, text="Workbook & template")
        self.main_tabs.add(self.template_tab, text="Full-size Template editor")
        self.main_tabs.add(self.full_preview_tab, text="Full-size preview")
        self.setup_tab.columnconfigure(0, weight=1)
        self.template_tab.columnconfigure(0, weight=1)
        self.template_tab.rowconfigure(0, weight=1)
        self.full_preview_tab.columnconfigure(0, weight=1)
        self.full_preview_tab.rowconfigure(0, weight=1)

        self.subject = tk.StringVar()
        self.categories = tk.StringVar()
        self.template_status = tk.StringVar(value="No template selected")
        template_frame = ttk.LabelFrame(self.setup_tab, text="2. Email template", padding=8)
        template_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self._build_template_panel(template_frame, body_height=9)
        self.editor_views = {"master": self._capture_editor_view()}

        fullsize_template_frame = ttk.LabelFrame(self.template_tab, text="Email template", padding=8)
        fullsize_template_frame.grid(row=0, column=0, sticky="nsew")
        self._build_template_panel(fullsize_template_frame, body_height=24, show_recipients=True)
        self.editor_views["fullsize"] = self._capture_editor_view()
        self._activate_editor_view("master")
        self.main_tabs.bind("<<NotebookTabChanged>>", self._global_tab_changed)

        merge_frame = ttk.LabelFrame(self.setup_tab, text="1. Mail merge workbook", padding=8)
        merge_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        merge_frame.columnconfigure(1, weight=1)
        ttk.Button(merge_frame, text="Select workbook", command=self.select_workbook).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(merge_frame, text="Create new merge", command=self.create_new_merge).grid(row=0, column=2)
        self.workbook_label = tk.StringVar(value="No workbook selected")
        ttk.Label(merge_frame, textvariable=self.workbook_label).grid(row=0, column=1, sticky="w")
        ttk.Label(merge_frame, text="Worksheet:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.sheet_name = tk.StringVar()
        self.sheet_box = ttk.Combobox(merge_frame, textvariable=self.sheet_name, state="readonly")
        self.sheet_box.grid(row=1, column=1, sticky="ew", pady=(6, 0))
        self.sheet_box.bind("<<ComboboxSelected>>", lambda _event: self.refresh_data())
        ttk.Label(merge_frame, text="Recipient headers: TO:, CC:, BCC:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.data_status = tk.StringVar(value="Select a workbook to load recipient rows.")
        ttk.Label(merge_frame, textvariable=self.data_status).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        attach_frame = ttk.LabelFrame(self.setup_tab, text="2. Attachments", padding=8)
        attach_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        attach_frame.columnconfigure(0, weight=1)
        self.attachment_list = tk.Listbox(attach_frame, height=3, selectmode="extended")
        self.attachment_list.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        buttons = ttk.Frame(attach_frame)
        buttons.grid(row=0, column=1, sticky="ns")
        ttk.Button(buttons, text="Add files…", command=self.add_attachments).pack(fill="x", pady=(0, 4))
        ttk.Button(buttons, text="Remove selected", command=self.remove_attachments).pack(fill="x")
        self.attachment_engine_status = tk.StringVar(
            value="EXCEL COM | XLSX/XLSM personalized per recipient | VBA retained in XLSM | Original files unchanged."
        )
        ttk.Label(
            attach_frame,
            textvariable=self.attachment_engine_status,
            foreground="#245A81",
            wraplength=900,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(7, 0))

        choose_frame = ttk.LabelFrame(self.setup_tab, text="3. Recipients", padding=8)
        choose_frame.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        self.recipient_mode = tk.StringVar(value="All")
        ttk.Label(choose_frame, text="Send to:").grid(row=0, column=0, sticky="w")
        self.mode_box = ttk.Combobox(choose_frame, textvariable=self.recipient_mode, values=["One", "Range", "All"], state="readonly", width=10)
        self.mode_box.grid(row=0, column=1, padx=6)
        self.mode_box.bind("<<ComboboxSelected>>", lambda _event: self._mode_changed())
        ttk.Label(choose_frame, text="From eligible record:").grid(row=0, column=2, padx=(8, 3))
        self.start_number = tk.StringVar(value="1")
        self.start_entry = ttk.Entry(choose_frame, textvariable=self.start_number, width=7)
        self.start_entry.grid(row=0, column=3)
        ttk.Label(choose_frame, text="To:").grid(row=0, column=4, padx=(8, 3))
        self.end_number = tk.StringVar(value="1")
        self.end_entry = ttk.Entry(choose_frame, textvariable=self.end_number, width=7)
        self.end_entry.grid(row=0, column=5)
        ttk.Button(choose_frame, text="Prepare preview", command=self.prepare_preview).grid(row=0, column=6, padx=(12, 0))
        ttk.Button(choose_frame, text="Open full-size preview", command=lambda: self.main_tabs.select(self.full_preview_tab)).grid(row=0, column=7, padx=(6, 0))

        preview_frame = ttk.LabelFrame(self.full_preview_tab, text="Preview selected messages", padding=10)
        preview_frame.grid(row=0, column=0, sticky="nsew")
        preview_frame.columnconfigure(0, weight=0)
        preview_frame.columnconfigure(1, weight=1)
        preview_frame.rowconfigure(8, weight=1)
        merge_controls = ttk.Frame(preview_frame)
        merge_controls.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        ttk.Button(merge_controls, text="Select merge workbook…", command=self.select_workbook).pack(side="left")
        ttk.Button(merge_controls, text="Create new merge", command=self.create_new_merge).pack(side="left", padx=(6, 10))
        ttk.Label(merge_controls, textvariable=self.workbook_label).pack(side="left", fill="x", expand=True)
        ttk.Label(merge_controls, text="Worksheet:").pack(side="left", padx=(8, 4))
        self.preview_sheet_box = ttk.Combobox(merge_controls, textvariable=self.sheet_name, state="readonly", width=18)
        self.preview_sheet_box.pack(side="left")
        self.preview_sheet_box.bind("<<ComboboxSelected>>", lambda _event: self.refresh_data())

        navigation = ttk.Frame(preview_frame)
        navigation.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        ttk.Button(navigation, text="Prepare / refresh preview", command=self.prepare_preview).pack(side="left")
        ttk.Button(navigation, text="Previous", command=lambda: self.navigate(-1)).pack(side="left", padx=(6, 0))
        ttk.Button(navigation, text="Next", command=lambda: self.navigate(1)).pack(side="left", padx=6)
        ttk.Button(navigation, text="Send selected messages…", command=self.send_messages).pack(side="right")
        self.preview_heading = tk.StringVar(value="No preview prepared")
        ttk.Label(navigation, textvariable=self.preview_heading).pack(side="left", padx=10)
        selection = ttk.Frame(preview_frame)
        selection.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        ttk.Label(selection, text="Send to:").pack(side="left")
        self.preview_mode_box = ttk.Combobox(selection, textvariable=self.recipient_mode, values=["One", "Range", "All"], state="readonly", width=9)
        self.preview_mode_box.pack(side="left", padx=(5, 12))
        self.preview_mode_box.bind("<<ComboboxSelected>>", lambda _event: self._mode_changed())
        ttk.Label(selection, text="From eligible record:").pack(side="left")
        self.preview_start_entry = ttk.Entry(selection, textvariable=self.start_number, width=7)
        self.preview_start_entry.pack(side="left", padx=(5, 12))
        ttk.Label(selection, text="To:").pack(side="left")
        self.preview_end_entry = ttk.Entry(selection, textvariable=self.end_number, width=7)
        self.preview_end_entry.pack(side="left", padx=5)
        self.preview_to = tk.StringVar(value="")
        self.preview_cc = tk.StringVar(value="")
        self.preview_bcc = tk.StringVar(value="")
        self.preview_subject = tk.StringVar(value="")
        for row_index, (label, variable) in enumerate((("TO:", self.preview_to), ("CC:", self.preview_cc), ("BCC:", self.preview_bcc), ("Subject:", self.preview_subject)), start=1):
            row_index += 2
            ttk.Label(preview_frame, text=label, width=10, anchor="w").grid(row=row_index, column=0, sticky="w", pady=2)
            ttk.Label(preview_frame, textvariable=variable, anchor="w", justify="left", wraplength=800).grid(row=row_index, column=1, sticky="ew", pady=2)
        self.preview_meta = tk.StringVar(value="")
        ttk.Label(preview_frame, textvariable=self.preview_meta, justify="left").grid(row=7, column=0, columnspan=2, sticky="w", pady=(4, 6))
        self.preview_body = tk.Text(preview_frame, height=24, wrap="word", state="disabled", font=("Segoe UI", 11))
        self.preview_body.grid(row=8, column=0, columnspan=2, sticky="nsew")
        self.preview_body.tag_configure("bold", font=("Segoe UI", 11, "bold"))
        self.preview_body.tag_configure("italic", font=("Segoe UI", 11, "italic"))
        self.preview_body.tag_configure("underline", underline=True)
        self.preview_body.tag_configure("link", foreground="#0563c1", underline=True)

        send_frame = ttk.Frame(root)
        send_frame.grid(row=1, column=0, sticky="ew")
        account_row = ttk.Frame(send_frame)
        account_row.pack(fill="x", pady=(0, 4))
        folder_row = ttk.Frame(send_frame)
        folder_row.pack(fill="x")
        ttk.Button(account_row, text="Load Outlook accounts & folders", command=self.load_accounts).pack(side="left")
        self.account_name = tk.StringVar()
        self.account_box = ttk.Combobox(account_row, textvariable=self.account_name, state="readonly", width=34)
        self.account_box.pack(side="left", padx=8)
        self.account_box.bind("<<ComboboxSelected>>", self._on_account_selected)
        ttk.Button(account_row, text="Send selected messages…", command=self.send_messages).pack(side="right")
        ttk.Label(folder_row, text="Save sent copies to:").pack(side="left", padx=(0, 6))
        self.outlook_folder_name = tk.StringVar()
        self.outlook_folder_box = ttk.Combobox(folder_row, textvariable=self.outlook_folder_name, state="readonly", width=60)
        self.outlook_folder_box.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.outlook_folder_box.bind("<<ComboboxSelected>>", self._on_folder_selected)
        self.run_status = tk.StringVar(value="Nothing has been sent.")
        ttk.Label(root, textvariable=self.run_status, wraplength=950).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self._mode_changed()

    def _build_template_panel(self, template_frame: ttk.LabelFrame, body_height: int, show_recipients: bool = False) -> None:
        template_frame.columnconfigure(1, weight=1)
        body_label_row = 2
        if show_recipients:
            for index, (header, attribute) in enumerate((("TO:", "editor_to"), ("CC:", "editor_cc"), ("BCC:", "editor_bcc")), start=1):
                variable = tk.StringVar(value="")
                setattr(self, attribute, variable)
                ttk.Label(template_frame, text=header, width=10, anchor="w").grid(row=index, column=0, sticky="w", pady=2)
                ttk.Entry(template_frame, textvariable=variable, state="readonly").grid(row=index, column=1, columnspan=4, sticky="ew", pady=2)
            subject_row = 4
            categories_row = 5
            body_label_row = 6
            notebook_row = 7
            status_row = 8
        else:
            subject_row = 1
            categories_row = 2
            body_label_row = 3
            notebook_row = 4
            status_row = 5
        template_frame.rowconfigure(notebook_row, weight=1)
        ttk.Button(template_frame, text="Open .emrps", command=self.open_template).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(template_frame, text="New template", command=self.new_template).grid(row=0, column=2, padx=6)
        ttk.Button(template_frame, text="Save", command=self.save_template).grid(row=0, column=3)
        ttk.Button(template_frame, text="Save As…", command=lambda: self.save_template(save_as=True)).grid(row=0, column=4, padx=(6, 0))
        ttk.Label(template_frame, text="Subject:").grid(row=subject_row, column=0, sticky="w", pady=(8, 2))
        ttk.Entry(template_frame, textvariable=self.subject).grid(row=subject_row, column=1, columnspan=4, sticky="ew", pady=(8, 2))
        ttk.Label(template_frame, text="Categories (comma-separated):").grid(row=categories_row, column=0, sticky="w", pady=2)
        ttk.Entry(template_frame, textvariable=self.categories).grid(row=categories_row, column=1, columnspan=4, sticky="ew", pady=2)
        ttk.Label(template_frame, text="Body (mergefields use {Column Header}):").grid(row=body_label_row, column=0, columnspan=5, sticky="w", pady=(6, 2))
        self.body_notebook = ttk.Notebook(template_frame)
        self.body_notebook.grid(row=notebook_row, column=0, columnspan=5, sticky="nsew")
        visual_tab = ttk.Frame(self.body_notebook, padding=4)
        html_tab = ttk.Frame(self.body_notebook, padding=4)
        for editor_tab in (visual_tab, html_tab):
            editor_tab.columnconfigure(0, weight=1)
            editor_tab.rowconfigure(1, weight=1)
        self.body_notebook.add(visual_tab, text="Visual editor")
        self.body_notebook.add(html_tab, text="HTML source")
        self._build_body_editors(visual_tab, html_tab, body_height)
        ttk.Label(template_frame, textvariable=self.template_status).grid(row=status_row, column=0, columnspan=5, sticky="w", pady=(4, 0))

    def _capture_editor_view(self) -> dict[str, object]:
        names = ("body", "html_source", "html_preview", "body_notebook", "body_font", "body_font_size", "html_preview_mode", "body_context_menu")
        return {name: getattr(self, name) for name in names}

    def _activate_editor_view(self, name: str) -> None:
        for attr, widget in self.editor_views[name].items():
            setattr(self, attr, widget)
        self._active_editor_view = name

    def _global_tab_changed(self, _event=None) -> None:
        if not hasattr(self, "editor_views"):
            return
        selected = self.main_tabs.select()
        target = "master" if selected == str(self.setup_tab) else "fullsize" if selected == str(self.template_tab) else None
        if target == self._active_editor_view:
            return
        source = self._current_body_html()
        self._body_html_cache = source
        if target is not None:
            self._activate_editor_view(target)
            self._set_body_html(source)

    def _build_body_editors(self, visual_tab: ttk.Frame, html_tab: ttk.Frame, body_height: int = 9) -> None:
        toolbar = ttk.Frame(visual_tab)
        toolbar.pack(fill="x", pady=(0, 4))
        for label, tag in (("B", "bold"), ("I", "italic"), ("U", "underline")):
            ttk.Button(toolbar, text=label, width=4, command=lambda name=tag: self._toggle_body_tag(name)).pack(side="left", padx=(0, 4))
        ttk.Label(toolbar, text="Font:").pack(side="left", padx=(8, 3))
        self.body_font = ttk.Combobox(
            toolbar,
            state="readonly",
            width=18,
            values=("Arial", "Aptos", "Calibri", "Cambria", "Courier New", "Georgia", "Segoe UI", "Tahoma", "Times New Roman", "Verdana"),
        )
        self.body_font.set("Segoe UI")
        self.body_font.pack(side="left")
        self.body_font.bind("<<ComboboxSelected>>", self._apply_body_font)
        ttk.Label(toolbar, text="Size:").pack(side="left", padx=(8, 3))
        self.body_font_size = ttk.Combobox(toolbar, width=5, values=tuple(str(size) for size in range(8, 37, 2)))
        self.body_font_size.set("11")
        self.body_font_size.pack(side="left")
        self.body_font_size.bind("<<ComboboxSelected>>", self._apply_body_font_size)
        self.body_font_size.bind("<Return>", self._apply_body_font_size)
        ttk.Button(toolbar, text="Text color", command=lambda: self._choose_body_color("foreground")).pack(side="left", padx=(4, 4))
        ttk.Button(toolbar, text="Highlight", command=lambda: self._choose_body_color("background")).pack(side="left")
        self.body = tk.Text(visual_tab, height=body_height, wrap="word", undo=True, font=("Segoe UI", 11))
        self.body.pack(fill="both", expand=True)
        for tag, font in (("bold", ("Segoe UI", 11, "bold")), ("italic", ("Segoe UI", 11, "italic"))):
            self.body.tag_configure(tag, font=font)
        self.body.tag_configure("underline", underline=True)
        self.body.tag_configure("link", foreground="#0563c1", underline=True)
        self.body.bind("<<Modified>>", self._visual_body_changed)
        self.body.bind("<Control-v>", self._paste_visual_formatting)
        self.body.bind("<Control-V>", self._paste_visual_formatting)
        self.body.bind("<Shift-Insert>", self._paste_visual_formatting)
        self.body_context_menu = tk.Menu(self.body, tearoff=False)
        self.body_context_menu.add_command(label="Paste", command=self._paste_visual_formatting)
        self.body.bind("<Button-3>", self._show_body_context_menu)

        html_toolbar = ttk.Frame(html_tab)
        html_toolbar.pack(fill="x", pady=(0, 4))
        self.html_preview_mode = tk.BooleanVar(value=False)
        ttk.Checkbutton(html_toolbar, text="Preview rendered HTML", variable=self.html_preview_mode, command=self._toggle_html_preview).pack(side="left")
        self.html_source = tk.Text(html_tab, height=body_height, wrap="none", undo=True)
        self.html_preview = tk.Text(html_tab, height=body_height, wrap="word", state="disabled")
        self.html_source.pack(fill="both", expand=True)
        self.html_source.bind("<<Modified>>", self._html_source_changed)
        for widget in (self.html_preview,):
            widget.tag_configure("bold", font=("Segoe UI", 11, "bold"))
            widget.tag_configure("italic", font=("Segoe UI", 11, "italic"))
            widget.tag_configure("underline", underline=True)
            widget.tag_configure("link", foreground="#0563c1", underline=True)
        self.body_notebook.bind("<<NotebookTabChanged>>", self._body_tab_changed)

    def _visual_body_changed(self, _event=None) -> None:
        if self.body.edit_modified():
            self._visual_body_dirty = True
            self.body.edit_modified(False)

    def _html_source_changed(self, _event=None) -> None:
        if self.html_source.edit_modified():
            self._body_html_cache = self.html_source.get("1.0", "end-1c")
            self._active_body_editor = "html"
            self.html_source.edit_modified(False)

    def _body_tab_changed(self, _event=None) -> None:
        selected = self.body_notebook.index(self.body_notebook.select())
        if selected == 1 and self._active_body_editor == "visual":
            if self._visual_body_dirty:
                self._body_html_cache = self._visual_to_html()
            self._set_html_source(self._body_html_cache)
            self._active_body_editor = "html"
        elif selected == 0 and self._active_body_editor == "html":
            self._body_html_cache = self.html_source.get("1.0", "end-1c")
            self._populate_visual_body(self._body_html_cache)
            self._visual_body_dirty = False
            self._active_body_editor = "visual"
        self._render_html_tab()

    def _set_html_source(self, source: str) -> None:
        self.html_source.delete("1.0", "end")
        self.html_source.insert("1.0", source)
        self.html_source.edit_modified(False)

    def _populate_visual_body(self, source: str) -> None:
        parts = parse_body_html(source)
        self.body.delete("1.0", "end")
        for chunk, tags in parts:
            self._insert_formatted_text(self.body, "end", chunk, tags)
        self.body.edit_modified(False)

    def _set_body_html(self, source: str) -> None:
        self._body_html_cache = source
        self._set_html_source(source)
        self._populate_visual_body(source)
        self._active_body_editor = "visual"
        self._visual_body_dirty = False

    def _current_body_html(self) -> str:
        if self.body_notebook.index(self.body_notebook.select()) == 1:
            self._body_html_cache = self.html_source.get("1.0", "end-1c")
            self._active_body_editor = "html"
        else:
            if self.body.edit_modified():
                self._visual_body_dirty = True
                self.body.edit_modified(False)
            if self._visual_body_dirty:
                self._body_html_cache = self._visual_to_html()
        return self._body_html_cache

    def _visual_to_html(self) -> str:
        text = self.body.get("1.0", "end-1c")
        if not text:
            return ""
        lines = text.split("\n")
        html_lines: list[str] = []
        offset = 0
        for line in lines:
            runs: list[tuple[str, tuple[str, ...]]] = []
            for char_index, char in enumerate(line):
                tags = tuple(tag for tag in self.body.tag_names(f"1.0 + {offset + char_index} chars") if tag in {"bold", "italic", "underline", "link"} or tag.startswith(("fg_", "bg_", "ff_", "fs_", "href_")))
                if runs and runs[-1][1] == tags:
                    runs[-1] = (runs[-1][0] + char, tags)
                else:
                    runs.append((char, tags))
            parts = []
            for content, tags in runs:
                encoded = html.escape(content)
                if "bold" in tags:
                    encoded = f"<strong>{encoded}</strong>"
                if "italic" in tags:
                    encoded = f"<em>{encoded}</em>"
                if "underline" in tags:
                    encoded = f"<u>{encoded}</u>"
                styles = []
                for tag in tags:
                    if tag.startswith("fg_"):
                        styles.append(f"color:#{tag[3:]}")
                    elif tag.startswith("bg_"):
                        styles.append(f"background-color:#{tag[3:]}")
                    elif tag.startswith("ff_"):
                        try:
                            family = bytes.fromhex(tag[3:]).decode("utf-8")
                            styles.append(f"font-family:'{html.escape(family, quote=True)}'")
                        except (ValueError, UnicodeDecodeError):
                            pass
                    elif tag.startswith("fs_") and tag[3:].isdigit():
                        styles.append(f"font-size:{tag[3:]}pt")
                if styles:
                    encoded = f"<span style=\"{' ; '.join(styles)}\">{encoded}</span>"
                href_tag = next((tag for tag in tags if tag.startswith("href_")), None)
                if href_tag:
                    try:
                        href = bytes.fromhex(href_tag[5:]).decode("utf-8")
                        encoded = f'<a href="{html.escape(href, quote=True)}">{encoded}</a>'
                    except (ValueError, UnicodeDecodeError):
                        pass
                parts.append(encoded)
            html_lines.append('<div style="margin:0">' + ("".join(parts) or "&nbsp;") + "</div>")
            offset += len(line) + 1
        return "".join(html_lines)

    def _toggle_body_tag(self, tag: str) -> None:
        try:
            start, end = self.body.index("sel.first"), self.body.index("sel.last")
        except tk.TclError:
            return
        if tag in self.body.tag_names(start):
            self.body.tag_remove(tag, start, end)
        else:
            self.body.tag_add(tag, start, end)
        self._style_body_range(start, end)
        self._visual_body_dirty = True

    def _apply_selection_tag(self, prefix: str, value: str) -> None:
        try:
            start, end = self.body.index("sel.first"), self.body.index("sel.last")
        except tk.TclError:
            return
        for existing in self.body.tag_names():
            if existing.startswith(prefix):
                self.body.tag_remove(existing, start, end)
        if prefix == "ff_":
            try:
                family = bytes.fromhex(value).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return
            self.body.tag_configure(prefix + value, font=(family, 11))
        elif prefix == "fs_":
            self.body.tag_configure(prefix + value, font=("Segoe UI", int(value)))
        self.body.tag_add(prefix + value, start, end)
        self._style_body_range(start, end)
        self._visual_body_dirty = True

    def _style_body_range(self, start: str, end: str) -> None:
        for old_tag in self.body.tag_names():
            if old_tag.startswith("fmt_"):
                self.body.tag_remove(old_tag, start, end)
        index = start
        while self.body.compare(index, "<", end):
            active = tuple(
                tag for tag in self.body.tag_names(index)
                if tag in {"bold", "italic", "underline"} or tag.startswith(("fg_", "bg_", "ff_", "fs_"))
            )
            style_tag = self._configure_format_tags(self.body, active)[-1]
            next_index = self.body.index(f"{index} + 1 chars")
            self.body.tag_add(style_tag, index, next_index)
            index = next_index

    def _apply_body_font(self, _event=None):
        family = self.body_font.get().strip()
        if family:
            self._apply_selection_tag("ff_", family.encode("utf-8").hex())

    def _apply_body_font_size(self, _event=None):
        try:
            size = int(self.body_font_size.get())
        except ValueError:
            messagebox.showerror("Invalid font size", "Enter a font size from 6 to 96 points.")
            return "break"
        if not 6 <= size <= 96:
            messagebox.showerror("Invalid font size", "Enter a font size from 6 to 96 points.")
            return "break"
        self._apply_selection_tag("fs_", str(size))
        return "break"

    def _paste_visual_formatting(self, _event=None):
        fragment = self._windows_clipboard_html()
        if not fragment:
            plain = self._windows_clipboard_text()
            if plain and re.search(r"<(?:html|body|div|p|span|table|tr|td|a|b|strong|br)(?:\s|>)", plain, re.I):
                fragment = plain
        if not fragment:
            if _event is None:
                self.body.event_generate("<<Paste>>")
                return "break"
            return None  # Fall through to Tk's regular plain-text Ctrl+V binding.
        parser = HTMLPreviewParser(compact_blocks=True)
        try:
            parser.feed(fragment)
        except Exception:
            return None
        parts = list(parser.parts)
        while parts:
            text, tags = parts[0]
            trimmed = text.lstrip("\n")
            if trimmed == text:
                break
            if trimmed:
                parts[0] = (trimmed, tags)
                break
            parts.pop(0)
        while parts:
            text, tags = parts[-1]
            trimmed = text.rstrip("\n")
            if trimmed == text:
                break
            if trimmed:
                parts[-1] = (trimmed, tags)
                break
            parts.pop()
        try:
            self.body.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        for chunk, tags in parts:
            self._insert_formatted_text(self.body, "insert", chunk, tags)
        self.body.edit_modified(True)
        self._visual_body_dirty = True
        self._active_body_editor = "visual"
        return "break"

    def _show_body_context_menu(self, event):
        index = self.body.index(f"@{event.x},{event.y}")
        try:
            selected_start = self.body.index("sel.first")
            selected_end = self.body.index("sel.last")
            if not self.body.compare(selected_start, "<=", index) or not self.body.compare(index, "<", selected_end):
                self.body.mark_set("insert", index)
        except tk.TclError:
            self.body.mark_set("insert", index)
        self.body_context_menu.tk_popup(event.x_root, event.y_root)
        return "break"

    @staticmethod
    def _windows_clipboard_html() -> str | None:
        if __import__("sys").platform != "win32":
            return None
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.CloseClipboard.argtypes = []
        user32.RegisterClipboardFormatW.argtypes = [ctypes.c_wchar_p]
        user32.RegisterClipboardFormatW.restype = ctypes.c_uint
        user32.GetClipboardData.argtypes = [ctypes.c_uint]
        user32.GetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool
        kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
        kernel32.GlobalSize.restype = ctypes.c_size_t
        if not user32.OpenClipboard(None):
            return None
        try:
            format_id = user32.RegisterClipboardFormatW("HTML Format")
            handle = user32.GetClipboardData(format_id)
            if not handle:
                return None
            pointer = kernel32.GlobalLock(handle)
            if not pointer:
                return None
            try:
                raw = ctypes.string_at(pointer, kernel32.GlobalSize(handle))
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
        header = raw[:4096]
        start = re.search(rb"StartFragment:\s*(\d+)", header)
        end = re.search(rb"EndFragment:\s*(\d+)", header)
        if start and end:
            return raw[int(start.group(1)):int(end.group(1))].decode("utf-8", errors="replace")
        start_marker, end_marker = b"<!--StartFragment-->", b"<!--EndFragment-->"
        if start_marker in raw and end_marker in raw:
            return raw.split(start_marker, 1)[1].split(end_marker, 1)[0].decode("utf-8", errors="replace")
        return None

    @staticmethod
    def _windows_clipboard_text() -> str | None:
        if __import__("sys").platform != "win32":
            return None
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.CloseClipboard.argtypes = []
        user32.GetClipboardData.argtypes = [ctypes.c_uint]
        user32.GetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool
        kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
        kernel32.GlobalSize.restype = ctypes.c_size_t
        if not user32.OpenClipboard(None):
            return None
        try:
            handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
            if not handle:
                return None
            pointer = kernel32.GlobalLock(handle)
            if not pointer:
                return None
            try:
                raw = ctypes.string_at(pointer, kernel32.GlobalSize(handle))
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
        raw = raw.split(b"\x00\x00", 1)[0]
        return raw.decode("utf-16-le", errors="replace")

    def _choose_body_color(self, target: str) -> None:
        color = colorchooser.askcolor(parent=self, title="Choose text color" if target == "foreground" else "Choose highlight color")[1]
        if not color:
            return
        try:
            start, end = self.body.index("sel.first"), self.body.index("sel.last")
        except tk.TclError:
            return
        tag = ("fg_" if target == "foreground" else "bg_") + color.lstrip("#").lower()
        options = {"foreground": color} if target == "foreground" else {"background": color}
        self.body.tag_configure(tag, **options)
        self.body.tag_raise(tag)
        self.body.tag_add(tag, start, end)
        self._visual_body_dirty = True

    def _configure_format_tags(self, widget: tk.Text, tags: tuple[str, ...]) -> tuple[str, ...]:
        family = "Segoe UI"
        size = 11
        weight = "bold" if "bold" in tags else "normal"
        slant = "italic" if "italic" in tags else "roman"
        for tag in tags:
            if tag.startswith("fg_"):
                widget.tag_configure(tag, foreground="#" + tag[3:])
            elif tag.startswith("bg_"):
                widget.tag_configure(tag, background="#" + tag[3:])
            elif tag.startswith("ff_"):
                try:
                    family = bytes.fromhex(tag[3:]).decode("utf-8")
                except (ValueError, UnicodeDecodeError):
                    pass
            elif tag.startswith("fs_") and tag[3:].isdigit():
                size = int(tag[3:])
        if "link" in tags:
            widget.tag_configure("link", foreground="#0563c1", underline=True)
        composed = "fmt_" + "_".join((family.encode("utf-8").hex(), str(size), weight, slant))
        widget.tag_configure(composed, font=(family, size, weight, slant))
        widget.tag_raise(composed)
        return (*tags, composed)

    def _insert_formatted_text(self, widget: tk.Text, index: str, text: str, tags: tuple[str, ...]) -> None:
        # Tk Text.insert expects one tag-list argument after the text. Spreading
        # tag names here makes later names appear as literal text in the widget.
        widget.insert(index, text, self._configure_format_tags(widget, tags))

    def _toggle_html_preview(self) -> None:
        self._render_html_tab()

    def _render_html_tab(self) -> None:
        if not hasattr(self, "html_source"):
            return
        if self.html_preview_mode.get():
            source = self.html_source.get("1.0", "end-1c")
            parts = parse_body_html(source)
            self.html_preview.configure(state="normal")
            self.html_preview.delete("1.0", "end")
            for chunk, tags in parts:
                self._insert_formatted_text(self.html_preview, "end", chunk, tags)
            self.html_preview.configure(state="disabled")
            self.html_source.pack_forget()
            self.html_preview.pack(fill="both", expand=True)
        else:
            self.html_preview.pack_forget()
            self.html_source.pack(fill="both", expand=True)

    def open_template(self) -> None:
        name = filedialog.askopenfilename(title="Open EMRPS template", initialdir=TEMPLATE_DIR, filetypes=[("EMRPS templates", "*.emrps"), ("All files", "*.*")])
        if not name:
            return
        try:
            self.template = Template.load(Path(name))
        except Exception as exc:
            messagebox.showerror("Cannot open template", str(exc))
            return
        self.template_path = Path(name)
        self.subject.set(self.template.subject)
        self.categories.set(self.template.categories)
        self._set_body_html(self.template.html_body)
        self.template_status.set(f"Loaded: {self.template_path}")
        self.refresh_data()

    def new_template(self) -> None:
        self.template_path = None
        self.template = Template("", "")
        self.subject.set("")
        self.categories.set("")
        self._set_body_html("")
        self.template_status.set("New template — save as a .emrps file when ready")
        self.refresh_data()

    def save_template(self, save_as: bool = False) -> None:
        destination = self.template_path
        if save_as or destination is None:
            initial_dir = str(destination.parent if destination is not None else TEMPLATE_DIR)
            name = filedialog.asksaveasfilename(title="Save EMRPS template", initialdir=initial_dir, defaultextension=".emrps", filetypes=[("EMRPS templates", "*.emrps")])
            if not name:
                return
            destination = Path(name)
        self.template = Template(self.subject.get(), self._current_body_html(), self.categories.get())
        try:
            self.template.save(destination)
        except Exception as exc:
            messagebox.showerror("Cannot save template", str(exc))
            return
        self.template_path = destination
        self.template_status.set(f"Saved: {self.template_path}")
        self.refresh_data()

    def select_workbook(self) -> None:
        name = filedialog.askopenfilename(title="Select mail merge workbook", filetypes=[("Excel workbooks", "*.xlsx *.xlsm"), ("All files", "*.*")])
        if not name:
            return
        try:
            import openpyxl
            book = openpyxl.load_workbook(name, read_only=True, data_only=True)
            sheets = list(book.sheetnames)
            book.close()
        except Exception as exc:
            messagebox.showerror("Cannot read workbook", str(exc))
            return
        self.workbook_path = Path(name)
        self.workbook_label.set(str(self.workbook_path))
        self.sheet_box["values"] = sheets
        self.preview_sheet_box["values"] = sheets
        self.sheet_name.set(sheets[0] if sheets else "")
        self.refresh_data()

    def create_new_merge(self) -> None:
        current_template = Template(self.subject.get(), self._current_body_html(), self.categories.get())
        name = filedialog.asksaveasfilename(
            title="Create new mail merge workbook",
            initialdir=APP_DATA_DIR / "workbooks",
            defaultextension=".xlsx",
            filetypes=[("Excel workbooks", "*.xlsx")],
        )
        if not name:
            return
        try:
            headers = create_merge_workbook(Path(name), current_template)
        except Exception as exc:
            messagebox.showerror("Cannot create merge workbook", str(exc))
            return
        self.workbook_path = Path(name)
        self.workbook_label.set(str(self.workbook_path))
        self.sheet_box["values"] = ["Merge"]
        self.preview_sheet_box["values"] = ["Merge"]
        self.sheet_name.set("Merge")
        self.refresh_data()
        messagebox.showinfo(
            "Merge workbook created",
            "The workbook has recipient headers TO:, CC:, and BCC:, a Subject: field for an optional row-specific subject, plus the template's mergefield headers.\n\n"
            + ", ".join(headers)
            + "\n\nAdd one record per row. Fill TO: with at least one email address; CC: and BCC: are optional. Leave Subject: blank to use the template subject. No rows are filtered by template.",
        )

    def refresh_data(self) -> None:
        self.data = None
        self.messages = []
        self.preview_signature = None
        self.preview_heading.set("No preview prepared")
        self._update_editor_recipient_fields()
        if not self.workbook_path or not self.sheet_name.get():
            self.data_status.set("Select a workbook and worksheet.")
            return
        try:
            self.data = load_workbook(self.workbook_path, self.sheet_name.get())
        except Exception as exc:
            self.data_status.set(str(exc))
            return
        self._update_editor_recipient_fields()
        header_lookup = {header.strip().casefold() for header in self.data.headers}
        required = {"to:", "cc:", "bcc:"}
        missing = sorted(required - header_lookup)
        if missing:
            self.data_status.set(
                f"{len(self.data.eligible_rows)} row(s) loaded from worksheet '{self.data.sheet_name}'. "
                f"Missing required headers: {', '.join(missing)}."
            )
        else:
            self.data_status.set(f"{len(self.data.eligible_rows)} row(s) loaded from worksheet '{self.data.sheet_name}'. No template filter is applied.")
        self.make_preview()

    def add_attachments(self) -> None:
        selected = filedialog.askopenfilenames(title="Select attachments")
        for item in selected:
            path = Path(item)
            if path not in self.attachments:
                self.attachments.append(path)
                self.attachment_list.insert("end", path.name)
        self._update_attachment_status()

    def remove_attachments(self) -> None:
        for index in reversed(self.attachment_list.curselection()):
            self.attachment_list.delete(index)
            del self.attachments[index]
        self._update_attachment_status()

    def _update_attachment_status(self) -> None:
        excel_count = sum(path.suffix.casefold() in {".xlsx", ".xlsm"} for path in self.attachments)
        other_count = len(self.attachments) - excel_count
        self.attachment_engine_status.set(
            f"EXCEL COM | Personalized XLSX/XLSM: {excel_count} | Original attachments: {other_count} | "
            "XLSM VBA retained | Isolated recipient copies | Source files unchanged."
        )

    def _mode_changed(self) -> None:
        mode = self.recipient_mode.get()
        start_state = "normal" if mode in {"One", "Range"} else "disabled"
        end_state = "normal" if mode == "Range" else "disabled"
        self.start_entry.configure(state=start_state)
        self.end_entry.configure(state=end_state)
        if hasattr(self, "preview_start_entry"):
            self.preview_start_entry.configure(state=start_state)
            self.preview_end_entry.configure(state=end_state)

    def _update_editor_recipient_fields(self) -> None:
        if not hasattr(self, "editor_to"):
            return
        row = self.data.eligible_rows[0] if self.data and self.data.eligible_rows else None
        for header, variable in (("TO:", self.editor_to), ("CC:", self.editor_cc), ("BCC:", self.editor_bcc)):
            actual = next((name for name in row.values if name.strip().casefold() == header.casefold()), None) if row else None
            value = row.values.get(actual) if actual else None
            variable.set(str(value).strip() if value is not None and str(value).strip() else "")

    def _selected_rows(self):
        if not self.data:
            raise ValueError("Select a workbook and worksheet first.")
        mode = self.recipient_mode.get()
        try:
            start = int(self.start_number.get()) if mode in {"One", "Range"} else None
            end = int(self.end_number.get()) if mode == "Range" else None
        except ValueError as exc:
            raise ValueError("Recipient numbers must be whole numbers.") from exc
        return select_rows(self.data.eligible_rows, mode, start, end)

    def prepare_preview(self) -> None:
        try:
            self.refresh_data()
            rows = self._selected_rows()
            if not rows:
                raise ValueError("The selected worksheet has no recipient rows yet. Add records below the header row and refresh the preview.")
            attachment_errors = validate_attachments(self.attachments)
            if attachment_errors:
                raise ValueError("\n".join(attachment_errors))
            self.messages = [render_message(Template(self.subject.get(), self._current_body_html(), self.categories.get()), row) for row in rows]
            self.preview_index = 0
            self.preview_signature = self._current_preview_signature()
            self.show_preview()
            self.main_tabs.select(self.full_preview_tab)
        except Exception as exc:
            messagebox.showerror("Cannot prepare preview", str(exc))

    def make_preview(self) -> None:
        if self.data and self.data.eligible_rows:
            try:
                row = self.data.eligible_rows[0]
                preview = render_message(Template(self.subject.get(), self._current_body_html(), self.categories.get()), row)
                self.preview_heading.set(f"Sample preview — eligible record 1, Excel row {row.excel_row}")
                self._set_preview_fields(preview)
                self._set_preview_body(preview.html_body)
            except Exception:
                pass

    def show_preview(self) -> None:
        if not self.messages:
            self.preview_heading.set("No preview prepared")
            return
        message = self.messages[self.preview_index]
        row = message.row
        state = "BLOCKED_VALIDATION — " + "; ".join(message.errors) if message.errors else "Ready to send"
        self.preview_heading.set(f"Message {self.preview_index + 1} of {len(self.messages)} — eligible record {row.eligible_number}, Excel row {row.excel_row}")
        self._set_preview_fields(message, state)
        self._set_preview_body(message.html_body)

    def _set_preview_fields(self, message, state: str | None = None) -> None:
        self.preview_to.set("; ".join(message.to_recipients) or "—")
        self.preview_cc.set("; ".join(message.cc_recipients) or "—")
        self.preview_bcc.set("; ".join(message.bcc_recipients) or "—")
        self.preview_subject.set(message.subject or "—")
        validation = state or ("BLOCKED_VALIDATION — " + "; ".join(message.errors) if message.errors else "Validation: ready")
        warning = f"    Warnings: {'; '.join(message.warnings)}" if message.warnings else ""
        self.preview_meta.set(
            f"Template: {self._template_label()}    Attachments: {', '.join(p.name for p in self.attachments) or 'None'}    {validation}{warning}"
        )

    def _set_preview_body(self, body: str) -> None:
        try:
            parts = parse_body_html(body)
        except Exception:
            parts = [(body, ())]
        self.preview_body.configure(state="normal")
        self.preview_body.delete("1.0", "end")
        for text, tags in parts:
            self._insert_formatted_text(self.preview_body, "end", text, tags)
        self.preview_body.configure(state="disabled")

    def _current_preview_signature(self):
        workbook_stamp = None
        if self.workbook_path and self.workbook_path.exists():
            stat = self.workbook_path.stat()
            workbook_stamp = (stat.st_size, stat.st_mtime_ns)
        return (
            self.subject.get(),
            self.categories.get(),
            self._current_body_html(),
            str(self.workbook_path or ""),
            self.sheet_name.get(),
            self.recipient_mode.get(),
            self.start_number.get(),
            self.end_number.get(),
            tuple(str(path) for path in self.attachments),
            workbook_stamp,
        )

    def navigate(self, offset: int) -> None:
        if self.messages:
            self.preview_index = (self.preview_index + offset) % len(self.messages)
            self.show_preview()

    def _load_preferences(self) -> None:
        try:
            saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                self.preferences.update(saved)
        except (OSError, ValueError):
            pass

    def _save_preferences(self) -> None:
        try:
            self.settings_path.write_text(json.dumps(self.preferences, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _on_account_selected(self, _event=None) -> None:
        account = self.account_name.get()
        if not account:
            return
        self.preferences["last_account"] = account
        folder_preferences = self.preferences.setdefault("outlook_folder_by_account", {})
        preferred = folder_preferences.get(account, "") if isinstance(folder_preferences, dict) else ""
        available = list(self.outlook_folder_box["values"])
        if preferred not in available:
            preferred = next((name for name in available if name.casefold().endswith("\\sent items")), "")
        self.outlook_folder_name.set(preferred)
        if isinstance(folder_preferences, dict) and preferred:
            folder_preferences[account] = preferred
        self._save_preferences()

    def _on_folder_selected(self, _event=None) -> None:
        account = self.account_name.get()
        folder = self.outlook_folder_name.get()
        if account and folder:
            folder_preferences = self.preferences.setdefault("outlook_folder_by_account", {})
            if isinstance(folder_preferences, dict):
                folder_preferences[account] = folder
                self.preferences["last_account"] = account
            self._remember_recent_folder(account, folder)

    def _remember_recent_folder(self, account: str, folder: str) -> None:
        if not account or not folder:
            return
        recent_by_account = self.preferences.setdefault("recent_outlook_folders", {})
        if not isinstance(recent_by_account, dict):
            recent_by_account = {}
            self.preferences["recent_outlook_folders"] = recent_by_account
        recent = recent_by_account.get(account, [])
        if not isinstance(recent, list):
            recent = []
        recent_by_account[account] = [folder, *(item for item in recent if isinstance(item, str) and item != folder)][:5]
        self._save_preferences()

    def load_accounts(self, quiet: bool = False, full_folder_scan: bool = True) -> None:
        try:
            import win32com.client
            outlook = win32com.client.Dispatch("Outlook.Application")
            session = outlook.Session
            names = [outlook_account_label(session, index) for index, _account in enumerate(session.Accounts, start=1)]
        except Exception as exc:
            if not quiet:
                messagebox.showerror("Outlook accounts unavailable", f"Could not read accounts from Outlook Classic. {exc}")
            return
        self.account_box["values"] = names
        preferred_account = self.preferences.get("last_account", "")
        selected_account_name = preferred_account if preferred_account in names else (names[0] if names else "")
        self.account_name.set(selected_account_name)
        folders: dict[str, object] = {}
        def add_children(parent, prefix: str, depth: int = 0) -> None:
            if depth > 20:
                return
            try:
                children = list(parent.Folders)
            except Exception:
                return
            for folder in children:
                try:
                    label = f"{prefix}\\{folder.Name}"
                    folders[label] = folder
                    add_children(folder, label, depth + 1)
                except Exception:
                    continue
        if full_folder_scan:
            for store in session.Stores:
                try:
                    root_folder = store.GetRootFolder()
                    store_label = str(store.DisplayName)
                    add_children(root_folder, store_label)
                except Exception:
                    continue
        elif selected_account_name:
            selected_account = next(
                (item for index, item in enumerate(session.Accounts, start=1) if outlook_account_label(session, index) == selected_account_name),
                None,
            )
            try:
                store = selected_account.DeliveryStore
                store_label = str(store.DisplayName)
                folder_preferences = self.preferences.get("outlook_folder_by_account", {})
                preferred_folder = folder_preferences.get(selected_account_name, "") if isinstance(folder_preferences, dict) else ""
                recent_by_account = self.preferences.get("recent_outlook_folders", {})
                recent = recent_by_account.get(selected_account_name, []) if isinstance(recent_by_account, dict) else []
                requested = [preferred_folder] if isinstance(preferred_folder, str) and preferred_folder else []
                if isinstance(recent, list):
                    requested.extend(path for path in recent if isinstance(path, str) and path not in requested)
                requested = requested[:5]
                prefix = store_label + "\\"
                for folder_path in requested:
                    if not folder_path.casefold().startswith(prefix.casefold()):
                        continue
                    try:
                        folder = store.GetRootFolder()
                        for part in folder_path[len(prefix):].split("\\"):
                            folder = folder.Folders.Item(part)
                        folders[folder_path] = folder
                    except Exception:
                        continue
                if not folders:
                    folder = store.GetDefaultFolder(5)
                    folder_label = f"{store_label}\\{folder.Name}"
                    folders[folder_label] = folder
            except Exception:
                pass
        self.outlook_folders = folders
        folder_names = sorted(folders, key=str.casefold) if full_folder_scan else list(folders)
        self.outlook_folder_box["values"] = folder_names
        self._on_account_selected()
        self._remember_recent_folder(selected_account_name, self.outlook_folder_name.get())
        if not names and not quiet:
            messagebox.showinfo("No Outlook accounts", "No Outlook Classic sending accounts were found.")
        elif names and not folder_names and not quiet:
            messagebox.showwarning("No Outlook folders", "Outlook accounts loaded, but no writable folders could be listed.")

    def send_messages(self) -> None:
        if not self.messages:
            messagebox.showerror("Preview required", "Prepare and inspect the selected messages first.")
            return
        if self.preview_signature != self._current_preview_signature():
            messagebox.showerror("Preview is out of date", "The template, workbook, recipient selection, or attachments changed. Refresh the preview before sending.")
            return
        if not self.account_name.get():
            messagebox.showerror("Account required", "Load and select the intended Outlook account before sending.")
            return
        folder_name = self.outlook_folder_name.get()
        if not folder_name or folder_name not in self.outlook_folders:
            messagebox.showerror("Outlook folder required", "Load Outlook folders and choose where Outlook should save each sent copy.")
            return
        attachment_errors = validate_attachments(self.attachments)
        if attachment_errors:
            log_path = self._log_path()
            records = self._initial_result_records(attachment_errors)
            write_results(log_path, records)
            messagebox.showerror("Attachment error", "No messages were sent. The results were saved to:\n" + str(log_path) + "\n\n" + "\n".join(attachment_errors))
            return
        ready = [message for message in self.messages if not message.errors]
        blocked = [message for message in self.messages if message.errors]
        if not self._review_send_selection():
            return
        if not ready:
            log_path = self._log_path()
            write_results(log_path, self._initial_result_records())
            messagebox.showerror("No valid messages", f"Every selected message has validation errors. Nothing was sent. Results saved to:\n{log_path}")
            return
        warning_rows = [message for message in self.messages if message.warnings]
        warning_examples = "\n".join(
            f"• Eligible record {message.row.eligible_number} (Excel row {message.row.excel_row}): {'; '.join(message.warnings)}"
            for message in warning_rows[:6]
        )
        warning_summary = (
            f"\n\n{len(warning_rows)} selected row(s) have non-blocking warnings. Blank mergefields will be replaced with empty text. Unresolved mergefields and invalid recipient addresses block the corresponding message.\n\nExamples:\n{warning_examples}"
            if warning_rows else "\n\nNo warnings were flagged."
        )
        confirm = messagebox.askyesno(
            "Confirm Outlook send",
            f"Are you sure you want to send {len(ready)} individual message(s) from Outlook Classic account '{self.account_name.get()}'?\n\n"
            f"Outlook will save each sent copy in:\n{folder_name}\n\n"
            f"XLSX/XLSM attachments will be personalized separately for every recipient. "
            f"PDF, DOCX, and other files will be attached unchanged.\n\n"
            f"{len(blocked)} message(s) are blocked by recipient validation or unresolved email-template mergefields.{warning_summary}",
            icon="warning",
        )
        if not confirm:
            return

        records = self._initial_result_records()
        log_path = self._log_path()

        write_results(log_path, records)
        sender = OutlookSender()
        attempted = 0
        pending_reconciliation = 0
        attachment_failures = 0
        send_failures = 0
        outbound_log = self._outbound_log_path()
        for message in ready:
            recipient = self._recipient_summary(message)
            try:
                # A private temporary directory per recipient prevents cross-recipient reuse.
                # Files remain present until Outlook's synchronous Send call has returned.
                with tempfile.TemporaryDirectory(prefix=f"EMRPS_{message.row.eligible_number:04d}_") as temp_dir:
                    personalized_attachments = merge_attachments(
                        self.attachments,
                        message.row,
                        Path(temp_dir),
                    )
                    outcome, details = submit_message(
                        sender,
                        self.account_name.get(),
                        message,
                        personalized_attachments,
                        self.outlook_folders[folder_name],
                    )
            except Exception as exc:
                outcome, details = "FAILED_ATTACHMENT_PROCESSING", str(exc)
            if message.warnings:
                details = (details + "; " if details else "") + "Warnings: " + "; ".join(message.warnings)
            outbound_record = result_record(
                message.row.eligible_number,
                message.row.excel_row,
                self._template_label(),
                recipient,
                outcome,
                details,
                subject=message.subject,
            )
            outbound_record["outlook_account"] = self.account_name.get()
            outbound_record["outlook_folder"] = folder_name
            records.append(outbound_record)
            if outcome == "SEND_ATTEMPTED":
                attempted += 1
            elif outcome == "PENDING_RECONCILIATION":
                pending_reconciliation += 1
            elif outcome == "FAILED_ATTACHMENT_PROCESSING":
                attachment_failures += 1
            elif outcome == "FAILED_SEND":
                send_failures += 1
            try:
                write_outbound_record(outbound_log, outbound_record)
            except OSError as exc:
                messagebox.showerror("Could not save outbound log", f"The individual email outcome could not be recorded in {outbound_log}. Further sends were stopped. {exc}")
                break
            try:
                write_results(log_path, records)
            except OSError as exc:
                messagebox.showerror("Could not save run results", f"The individual outbound log was saved to {outbound_log}, but the run results could not be written to {log_path}. Further sends were stopped. {exc}")
                break
        self.run_status.set(
            f"Submitted: {attempted} | Pending reconciliation: {pending_reconciliation} | "
            f"Attachment failures: {attachment_failures} | Send failures: {send_failures} | "
            f"Validation blocked: {len(blocked)}"
        )
        messagebox.showinfo(
            "Run finished",
            f"Outlook Send returned: {attempted}\n"
            f"Pending reconciliation: {pending_reconciliation}\n"
            f"Attachment processing failures: {attachment_failures}\n"
            f"Outlook send failures: {send_failures}\n"
            f"Blocked by validation: {len(blocked)}\n\n"
            f"Individual outbound log:\n{outbound_log}\n\n"
            f"Run results:\n{log_path}\n\n"
            "A Send return does not confirm delivery. Reconcile pending items in Outlook."
        )

    def _review_send_selection(self) -> bool:
        window = tk.Toplevel(self)
        window.title("Review selected workbook rows")
        window.geometry("1050x440")
        window.minsize(760, 320)
        window.transient(self)
        window.grab_set()
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(
            frame,
            text="Review the selected Excel rows before sending. Blank mergefield cells and address-format issues are flagged. Blank fields are left empty; only an empty TO: or missing required recipient header blocks a message.",
            wraplength=1000,
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))
        columns = ("record", "excel_row", "to", "cc", "bcc", "warnings", "status")
        table = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        headings = {
            "record": "Eligible record", "excel_row": "Excel row", "to": "TO:", "cc": "CC:",
            "bcc": "BCC:", "warnings": "Warnings", "status": "Status",
        }
        widths = {"record": 95, "excel_row": 75, "to": 160, "cc": 150, "bcc": 150, "warnings": 260, "status": 150}
        for column in columns:
            table.heading(column, text=headings[column])
            table.column(column, width=widths[column], minwidth=60, stretch=column in {"to", "cc", "bcc", "warnings"})
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        table.grid(row=1, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=1, sticky="ns")
        for message in self.messages:
            status = "BLOCKED" if message.errors else ("FLAGGED" if message.warnings else "Ready")
            flags = [*message.warnings]
            if message.errors:
                flags.extend("BLOCKING: " + error for error in message.errors)
            table.insert("", "end", values=(
                message.row.eligible_number,
                message.row.excel_row,
                "; ".join(message.to_recipients) or "—",
                "; ".join(message.cc_recipients) or "—",
                "; ".join(message.bcc_recipients) or "—",
                "; ".join(flags) or "—",
                status,
            ))
        accepted = {"value": False}
        actions = ttk.Frame(frame)
        actions.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        actions.columnconfigure(0, weight=1)
        ttk.Button(actions, text="Cancel", command=window.destroy).grid(row=0, column=2, sticky="e")
        def continue_to_confirmation() -> None:
            accepted["value"] = True
            window.destroy()
        ttk.Button(actions, text="Approve & continue", command=continue_to_confirmation).grid(row=0, column=1, sticky="e", padx=(0, 8))
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        self.wait_window(window)
        return accepted["value"]

    def _initial_result_records(self, extra_validation: list[str] | None = None) -> list[dict]:
        records: list[dict] = []
        for message in self.messages:
            errors = [*message.errors, *(extra_validation or [])]
            if errors:
                records.append(result_record(message.row.eligible_number, message.row.excel_row, self._template_label(), self._recipient_summary(message), "BLOCKED_VALIDATION", "; ".join(errors)))
        return records

    @staticmethod
    def _recipient_summary(message) -> str:
        return " | ".join(
            f"{label}: {'; '.join(addresses) or '—'}"
            for label, addresses in (
                ("TO", message.to_recipients),
                ("CC", message.cc_recipients),
                ("BCC", message.bcc_recipients),
            )
        )

    def _template_label(self) -> str:
        return self.template_path.stem if self.template_path else "Unsaved template"

    def _log_path(self) -> Path:
        from datetime import datetime
        return APP_DATA_DIR / "logs" / f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    def _outbound_log_path(self) -> Path:
        return APP_DATA_DIR / "logs" / "outbound_emails.csv"


if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception as exc:
        import traceback
        details = traceback.format_exc()
        diagnostic = APP_DATA_DIR / "logs" / "startup_error.txt"
        try:
            diagnostic.parent.mkdir(parents=True, exist_ok=True)
            diagnostic.write_text(details, encoding="utf-8")
            message = f"{exc}\n\nDetails saved to:\n{diagnostic}"
        except OSError:
            message = f"{exc}\n\n{details}"
        try:
            messagebox.showerror("EMRPS could not open", message)
        except Exception:
            print(message)
