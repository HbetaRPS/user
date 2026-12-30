
"""
=== GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN ===
PROGRAM: GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN
FILE: generador_notas_investigacion.py
VERSION: 1.2.2
STAGE: Experimental
AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
DESCRIPTION:
    Generador de notas de investigación desde un único Excel.
    Admite cinco plantillas simultáneas y dos modos de generación:
    1. Una nota por cada fila.
    2. Una nota cuando su columna condicionante contiene un valor.
    Incluye memoria SQLite, configuración JSON, GUI y CLI.
DATE: 2026-12-22

DEPENDENCIES:
    py -3.13 -m pip install customtkinter pandas openpyxl

CHANGELOG:
    1.3.0:
        - Selectores de plantillas y grupos en la pantalla principal.
        - Presets persistentes de varias plantillas en SQLite.
        - Guardar, aplicar y eliminar grupos de plantillas.
    1.2.2:
        - Etiquetas y ayudas descriptivas para cada campo del editor de plantillas.
        - Reorganizada la disposición del editor para evitar campos superpuestos.
    1.2.1:
        - Corregida la duplicación de argumentos en el constructor CTkButton.
    1.2.0:
        - Dos modos de generación simultáneos.
        - Hasta cinco plantillas.
        - Hasta cinco columnas condicionantes.
        - Configuración individual de modo y columna.
        - GUI CustomTkinter.
        - Terminal integrada.
        - Destinos de salida configurables.
        - Nombres de archivos personalizables.
        - Logs TXT y JSON de errores.
        - CLI compatible.
    1.1.0:
        - Memoria SQLite e historial.
        - Administración de cinco plantillas.
    1.0.2:
        - Excel único y dos notas por registro.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import re
import sqlite3
import sys
import tempfile
import threading
import traceback

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import customtkinter as ctk

from tkinter import filedialog, messagebox
from openpyxl.styles import Alignment, Font, PatternFill


# ============================================================
# -- PROGRAM CONFIGURATION
# ============================================================

PROGRAM_NAME = "GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN"
VERSION = "1.3.0"

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

MAX_TEMPLATES = 15

BASE_DIR = Path(__file__).resolve().parent

CACHE_DIR = (
    BASE_DIR
    / "cache"
    / "GASPAR OS - GENERADOR DE NOTAS DE INVESTIGACION"
)

FILES_DIR = CACHE_DIR / "files"
LOG_DIR = CACHE_DIR / "logs"

DB_PATH = CACHE_DIR / "memory.sqlite3"
CONFIG_PATH = CACHE_DIR / "config.json"

OUTPUT_COLUMNS = [
    "Caso ID",
    "Tipo",
    "Asunto",
    "Fecha",
    "Comentarios",
]

TOKEN_PATTERN = re.compile(r"\{([^{}]+)\}")

FONT_FAMILY = "Segoe UI"

COLORS = {
    "primary": "#245A81",
    "hover": "#193F5C",
    "success": "#269B68",
    "danger": "#C44949",
    "muted": "#718292",
    "dark": "#202B38",
    "light": "#F3F6FA",
}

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
        "mode": "ALL",
        "condition_column": "",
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
        "mode": "ALL",
        "condition_column": "",
        "active": 1,
    },
]


# ============================================================
# -- DIRECTORIES
# ============================================================

def initialize_directories() -> None:

    for folder in (
        CACHE_DIR,
        FILES_DIR,
        LOG_DIR,
    ):
        folder.mkdir(
            parents=True,
            exist_ok=True,
        )


initialize_directories()


# ============================================================
# -- LOGGING
# ============================================================

class QueueLogHandler(logging.Handler):

    def __init__(self, output_queue: queue.Queue):
        super().__init__()
        self.output_queue = output_queue

    def emit(self, record):

        try:
            message = self.format(record)
            self.output_queue.put(message)

        except Exception:
            self.handleError(record)


LOG_QUEUE = queue.Queue()

LOGGER = logging.getLogger("GASPAR_NOTES")
LOGGER.setLevel(logging.INFO)
LOGGER.propagate = False

if not LOGGER.handlers:

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(
        LOG_DIR / "generator.log",
        encoding="utf-8",
    )

    file_handler.setFormatter(formatter)

    queue_handler = QueueLogHandler(LOG_QUEUE)
    queue_handler.setFormatter(formatter)

    LOGGER.addHandler(file_handler)
    LOGGER.addHandler(queue_handler)


def save_error_logs(error: Exception) -> None:

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    text_path = (
        FILES_DIR
        / f"Error_log_{timestamp}.txt"
    )

    json_path = (
        FILES_DIR
        / f"Error_log_{timestamp}.json"
    )

    details = {
        "program": PROGRAM_NAME,
        "version": VERSION,
        "timestamp": datetime.now().isoformat(),
        "error_type": type(error).__name__,
        "error": str(error),
        "traceback": traceback.format_exc(),
    }

    text_path.write_text(
        details["traceback"],
        encoding="utf-8",
    )

    json_path.write_text(
        json.dumps(
            details,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )


# ============================================================
# -- CONFIGURATION MANAGER
# ============================================================

class ConfigManager:

    DEFAULTS = {
        "input_path": "",
        "output_destination": "CACHE",
        "output_folder": "",
        "output_prefix": "notas_investigacion",
        "case_template": DEFAULT_CASE_TEMPLATE,
        "output_field": "Ninguno",
        "appearance": "System",
    }

    def __init__(self):

        self.data = self.DEFAULTS.copy()
        self.load()

    def load(self):

        if not CONFIG_PATH.exists():
            self.save()
            return

        try:

            loaded = json.loads(
                CONFIG_PATH.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(loaded, dict):
                self.data.update(loaded)

        except Exception as error:

            LOGGER.exception(
                "ERROR LEYENDO CONFIG.JSON"
            )

    def save(self):

        temporary = CONFIG_PATH.with_suffix(
            ".tmp"
        )

        temporary.write_text(
            json.dumps(
                self.data,
                ensure_ascii=False,
                indent=4,
            ),
            encoding="utf-8",
        )

        os.replace(
            temporary,
            CONFIG_PATH,
        )

    def get(self, key, default=None):

        return self.data.get(
            key,
            default,
        )

    def set(self, key, value):

        self.data[key] = value
        self.save()


# ============================================================
# -- SQLITE MEMORY
# ============================================================

class MemoryDatabase:

    def __init__(self):

        self.path = DB_PATH
        self.initialize()

    def connect(self):

        connection = sqlite3.connect(
            self.path,
            timeout=30,
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA busy_timeout=30000"
        )

        connection.execute(
            "PRAGMA foreign_keys=ON"
        )

        return connection

    def initialize(self):

        with self.connect() as connection:

            connection.execute(
                "PRAGMA journal_mode=WAL"
            )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    note_type TEXT NOT NULL,
                    comments TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'ALL',
                    condition_column TEXT NOT NULL DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1,
                    position INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS template_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    template_ids TEXT NOT NULL,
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
                    skipped_rows INTEGER NOT NULL,
                    active_templates TEXT NOT NULL,
                    mode_summary TEXT NOT NULL,
                    status TEXT NOT NULL
                )
            """)

            # Migration for previous database versions.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(templates)"
                )
            }

            migrations = {
                "mode": (
                    "ALTER TABLE templates "
                    "ADD COLUMN mode TEXT NOT NULL DEFAULT 'ALL'"
                ),
                "condition_column": (
                    "ALTER TABLE templates "
                    "ADD COLUMN condition_column "
                    "TEXT NOT NULL DEFAULT ''"
                ),
            }

            for column, sql in migrations.items():

                if column not in columns:
                    connection.execute(sql)

            count = connection.execute(
                "SELECT COUNT(*) FROM templates"
            ).fetchone()[0]

            if count == 0:

                now = datetime.now().isoformat()

                for position, item in enumerate(
                    DEFAULT_TEMPLATES,
                    start=1,
                ):

                    connection.execute(
                        """
                        INSERT INTO templates (
                            name,
                            note_type,
                            comments,
                            mode,
                            condition_column,
                            active,
                            position,
                            created_at,
                            updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["name"],
                            item["note_type"],
                            item["comments"],
                            item["mode"],
                            item["condition_column"],
                            item["active"],
                            position,
                            now,
                            now,
                        ),
                    )

    def get_templates(self):

        with self.connect() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM templates
                ORDER BY position, id
                """
            ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    def save_template(
        self,
        template_id,
        name,
        note_type,
        comments,
        mode,
        condition_column,
        active,
    ):

        now = datetime.now().isoformat()

        with self.connect() as connection:

            if template_id is None:

                count = connection.execute(
                    "SELECT COUNT(*) FROM templates"
                ).fetchone()[0]

                if count >= MAX_TEMPLATES:
                    raise ValueError(
                        "Máximo de 15 plantillas."
                    )

                position = connection.execute(
                    "SELECT COALESCE(MAX(position),0)+1 "
                    "FROM templates"
                ).fetchone()[0]

                cursor = connection.execute(
                    """
                    INSERT INTO templates (
                        name, note_type, comments,
                        mode, condition_column, active,
                        position, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        note_type,
                        comments,
                        mode,
                        condition_column,
                        int(active),
                        position,
                        now,
                        now,
                    ),
                )

                return cursor.lastrowid

            connection.execute(
                """
                UPDATE templates
                SET name=?,
                    note_type=?,
                    comments=?,
                    mode=?,
                    condition_column=?,
                    active=?,
                    updated_at=?
                WHERE id=?
                """,
                (
                    name,
                    note_type,
                    comments,
                    mode,
                    condition_column,
                    int(active),
                    now,
                    template_id,
                ),
            )

        return template_id

    def delete_template(self, template_id):

        with self.connect() as connection:

            count = connection.execute(
                "SELECT COUNT(*) FROM templates"
            ).fetchone()[0]

            if count <= 1:
                raise ValueError(
                    "Debe conservarse una plantilla."
                )

            connection.execute(
                "DELETE FROM templates WHERE id=?",
                (template_id,),
            )

    def get_template_groups(self):

        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM template_groups ORDER BY name COLLATE NOCASE"
            ).fetchall()

        return [dict(row) for row in rows]

    def save_template_group(self, name, template_ids):

        name = str(name).strip()
        template_ids = list(dict.fromkeys(int(value) for value in template_ids))

        if not name:
            raise ValueError("El nombre del grupo es obligatorio.")
        if not template_ids:
            raise ValueError("Selecciona al menos una plantilla para guardar el grupo.")
        if len(template_ids) > MAX_TEMPLATES:
            raise ValueError("Un grupo no puede contener más de cinco plantillas.")

        valid_ids = {item["id"] for item in self.get_templates()}
        missing = [value for value in template_ids if value not in valid_ids]
        if missing:
            raise ValueError("El grupo contiene plantillas que ya no existen.")

        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO template_groups (name, template_ids, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    template_ids=excluded.template_ids,
                    updated_at=excluded.updated_at
                """,
                (name, json.dumps(template_ids), now, now),
            )

    def delete_template_group(self, name):

        with self.connect() as connection:
            connection.execute(
                "DELETE FROM template_groups WHERE name=?",
                (name,),
            )

    def save_history(
        self,
        input_file,
        output_file,
        input_rows,
        generated_notes,
        skipped_rows,
        active_templates,
        mode_summary,
        status="SUCCESS",
    ):

        with self.connect() as connection:

            connection.execute(
                """
                INSERT INTO execution_history (
                    executed_at,
                    input_file,
                    output_file,
                    input_rows,
                    generated_notes,
                    skipped_rows,
                    active_templates,
                    mode_summary,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(),
                    str(input_file),
                    str(output_file),
                    input_rows,
                    generated_notes,
                    skipped_rows,
                    json.dumps(
                        active_templates,
                        ensure_ascii=False,
                    ),
                    mode_summary,
                    status,
                ),
            )

    def get_history(self, limit=200):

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

        return [
            dict(row)
            for row in rows
        ]


# ============================================================
# -- EXCEL NORMALIZATION
# ============================================================

def normalize_columns(frame):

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


def is_empty(value):

    if value is None:
        return True

    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass

    if isinstance(value, str):
        return not value.strip()

    return False


def normalize_value(value):

    if is_empty(value):
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    return str(value).strip()


def format_placeholder(token, value):

    if is_empty(value):
        return ""

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.strftime("%m/%d/%Y")

    if isinstance(value, date):
        return value.strftime("%m/%d/%Y")

    text = normalize_value(value)

    if token.upper() == "FECHA":

        parsed = pd.to_datetime(
            value,
            errors="raise",
        )

        return parsed.strftime("%m/%d/%Y")

    if token.upper() in {
        "COOPERATIVA",
        "RECIPIENTE",
        "CONTROL",
    }:
        return text.upper()

    return text


def find_tokens(*templates):

    tokens = []

    for template in templates:

        for raw in TOKEN_PATTERN.findall(
            template or ""
        ):

            token = raw.strip().upper()

            if token and token not in tokens:
                tokens.append(token)

    return tokens


def render_template(template, row):

    raw_tokens = TOKEN_PATTERN.findall(
        template
    )

    if (
        len(raw_tokens) == 1
        and template.strip()
        == "{" + raw_tokens[0] + "}"
    ):

        token = raw_tokens[0].strip().upper()

        return row[token]

    def replace(match):

        token = match.group(1).strip().upper()

        return format_placeholder(
            token,
            row[token],
        )

    return TOKEN_PATTERN.sub(
        replace,
        template,
    )


# ============================================================
# -- VALIDATION
# ============================================================

def validate_configuration(
    frame,
    case_template,
    templates,
):

    if not templates:
        raise ValueError(
            "No existen plantillas activas."
        )

    if not case_template.strip():
        raise ValueError(
            "La plantilla Caso ID está vacía."
        )

    if len(templates) > MAX_TEMPLATES:
        raise ValueError(
            "Máximo de cinco plantillas."
        )

    all_templates = [
        case_template,
    ]

    condition_columns = set()

    for template in templates:

        if not template["name"].strip():
            raise ValueError(
                "Una plantilla no tiene nombre."
            )

        if not template["note_type"].strip():
            raise ValueError(
                f"Tipo vacío: {template['name']}"
            )

        if not template["comments"].strip():
            raise ValueError(
                f"Comentarios vacíos: {template['name']}"
            )

        mode = template["mode"]

        if mode not in {"ALL", "CONDITION"}:
            raise ValueError(
                f"Modo inválido: {template['name']}"
            )

        all_templates.extend([
            template["note_type"],
            template["comments"],
        ])

        if mode == "CONDITION":

            column = (
                template["condition_column"]
                .strip()
                .upper()
            )

            if not column:
                raise ValueError(
                    "Falta la columna condicionante en "
                    + template["name"]
                )

            condition_columns.add(column)

    if len(condition_columns) > MAX_TEMPLATES:
        raise ValueError(
            "Máximo de cinco columnas condicionantes."
        )

    for template in all_templates:

        residue = TOKEN_PATTERN.sub(
            "",
            template,
        )

        if "{" in residue or "}" in residue:
            raise ValueError(
                f"Mergefield mal formado: {template}"
            )

    tokens = find_tokens(*all_templates)

    tokens.extend(
        column
        for column in condition_columns
        if column not in tokens
    )

    missing = [
        token
        for token in tokens
        if token not in frame.columns
    ]

    if missing:
        raise ValueError(
            "Faltan encabezados en el Excel:\n"
            + "\n".join(
                "{" + token + "}"
                for token in missing
            )
        )


# ============================================================
# -- GENERATION ENGINE
# ============================================================

def build_notes(
    source_frame,
    case_template,
    templates,
):

    source_frame = normalize_columns(
        source_frame
    )

    if source_frame.empty:
        raise ValueError(
            "El Excel no contiene registros."
        )

    validate_configuration(
        source_frame,
        case_template,
        templates,
    )

    output_rows = []

    skipped = 0
    total_rows = len(source_frame)

    execution_date = date.today()

    for row_number, (_, row) in enumerate(
        source_frame.iterrows(),
        start=1,
    ):

        case_id = render_template(
            case_template,
            row,
        )

        row_generated = 0

        for template in templates:

            mode = template["mode"]

            # MODE 1:
            # Every input row generates a note.
            if mode == "ALL":
                should_generate = True

            # MODE 2:
            # Generate only when assigned column has value.
            else:

                column = (
                    template["condition_column"]
                    .strip()
                    .upper()
                )

                should_generate = not is_empty(
                    row[column]
                )

            if not should_generate:
                continue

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

            row_generated += 1

        if row_generated == 0:
            skipped += 1

        LOGGER.info(
            "ROW %s/%s | NOTAS=%s",
            row_number,
            total_rows,
            row_generated,
        )

    LOGGER.info(
        "GENERACIÓN FINALIZADA | NOTAS=%s | FILAS SIN NOTAS=%s",
        len(output_rows),
        skipped,
    )

    return (
        pd.DataFrame(
            output_rows,
            columns=OUTPUT_COLUMNS,
        ),
        skipped,
    )


# ============================================================
# -- OUTPUT FILENAME
# ============================================================

def filename_component(value):

    if is_empty(value):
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

    text = re.sub(
        r"\s+",
        "_",
        text,
    )

    text = re.sub(
        r"_+",
        "_",
        text,
    )

    return text.strip(" ._")


def get_output_folder(config, source_path):

    destination = config.get(
        "output_destination",
        "CACHE",
    )

    if destination == "CACHE":
        return FILES_DIR

    if destination == "SOURCE":
        return source_path.parent / "files"

    if destination == "CUSTOM":

        folder = config.get(
            "output_folder",
            "",
        )

        if not folder:
            raise ValueError(
                "Selecciona una carpeta de salida."
            )

        return Path(folder)

    raise ValueError(
        "Destino de salida inválido."
    )


def build_output_filename(
    folder,
    prefix,
    field,
    values,
):

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    base = filename_component(
        prefix
    ) or "notas_investigacion"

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

            base += "_" + suffix[:150].rstrip(
                " ._"
            )

    base += "_" + timestamp

    candidate = folder / f"{base}.xlsx"
    counter = 2

    while candidate.exists():

        candidate = folder / (
            f"{base}_{counter}.xlsx"
        )

        counter += 1

    return candidate


# ============================================================
# -- XLSX WRITER
# ============================================================

def write_xlsx(frame, output_path):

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

            temporary_path = Path(
                temporary.name
            )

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

                sheet.column_dimensions[
                    column
                ].width = width

            for cell in sheet[1]:

                cell.fill = PatternFill(
                    "solid",
                    fgColor="17365D",
                )

                cell.font = Font(
                    color="FFFFFF",
                    bold=True,
                )

            for row in sheet.iter_rows(
                min_row=2
            ):

                for cell in row:

                    cell.alignment = Alignment(
                        vertical="top",
                        wrap_text=cell.column in (2, 5),
                    )

            for cell in sheet["D"][1:]:

                cell.number_format = "mm/dd/yyyy"

        os.replace(
            temporary_path,
            output_path,
        )

        temporary_path = None

    finally:

        if temporary_path and temporary_path.exists():

            temporary_path.unlink(
                missing_ok=True
            )


# ============================================================
# -- EXECUTION SERVICE
# ============================================================

class GenerationService:

    def __init__(self):

        self.database = MemoryDatabase()
        self.config = ConfigManager()

    def execute(
        self,
        input_path,
        templates=None,
        output_path=None,
    ):

        input_path = Path(input_path)

        if not input_path.is_file():
            raise FileNotFoundError(
                f"No existe el Excel: {input_path}"
            )

        if input_path.suffix.lower() not in {
            ".xlsx",
            ".xlsm",
        }:
            raise ValueError(
                "El archivo debe ser XLSX o XLSM."
            )

        if templates is None:

            templates = [
                item
                for item in self.database.get_templates()
                if item["active"]
            ]

        if not templates:
            raise ValueError(
                "No hay plantillas activas."
            )

        LOGGER.info("INICIO DE GENERACIÓN")
        LOGGER.info("INPUT: %s", input_path)

        source_frame = pd.read_excel(
            input_path,
            dtype=object,
        )

        normalized = normalize_columns(
            source_frame
        )

        notes, skipped = build_notes(
            source_frame,
            self.config.get(
                "case_template",
                DEFAULT_CASE_TEMPLATE,
            ),
            templates,
        )

        if output_path is None:

            folder = get_output_folder(
                self.config,
                input_path,
            )

            field = self.config.get(
                "output_field",
                "Ninguno",
            )

            values = None

            if field != "Ninguno":

                if field.upper() not in normalized.columns:
                    raise ValueError(
                        f"No existe el campo {field}."
                    )

                values = normalized[
                    field.upper()
                ].tolist()

            output_path = build_output_filename(
                folder,
                self.config.get(
                    "output_prefix",
                    "notas_investigacion",
                ),
                field,
                values,
            )

        output_path = Path(output_path)

        write_xlsx(
            notes,
            output_path,
        )

        active_names = [
            item["name"]
            for item in templates
        ]

        modes = {
            "ALL": sum(
                item["mode"] == "ALL"
                for item in templates
            ),
            "CONDITION": sum(
                item["mode"] == "CONDITION"
                for item in templates
            ),
        }

        mode_summary = json.dumps(
            modes,
            ensure_ascii=False,
        )

        self.database.save_history(
            input_file=input_path,
            output_file=output_path,
            input_rows=len(source_frame),
            generated_notes=len(notes),
            skipped_rows=skipped,
            active_templates=active_names,
            mode_summary=mode_summary,
        )

        LOGGER.info(
            "OUTPUT: %s",
            output_path,
        )

        LOGGER.info(
            "COMPLETADO | FILAS=%s | NOTAS=%s | OMITIDAS=%s",
            len(source_frame),
            len(notes),
            skipped,
        )

        return {
            "input_rows": len(source_frame),
            "generated_notes": len(notes),
            "skipped_rows": skipped,
            "output_path": output_path,
            "templates": active_names,
        }


# ============================================================
# -- GUI
# ============================================================

class NotesGeneratorApp:

    def __init__(self, root):

        self.root = root
        self.service = GenerationService()

        self.database = self.service.database
        self.config = self.service.config

        self.templates = self.database.get_templates()

        self.selected_template_id = None

        self.available_headers = []

        self.running = False

        self._configure_window()
        self._build_ui()
        self._refresh_templates()
        self._refresh_history()
        self._load_headers()

        self._poll_terminal()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self._on_close,
        )

    # --------------------------------------------------------
    # WINDOW
    # --------------------------------------------------------

    def _configure_window(self):

        self.root.title(
            f"GASPAR OS | GENERADOR DE NOTAS {VERSION}"
        )

        self.root.geometry(
            "1120x790"
        )

        self.root.minsize(
            950,
            680,
        )

        ctk.set_appearance_mode(
            self.config.get(
                "appearance",
                "System",
            )
        )

        ctk.set_default_color_theme(
            "blue"
        )

        self.root.grid_columnconfigure(
            0,
            weight=1,
        )

        self.root.grid_rowconfigure(
            0,
            weight=1,
        )

    # --------------------------------------------------------
    # UI HELPERS
    # --------------------------------------------------------

    def _label(
        self,
        parent,
        text,
        row,
        column=0,
        **kwargs,
    ):

        label = ctk.CTkLabel(
            parent,
            text=text,
            font=(
                FONT_FAMILY,
                11,
                "bold",
            ),
            anchor="w",
            **kwargs,
        )

        label.grid(
            row=row,
            column=column,
            sticky="w",
            padx=8,
            pady=6,
        )

        return label

    def _entry(
        self,
        parent,
        variable,
        row,
        column=0,
        **kwargs,
    ):

        entry = ctk.CTkEntry(
            parent,
            textvariable=variable,
            height=32,
            **kwargs,
        )

        entry.grid(
            row=row,
            column=column,
            sticky="ew",
            padx=8,
            pady=5,
        )

        return entry

    def _button(
        self,
        parent,
        text,
        command,
        **kwargs,
    ):
        options = {
            "height": 34,
            "corner_radius": 7,
            "font": (FONT_FAMILY, 11, "bold"),
            "fg_color": COLORS["primary"],
            "hover_color": COLORS["hover"],
        }
        options.update(kwargs)

        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            **options,
        )

    # --------------------------------------------------------
    # MAIN UI
    # --------------------------------------------------------

    def _build_ui(self):

        main = ctk.CTkFrame(
            self.root,
            fg_color="transparent",
        )

        main.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=14,
            pady=9,
        )

        main.grid_columnconfigure(
            0,
            weight=1,
        )

        main.grid_rowconfigure(
            1,
            weight=1,
        )

        # HEADER

        header = ctk.CTkFrame(
            main,
            fg_color="transparent",
            height=28,
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(0, 8),
        )

        header.grid_columnconfigure(
            0,
            weight=1,
        )

        ctk.CTkLabel(
            header,
            text="GENERADOR DE NOTAS",
            font=(
                FONT_FAMILY,
                11,
                "bold",
            ),
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )

        self.appearance_var = ctk.StringVar(
            value=self.config.get(
                "appearance",
                "System",
            )
        )

        appearance = ctk.CTkOptionMenu(
            header,
            values=[
                "System",
                "Light",
                "Dark",
            ],
            variable=self.appearance_var,
            command=self._change_appearance,
            width=105,
            height=27,
        )

        appearance.grid(
            row=0,
            column=1,
            sticky="e",
        )

        # NOTEBOOK

        self.notebook = ctk.CTkTabview(
            main,
            corner_radius=8,
        )

        self.notebook.grid(
            row=1,
            column=0,
            sticky="nsew",
        )

        self.tab_generate = self.notebook.add(
            "GENERACIÓN"
        )

        self.tab_templates = self.notebook.add(
            "PLANTILLAS"
        )

        self.tab_settings = self.notebook.add(
            "SETTINGS"
        )

        self.tab_history = self.notebook.add(
            "HISTORIAL"
        )

        self.tab_terminal = self.notebook.add(
            "TERMINAL"
        )

        self._build_generate_tab()
        self._build_templates_tab()
        self._build_settings_tab()
        self._build_history_tab()
        self._build_terminal_tab()

        # STATUS BAR

        status_frame = ctk.CTkFrame(
            main,
            fg_color="transparent",
            height=22,
        )

        status_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            pady=(7, 0),
        )

        status_frame.grid_columnconfigure(
            1,
            weight=1,
        )

        self.status_var = ctk.StringVar(
            value="Sistema preparado."
        )

        ctk.CTkLabel(
            status_frame,
            text="●",
            text_color=COLORS["success"],
            font=(FONT_FAMILY, 10),
        ).grid(
            row=0,
            column=0,
            padx=(2, 6),
        )

        ctk.CTkLabel(
            status_frame,
            textvariable=self.status_var,
            font=(FONT_FAMILY, 10),
            anchor="w",
        ).grid(
            row=0,
            column=1,
            sticky="ew",
        )

        ctk.CTkLabel(
            status_frame,
            text=f"GASPAR OS | {VERSION}",
            font=(FONT_FAMILY, 10),
            text_color=COLORS["muted"],
        ).grid(
            row=0,
            column=2,
            sticky="e",
        )

    # --------------------------------------------------------
    # GENERATION TAB
    # --------------------------------------------------------

    def _build_generate_tab(self):

        tab = self.tab_generate

        tab.grid_columnconfigure(
            1,
            weight=1,
        )

        self.input_var = ctk.StringVar(
            value=self.config.get(
                "input_path",
                "",
            )
        )

        self.case_var = ctk.StringVar(
            value=self.config.get(
                "case_template",
                DEFAULT_CASE_TEMPLATE,
            )
        )

        self.output_field_var = ctk.StringVar(
            value=self.config.get(
                "output_field",
                "Ninguno",
            )
        )

        self._label(
            tab,
            "EXCEL DE ENTRADA",
            0,
        )

        self._entry(
            tab,
            self.input_var,
            0,
            1,
        )

        self._button(
            tab,
            "SELECCIONAR",
            self._select_input,
            width=115,
        ).grid(
            row=0,
            column=2,
            padx=8,
        )

        self._label(
            tab,
            "PLANTILLA CASO ID",
            1,
        )

        self._entry(
            tab,
            self.case_var,
            1,
            1,
            placeholder_text="{CASO ID}",
        ).grid(
            row=1,
            column=1,
            columnspan=2,
            sticky="ew",
        )

        # OUTPUT FILENAME FIELD

        filename_frame = ctk.CTkFrame(
            tab,
            corner_radius=8,
        )

        filename_frame.grid(
            row=2,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=8,
            pady=10,
        )

        filename_frame.grid_columnconfigure(
            1,
            weight=1,
        )

        self._label(
            filename_frame,
            "CAMPO PARA NOMBRE",
            0,
        )

        self.output_combo = ctk.CTkComboBox(
            filename_frame,
            variable=self.output_field_var,
            values=["Ninguno"],
            state="readonly",
            height=32,
        )

        self.output_combo.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=8,
        )

        # TEMPLATE AND GROUP PRESETS

        preset_frame = ctk.CTkFrame(
            tab,
            corner_radius=8,
        )
        preset_frame.grid(
            row=3, column=0, columnspan=3, sticky="ew",
            padx=8, pady=(5, 8),
        )
        preset_frame.grid_columnconfigure(1, weight=1)
        preset_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            preset_frame, text="PLANTILLA",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(10, 5), pady=9)

        self.template_selector_var = ctk.StringVar(value="Seleccionar plantilla")
        self.template_selector = ctk.CTkComboBox(
            preset_frame, variable=self.template_selector_var,
            values=["Seleccionar plantilla"], state="readonly", height=30,
            command=self._select_template_preset,
        )
        self.template_selector.grid(row=0, column=1, sticky="ew", padx=5, pady=8)

        ctk.CTkLabel(
            preset_frame, text="GRUPO / PRESET",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=0, column=2, sticky="w", padx=(10, 5), pady=9)

        self.group_selector_var = ctk.StringVar(value="Seleccionar grupo")
        self.group_selector = ctk.CTkComboBox(
            preset_frame, variable=self.group_selector_var,
            values=["Seleccionar grupo"], state="readonly", height=30,
            command=self._apply_template_group,
        )
        self.group_selector.grid(row=0, column=3, sticky="ew", padx=5, pady=8)

        self._button(
            preset_frame, "GUARDAR GRUPO", self._save_template_group, width=125,
        ).grid(row=0, column=4, padx=(5, 5), pady=8)

        self._button(
            preset_frame, "ELIMINAR", self._delete_template_group,
            width=85, fg_color=COLORS["danger"], hover_color="#A52E2E",
        ).grid(row=0, column=5, padx=(0, 10), pady=8)

        # ACTIVE TEMPLATES

        self.active_frame = ctk.CTkFrame(
            tab,
            corner_radius=8,
        )

        self.active_frame.grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=8,
            pady=8,
        )

        self.active_frame.grid_columnconfigure(
            0,
            weight=1,
        )

        ctk.CTkLabel(
            self.active_frame,
            text="PLANTILLAS ACTIVAS",
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=10,
            pady=8,
        )

        self.active_vars = {}

        # SUMMARY

        self.generation_summary = ctk.CTkLabel(
            tab,
            text=(
                "MODO 1: todas las filas.\n"
                "MODO 2: solamente filas con valor "
                "en su columna asignada."
            ),
            justify="left",
            anchor="w",
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
        )

        self.generation_summary.grid(
            row=5,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=10,
            pady=8,
        )

        # MAIN ACTION

        self.generate_button = self._button(
            tab,
            "GENERAR EXCEL",
            self._generate,
            height=43,
            font=(FONT_FAMILY, 13, "bold"),
        )

        self.generate_button.grid(
            row=6,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=8,
            pady=12,
        )

        self._refresh_active_checkboxes()
        self._refresh_preset_selectors()

    def _refresh_preset_selectors(self):

        if not hasattr(self, "template_selector"):
            return

        self.templates = self.database.get_templates()
        names = [item["name"] for item in self.templates]
        self.template_selector.configure(
            values=names or ["Sin plantillas"]
        )
        if self.template_selector_var.get() not in names:
            self.template_selector_var.set(
                names[0] if names else "Sin plantillas"
            )

        groups = [item["name"] for item in self.database.get_template_groups()]
        self.group_selector.configure(
            values=groups or ["Sin grupos guardados"]
        )
        if self.group_selector_var.get() not in groups:
            self.group_selector_var.set(
                groups[0] if groups else "Sin grupos guardados"
            )

    def _select_template_preset(self, selected_name):

        selected = next(
            (item for item in self.database.get_templates()
             if item["name"] == selected_name),
            None,
        )
        if selected is None:
            return

        for template in self.database.get_templates():
            active = template["id"] == selected["id"]
            self.database.save_template(
                template_id=template["id"],
                name=template["name"],
                note_type=template["note_type"],
                comments=template["comments"],
                mode=template["mode"],
                condition_column=template["condition_column"],
                active=active,
            )

        self._refresh_active_checkboxes()
        self.status_var.set(f"Plantilla seleccionada: {selected_name}")

    def _apply_template_group(self, group_name):

        group = next(
            (item for item in self.database.get_template_groups()
             if item["name"] == group_name),
            None,
        )
        if group is None:
            return

        selected_ids = set(json.loads(group["template_ids"]))
        existing = self.database.get_templates()
        existing_ids = {item["id"] for item in existing}
        selected_ids &= existing_ids

        if not selected_ids:
            messagebox.showwarning(
                "Grupo vacío",
                "Ninguna de las plantillas guardadas en este grupo existe actualmente.",
            )
            return

        for template in existing:
            self.database.save_template(
                template_id=template["id"],
                name=template["name"],
                note_type=template["note_type"],
                comments=template["comments"],
                mode=template["mode"],
                condition_column=template["condition_column"],
                active=template["id"] in selected_ids,
            )

        self._refresh_active_checkboxes()
        self.status_var.set(
            f"Grupo aplicado: {group_name} | {len(selected_ids)} plantillas activas."
        )

    def _delete_template_group(self):

        group_name = self.group_selector_var.get().strip()
        if not group_name or group_name == "Sin grupos guardados":
            messagebox.showwarning(
                "Selecciona un grupo",
                "Selecciona el grupo que deseas eliminar.",
            )
            return

        if not messagebox.askyesno(
            "Eliminar grupo",
            f"¿Eliminar el preset «{group_name}»?\n\n"
            "Las plantillas originales no se eliminarán.",
        ):
            return

        self.database.delete_template_group(group_name)
        self.group_selector_var.set("Seleccionar grupo")
        self._refresh_preset_selectors()
        self.status_var.set(f"Grupo eliminado: {group_name}")

    def _save_template_group(self):

        selected_ids = [
            template_id
            for template_id, variable in self.active_vars.items()
            if variable.get()
        ]
        if not selected_ids:
            messagebox.showwarning(
                "Sin plantillas",
                "Activa las plantillas que deseas incluir en el grupo.",
            )
            return

        dialog = ctk.CTkInputDialog(
            text="Nombre para este grupo de plantillas:",
            title="Guardar grupo / preset",
        )
        name = dialog.get_input()
        if name is None or not name.strip():
            return

        try:
            self.database.save_template_group(name.strip(), selected_ids)
            self._refresh_preset_selectors()
            self.group_selector_var.set(name.strip())
            self.status_var.set(
                f"Grupo guardado: {name.strip()} ({len(selected_ids)} plantillas)."
            )
        except Exception as error:
            messagebox.showerror("No se pudo guardar el grupo", str(error))

    def _refresh_active_checkboxes(self):

        for widget in self.active_frame.winfo_children():

            if int(widget.grid_info().get("row", 0)) != 0:
                widget.destroy()

        self.templates = self.database.get_templates()

        self.active_vars.clear()

        for index, template in enumerate(
            self.templates,
            start=1,
        ):

            variable = ctk.BooleanVar(
                value=bool(template["active"])
            )

            self.active_vars[
                template["id"]
            ] = variable

            mode_label = (
                "TODAS LAS FILAS"
                if template["mode"] == "ALL"
                else (
                    "CONDICIÓN: {"
                    + template["condition_column"]
                    + "}"
                )
            )

            checkbox = ctk.CTkCheckBox(
                self.active_frame,
                text=(
                    f'{template["name"]}  |  '
                    f'{mode_label}'
                ),
                variable=variable,
                command=lambda item=template: (
                    self._toggle_active(item)
                ),
                font=(FONT_FAMILY, 10),
            )

            checkbox.grid(
                row=index,
                column=0,
                sticky="w",
                padx=12,
                pady=5,
            )

    def _toggle_active(self, template):

        self.database.save_template(
            template_id=template["id"],
            name=template["name"],
            note_type=template["note_type"],
            comments=template["comments"],
            mode=template["mode"],
            condition_column=template["condition_column"],
            active=self.active_vars[
                template["id"]
            ].get(),
        )

        self._refresh_active_checkboxes()

    # --------------------------------------------------------
    # TEMPLATE TAB
    # --------------------------------------------------------

    def _build_templates_tab(self):

        tab = self.tab_templates
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        self.template_list = ctk.CTkScrollableFrame(
            tab,
            width=235,
        )
        self.template_list.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(5, 12),
            pady=5,
        )

        editor = ctk.CTkScrollableFrame(
            tab,
            fg_color="transparent",
        )
        editor.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=5,
            pady=5,
        )
        editor.grid_columnconfigure(0, weight=1)
        editor.grid_rowconfigure(12, weight=1)

        self.template_name_var = ctk.StringVar()
        self.template_type_var = ctk.StringVar()
        self.template_mode_var = ctk.StringVar(value="ALL")
        self.condition_column_var = ctk.StringVar()
        self.template_active_var = ctk.BooleanVar(value=True)

        # NOMBRE DE PLANTILLA
        self._label(editor, "NOMBRE DE PLANTILLA", 0)
        self._entry(editor, self.template_name_var, 1)
        ctk.CTkLabel(
            editor,
            text=(
                "Nombre interno para identificar esta plantilla en la lista. "
                "No se escribe en el Excel generado."
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 7))

        # TIPO DE NOTA
        self._label(editor, "TIPO DE NOTA | VALOR DE LA COLUMNA TIPO", 3)
        self._entry(editor, self.template_type_var, 4)
        ctk.CTkLabel(
            editor,
            text=(
                "Texto que aparecerá en la columna «Tipo» del Excel. "
                "Puede ser fijo o incluir mergefields. Ejemplo: "
                "INVESTIGACIÓN DE {COOPERATIVA}."
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 7))

        # MODO DE GENERACIÓN
        self._label(editor, "MODO DE GENERACIÓN", 6)
        mode_frame = ctk.CTkFrame(editor, fg_color="transparent")
        mode_frame.grid(row=7, column=0, sticky="ew", padx=8, pady=3)

        ctk.CTkRadioButton(
            mode_frame,
            text="MODO 1 | TODAS LAS FILAS",
            variable=self.template_mode_var,
            value="ALL",
            command=self._update_mode_controls,
        ).grid(row=0, column=0, sticky="w", padx=(0, 18), pady=4)
        ctk.CTkRadioButton(
            mode_frame,
            text="MODO 2 | SOLO SI LA COLUMNA TIENE VALOR",
            variable=self.template_mode_var,
            value="CONDITION",
            command=self._update_mode_controls,
        ).grid(row=1, column=0, sticky="w", pady=4)
        ctk.CTkLabel(
            editor,
            text=(
                "Modo 1 genera una nota por cada fila. Modo 2 genera la nota "
                "únicamente cuando la columna indicada abajo no está vacía. "
                "Ambos modos pueden utilizarse simultáneamente en distintas plantillas."
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=8, column=0, sticky="ew", padx=8, pady=(0, 7))

        # COLUMNA CONDICIONANTE
        self._label(editor, "COLUMNA CONDICIONANTE | FORMATO {MERGEFIELD}", 9)
        self.condition_entry = self._entry(
            editor,
            self.condition_column_var,
            10,
            placeholder_text="Ejemplo: {TELEFONO}",
        )
        self.condition_help = ctk.CTkLabel(
            editor,
            text=(
                "Escribe el encabezado exacto de una columna del Excel entre llaves. "
                "Ejemplo: {TELEFONO}. La nota solo se crea para las filas que tengan "
                "un valor en esa columna. Este campo se usa únicamente en Modo 2."
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        self.condition_help.grid(
            row=11, column=0, sticky="ew", padx=8, pady=(0, 7)
        )

        # CONTENIDO DE LA NOTA
        self._label(editor, "CONTENIDO DE LA NOTA | COMENTARIOS", 12)
        ctk.CTkLabel(
            editor,
            text=(
                "Redacta aquí la nota que se insertará en «Comentarios». "
                "Usa {NOMBRE_DEL_ENCABEZADO} para insertar el valor de una columna "
                "del Excel. Ejemplo: {FECHA}: SE CONTACTA A {RECIPIENTE}."
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=13, column=0, sticky="ew", padx=8, pady=(0, 5))

        self.template_comments = ctk.CTkTextbox(
            editor,
            height=190,
            wrap="word",
            undo=True,
        )
        self.template_comments.grid(
            row=14,
            column=0,
            sticky="ew",
            padx=8,
            pady=5,
        )

        ctk.CTkCheckBox(
            editor,
            text="PLANTILLA ACTIVA | incluirla en la generación",
            variable=self.template_active_var,
        ).grid(
            row=15,
            column=0,
            sticky="w",
            padx=8,
            pady=7,
        )

        buttons = ctk.CTkFrame(editor, fg_color="transparent")
        buttons.grid(
            row=16,
            column=0,
            sticky="ew",
            padx=8,
            pady=10,
        )
        self._button(buttons, "NUEVA", self._new_template, width=90).pack(
            side="left", padx=(0, 6)
        )
        self._button(buttons, "GUARDAR", self._save_template, width=100).pack(
            side="left", padx=6
        )
        self._button(
            buttons,
            "ELIMINAR",
            self._delete_template,
            width=100,
            fg_color=COLORS["danger"],
            hover_color="#A52E2E",
        ).pack(side="left", padx=6)

        self._update_mode_controls()

    def _update_mode_controls(self):

        enabled = (
            self.template_mode_var.get()
            == "CONDITION"
        )

        state = (
            "normal"
            if enabled
            else "disabled"
        )

        self.condition_entry.configure(
            state=state
        )

    def _refresh_templates(self):

        for widget in self.template_list.winfo_children():
            widget.destroy()

        self.templates = self.database.get_templates()

        for template in self.templates:

            marker = (
                "●"
                if template["active"]
                else "○"
            )

            button = ctk.CTkButton(
                self.template_list,
                text=(
                    f'{marker} {template["name"]}'
                ),
                anchor="w",
                fg_color="transparent",
                text_color=(
                    COLORS["primary"],
                    COLORS["light"],
                ),
                hover_color=COLORS["dark"],
                command=lambda item=template: (
                    self._select_template(item)
                ),
            )

            button.pack(
                fill="x",
                padx=3,
                pady=4,
            )

        self._refresh_active_checkboxes()
        self._refresh_preset_selectors()

    def _select_template(self, template):

        self.selected_template_id = template["id"]

        self.template_name_var.set(
            template["name"]
        )

        self.template_type_var.set(
            template["note_type"]
        )

        self.template_mode_var.set(
            template["mode"]
        )

        self.condition_column_var.set(
            (
                "{"
                + template["condition_column"]
                + "}"
            )
            if template["condition_column"]
            else ""
        )

        self.template_active_var.set(
            bool(template["active"])
        )

        self.template_comments.delete(
            "1.0",
            "end",
        )

        self.template_comments.insert(
            "1.0",
            template["comments"],
        )

        self._update_mode_controls()

    def _new_template(self):

        if len(self.database.get_templates()) >= MAX_TEMPLATES:

            messagebox.showwarning(
                "Límite",
                "Máximo de cinco plantillas.",
            )

            return

        self.selected_template_id = None

        self.template_name_var.set(
            "NUEVA PLANTILLA"
        )

        self.template_type_var.set(
            "NUEVO TIPO"
        )

        self.template_mode_var.set(
            "ALL"
        )

        self.condition_column_var.set("")

        self.template_active_var.set(True)

        self.template_comments.delete(
            "1.0",
            "end",
        )

        self._update_mode_controls()

    def _save_template(self):

        name = self.template_name_var.get().strip()

        note_type = self.template_type_var.get().strip()

        comments = self.template_comments.get(
            "1.0",
            "end-1c",
        ).strip()

        mode = self.template_mode_var.get()

        raw_column = self.condition_column_var.get().strip()

        condition_column = ""

        if raw_column:

            condition_column = raw_column.strip(
                "{} "
            ).upper()

        if mode == "CONDITION" and not condition_column:

            messagebox.showerror(
                "Columna requerida",
                "Escribe Columna: {MERGEFIELD}.",
            )

            return

        if not name or not note_type or not comments:

            messagebox.showerror(
                "Datos incompletos",
                "Nombre, Tipo y Comentarios son obligatorios.",
            )

            return

        current = self.database.get_templates()

        unique_columns = {
            item["condition_column"]
            for item in current
            if (
                item["mode"] == "CONDITION"
                and item["condition_column"]
                and item["id"] != self.selected_template_id
            )
        }

        if mode == "CONDITION":
            unique_columns.add(condition_column)

        if len(unique_columns) > MAX_TEMPLATES:

            messagebox.showerror(
                "Límite",
                "Máximo de cinco columnas condicionantes.",
            )

            return

        try:

            template_id = self.database.save_template(
                template_id=self.selected_template_id,
                name=name,
                note_type=note_type,
                comments=comments,
                mode=mode,
                condition_column=condition_column,
                active=self.template_active_var.get(),
            )

            self.selected_template_id = template_id

            self._refresh_templates()

            self.status_var.set(
                f"Plantilla guardada: {name}"
            )

        except Exception as error:

            LOGGER.exception(
                "ERROR GUARDANDO PLANTILLA"
            )

            messagebox.showerror(
                "Error",
                str(error),
            )

    def _delete_template(self):

        if self.selected_template_id is None:

            messagebox.showwarning(
                "Selección",
                "Selecciona una plantilla.",
            )

            return

        if not messagebox.askyesno(
            "Confirmación",
            "¿Eliminar la plantilla seleccionada?",
        ):
            return

        try:

            self.database.delete_template(
                self.selected_template_id
            )

            self.selected_template_id = None

            self._new_template()
            self._refresh_templates()

            self.status_var.set(
                "Plantilla eliminada."
            )

        except Exception as error:

            messagebox.showerror(
                "Error",
                str(error),
            )

    # --------------------------------------------------------
    # SETTINGS TAB
    # --------------------------------------------------------

    def _build_settings_tab(self):

        tab = self.tab_settings

        tab.grid_columnconfigure(
            1,
            weight=1,
        )

        self.prefix_var = ctk.StringVar(
            value=self.config.get(
                "output_prefix",
                "notas_investigacion",
            )
        )

        self.destination_var = ctk.StringVar(
            value=self.config.get(
                "output_destination",
                "CACHE",
            )
        )

        self.custom_folder_var = ctk.StringVar(
            value=self.config.get(
                "output_folder",
                "",
            )
        )

        self._label(
            tab,
            "OUTPUT FILE NAME",
            0,
        )

        self._entry(
            tab,
            self.prefix_var,
            0,
            1,
        )

        self._label(
            tab,
            "OUTPUT DESTINATION",
            1,
        )

        destination = ctk.CTkOptionMenu(
            tab,
            variable=self.destination_var,
            values=[
                "CACHE",
                "SOURCE",
                "CUSTOM",
            ],
            command=self._update_destination,
        )

        destination.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=8,
            pady=5,
        )

        self._label(
            tab,
            "CUSTOM FOLDER",
            2,
        )

        self._entry(
            tab,
            self.custom_folder_var,
            2,
            1,
        )

        self._button(
            tab,
            "SELECCIONAR",
            self._select_custom_folder,
            width=110,
        ).grid(
            row=2,
            column=2,
            padx=8,
        )

        ctk.CTkLabel(
            tab,
            text=(
                "CACHE: cache/program/files\n"
                "SOURCE: carpeta files junto al Excel\n"
                "CUSTOM: carpeta seleccionada por el usuario\n\n"
                "Los archivos generados siempre incluyen timestamp."
            ),
            justify="left",
            text_color=COLORS["muted"],
        ).grid(
            row=3,
            column=0,
            columnspan=3,
            sticky="w",
            padx=10,
            pady=18,
        )

        self._button(
            tab,
            "GUARDAR CONFIGURACIÓN",
            self._save_settings,
        ).grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            padx=8,
            pady=12,
        )

    def _update_destination(self, _value=None):

        self.config.set(
            "output_destination",
            self.destination_var.get(),
        )

    def _select_custom_folder(self):

        folder = filedialog.askdirectory(
            title="Seleccionar carpeta de salida",
        )

        if folder:
            self.custom_folder_var.set(folder)

    def _save_settings(self):

        self.config.set(
            "output_prefix",
            self.prefix_var.get(),
        )

        self.config.set(
            "output_destination",
            self.destination_var.get(),
        )

        self.config.set(
            "output_folder",
            self.custom_folder_var.get(),
        )

        self.config.set(
            "case_template",
            self.case_var.get(),
        )

        self.config.set(
            "output_field",
            self.output_field_var.get(),
        )

        self.config.set(
            "input_path",
            self.input_var.get(),
        )

        self.status_var.set(
            "Configuración guardada."
        )

    # --------------------------------------------------------
    # HISTORY TAB
    # --------------------------------------------------------

    def _build_history_tab(self):

        tab = self.tab_history

        tab.grid_columnconfigure(
            0,
            weight=1,
        )

        tab.grid_rowconfigure(
            0,
            weight=1,
        )

        self.history_text = ctk.CTkTextbox(
            tab,
            wrap="none",
        )

        self.history_text.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=8,
            pady=8,
        )

        self._button(
            tab,
            "ACTUALIZAR HISTORIAL",
            self._refresh_history,
        ).grid(
            row=1,
            column=0,
            sticky="ew",
            padx=8,
            pady=8,
        )

    def _refresh_history(self):

        if not hasattr(
            self,
            "history_text",
        ):
            return

        records = self.database.get_history()

        self.history_text.configure(
            state="normal"
        )

        self.history_text.delete(
            "1.0",
            "end",
        )

        for item in records:

            self.history_text.insert(
                "end",
                (
                    f'{item["executed_at"]}\n'
                    f'INPUT: {item["input_file"]}\n'
                    f'OUTPUT: {item["output_file"]}\n'
                    f'FILAS: {item["input_rows"]} | '
                    f'NOTAS: {item["generated_notes"]} | '
                    f'OMITIDAS: {item["skipped_rows"]}\n'
                    f'PLANTILLAS: {item["active_templates"]}\n'
                    f'MODOS: {item["mode_summary"]}\n'
                    f'ESTADO: {item["status"]}\n'
                    + "-" * 70
                    + "\n\n"
                ),
            )

        self.history_text.configure(
            state="disabled"
        )

    # --------------------------------------------------------
    # TERMINAL TAB
    # --------------------------------------------------------

    def _build_terminal_tab(self):

        tab = self.tab_terminal

        tab.grid_columnconfigure(
            0,
            weight=1,
        )

        tab.grid_rowconfigure(
            0,
            weight=1,
        )

        self.terminal_text = ctk.CTkTextbox(
            tab,
            wrap="none",
            font=(
                "Consolas",
                10,
            ),
        )

        self.terminal_text.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=8,
            pady=8,
        )

        self.terminal_text.insert(
            "end",
            "GASPAR OS TERMINAL\n"
            f"VERSION: {VERSION}\n"
            f"CACHE: {CACHE_DIR}\n"
            "READY.\n\n",
        )

        self.terminal_text.configure(
            state="disabled"
        )

        self._button(
            tab,
            "LIMPIAR TERMINAL",
            self._clear_terminal,
        ).grid(
            row=1,
            column=0,
            sticky="ew",
            padx=8,
            pady=8,
        )

    def _clear_terminal(self):

        self.terminal_text.configure(
            state="normal"
        )

        self.terminal_text.delete(
            "1.0",
            "end",
        )

        self.terminal_text.configure(
            state="disabled"
        )

    def _poll_terminal(self):

        if not hasattr(
            self,
            "terminal_text",
        ):
            return

        while True:

            try:
                message = LOG_QUEUE.get_nowait()

            except queue.Empty:
                break

            self.terminal_text.configure(
                state="normal"
            )

            self.terminal_text.insert(
                "end",
                message + "\n",
            )

            self.terminal_text.see(
                "end"
            )

            self.terminal_text.configure(
                state="disabled"
            )

        self.root.after(
            150,
            self._poll_terminal,
        )

    # --------------------------------------------------------
    # FILES
    # --------------------------------------------------------

    def _select_input(self):

        path = filedialog.askopenfilename(
            title="Seleccionar Excel",
            filetypes=[
                ("Excel", "*.xlsx *.xlsm"),
                ("Todos", "*.*"),
            ],
        )

        if not path:
            return

        self.input_var.set(path)

        self.config.set(
            "input_path",
            path,
        )

        self._load_headers()

    def _load_headers(self):

        path = Path(
            self.input_var.get()
        )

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

            self.output_combo.configure(
                values=values
            )

            if self.output_field_var.get() not in values:

                self.output_field_var.set(
                    "Ninguno"
                )

            LOGGER.info(
                "ENCABEZADOS CARGADOS: %s",
                len(values) - 1,
            )

        except Exception as error:

            LOGGER.exception(
                "ERROR LEYENDO ENCABEZADOS"
            )

            messagebox.showerror(
                "Error",
                str(error),
            )

    # --------------------------------------------------------
    # GENERATION
    # --------------------------------------------------------

    def _generate(self):

        if self.running:
            return

        input_path = Path(
            self.input_var.get()
        )

        if not input_path.is_file():

            messagebox.showerror(
                "Excel",
                "Selecciona un Excel válido.",
            )

            return

        templates = [
            item
            for item in self.database.get_templates()
            if self.active_vars.get(
                item["id"],
                ctk.BooleanVar(value=False),
            ).get()
        ]

        if not templates:

            messagebox.showerror(
                "Plantillas",
                "Activa al menos una plantilla.",
            )

            return

        self._save_settings()

        self.running = True

        self.generate_button.configure(
            state="disabled",
            text="PROCESANDO...",
        )

        self.status_var.set(
            "Generación en progreso."
        )

        worker = threading.Thread(
            target=self._generation_worker,
            args=(input_path, templates),
            daemon=True,
        )

        worker.start()

    def _generation_worker(
        self,
        input_path,
        templates,
    ):

        try:

            result = self.service.execute(
                input_path,
                templates,
            )

            self.root.after(
                0,
                lambda: self._generation_success(result),
            )

        except Exception as error:

            LOGGER.exception(
                "ERROR EN GENERACIÓN"
            )

            save_error_logs(error)

            self.root.after(
                0,
                lambda error_text=str(error): self._generation_error(error_text)
            )

    def _generation_success(self, result):

        self.running = False

        self.generate_button.configure(
            state="normal",
            text="GENERAR EXCEL",
        )

        self.status_var.set(
            "Generación completada."
        )

        self._refresh_history()

        messagebox.showinfo(
            "Generación completada",
            (
                f"Filas de entrada: {result['input_rows']}\n"
                f"Notas generadas: {result['generated_notes']}\n"
                f"Filas sin notas: {result['skipped_rows']}\n\n"
                f"Archivo:\n{result['output_path']}"
            ),
        )

    def _generation_error(self, error):

        self.running = False

        self.generate_button.configure(
            state="normal",
            text="GENERAR EXCEL",
        )

        self.status_var.set(
            "Error durante la generación."
        )

        messagebox.showerror(
            "Error",
            error,
        )

    # --------------------------------------------------------
    # APPEARANCE
    # --------------------------------------------------------

    def _change_appearance(self, value):

        ctk.set_appearance_mode(value)

        self.config.set(
            "appearance",
            value,
        )

    # --------------------------------------------------------
    # CLOSE
    # --------------------------------------------------------

    def _on_close(self):

        if self.running:

            if not messagebox.askyesno(
                "Proceso activo",
                "Hay una generación en progreso. ¿Cerrar?",
            ):
                return

        try:
            self._save_settings()

        except Exception:
            LOGGER.exception(
                "ERROR GUARDANDO CONFIGURACIÓN"
            )

        self.root.destroy()


# ============================================================
# -- CLI
# ============================================================

def run_cli(args):

    service = GenerationService()

    if args.list_groups:

        for item in service.database.get_template_groups():
            print(f'{item["name"]} | {item["template_ids"]}')
        return 0

    if args.list_templates:

        for item in service.database.get_templates():

            print(
                f'{item["id"]} | '
                f'{item["name"]} | '
                f'{item["mode"]} | '
                f'{item["condition_column"]} | '
                f'ACTIVE={item["active"]}'
            )

        return 0

    if args.input:

        selected_templates = None
        if args.group:
            group = next(
                (item for item in service.database.get_template_groups()
                 if item["name"].casefold() == args.group.casefold()),
                None,
            )
            if group is None:
                raise ValueError(f"No existe el grupo: {args.group}")
            selected_ids = set(json.loads(group["template_ids"]))
            selected_templates = [
                item for item in service.database.get_templates()
                if item["id"] in selected_ids
            ]
        result = service.execute(
            input_path=args.input,
            templates=selected_templates,
            output_path=args.output,
        )

        print(
            json.dumps(
                {
                    "input_rows": result["input_rows"],
                    "generated_notes": result["generated_notes"],
                    "skipped_rows": result["skipped_rows"],
                    "output_path": str(result["output_path"]),
                },
                ensure_ascii=False,
                indent=4,
            )
        )

        return 0

    return None


def parse_arguments():

    parser = argparse.ArgumentParser(
        description=PROGRAM_NAME
    )

    parser.add_argument(
        "--input",
        help="Excel de entrada.",
    )

    parser.add_argument(
        "--output",
        help="Ruta completa del Excel de salida.",
    )

    parser.add_argument(
        "--list-templates",
        action="store_true",
        help="Mostrar plantillas guardadas.",
    )

    parser.add_argument(
        "--list-groups",
        action="store_true",
        help="Mostrar grupos / presets guardados.",
    )

    parser.add_argument(
        "--group",
        help="Ejecutar utilizando un grupo / preset guardado.",
    )

    return parser.parse_args()


# ============================================================
# -- ENTRY POINT
# ============================================================

def main():

    try:

        args = parse_arguments()

        cli_result = run_cli(args)

        if cli_result is not None:
            return cli_result

        root = ctk.CTk()

        NotesGeneratorApp(root)

        root.mainloop()

        return 0

    except Exception as error:

        LOGGER.exception(
            "ERROR FATAL"
        )

        save_error_logs(error)

        print(
            f"ERROR FATAL: {error}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":

    sys.exit(
        main()
    )
