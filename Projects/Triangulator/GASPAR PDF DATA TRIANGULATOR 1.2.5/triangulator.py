
# =============================================================================
# NAME: GASPAR PDF DATA TRIANGULATOR
# VERSION: 1.2.2
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# RUNTIME: Python 3.13+
# =============================================================================

from __future__ import annotations

import json
import re
import sqlite3
import threading
import traceback
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from workflow_ui import WorkflowMixin
from learning import (DocumentReader, seed_field,
                      export_knowledge, restore_knowledge)

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    EXCEL_AVAILABLE = True
except Exception:
    Workbook = None
    EXCEL_AVAILABLE = False

APP_NAME = "GASPAR PDF DATA TRIANGULATOR"
APP_VERSION = "1.2.5"

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "cache" / APP_NAME
SETTINGS_DIR = DATA_DIR / "settings"

DB_PATH = SETTINGS_DIR / "profiles.sqlite3"
CONFIG_PATH = SETTINGS_DIR / "config.json"

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalize_space(value):
    return re.sub(r"\s+", " ", value or "").strip()


def safe_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


class Repository:

    def __init__(self, path):

        path.parent.mkdir(parents=True, exist_ok=True)

        self.connection = sqlite3.connect(
            path,
            check_same_thread=False
        )

        self.connection.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        # Independent report readers need a stable snapshot while batches commit.
        self.connection.execute("PRAGMA busy_timeout=10000")
        self.connection.execute("PRAGMA journal_mode=WAL")

        self._initialize()

    def _initialize(self):

        with self.lock, self.connection:

            self.connection.executescript("""
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS fields (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL
                        REFERENCES profiles(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    anchor TEXT NOT NULL DEFAULT '',
                    regex TEXT NOT NULL DEFAULT '',
                    examples_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL,
                    UNIQUE(profile_id, name)
                );

                CREATE TABLE IF NOT EXISTS validation_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL
                        REFERENCES profiles(id) ON DELETE CASCADE,
                    document_name TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
            """)

    def profiles(self):

        with self.lock:
            return list(self.connection.execute(
                "SELECT * FROM profiles ORDER BY name COLLATE NOCASE"
            ))

    def create_profile(self, name, description=""):

        name = normalize_space(name)

        if not name:
            raise ValueError("El nombre del formato es obligatorio.")

        now = timestamp()

        with self.lock, self.connection:

            cur = self.connection.execute(
                """
                INSERT INTO profiles(
                    name, description, created_at, updated_at
                )
                VALUES(?,?,?,?)
                """,
                (name, description.strip(), now, now)
            )

            return int(cur.lastrowid)

    def rename_profile(self, profile_id, name, description):

        name = normalize_space(name)

        if not name:
            raise ValueError("El nombre del formato es obligatorio.")

        with self.lock, self.connection:

            self.connection.execute(
                """
                UPDATE profiles
                SET name=?, description=?, updated_at=?
                WHERE id=?
                """,
                (name, description.strip(), timestamp(), profile_id)
            )

    def duplicate_profile(self, profile_id, new_name):

        source = self.get_profile(profile_id)

        if not source:
            raise ValueError("Formato de origen no encontrado.")

        new_id = self.create_profile(
            new_name,
            source["description"]
        )

        for field in self.get_fields(profile_id):

            self.save_field(
                new_id,
                field["name"],
                field["anchor"],
                field["regex"],
                json.loads(field["examples_json"])
            )

        restore_knowledge(self, new_id, export_knowledge(self, profile_id))
        with self.lock:
            has_output=self.connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='format_output_settings'").fetchone()
        if has_output:
            from format_config import copy_format_output
            copy_format_output(self,profile_id,new_id)
        return new_id

    def delete_profile(self, profile_id):

        with self.lock, self.connection:

            self.connection.execute(
                "DELETE FROM profiles WHERE id=?",
                (profile_id,)
            )

    def get_profile(self, profile_id):

        with self.lock:

            return self.connection.execute(
                "SELECT * FROM profiles WHERE id=?",
                (profile_id,)
            ).fetchone()

    def get_fields(self, profile_id):

        with self.lock:

            return list(self.connection.execute(
                """
                SELECT * FROM fields
                WHERE profile_id=?
                ORDER BY name COLLATE NOCASE
                """,
                (profile_id,)
            ))

    def save_field(
        self,
        profile_id,
        name,
        anchor,
        regex,
        examples,
        sync_output=True
    ):

        name = normalize_space(name)

        if not name:
            raise ValueError("El nombre de la columna es obligatorio.")

        with self.lock, self.connection:

            self.connection.execute("""
                INSERT INTO fields(
                    profile_id,
                    name,
                    anchor,
                    regex,
                    examples_json,
                    updated_at
                )
                VALUES(?,?,?,?,?,?)

                ON CONFLICT(profile_id, name)
                DO UPDATE SET
                    anchor=excluded.anchor,
                    regex=excluded.regex,
                    examples_json=excluded.examples_json,
                    updated_at=excluded.updated_at
            """, (
                profile_id,
                name,
                anchor,
                regex,
                safe_json(examples),
                timestamp()
            ))
            field_id = self.connection.execute(
                "SELECT id FROM fields WHERE profile_id=? AND name=?", (profile_id, name)
            ).fetchone()[0]
        seed_field(self, field_id, anchor, regex)
        if sync_output:
            with self.lock:
                configured=self.connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='field_output_settings'").fetchone()
            if configured:
                from format_config import ensure_field_output
                ensure_field_output(self,profile_id,field_id)

    def delete_field(self, field_id, sync_output=True):
        if sync_output:
            with self.lock:
                configured=self.connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='format_output_settings'").fetchone()
                owner=self.connection.execute("SELECT profile_id FROM fields WHERE id=?",(field_id,)).fetchone()
            if configured and owner:
                from format_config import delete_field_configuration
                return delete_field_configuration(self,owner["profile_id"],field_id)

        with self.lock, self.connection:

            self.connection.execute(
                "DELETE FROM fields WHERE id=?",
                (field_id,)
            )

    def save_validation(
        self,
        profile_id,
        document_name,
        result
    ):

        with self.lock, self.connection:

            self.connection.execute(
                """
                INSERT INTO validation_runs(
                    profile_id,
                    document_name,
                    result_json,
                    created_at
                )
                VALUES(?,?,?,?)
                """,
                (
                    profile_id,
                    document_name,
                    safe_json(result),
                    timestamp()
                )
            )

    def export_profile(self, profile_id, path):

        profile = self.get_profile(profile_id)

        if not profile:
            raise ValueError("Formato no encontrado.")

        payload = {
            "schema": "gaspar.pdf-data-triangulator.profile.v1",
            "knowledge": export_knowledge(self, profile_id),

            "profile": {
                "name": profile["name"],
                "description": profile["description"]
            },

            "fields": [
                dict(row) | {
                    "examples": json.loads(row["examples_json"])
                }
                for row in self.get_fields(profile_id)
            ]
        }

        path.write_text(
            safe_json(payload),
            encoding="utf-8"
        )

    def import_profile(self, path):

        payload = json.loads(
            path.read_text(encoding="utf-8")
        )

        if payload.get("schema") != \
                "gaspar.pdf-data-triangulator.profile.v1":

            raise ValueError("El archivo no es un perfil compatible.")

        profile = payload["profile"]

        profile_id = self.create_profile(
            profile["name"],
            profile.get("description", "")
        )

        for field in payload.get("fields", []):

            self.save_field(
                profile_id,
                field["name"],
                field.get("anchor", ""),
                field.get("regex", ""),
                field.get("examples", [])
            )

        if "knowledge" in payload:
            restore_knowledge(self, profile_id, payload["knowledge"])
        return profile_id

    def close(self):

        with self.lock:
            self.connection.close()


