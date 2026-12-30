
"""
=== GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN ===
PROGRAM: GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN
FILE: generador_notas_investigacion.py
VERSION: 1.1.0
STAGE: Experimental
AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
DESCRIPTION: Generador de notas desde un Excel único, con hasta cinco
             plantillas simultáneas, memoria SQLite e historial.
DATE: 2026-12-22

CHANGELOG:
- 1.1.0: Memoria SQLite, administración de cinco plantillas,
         activación simultánea y registro de ejecuciones.
- 1.0.3: Tipo configurable independientemente por plantilla.
- 1.0.2: Un Excel de entrada y dos notas por registro.

DEPENDENCIES:
    py -3.13 -m pip install pandas openpyxl

=== IMPORTS ===
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import sys
import tempfile
import tkinter as tk

from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill


# ============================================================
# CONFIGURATION
# ============================================================

PROGRAM_NAME = "GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN"
VERSION = "1.1.0"
MAX_TEMPLATES = 5

OUTPUT_COLUMNS = [
    "Caso ID",
    "Tipo",
    "Asunto",
    "Fecha",
    "Comentarios",
]

TOKEN_PATTERN = re.compile(r"\{([^{}]+)\}")

BASE_DIR = Path(__file__).resolve().parent

CACHE_DIR = (
    BASE_DIR
    / "cache"
    / "GASPAR OS - GENERADOR DE NOTAS DE INVESTIGACION"
)

FILES_DIR = CACHE_DIR / "files"
LOG_DIR = CACHE_DIR / "logs"
DB_PATH = CACHE_DIR / "memory.sqlite3"

DEFAULT_CASE_TEMPLATE = "{CASO ID}"

DEFAULT_TEMPLATES = [
    {
        "name": "INVESTIGACION DE COOPERATIVA",
        "note_type": "INVESTIGACION DE COOPERATIVA",
        "comments": (
            '{FECHA}: -SE ENVIA A INVESTIGAR A COOPERATIVA '
            '"{COOPERATIVA}". RECIBIDO POR {RECIPIENTE} '
            '- HAMILTON - {CONTROL}'
        ),
        "active": 1,
    },
    {
        "name": "SEGUIMIENTO DE COOPERATIVA",
        "note_type": "SEGUIMIENTO DE COOPERATIVA",
        "comments": (
            '{FECHA}: -SE REALIZA SEGUIMIENTO A COOPERATIVA '
            '"{COOPERATIVA}". RECIBIDO POR {RECIPIENTE} '
            '- HAMILTON - {CONTROL}'
        ),
        "active": 1,
    },
]


# ============================================================
# LOGGING
# ============================================================

def configure_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(PROGRAM_NAME)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        handler = logging.FileHandler(
            LOG_DIR / f"generator_{date.today():%Y%m%d}.log",
            encoding="utf-8",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


LOGGER = configure_logging()


# ============================================================
# DATABASE
# ============================================================

class MemoryDatabase:
    """Persistencia de configuración, plantillas e historial."""

    def __init__(self, database_path: Path):
        database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.database_path = database_path
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")

            connection.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    note_type TEXT NOT NULL,
                    comments TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 0,
                    position INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS execution_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    executed_at TEXT NOT NULL,
                    input_file TEXT NOT NULL,
                    output_file TEXT NOT NULL,
                    input_rows INTEGER NOT NULL,
                    generated_notes INTEGER NOT NULL,
                    active_templates TEXT NOT NULL,
                    status TEXT NOT NULL
                )
            """)

            count = connection.execute(
                "SELECT COUNT(*) FROM templates"
            ).fetchone()[0]

            if count == 0:
                now = datetime.now().isoformat(timespec="seconds")

                for position, template in enumerate(
                    DEFAULT_TEMPLATES,
                    start=1,
                ):
                    connection.execute(
                        """
                        INSERT INTO templates (
                            name,
                            note_type,
                            comments,
                            active,
                            position,
                            created_at,
                            updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            template["name"],
                            template["note_type"],
                            template["comments"],
                            template["active"],
                            position,
                            now,
                            now,
                        ),
                    )

    def get_setting(
        self,
        key: str,
        default: str = "",
    ) -> str:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT value FROM settings WHERE key=?",
                (key,),
            ).fetchone()

        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key)
                DO UPDATE SET value=excluded.value
                """,
                (key, str(value)),
            )

    def get_templates(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM templates
                ORDER BY position, id
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def save_template(
        self,
        template_id: int | None,
        name: str,
        note_type: str,
        comments: str,
        active: bool,
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")

        with self.connect() as connection:
            if template_id is None:
                count = connection.execute(
                    "SELECT COUNT(*) FROM templates"
                ).fetchone()[0]

                if count >= MAX_TEMPLATES:
                    raise ValueError(
                        "Ya existen cinco plantillas. "
                        "Elimina una antes de crear otra."
                    )

                position = connection.execute(
                    "SELECT COALESCE(MAX(position), 0) + 1 "
                    "FROM templates"
                ).fetchone()[0]

                cursor = connection.execute(
                    """
                    INSERT INTO templates (
                        name, note_type, comments,
                        active, position, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        note_type,
                        comments,
                        int(active),
                        position,
                        now,
                        now,
                    ),
                )

                return int(cursor.lastrowid)

            connection.execute(
                """
                UPDATE templates
                SET name=?,
                    note_type=?,
                    comments=?,
                    active=?,
                    updated_at=?
                WHERE id=?
                """,
                (
                    name,
                    note_type,
                    comments,
                    int(active),
                    now,
                    template_id,
                ),
            )

        return template_id

    def delete_template(self, template_id: int) -> None:
        with self.connect() as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM templates"
            ).fetchone()[0]

            if count <= 1:
                raise ValueError(
                    "Debe conservarse al menos una plantilla."
                )

            connection.execute(
                "DELETE FROM templates WHERE id=?",
                (template_id,),
            )

    def save_history(
        self,
        input_file: Path,
        output_file: Path,
        input_rows: int,
        generated_notes: int,
        active_templates: list[str],
        status: str = "SUCCESS",
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO execution_history (
                    executed_at,
                    input_file,
                    output_file,
                    input_rows,
                    generated_notes,
                    active_templates,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(timespec="seconds"),
                    str(input_file),
                    str(output_file),
                    input_rows,
                    generated_notes,
                    json.dumps(active_templates, ensure_ascii=False),
                    status,
                ),
            )

    def get_history(self, limit: int = 100) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM execution_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [dict(row) for row in rows]


# ============================================================
# EXCEL AND TEMPLATE PROCESSING
# ============================================================

def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()

    result.columns = [
        str(column).strip().upper()
        for column in result.columns
    ]

    duplicates = result.columns[
        result.columns.duplicated()
    ].tolist()

    if duplicates:
        raise ValueError(
            "Encabezados duplicados: "
            + ", ".join(duplicates)
        )

    return result


def normalize_value(value: object) -> str:
    if pd.isna(value):
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def format_placeholder(token: str, value: object) -> str:
    if pd.isna(value):
        return ""

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%m/%d/%Y")

    if isinstance(value, date):
        return value.strftime("%m/%d/%Y")

    text = normalize_value(value)

    if token.upper() == "FECHA":
        parsed = pd.to_datetime(value, errors="raise")
        return parsed.strftime("%m/%d/%Y")

    if token.upper() in {
        "COOPERATIVA",
        "RECIPIENTE",
        "CONTROL",
    }:
        return text.upper()

    return text


def find_tokens(*templates: str) -> list[str]:
    tokens = []

    for template in templates:
        for raw in TOKEN_PATTERN.findall(template or ""):
            token = raw.strip().upper()

            if token and token not in tokens:
                tokens.append(token)

    return tokens


def render_template(
    template: str,
    row: pd.Series,
) -> object:
    raw_tokens = TOKEN_PATTERN.findall(template)

    if (
        len(raw_tokens) == 1
        and template.strip() == "{" + raw_tokens[0] + "}"
    ):
        return row[raw_tokens[0].strip().upper()]

    def replace(match: re.Match) -> str:
        token = match.group(1).strip().upper()
        return format_placeholder(token, row[token])

    return TOKEN_PATTERN.sub(replace, template)


def validate_configuration(
    frame: pd.DataFrame,
    case_template: str,
    templates: list[dict],
) -> None:
    if not case_template.strip():
        raise ValueError("La plantilla Caso ID está vacía.")

    if not templates:
        raise ValueError("No hay plantillas seleccionadas.")

    all_templates = [case_template]

    for template in templates:
        if not template["name"].strip():
            raise ValueError("Una plantilla no tiene nombre.")

        if not template["note_type"].strip():
            raise ValueError(
                f"El Tipo está vacío: {template['name']}"
            )

        if not template["comments"].strip():
            raise ValueError(
                f"Los comentarios están vacíos: {template['name']}"
            )

        all_templates.extend([
            template["note_type"],
            template["comments"],
        ])

    for template in all_templates:
        residue = TOKEN_PATTERN.sub("", template)

        if "{" in residue or "}" in residue:
            raise ValueError(
                f"Mergefield mal formado: {template}"
            )

    tokens = find_tokens(*all_templates)

    missing = [
        token
        for token in tokens
        if token not in frame.columns
    ]

    if missing:
        raise ValueError(
            "No existen estos encabezados en el Excel:\n\n"
            + "\n".join("{" + token + "}" for token in missing)
        )


def build_notes(
    source_frame: pd.DataFrame,
    case_template: str,
    templates: list[dict],
) -> pd.DataFrame:
    source_frame = normalize_columns(source_frame)

    if source_frame.empty:
        raise ValueError("El Excel no contiene registros.")

    validate_configuration(
        source_frame,
        case_template,
        templates,
    )

    output_rows = []
    execution_date = date.today()

    total_rows = len(source_frame)

    for row_number, (_, row) in enumerate(
        source_frame.iterrows(),
        start=1,
    ):
        case_id = render_template(case_template, row)

        for template in templates:
            note_type = render_template(
                template["note_type"],
                row,
            )

            comments = render_template(
                template["comments"],
                row,
            )

            output_rows.append({
                "Caso ID": case_id,
                "Tipo": note_type,
                "Asunto": "",
                "Fecha": execution_date,
                "Comentarios": comments,
            })

        LOGGER.info(
            "ROW %s/%s | %s NOTAS",
            row_number,
            total_rows,
            len(templates),
        )

    return pd.DataFrame(
        output_rows,
        columns=OUTPUT_COLUMNS,
    )


# ============================================================
# OUTPUT FILENAME
# ============================================================

def filename_component(value: object) -> str:
    if pd.isna(value):
        return ""

    if isinstance(value, (pd.Timestamp, datetime, date)):
        text = value.strftime("%Y%m%d")
    else:
        text = normalize_value(value)

    text = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        text,
    )

    text = re.sub(r"\s+", "_", text)
    text = re.sub(r"_+", "_", text)

    return text.strip(" ._")


def build_output_filename(
    folder: Path,
    field: str,
    values: list[object] | None,
) -> Path:
    base = f"notas_investigacion_{date.today():%Y%m%d}"

    if field != "Ninguno" and values is not None:
        unique = []
        seen = set()

        for value in values:
            item = filename_component(value)

            if item and item.casefold() not in seen:
                seen.add(item.casefold())
                unique.append(item)

        if unique:
            suffix = "_".join(unique)
            base += "_" + suffix[:180].rstrip(" ._")

    candidate = folder / f"{base}.xlsx"
    counter = 2

    while candidate.exists():
        candidate = folder / f"{base}_{counter}.xlsx"
        counter += 1

    return candidate


def write_xlsx(
    frame: pd.DataFrame,
    output_path: Path,
) -> None:
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".xlsx",
            prefix="gaspar_",
            dir=output_path.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)

        with pd.ExcelWriter(
            temporary_path,
            engine="openpyxl",
            date_format="mm/dd/yyyy",
        ) as writer:
            frame.to_excel(
                writer,
                index=False,
                sheet_name="Notas",
            )

            sheet = writer.sheets["Notas"]
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions

            widths = {
                "A": 18,
                "B": 45,
                "C": 20,
                "D": 14,
                "E": 105,
            }

            for column, width in widths.items():
                sheet.column_dimensions[column].width = width

            for cell in sheet[1]:
                cell.fill = PatternFill(
                    "solid",
                    fgColor="17365D",
                )
                cell.font = Font(
                    color="FFFFFF",
                    bold=True,
                )

            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(
                        vertical="top",
                        wrap_text=cell.column in (2, 5),
                    )

            for cell in sheet["D"][1:]:
                cell.number_format = "mm/dd/yyyy"

        os.replace(temporary_path, output_path)
        temporary_path = None

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink(missing_ok=True)


# ============================================================
# GUI
# ============================================================

class NotesGeneratorApp:

    def __init__(self, root: tk.Tk):
        self.root = root
        self.database = MemoryDatabase(DB_PATH)

        self.root.title(
            "GASPAR | Generador de notas de investigación 1.1.0"
        )
        self.root.geometry("1050x800")
        self.root.minsize(900, 680)

        self.input_path = tk.StringVar(
            value=self.database.get_setting("input_path")
        )

        self.output_folder = tk.StringVar(
            value=self.database.get_setting("output_folder")
        )

        self.case_template = tk.StringVar(
            value=self.database.get_setting(
                "case_template",
                DEFAULT_CASE_TEMPLATE,
            )
        )

        self.output_field = tk.StringVar(
            value=self.database.get_setting(
                "output_field",
                "Ninguno",
            )
        )

        self.status = tk.StringVar(
            value="Configuración recuperada de memoria."
        )

        self.templates = self.database.get_templates()
        self.selected_template_id: int | None = None

        self.available_headers: list[str] = []

        self._build_ui()
        self._refresh_template_list()
        self._load_last_input_headers()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._on_close,
        )

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def _build_ui(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12,
        )

        self.generate_tab = ttk.Frame(
            notebook,
            padding=14,
        )

        self.templates_tab = ttk.Frame(
            notebook,
            padding=14,
        )

        self.history_tab = ttk.Frame(
            notebook,
            padding=14,
        )

        notebook.add(
            self.generate_tab,
            text="ARCHIVO Y GENERACIÓN",
        )

        notebook.add(
            self.templates_tab,
            text="ADMINISTRAR PLANTILLAS",
        )

        notebook.add(
            self.history_tab,
            text="HISTORIAL",
        )

        self._build_generate_tab()
        self._build_templates_tab()
        self._build_history_tab()

    def _build_generate_tab(self):
        tab = self.generate_tab
        tab.columnconfigure(1, weight=1)

        ttk.Label(
            tab,
            text="ARCHIVO DE ENTRADA",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=8)

        ttk.Entry(
            tab,
            textvariable=self.input_path,
        ).grid(
            row=0,
            column=1,
            sticky="ew",
            padx=8,
        )

        ttk.Button(
            tab,
            text="SELECCIONAR",
            command=self._select_input,
        ).grid(row=0, column=2)

        ttk.Label(
            tab,
            text="CARPETA DE SALIDA",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=1, column=0, sticky="w", pady=8)

        ttk.Entry(
            tab,
            textvariable=self.output_folder,
        ).grid(
            row=1,
            column=1,
            sticky="ew",
            padx=8,
        )

        ttk.Button(
            tab,
            text="SELECCIONAR",
            command=self._select_output,
        ).grid(row=1, column=2)

        ttk.Label(
            tab,
            text="PLANTILLA CASO ID",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=2, column=0, sticky="w", pady=8)

        ttk.Entry(
            tab,
            textvariable=self.case_template,
        ).grid(
            row=2,
            column=1,
            columnspan=2,
            sticky="ew",
            padx=8,
        )

        filename_frame = ttk.LabelFrame(
            tab,
            text="OUTPUT FILENAME",
            padding=10,
        )
        filename_frame.grid(
            row=3,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=12,
        )

        filename_frame.columnconfigure(1, weight=1)

        ttk.Label(
            filename_frame,
            text="Campo:",
        ).grid(row=0, column=0, sticky="w")

        self.output_combo = ttk.Combobox(
            filename_frame,
            textvariable=self.output_field,
            values=["Ninguno"],
            state="readonly",
        )

        self.output_combo.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=8,
        )

        active_frame = ttk.LabelFrame(
            tab,
            text="PLANTILLAS ACTIVAS PARA ESTA EJECUCIÓN",
            padding=10,
        )
        active_frame.grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=10,
        )

        self.active_frame = active_frame

        self.active_vars: dict[int, tk.BooleanVar] = {}

        ttk.Label(
            tab,
            text=(
                "Cada plantilla activa genera una nota por cada fila "
                "del Excel. Puedes utilizar hasta cinco simultáneamente."
            ),
            wraplength=850,
        ).grid(
            row=5,
            column=0,
            columnspan=3,
            sticky="w",
            pady=8,
        )

        self.generate_button = ttk.Button(
            tab,
            text="GENERAR EXCEL",
            command=self._generate,
        )

        self.generate_button.grid(
            row=6,
            column=2,
            sticky="e",
            pady=14,
        )

        ttk.Separator(
            tab,
            orient="horizontal",
        ).grid(
            row=7,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=10,
        )

        ttk.Label(
            tab,
            textvariable=self.status,
            wraplength=850,
        ).grid(
            row=8,
            column=0,
            columnspan=3,
            sticky="w",
        )

        self._refresh_active_checkboxes()

    def _build_templates_tab(self):
        tab = self.templates_tab
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(1, weight=1)

        ttk.Label(
            tab,
            text="PLANTILLAS GUARDADAS",
            font=("Segoe UI", 10, "bold"),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            pady=(0, 8),
        )

        self.template_list = tk.Listbox(
            tab,
            width=32,
            exportselection=False,
            height=18,
        )

        self.template_list.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=(0, 14),
        )

        self.template_list.bind(
            "<<ListboxSelect>>",
            self._on_template_select,
        )

        editor = ttk.Frame(tab)
        editor.grid(
            row=1,
            column=1,
            sticky="nsew",
        )

        editor.columnconfigure(0, weight=1)
        editor.rowconfigure(5, weight=1)

        ttk.Label(
            editor,
            text="NOMBRE DE PLANTILLA",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="w")

        self.template_name = tk.StringVar()

        ttk.Entry(
            editor,
            textvariable=self.template_name,
        ).grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(4, 10),
        )

        ttk.Label(
            editor,
            text="VALOR DE LA COLUMNA TIPO",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=2, column=0, sticky="w")

        self.template_type = tk.StringVar()

        ttk.Entry(
            editor,
            textvariable=self.template_type,
        ).grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(4, 10),
        )

        ttk.Label(
            editor,
            text="PLANTILLA DE COMENTARIOS",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=4, column=0, sticky="w")

        self.template_comments = tk.Text(
            editor,
            height=12,
            wrap="word",
            undo=True,
        )

        self.template_comments.grid(
            row=5,
            column=0,
            sticky="nsew",
            pady=(4, 10),
        )

        ttk.Label(
            editor,
            text=(
                "Los campos entre llaves se sustituyen por los "
                "valores de los encabezados del Excel."
            ),
            wraplength=650,
        ).grid(row=6, column=0, sticky="w", pady=5)

        buttons = ttk.Frame(editor)
        buttons.grid(
            row=7,
            column=0,
            sticky="ew",
            pady=12,
        )

        ttk.Button(
            buttons,
            text="NUEVA",
            command=self._new_template,
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            buttons,
            text="GUARDAR",
            command=self._save_template,
        ).pack(side="left", padx=6)

        ttk.Button(
            buttons,
            text="ELIMINAR",
            command=self._delete_template,
        ).pack(side="left", padx=6)

    def _build_history_tab(self):
        tab = self.history_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        columns = (
            "executed_at",
            "input_rows",
            "generated_notes",
            "status",
            "output_file",
        )

        self.history_tree = ttk.Treeview(
            tab,
            columns=columns,
            show="headings",
        )

        headings = {
            "executed_at": "FECHA",
            "input_rows": "FILAS",
            "generated_notes": "NOTAS",
            "status": "ESTADO",
            "output_file": "ARCHIVO GENERADO",
        }

        widths = {
            "executed_at": 150,
            "input_rows": 65,
            "generated_notes": 70,
            "status": 90,
            "output_file": 480,
        }

        for column in columns:
            self.history_tree.heading(
                column,
                text=headings[column],
            )
            self.history_tree.column(
                column,
                width=widths[column],
                anchor="w",
            )

        self.history_tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar = ttk.Scrollbar(
            tab,
            orient="vertical",
            command=self.history_tree.yview,
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        self.history_tree.configure(
            yscrollcommand=scrollbar.set,
        )

        ttk.Button(
            tab,
            text="ACTUALIZAR HISTORIAL",
            command=self._refresh_history,
        ).grid(
            row=1,
            column=0,
            sticky="e",
            pady=10,
        )

        self._refresh_history()

    # --------------------------------------------------------
    # TEMPLATE MANAGEMENT
    # --------------------------------------------------------

    def _refresh_template_list(self):
        self.templates = self.database.get_templates()

        self.template_list.delete(0, tk.END)

        for template in self.templates:
            marker = "[ACTIVA]" if template["active"] else "[INACTIVA]"

            self.template_list.insert(
                tk.END,
                f'{marker} {template["name"]}',
            )

        self._refresh_active_checkboxes()

    def _refresh_active_checkboxes(self):
        for widget in self.active_frame.winfo_children():
            widget.destroy()

        self.active_vars.clear()

        for template in self.templates:
            variable = tk.BooleanVar(
                value=bool(template["active"])
            )

            self.active_vars[template["id"]] = variable

            checkbox = ttk.Checkbutton(
                self.active_frame,
                text=template["name"],
                variable=variable,
                command=lambda item=template: self._toggle_active(item),
            )

            checkbox.pack(
                anchor="w",
                pady=3,
            )

    def _on_template_select(self, _event=None):
        selection = self.template_list.curselection()

        if not selection:
            return

        index = selection[0]

        if index >= len(self.templates):
            return

        template = self.templates[index]
        self.selected_template_id = template["id"]

        self.template_name.set(template["name"])
        self.template_type.set(template["note_type"])

        self.template_comments.delete("1.0", tk.END)
        self.template_comments.insert(
            "1.0",
            template["comments"],
        )

    def _new_template(self):
        if len(self.templates) >= MAX_TEMPLATES:
            messagebox.showwarning(
                "Límite de plantillas",
                "El máximo permitido es cinco plantillas.",
            )
            return

        self.template_list.selection_clear(0, tk.END)
        self.selected_template_id = None

        self.template_name.set("NUEVA PLANTILLA")
        self.template_type.set("NUEVO TIPO")

        self.template_comments.delete("1.0", tk.END)

        self.status.set(
            "Nueva plantilla. Completa los campos y pulsa GUARDAR."
        )

    def _save_template(self):
        name = self.template_name.get().strip()
        note_type = self.template_type.get().strip()
        comments = self.template_comments.get(
            "1.0",
            "end-1c",
        ).strip()

        if not name or not note_type or not comments:
            messagebox.showerror(
                "Datos incompletos",
                "Nombre, Tipo y Comentarios son obligatorios.",
            )
            return

        try:
            template_id = self.database.save_template(
                template_id=self.selected_template_id,
                name=name,
                note_type=note_type,
                comments=comments,
                active=(
                    bool(self.active_vars[self.selected_template_id].get())
                    if self.selected_template_id in self.active_vars
                    else False
                ),
            )

            self.selected_template_id = template_id
            self._refresh_template_list()

            for index, template in enumerate(self.templates):
                if template["id"] == template_id:
                    self.template_list.selection_set(index)
                    self.template_list.activate(index)
                    break

            self.status.set(
                f"Plantilla guardada: {name}"
            )

        except Exception as error:
            LOGGER.exception("ERROR GUARDANDO PLANTILLA")
            messagebox.showerror(
                "Error",
                str(error),
            )

    def _delete_template(self):
        if self.selected_template_id is None:
            messagebox.showwarning(
                "Selecciona una plantilla",
                "Selecciona una plantilla para eliminar.",
            )
            return

        if not messagebox.askyesno(
            "Confirmar eliminación",
            "¿Eliminar esta plantilla de la memoria?",
        ):
            return

        try:
            self.database.delete_template(
                self.selected_template_id
            )

            self.selected_template_id = None
            self.template_name.set("")
            self.template_type.set("")
            self.template_comments.delete("1.0", tk.END)

            self._refresh_template_list()

            self.status.set("Plantilla eliminada.")

        except Exception as error:
            messagebox.showerror(
                "Error",
                str(error),
            )

    def _toggle_active(self, template: dict):
        variable = self.active_vars[template["id"]]

        self.database.save_template(
            template_id=template["id"],
            name=template["name"],
            note_type=template["note_type"],
            comments=template["comments"],
            active=variable.get(),
        )

        self._refresh_template_list()

    # --------------------------------------------------------
    # FILE SELECTION AND MEMORY
    # --------------------------------------------------------

    def _select_input(self):
        initial = self.input_path.get() or str(BASE_DIR)

        path = filedialog.askopenfilename(
            title="Seleccionar Excel de entrada",
            initialdir=Path(initial).parent,
            filetypes=[
                ("Excel", "*.xlsx *.xlsm"),
                ("Todos", "*.*"),
            ],
        )

        if not path:
            return

        self.input_path.set(path)
        self.database.set_setting("input_path", path)

        self._load_last_input_headers()

    def _select_output(self):
        initial = self.output_folder.get() or str(FILES_DIR)

        path = filedialog.askdirectory(
            title="Seleccionar carpeta de salida",
            initialdir=initial,
        )

        if path:
            self.output_folder.set(path)
            self.database.set_setting("output_folder", path)

    def _load_last_input_headers(self):
        path = Path(self.input_path.get())

        if not path.is_file():
            return

        try:
            frame = pd.read_excel(
                path,
                nrows=0,
            )

            self.available_headers = sorted(
                str(column).strip().upper()
                for column in frame.columns
            )

            values = [
                "Ninguno",
                *self.available_headers,
            ]

            self.output_combo.configure(values=values)

            if self.output_field.get() not in values:
                self.output_field.set("Ninguno")

        except Exception as error:
            LOGGER.exception("ERROR LEYENDO ENCABEZADOS")
            self.status.set(
                f"No se pudieron leer los encabezados: {error}"
            )

    def _save_settings(self):
        self.database.set_setting(
            "input_path",
            self.input_path.get(),
        )

        self.database.set_setting(
            "output_folder",
            self.output_folder.get(),
        )

        self.database.set_setting(
            "case_template",
            self.case_template.get(),
        )

        self.database.set_setting(
            "output_field",
            self.output_field.get(),
        )

    # --------------------------------------------------------
    # GENERATION
    # --------------------------------------------------------

    def _get_active_templates(self) -> list[dict]:
        current = self.database.get_templates()

        active = [
            template
            for template in current
            if bool(
                self.active_vars.get(
                    template["id"],
                    tk.BooleanVar(value=False),
                ).get()
            )
        ]

        if len(active) > MAX_TEMPLATES:
            raise ValueError(
                "No se pueden activar más de cinco plantillas."
            )

        if not active:
            raise ValueError(
                "Activa al menos una plantilla."
            )

        return active

    def _generate(self):
        input_path = Path(self.input_path.get())
        output_folder = Path(self.output_folder.get())

        if not input_path.is_file():
            messagebox.showerror(
                "Excel de entrada",
                "Selecciona un Excel válido.",
            )
            return

        if input_path.suffix.lower() not in {".xlsx", ".xlsm"}:
            messagebox.showerror(
                "Formato",
                "El archivo debe ser .xlsx o .xlsm.",
            )
            return

        if not output_folder.is_dir():
            messagebox.showerror(
                "Carpeta de salida",
                "Selecciona una carpeta de salida válida.",
            )
            return

        try:
            active_templates = self._get_active_templates()

            self._save_settings()

            self.generate_button.state(["disabled"])
            self.status.set("Procesando...")
            self.root.update_idletasks()

            LOGGER.info("INICIO VERSION %s", VERSION)
            LOGGER.info("INPUT: %s", input_path)

            source_frame = pd.read_excel(
                input_path,
                dtype=object,
            )

            notes = build_notes(
                source_frame=source_frame,
                case_template=self.case_template.get(),
                templates=active_templates,
            )

            field = self.output_field.get()
            values = None

            if field != "Ninguno":
                normalized = normalize_columns(source_frame)
                normalized_field = field.upper()

                if normalized_field not in normalized.columns:
                    raise ValueError(
                        f"No existe el campo {field}."
                    )

                values = normalized[normalized_field].tolist()

            output_path = build_output_filename(
                output_folder,
                field,
                values,
            )

            write_xlsx(
                notes,
                output_path,
            )

            names = [
                template["name"]
                for template in active_templates
            ]

            self.database.save_history(
                input_file=input_path,
                output_file=output_path,
                input_rows=len(source_frame),
                generated_notes=len(notes),
                active_templates=names,
            )

            self._refresh_history()

            self.status.set(
                f"Completado: {len(notes)} notas generadas."
            )

            LOGGER.info(
                "COMPLETADO | ENTRADA=%s | NOTAS=%s",
                len(source_frame),
                len(notes),
            )

            messagebox.showinfo(
                "Generación terminada",
                (
                    f"Filas de entrada: {len(source_frame)}\n"
                    f"Plantillas activas: {len(active_templates)}\n"
                    f"Notas generadas: {len(notes)}\n\n"
                    f"Archivo:\n{output_path}"
                ),
            )

        except Exception as error:
            LOGGER.exception("ERROR DE GENERACIÓN")

            self.status.set(
                "Error durante la generación."
            )

            messagebox.showerror(
                "Error",
                str(error),
            )

        finally:
            self.generate_button.state(["!disabled"])

    # --------------------------------------------------------
    # HISTORY
    # --------------------------------------------------------

    def _refresh_history(self):
        if not hasattr(self, "history_tree"):
            return

        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        for record in self.database.get_history():
            self.history_tree.insert(
                "",
                tk.END,
                values=(
                    record["executed_at"],
                    record["input_rows"],
                    record["generated_notes"],
                    record["status"],
                    record["output_file"],
                ),
            )

    # --------------------------------------------------------
    # CLOSE
    # --------------------------------------------------------

    def _on_close(self):
        try:
            self._save_settings()
        except Exception:
            LOGGER.exception("ERROR GUARDANDO CONFIGURACIÓN")

        self.root.destroy()


# ============================================================
# ENTRY POINT
# ============================================================

def main() -> int:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        FILES_DIR.mkdir(parents=True, exist_ok=True)

        root = tk.Tk()
        NotesGeneratorApp(root)
        root.mainloop()

        return 0

    except Exception:
        LOGGER.exception("ERROR FATAL")
        return 1


if __name__ == "__main__":
    sys.exit(main())