@dataclass
class DocumentText:

    path: Path
    text: str
    pages: int
    method: str
    detail: Any = None


class PDFEngine:

    def __init__(self, config):
        self.config = config

    def read(self, path):
        detail = DocumentReader(self.config).read(path)
        chunks = []
        methods = set()
        for page in detail.pages:
            methods.add({"NATIVE": "TEXTO NATIVO", "OCR_UNAVAILABLE": "OCR NO DISPONIBLE"}.get(page.method, page.method))
            text = page.text.strip()
            if page.method == "OCR_UNAVAILABLE":
                text = f"[OCR NO DISPONIBLE: {page.error}]"
            chunks.append(f"========== PÁGINA {page.number} ==========\n{text}")
        return DocumentText(Path(path), "\n\n".join(chunks), len(chunks),
                            " + ".join(sorted(methods)), detail)

class RuleEngine:

    @staticmethod
    def infer_anchor(full_text, selected):

        start = full_text.find(selected)

        if start < 0:
            return ""

        line_start = full_text.rfind("\n", 0, start) + 1

        prefix = full_text[line_start:start]

        prefix = normalize_space(prefix)

        prefix = re.sub(
            r"^[^:]{100,}:",
            "",
            prefix
        )

        return prefix[-100:].strip()

    @staticmethod
    def generate_regex(anchor):

        if not anchor:
            return ""

        return (
            re.escape(anchor)
            + r"\s*[:：]?\s*([^\r\n]+)"
        )

    @staticmethod
    def extract(text, regex):

        if not regex:
            return ""

        try:

            match = re.search(
                regex,
                text,
                flags=re.IGNORECASE | re.MULTILINE
            )

            return (
                normalize_space(match.group(1))
                if match else ""
            )

        except (re.error, IndexError):

            return ""

    @staticmethod
    def triangulate(texts, fields):

        output = []

        for doc_name, text in texts:

            record = {
                "DOCUMENTO": doc_name
            }

            for field in fields:

                record[field["name"]] = RuleEngine.extract(
                    text,
                    field["regex"]
                )

            output.append(record)

        return output

class App(WorkflowMixin, ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title(f"{APP_NAME} | {APP_VERSION}")

        self.geometry("1420x900")
        self.minsize(1080, 700)

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)

        self.config_data = self._load_config()

        self.repository = Repository(DB_PATH)
        self._init_workflow()

        self.pdf_engine = PDFEngine(self.config_data)
        self.rule_engine = RuleEngine()

        self.current_document = None

        self.current_profile_id = None
        self.current_profile_name = ""

        self.current_pdf_paths = []
        self.last_results = []

        self._build_ui()

        self.refresh_profiles()

        self.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )

    def _load_config(self):

        defaults = {
            "tesseract_path": str(Path.home() / "AppData/Local/Programs/Tesseract-OCR/tesseract.exe"),
            "ocr_languages": "spa+eng",
            "ocr_psm": 6,
            "ocr_dpi": 220,
            "appearance": "System"
        }

        try:

            if CONFIG_PATH.exists():

                loaded = json.loads(
                    CONFIG_PATH.read_text(encoding="utf-8")
                )

                if isinstance(loaded, dict):
                    defaults.update(loaded)

        except Exception:
            pass

        CONFIG_PATH.write_text(
            safe_json(defaults),
            encoding="utf-8"
        )

        ctk.set_appearance_mode(
            defaults.get("appearance", "System")
        )

        return defaults

    def _build_ui(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(
            self,
            fg_color="#193F5C",
            corner_radius=0,
            height=62
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew"
        )

        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text=APP_NAME,
            text_color="white",
            font=ctk.CTkFont(
                "Segoe UI",
                18,
                "bold"
            )
        ).grid(
            row=0,
            column=0,
            padx=20,
            pady=15,
            sticky="w"
        )

        self.header_profile = ctk.CTkLabel(
            header,
            text="FORMATO: SIN SELECCIÓN",
            text_color="#D9E8F2",
            font=ctk.CTkFont(
                "Segoe UI",
                11,
                "bold"
            )
        )

        self.header_profile.grid(
            row=0,
            column=1,
            padx=15,
            sticky="e"
        )

        self.tabs = ctk.CTkTabview(
            self,
            corner_radius=8
        )

        self.tabs.grid(
            row=1,
            column=0,
            padx=12,
            pady=12,
            sticky="nsew"
        )

        for name in (
            "FORMATOS",
            "LECTOR PDF",
            "DATA HIGHLIGHTER",
            "RULE ENGINE",
            "TRIANGULACIÓN",
            "READ FOLDER"
        ):

            self.tabs.add(name)

        self._build_profiles_tab()
        self._build_reader_tab()
        self._build_highlighter_tab()
        self._build_rules_tab()
        self._build_triangulation_tab()
        self._build_folder_tab()

        self.status = ctk.CTkLabel(
            self,
            text="LISTO",
            anchor="w",
            font=ctk.CTkFont("Segoe UI", 10)
        )

        self.status.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=(0, 8)
        )

    def _build_profiles_tab(self):

        tab = self.tabs.tab("FORMATOS")

        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(tab)

        bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        actions = (
            ("NUEVO FORMATO", self.new_profile),
            ("EDITAR", self.edit_profile),
            ("DUPLICAR", self.duplicate_profile),
            ("ELIMINAR", self.delete_profile),
            ("IMPORTAR", self.import_profile),
            ("EXPORTAR", self.export_profile)
        )

        for label, command in actions:

            ctk.CTkButton(
                bar,
                text=label,
                command=command,
                height=34
            ).pack(
                side="left",
                padx=4,
                pady=6
            )

        self.profile_list = tk.Listbox(
            tab,
            font=("Segoe UI", 11),
            activestyle="none",
            selectmode=tk.SINGLE
        )

        self.profile_list.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=8,
            pady=8
        )

        self.profile_list.bind(
            "<<ListboxSelect>>",
            self.on_profile_select
        )

        self.profile_description = ctk.CTkTextbox(
            tab,
            height=100
        )

        self.profile_description.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        self.profile_description.insert(
            "1.0",
            "Selecciona un formato para ver su descripción "
            "y sus columnas."
        )

    def _build_reader_tab(self):

        tab = self.tabs.tab("LECTOR PDF")

        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(tab)

        bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        ctk.CTkButton(
            bar,
            text="ABRIR PDF",
            command=self.open_pdf
        ).pack(side="left", padx=5, pady=5)

        ctk.CTkButton(
            bar,
            text="GUARDAR TEXTO TXT",
            command=self.save_text
        ).pack(side="left", padx=5, pady=5)

        self.reader_info = ctk.CTkLabel(
            bar,
            text="NINGÚN DOCUMENTO",
            anchor="w"
        )

        self.reader_info.pack(
            side="left",
            padx=12,
            fill="x",
            expand=True
        )

        self.reader_text = ctk.CTkTextbox(
            tab,
            wrap="none",
            font=("Consolas", 11)
        )

        self.reader_text.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=8,
            pady=(0, 8)
        )

    def _build_highlighter_tab(self):

        tab = self.tabs.tab("DATA HIGHLIGHTER")

        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(tab)

        top.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        self.column_entry = ctk.CTkEntry(
            top,
            placeholder_text=(
                "NOMBRE DE LA COLUMNA "
                "(ej. NUMERO DE CASO)"
            ),
            width=330
        )

        self.column_entry.pack(
            side="left",
            padx=5,
            pady=6
        )

        ctk.CTkButton(
            top,
            text="ASIGNAR SELECCIÓN",
            command=self.assign_selection
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            top,
            text="CARGAR TEXTO ACTUAL",
            command=self.load_current_into_highlighter
        ).pack(side="left", padx=5)

        ctk.CTkButton(
            top,
            text="ELIMINAR COLUMNA",
            command=self.delete_selected_field
        ).pack(side="left", padx=5)

        body = ctk.CTkFrame(tab)

        body.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=8,
            pady=(0, 8)
        )

        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.highlight_text = tk.Text(
            body,
            wrap="none",
            font=("Consolas", 11),
            undo=True,
            selectbackground="#F2C94C",
            selectforeground="#17212B"
        )

        self.highlight_text.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=5,
            pady=5
        )

        side = ctk.CTkFrame(body)

        side.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=5,
            pady=5
        )

        ctk.CTkLabel(
            side,
            text="COLUMNAS DEL FORMATO",
            font=ctk.CTkFont(
                "Segoe UI",
                12,
                "bold"
            )
        ).pack(
            anchor="w",
            padx=8,
            pady=8
        )

        self.field_list = tk.Listbox(
            side,
            font=("Segoe UI", 10),
            activestyle="none"
        )

        self.field_list.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=5
        )

        self.field_list.bind(
            "<<ListboxSelect>>",
            self.show_field_details
        )

        self.field_details = ctk.CTkTextbox(
            side,
            height=150
        )

        self.field_details.pack(
            fill="x",
            padx=8,
            pady=8
        )

        self.field_details.insert(
            "1.0",
            "Selecciona una columna para ver su regla y ejemplos."
        )

    def _build_rules_tab(self):

        tab = self.tabs.tab("RULE ENGINE")

        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(tab)

        bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        ctk.CTkButton(
            bar,
            text="GENERAR / ACTUALIZAR REGLAS",
            command=self.generate_rules
        ).pack(side="left", padx=5, pady=5)

        ctk.CTkButton(
            bar,
            text="PROBAR CON TEXTO ACTUAL",
            command=self.test_current_rules
        ).pack(side="left", padx=5, pady=5)

        self._build_anchor_controls(bar)

        self.rules_text = ctk.CTkTextbox(
            tab,
            font=("Consolas", 11),
            wrap="none"
        )

        self.rules_text.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=8,
            pady=(0, 8)
        )

    def _build_triangulation_tab(self):

        tab = self.tabs.tab("TRIANGULACIÓN")

        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(2, weight=1)

        bar = ctk.CTkFrame(tab)

        bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=8,
            pady=8
        )

        actions = (
            ("AGREGAR PDF DE VALIDACIÓN", self.add_validation_pdfs),
            ("EJECUTAR TRIANGULACIÓN", self.run_triangulation),
            ("EXPORTAR EXCEL", self.export_excel),
            ("EXPORTAR CSV", self.export_csv)
        )

        for label, command in actions:

            ctk.CTkButton(
                bar,
                text=label,
                command=command
            ).pack(
                side="left",
                padx=5,
                pady=5
            )

        self.validation_list = tk.Listbox(
            tab,
            height=5,
            font=("Segoe UI", 10),
            selectmode=tk.EXTENDED
        )

        self.validation_list.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=8,
            pady=5
        )

        self.results_text = ctk.CTkTextbox(
            tab,
            font=("Consolas", 11),
            wrap="none"
        )

        self.results_text.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=8,
            pady=8
        )

    def set_status(self, message):

        self.status.configure(text=message)
        self.update_idletasks()

    def require_profile(self):

        if self.current_profile_id is None:

            messagebox.showwarning(
                "Formato requerido",
                "Crea o selecciona un formato primero."
            )

            return False

        return True

    def refresh_profiles(self, select_id=None):

        self.profile_list.delete(0, tk.END)

        self._profile_rows = self.repository.profiles()

        for row in self._profile_rows:

            self.profile_list.insert(
                tk.END,
                row["name"]
            )

        if select_id is not None:

            for index, row in enumerate(self._profile_rows):

                if row["id"] == select_id:

                    self.profile_list.selection_set(index)

                    self.profile_list.event_generate(
                        "<<ListboxSelect>>"
                    )

                    break

        self.refresh_fields()

    def selected_profile_row(self):

        selection = self.profile_list.curselection()

        return (
            self._profile_rows[selection[0]]
            if selection else None
        )

    def on_profile_select(self, _event=None):

        row = self.selected_profile_row()

        if not row:
            return

        self.current_profile_id = int(row["id"])
        self.current_profile_name = row["name"]

        self.header_profile.configure(
            text=f"FORMATO: {row['name'].upper()}"
        )

        self.profile_description.delete(
            "1.0",
            tk.END
        )

        self.profile_description.insert(
            "1.0",
            f"{row['description']}\n\nCOLUMNAS:\n"
            + "\n".join(
                f"• {f['name']}"
                for f in self.repository.get_fields(
                    self.current_profile_id
                )
            )
        )

        self.refresh_fields()

        self.set_status(
            f"FORMATO ACTIVO: {row['name']}"
        )

    def new_profile(self):

        self.profile_dialog("NUEVO FORMATO")

    def profile_dialog(self, title, row=None):

        win = ctk.CTkToplevel(self)

        win.title(title)
        win.geometry("480x300")
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(
            win,
            text="NOMBRE DEL FORMATO"
        ).pack(
            anchor="w",
            padx=18,
            pady=(18, 4)
        )

        name = ctk.CTkEntry(
            win,
            width=430
        )

        name.pack(
            padx=18,
            fill="x"
        )

        ctk.CTkLabel(
            win,
            text="DESCRIPCIÓN"
        ).pack(
            anchor="w",
            padx=18,
            pady=(12, 4)
        )

        desc = ctk.CTkTextbox(
            win,
            height=100
        )

        desc.pack(
            padx=18,
            fill="x"
        )

        if row:

            name.insert(0, row["name"])

            desc.insert(
                "1.0",
                row["description"]
            )

        def save():

            try:

                if row:

                    self.repository.rename_profile(
                        row["id"],
                        name.get(),
                        desc.get("1.0", "end-1c")
                    )

                    profile_id = int(row["id"])

                else:

                    profile_id = self.repository.create_profile(
                        name.get(),
                        desc.get("1.0", "end-1c")
                    )

                win.destroy()

                self.refresh_profiles(profile_id)

            except Exception as exc:

                messagebox.showerror(
                    "Formato",
                    str(exc),
                    parent=win
                )

        ctk.CTkButton(
            win,
            text="GUARDAR",
            command=save
        ).pack(pady=15)

    def edit_profile(self):

        row = self.selected_profile_row()

        if row:

            self.profile_dialog(
                "EDITAR FORMATO",
                row
            )

        else:

            messagebox.showinfo(
                "Formatos",
                "Selecciona un formato."
            )

    def duplicate_profile(self):

        row = self.selected_profile_row()

        if not row:

            messagebox.showinfo(
                "Formatos",
                "Selecciona un formato."
            )

            return

        name = simpledialog.askstring(
            "Duplicar formato",
            "Nombre del nuevo formato:",
            parent=self
        )

        if name:

            try:

                new_id = self.repository.duplicate_profile(
                    row["id"],
                    name
                )

                self.refresh_profiles(new_id)

            except Exception as exc:

                messagebox.showerror(
                    "Duplicar",
                    str(exc)
                )

    def delete_profile(self):

        row = self.selected_profile_row()

        if row and messagebox.askyesno(
            "Eliminar formato",
            f"¿Eliminar '{row['name']}' y todas sus reglas?"
        ):

            self.repository.delete_profile(row["id"])

            self.current_profile_id = None
            self.current_profile_name = ""

            self.header_profile.configure(
                text="FORMATO: SIN SELECCIÓN"
            )

            self.refresh_profiles()

    def import_profile(self):

        filename = filedialog.askopenfilename(
            filetypes=[("Perfil JSON", "*.json")]
        )

        if filename:

            try:

                profile_id = self.repository.import_profile(
                    Path(filename)
                )

                self.refresh_profiles(profile_id)

            except Exception as exc:

                messagebox.showerror(
                    "Importar perfil",
                    str(exc)
                )

    def export_profile(self):

        if not self.require_profile():
            return

        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("Perfil JSON", "*.json")]
        )

        if filename:

            try:

                self.repository.export_profile(
                    self.current_profile_id,
                    Path(filename)
                )

                self.set_status("PERFIL EXPORTADO")

            except Exception as exc:

                messagebox.showerror(
                    "Exportar perfil",
                    str(exc)
                )

    def open_pdf(self):

        filename = filedialog.askopenfilename(
            filetypes=[("PDF", "*.pdf")]
        )

        if not filename:
            return

        self.set_status("LEYENDO PDF...")

        try:

            self.current_document = self.pdf_engine.read(
                Path(filename)
            )

            self.reader_text.delete(
                "1.0",
                tk.END
            )

            self.reader_text.insert(
                "1.0",
                self.current_document.text
            )

            self.reader_info.configure(
                text=(
                    f"{self.current_document.path.name} | "
                    f"{self.current_document.pages} PÁGINAS | "
                    f"{self.current_document.method}"
                )
            )

            self.load_current_into_highlighter()

            self.tabs.set("LECTOR PDF")

            self.set_status("PDF PROCESADO")

        except Exception as exc:

            self.set_status("ERROR AL LEER PDF")

            messagebox.showerror(
                "PDF",
                f"No se pudo procesar el documento.\n\n{exc}"
            )

    def save_text(self):

        if not self.current_document:

            messagebox.showinfo(
                "TXT",
                "Abre un PDF primero."
            )

            return

        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=f"{self.current_document.path.stem}.txt",
            filetypes=[("Texto", "*.txt")]
        )

        if filename:

            Path(filename).write_text(
                self.current_document.text,
                encoding="utf-8"
            )

            self.set_status("TEXTO TXT GUARDADO")

    def load_current_into_highlighter(self):

        if not self.current_document:
            return

        self.highlight_text.delete(
            "1.0",
            tk.END
        )

        self.highlight_text.insert(
            "1.0",
            self.current_document.text
        )

        self.tabs.set("DATA HIGHLIGHTER")

    def assign_selection(self):

        if not self.require_profile():
            return

        try:

            selected = self.highlight_text.get(
                "sel.first",
                "sel.last"
            )

        except tk.TclError:

            messagebox.showwarning(
                "Selección",
                "Selecciona primero el valor dentro del texto."
            )

            return

        offset = len(self.highlight_text.get("1.0", "sel.first"))
        offset += len(selected) - len(selected.lstrip())
        selected = selected.strip()

        name = normalize_space(
            self.column_entry.get()
        ).upper()

        if not selected or not name:

            messagebox.showwarning(
                "Selección",
                "Indica el nombre de la columna y selecciona un valor."
            )

            return

        full_text = self.highlight_text.get(
            "1.0",
            "end-1c"
        )

        anchor = self.rule_engine.infer_anchor(
            full_text,
            selected
        )

        regex = self.rule_engine.generate_regex(
            anchor
        )

        existing = next(
            (
                f for f in self.repository.get_fields(
                    self.current_profile_id
                )
                if f["name"] == name
            ),
            None
        )

        examples = (
            json.loads(existing["examples_json"])
            if existing else []
        )

        if selected not in examples:
            examples.append(selected)

        self.repository.save_field(
            self.current_profile_id,
            name,
            existing["anchor"] if existing else anchor,
            existing["regex"] if existing else regex,
            examples
        )

        field = next(f for f in self.repository.get_fields(self.current_profile_id)
                     if f["name"] == name)
        try:
            self._record_highlight(field["id"], selected, offset, full_text)
        except Exception as exc:
            messagebox.showwarning("Evidencia", f"El campo se guardó sin ejemplo confirmado.\n{exc}")

        tag_name = (
            "field_"
            + re.sub(
                "[^A-Za-z0-9_]",
                "_",
                name
            )
        )

        self.highlight_text.tag_add(
            tag_name,
            "sel.first",
            "sel.last"
        )

        self.highlight_text.tag_config(
            tag_name,
            background="#F2C94C",
            foreground="#17212B"
        )

        self.refresh_fields()

        self.column_entry.delete(
            0,
            tk.END
        )

        self.set_status(
            f"VARIABLE GUARDADA: {name}"
        )

    def refresh_fields(self):

        if not hasattr(self, "field_list"):
            return

        self.field_list.delete(
            0,
            tk.END
        )

        if self.current_profile_id is None:
            return

        self._field_rows = self.repository.get_fields(
            self.current_profile_id
        )

        for field in self._field_rows:

            self.field_list.insert(
                tk.END,
                field["name"]
            )

    def selected_field_row(self):

        selection = self.field_list.curselection()

        return (
            self._field_rows[selection[0]]
            if selection and hasattr(self, "_field_rows")
            else None
        )

    def show_field_details(self, _event=None):

        field = self.selected_field_row()

        if not field:
            return

        examples = json.loads(
            field["examples_json"]
        )

        self.field_details.delete(
            "1.0",
            tk.END
        )

        self.field_details.insert(
            "1.0",
            (
                f"COLUMNA: {field['name']}\n"
                f"ANCLA: {field['anchor']}\n"
                f"REGEX: {field['regex']}\n"
                f"EJEMPLOS:\n"
                + "\n".join(examples)
            )
        )

    def delete_selected_field(self):

        if not self.require_profile():
            return

        field = self.selected_field_row()

        if field:
            try:
                from format_config import field_delete_dependencies
                dependencies=field_delete_dependencies(
                    self.repository,self.current_profile_id,field["id"])
                if dependencies["protected"]:
                    messagebox.showerror("Eliminar columna",
                        "El formato histórico no permite eliminar campos.",parent=self)
                    return
                details=(f"Columnas que se eliminarán: {', '.join(dependencies['columns']) or 'ninguna'}\n"
                         f"Reglas dependientes: "+
                         (", ".join(f"{item['field']} · {item['rule']}"
                                    for item in dependencies["rules"]) or "ninguna"))
                if dependencies["rules"]:
                    messagebox.showerror("Dependencias del campo",
                        details+"\n\nActualiza o elimina primero esas reglas; el campo no se eliminó.",
                        parent=self)
                    return
                if messagebox.askyesno("Eliminar columna",
                        f"¿Eliminar {field['name']}?\n{details}",parent=self):
                    self.repository.delete_field(field["id"])
                    self.refresh_fields()
            except Exception as exc:
                messagebox.showerror("Eliminar columna",str(exc),parent=self)

    def generate_rules(self):

        if not self.require_profile():
            return

        fields = self.repository.get_fields(
            self.current_profile_id
        )

        if not fields:

            messagebox.showinfo(
                "Rule Engine",
                "Crea columnas mediante DATA HIGHLIGHTER primero."
            )

            return

        lines = [
            f"FORMATO: {self.current_profile_name}",
            f"GENERADO: {timestamp()}",
            "",
            "REGLAS DE EXTRACCIÓN",
            "=" * 70
        ]

        from learning import load_formats
        profile = next(p for p in load_formats(self.repository)
                       if p["id"] == self.current_profile_id)
        knowledge = {f["id"]:f for f in profile["fields"]}

        for field in fields:

            lines.extend([
                f"\nVARIABLE: {field['name']}",

                f"ANCLA: "
                f"{field['anchor'] or '[SIN ANCLA]'}",

                f"REGEX: "
                f"{field['regex'] or '[SIN REGEX LEGACY]'}",

                f"EJEMPLOS: {field['examples_json']}"
            ])
            learned = knowledge[field["id"]]
            for rule in learned["rules"]:
                lines.append(f"  {rule['strategy']} v{rule['version']} | {rule['config_json']}")
            for anchor in learned["anchors"]:
                lines.append(f"  ANCLA ACTIVA {anchor['direction']}: {anchor['text']}")

        self.rules_text.delete(
            "1.0",
            tk.END
        )

        self.rules_text.insert(
            "1.0",
            "\n".join(lines)
        )

        self.set_status(
            "REGLAS GENERADAS Y GUARDADAS EN SQLITE"
        )

    def test_current_rules(self):

        if not self.require_profile() or not self.current_document:

            messagebox.showinfo(
                "Rule Engine",
                "Selecciona un formato y abre un PDF."
            )

            return

        fields = self.repository.get_fields(
            self.current_profile_id
        )

        result = [self._triangulate_document(self.current_document)]

        self.rules_text.insert(
            "end",
            "\n\nRESULTADO DE PRUEBA\n"
            + safe_json(result)
        )

    def add_validation_pdfs(self):

        files = filedialog.askopenfilenames(
            filetypes=[("PDF", "*.pdf")]
        )

        for filename in files:

            path = Path(filename)

            if path not in self.current_pdf_paths:

                self.current_pdf_paths.append(path)

                self.validation_list.insert(
                    tk.END,
                    str(path)
                )

    def run_triangulation(self):

        if not self.require_profile():
            return

        if not self.current_pdf_paths:

            messagebox.showinfo(
                "Triangulación",
                "Agrega documentos PDF de validación."
            )

            return

        fields = self.repository.get_fields(
            self.current_profile_id
        )

        if not fields:

            messagebox.showwarning(
                "Triangulación",
                "El formato no tiene columnas configuradas."
            )

            return

        self.set_status(
            "TRIANGULANDO DOCUMENTOS..."
        )

        self.results_text.delete(
            "1.0",
            tk.END
        )

        self.update_idletasks()

        results = []
        failures = []

        for path in self.current_pdf_paths:

            try:

                doc = self.pdf_engine.read(path)

                record = self._triangulate_document(doc)

                results.append(record)

                self.repository.save_validation(
                    self.current_profile_id,
                    path.name,
                    record
                )

            except Exception as exc:

                failures.append(
                    f"{path.name}: {exc}"
                )

        self.last_results = results

        self.results_text.insert(
            "1.0",
            self.format_table(results)
        )

        if failures:

            self.results_text.insert(
                "end",
                "\n\nERRORES\n"
                + "\n".join(failures)
            )

        self.set_status(
            f"TRIANGULACIÓN COMPLETADA | "
            f"{len(results)} DOCUMENTOS | "
            f"{len(failures)} ERRORES"
        )

    @staticmethod
    def format_table(rows):

        if not rows:
            return "SIN RESULTADOS"

        headers = list(rows[0].keys())

        widths = {
            h: min(
                32,
                max(
                    len(h),
                    *(
                        len(str(r.get(h, "")))
                        for r in rows
                    )
                )
            )
            for h in headers
        }

        line = " | ".join(
            h.ljust(widths[h])
            for h in headers
        )

        sep = "-+-".join(
            "-" * widths[h]
            for h in headers
        )

        body = [
            " | ".join(
                str(r.get(h, ""))[:widths[h]].ljust(widths[h])
                for h in headers
            )
            for r in rows
        ]

        return "\n".join([
            line,
            sep,
            *body
        ])

    def export_csv(self):

        if not self.last_results:

            messagebox.showinfo(
                "CSV",
                "Ejecuta la triangulación primero."
            )

            return

        import csv

        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")]
        )

        if filename:

            with open(
                filename,
                "w",
                newline="",
                encoding="utf-8-sig"
            ) as handle:

                writer = csv.DictWriter(
                    handle,
                    fieldnames=list(
                        self.last_results[0].keys()
                    )
                )

                writer.writeheader()
                writer.writerows(self.last_results)

            self.set_status("CSV EXPORTADO")

    def export_excel(self):

        if not EXCEL_AVAILABLE:

            messagebox.showerror(
                "Excel",
                "Falta openpyxl. Instala con: "
                "py -3.13 -m pip install openpyxl"
            )

            return

        if not self.last_results:

            messagebox.showinfo(
                "Excel",
                "Ejecuta la triangulación primero."
            )

            return

        filename = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")]
        )

        if not filename:
            return

        workbook = Workbook()

        sheet = workbook.active
        sheet.title = "RESULTADOS"

        headers = list(
            self.last_results[0].keys()
        )

        from excel_cells import sanitize_excel_cell, write_diagnostics
        truncations = []
        sheet.append([sanitize_excel_cell(h,truncations,worksheet=sheet.title,field=h) for h in headers])

        for row in self.last_results:

            sheet.append([
                sanitize_excel_cell(row.get(header, ""),truncations,document=row.get("Filename"),worksheet=sheet.title,field=header)
                for header in headers
            ])

        for cell in sheet[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF"
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="245A81"
            )

            cell.alignment = Alignment(
                horizontal="center"
            )

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        for column in sheet.columns:

            letter = column[0].column_letter

            sheet.column_dimensions[letter].width = min(
                45,
                max(
                    14,
                    max(
                        len(str(c.value or ""))
                        for c in column
                    ) + 2
                )
            )

        workbook.save(filename)
        write_diagnostics(filename,truncations)

        self.set_status("EXCEL EXPORTADO")

    def on_close(self):

        if self.batch_thread and self.batch_thread.is_alive():
            self.cancel_batch()
            self.set_status("CANCELANDO PROCESAMIENTO…")
            self.after(250, self.on_close)
            return

        try:

            self.repository.close()

        finally:

            self.destroy()


def main():

    try:

        from app12 import App12
        app = App12()
        app.mainloop()

    except Exception:

        messagebox.showerror(
            APP_NAME,
            traceback.format_exc()
        )

        raise


if __name__ == "__main__":
    main()
