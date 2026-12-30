
"""
=== GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN ===
PROGRAM: GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN
FILE: generador_notas_resultados_actualizado.py
VERSION: 1.8.0
STAGE: Experimental
AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
DESCRIPTION:
    Generador de notas de investigación desde un único Excel.
    Admite cinco plantillas simultáneas, reglas independientes por grupo
    y hasta tres grupos coincidentes por fila, además de dos modos de generación:
    1. Una nota por cada fila.
    2. Una nota cuando su columna condicionante contiene un valor.
    Incluye memoria SQLite, configuración JSON, GUI y CLI.
DATE: 2026-12-23

DEPENDENCIES:
    py -3.13 -m pip install customtkinter pandas openpyxl

CHANGELOG:
    1.8.0:
        - Pestañas en orden de trabajo y lista de requisitos antes de generar.
        - Vista previa sin escribir archivos (GUI y --dry-run).
        - Columnas del Excel en listas; abrir resultado al terminar.
        - Corregida la pérdida de casillas y plantillas sin refrescar en GRUPOS.
    1.7.0:
        - La pantalla GENERACIÓN presenta grupos disponibles en lugar de plantillas.
        - REGLAS DE GRUPOS incorpora un sidebar informativo de grupos.
        - GRUPOS incorpora paneles laterales de reglas y plantillas.
        - El sidebar de PLANTILLAS es redimensionable mediante separador.
    1.6.0:
        - La selección de plantillas dentro de cada grupo funciona como
          interruptor ON/OFF independiente por grupo.
        - Una plantilla apagada en un grupo queda excluida antes de validar,
          evaluar condiciones, resolver mergefields o generar notas.
        - Solo se validan las reglas y plantillas de grupos con plantillas ON.
        - Los grupos sin plantillas ON se omiten completamente.
    1.5.0:
        - Separadas la administración de grupos y la edición de reglas en tabs.
        - Orden de tabs: GENERACIÓN, REGLAS DE GRUPOS, GRUPOS, PLANTILLAS,
          SETTINGS, TERMINAL e HISTORIAL.
        - La administración de grupos conserva selección de plantillas,
          creación, edición y eliminación sin mezclar reglas.
    1.4.0:
        - Evaluación independiente de reglas por grupo.
        - Hasta tres grupos pueden coincidir y generar notas en una misma fila.
        - Cada grupo usa su primera regla coincidente; los demás grupos
          se evalúan independientemente y omiten la fila si no coinciden.
        - Métricas e historial contabilizan todos los grupos coincidentes.
    1.3.1:
        - Añadida la regla COLUMN_IS_NOT_EMPTY en GUI, SQLite y motor.
        - Migración automática del CHECK constraint sin perder reglas existentes.
    1.3.0:
        - Grupos de plantillas persistentes y reglas condicionales.
        - Reglas VALUE_EQUALS, COLUMN_EMPTY y VALUE_CONTAINS.
        - Prioridad determinista: primera coincidencia.
        - Evaluación opcional integrada en GUI y CLI.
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
VERSION = "1.8.0"

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

MAX_TEMPLATES = 5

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
        "group_rules_enabled": False,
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
                CREATE TABLE IF NOT EXISTS group_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    rule_type TEXT NOT NULL CHECK (rule_type IN
                        ('VALUE_EQUALS', 'COLUMN_EMPTY', 'COLUMN_IS_NOT_EMPTY', 'VALUE_CONTAINS')),
                    column_name TEXT NOT NULL,
                    match_value TEXT NOT NULL DEFAULT '',
                    group_id INTEGER NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 100,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(group_id) REFERENCES template_groups(id)
                        ON DELETE CASCADE
                )
            """)

            # Migrate existing databases whose CHECK constraint predates
            # COLUMN_IS_NOT_EMPTY. Existing rules and IDs are preserved.
            rule_table = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='group_rules'"
            ).fetchone()
            if rule_table and "COLUMN_IS_NOT_EMPTY" not in (rule_table["sql"] or ""):
                connection.execute("DROP INDEX IF EXISTS idx_group_rules_order")
                connection.execute("""
                    CREATE TABLE group_rules_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        rule_type TEXT NOT NULL CHECK (rule_type IN
                            ('VALUE_EQUALS', 'COLUMN_EMPTY', 'COLUMN_IS_NOT_EMPTY', 'VALUE_CONTAINS')),
                        column_name TEXT NOT NULL,
                        match_value TEXT NOT NULL DEFAULT '',
                        group_id INTEGER NOT NULL,
                        priority INTEGER NOT NULL DEFAULT 100,
                        active INTEGER NOT NULL DEFAULT 1,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        FOREIGN KEY(group_id) REFERENCES template_groups(id)
                            ON DELETE CASCADE
                    )
                """)
                connection.execute("""
                    INSERT INTO group_rules_new
                    SELECT id, name, rule_type, column_name, match_value, group_id,
                           priority, active, created_at, updated_at
                    FROM group_rules
                """)
                connection.execute("DROP TABLE group_rules")
                connection.execute("ALTER TABLE group_rules_new RENAME TO group_rules")

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_group_rules_order
                ON group_rules(active, priority, id)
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
                    status TEXT NOT NULL,
                    rules_used TEXT NOT NULL DEFAULT '[]',
                    rows_matched INTEGER NOT NULL DEFAULT 0,
                    rows_unmatched INTEGER NOT NULL DEFAULT 0,
                    groups_used TEXT NOT NULL DEFAULT '{}'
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

            history_columns = {
                row["name"] for row in connection.execute(
                    "PRAGMA table_info(execution_history)"
                )
            }
            history_migrations = {
                "rules_used": "ALTER TABLE execution_history ADD COLUMN rules_used TEXT NOT NULL DEFAULT '[]'",
                "rows_matched": "ALTER TABLE execution_history ADD COLUMN rows_matched INTEGER NOT NULL DEFAULT 0",
                "rows_unmatched": "ALTER TABLE execution_history ADD COLUMN rows_unmatched INTEGER NOT NULL DEFAULT 0",
                "groups_used": "ALTER TABLE execution_history ADD COLUMN groups_used TEXT NOT NULL DEFAULT '{}'",
            }
            for column, sql in history_migrations.items():
                if column not in history_columns:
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
                        "Máximo de cinco plantillas."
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

            group_rows = connection.execute(
                "SELECT id, template_ids FROM template_groups"
            ).fetchall()
            for group_row in group_rows:
                remaining = [
                    int(item) for item in json.loads(group_row["template_ids"])
                    if int(item) != int(template_id)
                ]
                if remaining:
                    connection.execute(
                        "UPDATE template_groups SET template_ids=?, updated_at=? WHERE id=?",
                        (json.dumps(remaining), datetime.now().isoformat(timespec="seconds"), group_row["id"]),
                    )
                else:
                    connection.execute(
                        "DELETE FROM template_groups WHERE id=?",
                        (group_row["id"],),
                    )

            connection.execute(
                "DELETE FROM templates WHERE id=?",
                (template_id,),
            )

    def get_groups(self):
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM template_groups ORDER BY name COLLATE NOCASE, id"
            ).fetchall()
        return [dict(row) for row in rows]

    def save_group(self, group_id, name, template_ids):
        name = str(name).strip()
        ids = sorted({int(value) for value in template_ids})
        if not name:
            raise ValueError("El grupo necesita un nombre.")
        if not ids:
            raise ValueError("Selecciona al menos una plantilla para el grupo.")
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            existing = {row[0] for row in connection.execute(
                "SELECT id FROM templates WHERE id IN (%s)" % ",".join("?" for _ in ids), ids
            )} if ids else set()
            if existing != set(ids):
                raise ValueError("Una o más plantillas seleccionadas ya no existen.")
            payload = json.dumps(ids)
            if group_id is None:
                cursor = connection.execute(
                    "INSERT INTO template_groups(name, template_ids, created_at, updated_at) VALUES(?,?,?,?)",
                    (name, payload, now, now),
                )
                return int(cursor.lastrowid)
            connection.execute(
                "UPDATE template_groups SET name=?, template_ids=?, updated_at=? WHERE id=?",
                (name, payload, now, group_id),
            )
        return group_id

    def delete_group(self, group_id):
        with self.connect() as connection:
            connection.execute("DELETE FROM template_groups WHERE id=?", (group_id,))

    def get_rules(self):
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT r.*, g.name AS group_name FROM group_rules r
                   JOIN template_groups g ON g.id=r.group_id
                   ORDER BY r.priority, r.id"""
            ).fetchall()
        return [dict(row) for row in rows]

    def save_rule(self, rule_id, name, rule_type, column_name, match_value, group_id, priority, active):
        allowed = {"VALUE_EQUALS", "COLUMN_EMPTY", "COLUMN_IS_NOT_EMPTY", "VALUE_CONTAINS"}
        if rule_type not in allowed:
            raise ValueError("Tipo de regla inválido.")
        name = str(name).strip()
        column_name = str(column_name).strip().strip("{}").upper()
        match_value = "" if rule_type in {"COLUMN_EMPTY", "COLUMN_IS_NOT_EMPTY"} else str(match_value).strip()
        if not name or not column_name:
            raise ValueError("Nombre y columna son obligatorios.")
        if rule_type not in {"COLUMN_EMPTY", "COLUMN_IS_NOT_EMPTY"} and not match_value:
            raise ValueError("Esta regla requiere un valor de comparación.")
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            if not connection.execute("SELECT 1 FROM template_groups WHERE id=?", (group_id,)).fetchone():
                raise ValueError("El grupo seleccionado no existe.")
            values = (name, rule_type, column_name, match_value, int(group_id), int(priority), int(active), now)
            if rule_id is None:
                cursor = connection.execute(
                    """INSERT INTO group_rules(name,rule_type,column_name,match_value,group_id,priority,active,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?)""", values[:-1] + (now, now)
                )
                return int(cursor.lastrowid)
            connection.execute(
                """UPDATE group_rules SET name=?,rule_type=?,column_name=?,match_value=?,group_id=?,
                   priority=?,active=?,updated_at=? WHERE id=?""", values + (rule_id,)
            )
        return rule_id

    def delete_rule(self, rule_id):
        with self.connect() as connection:
            connection.execute("DELETE FROM group_rules WHERE id=?", (rule_id,))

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
        rules_used=None,
        rows_matched=0,
        rows_unmatched=0,
        groups_used=None,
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
                    status,
                    rules_used,
                    rows_matched,
                    rows_unmatched,
                    groups_used
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    json.dumps(rules_used or [], ensure_ascii=False),
                    int(rows_matched),
                    int(rows_unmatched),
                    json.dumps(groups_used or {}, ensure_ascii=False),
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
# -- GROUP RULE ENGINE
# ============================================================

class GroupRuleEngine:
    """Evalúa reglas de forma independiente para cada grupo."""

    VALID_TYPES = {
        "VALUE_EQUALS",
        "COLUMN_EMPTY",
        "COLUMN_IS_NOT_EMPTY",
        "VALUE_CONTAINS",
    }
    MAX_MATCHED_GROUPS = 3

    @staticmethod
    def _comparison_text(value):
        return normalize_value(value).casefold()

    @classmethod
    def matches(cls, rule, row):
        rule_type = rule["rule_type"]
        if rule_type not in cls.VALID_TYPES:
            raise ValueError(f"Tipo de regla inválido: {rule_type}")
        column = str(rule["column_name"]).strip().strip("{}").upper()
        if column not in row.index:
            raise ValueError(f"La columna de regla {{{column}}} no existe en el Excel.")
        actual = row[column]
        if rule_type == "COLUMN_EMPTY":
            return is_empty(actual)
        if rule_type == "COLUMN_IS_NOT_EMPTY":
            return not is_empty(actual)
        expected = cls._comparison_text(rule.get("match_value", ""))
        actual_text = cls._comparison_text(actual)
        if rule_type == "VALUE_EQUALS":
            return actual_text == expected
        return expected in actual_text

    @classmethod
    def resolve_all(cls, rules, row):
        """Devuelve hasta tres grupos distintos que coincidan con sus reglas.

        Dentro de cada grupo gana su primera regla activa por prioridad e ID.
        La evaluación de un grupo nunca impide evaluar los demás.
        """
        ordered = sorted(
            (item for item in rules if bool(item.get("active"))),
            key=lambda item: (int(item.get("priority", 100)), int(item["id"])),
        )
        matches = []
        resolved_group_ids = set()
        for rule in ordered:
            group_id = int(rule["group_id"])
            if group_id in resolved_group_ids:
                continue
            if cls.matches(rule, row):
                matches.append(rule)
                resolved_group_ids.add(group_id)
                if len(matches) == cls.MAX_MATCHED_GROUPS:
                    break
        return matches

    @classmethod
    def resolve(cls, rules, row):
        """Compatibilidad: devuelve la primera coincidencia global."""
        matches = cls.resolve_all(rules, row)
        return matches[0] if matches else None


# ============================================================
# -- GENERATION ENGINE
# ============================================================

def build_notes(
    source_frame,
    case_template,
    templates,
    group_rules=None,
    groups=None,
    use_group_rules=False,
):

    source_frame = normalize_columns(
        source_frame
    )

    if source_frame.empty:
        raise ValueError(
            "El Excel no contiene registros."
        )

    group_rules = group_rules or []
    groups = groups or []
    groups_by_id = {int(item["id"]): item for item in groups}
    templates_by_id = {int(item["id"]): item for item in templates}

    if use_group_rules:
        # template_ids is the per-group ON/OFF switch. Only IDs stored in a
        # group's list are ON; every other template is invisible to that group.
        enabled_templates_by_group = {}
        eligible_group_ids = set()
        validation_templates = {}
        for group in groups:
            try:
                member_ids = json.loads(group["template_ids"])
            except (TypeError, json.JSONDecodeError) as error:
                raise ValueError(
                    f"El grupo {group['name']} tiene una lista de plantillas inválida."
                ) from error
            enabled = []
            for member_id in member_ids:
                template_id = int(member_id)
                if template_id not in templates_by_id:
                    raise ValueError(
                        f"El grupo {group['name']} contiene una plantilla eliminada."
                    )
                enabled.append(templates_by_id[template_id])
                validation_templates[template_id] = templates_by_id[template_id]
            enabled_templates_by_group[int(group["id"])] = enabled
            if enabled:
                eligible_group_ids.add(int(group["id"]))

        if not validation_templates:
            raise ValueError(
                "Ningún grupo tiene plantillas activadas. Entra en GRUPOS y "
                "activa al menos una plantilla dentro de un grupo."
            )

        # Do not inspect rules for groups with no enabled templates.
        group_rules = [
            rule for rule in group_rules
            if int(rule["group_id"]) in eligible_group_ids
        ]
        for rule in group_rules:
            column = str(rule["column_name"]).strip().strip("{}").upper()
            if column not in source_frame.columns:
                raise ValueError(
                    f"La columna de regla {{{column}}} no existe en el Excel."
                )
        validate_configuration(
            source_frame, case_template, list(validation_templates.values())
        )
    else:
        enabled_templates_by_group = {}
        validate_configuration(source_frame, case_template, templates)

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
        row_template_sets = [("MANUAL", templates)]
        matched_rules = []

        if use_group_rules:
            row_template_sets = []
            matched_rules = GroupRuleEngine.resolve_all(group_rules, row)
            for matched_rule in matched_rules:
                selected_group = groups_by_id[int(matched_rule["group_id"])]
                # Only ON templates are materialized for this group. OFF
                # templates are not validated, inspected, or rendered.
                group_templates = enabled_templates_by_group.get(
                    int(selected_group["id"]), []
                )
                if not group_templates:
                    continue
                group_templates.sort(
                    key=lambda item: (int(item.get("position", 0)), int(item["id"]))
                )
                row_template_sets.append((selected_group["name"], group_templates))
            LOGGER.info(
                "ROW %s/%s | GRUPOS COINCIDENTES=%s | %s",
                row_number,
                total_rows,
                len(matched_rules),
                ", ".join(item["name"] for item in matched_rules) or "NINGUNO",
            )

        for group_name, row_templates in row_template_sets:
            for template in row_templates:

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
        selected_group_ids=None,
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

        all_templates = self.database.get_templates()
        use_group_rules = bool(self.config.get("group_rules_enabled", False))
        groups = self.database.get_groups() if use_group_rules else []
        group_rules = self.database.get_rules() if use_group_rules else []
        if use_group_rules and selected_group_ids is not None:
            selected_ids = {int(item) for item in selected_group_ids}
            groups = [item for item in groups if int(item["id"]) in selected_ids]
            group_rules = [item for item in group_rules if int(item["group_id"]) in selected_ids]
            if not groups:
                raise ValueError("Selecciona al menos un grupo disponible.")

        if use_group_rules:
            # Los grupos controlan qué plantillas aplican por fila;
            # no dependen de la selección manual de la pantalla principal.
            templates = all_templates
        elif templates is None:
            templates = [item for item in all_templates if item["active"]]

        if not templates:
            raise ValueError("No hay plantillas disponibles para generar notas.")
        if use_group_rules and not any(bool(rule["active"]) for rule in group_rules):
            raise ValueError("La evaluación por reglas está activada, pero no hay reglas activas.")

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
            self.config.get("case_template", DEFAULT_CASE_TEMPLATE),
            templates,
            group_rules=group_rules,
            groups=groups,
            use_group_rules=use_group_rules,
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

        rules_used = []
        rows_matched = 0
        rows_unmatched = 0
        groups_used = {}
        if use_group_rules:
            rules_used = [
                {"id": item["id"], "name": item["name"], "priority": item["priority"]}
                for item in group_rules if bool(item["active"])
            ]
            for _, source_row in normalized.iterrows():
                matched = GroupRuleEngine.resolve_all(group_rules, source_row)
                if not matched:
                    rows_unmatched += 1
                else:
                    rows_matched += 1
                    for matched_rule in matched:
                        group_name = matched_rule["group_name"]
                        groups_used[group_name] = groups_used.get(group_name, 0) + 1

        self.database.save_history(
            input_file=input_path,
            output_file=output_path,
            input_rows=len(source_frame),
            generated_notes=len(notes),
            skipped_rows=skipped,
            active_templates=active_names,
            mode_summary=mode_summary,
            rules_used=rules_used,
            rows_matched=rows_matched,
            rows_unmatched=rows_unmatched,
            groups_used=groups_used,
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
            "group_rules_enabled": use_group_rules,
            "active_rules": sum(bool(item["active"]) for item in group_rules),
        }


def _preview(self, input_path, selected_group_ids=None):
    """Calcula las notas sin escribir Excel ni historial."""
    use_rules = bool(self.config.get("group_rules_enabled", False))
    templates = self.database.get_templates()
    groups = self.database.get_groups()
    rules = self.database.get_rules()
    if selected_group_ids is not None:
        groups = [g for g in groups if g["id"] in selected_group_ids]
        rules = [r for r in rules if r["group_id"] in selected_group_ids]
    if not use_rules:
        templates = [t for t in templates if t["active"]]
    frame = pd.read_excel(input_path, dtype=object)
    notes, skipped = build_notes(
        frame, self.config.get("case_template", DEFAULT_CASE_TEMPLATE), templates,
        group_rules=rules, groups=groups, use_group_rules=use_rules)
    return notes, skipped, len(frame)


GenerationService.preview = _preview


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

        # Tabs are intentionally ordered to match the requested workflow.
        names = ["▶ GENERAR", "1 · PLANTILLAS", "2 · GRUPOS", "3 · REGLAS",
                 "AJUSTES", "HISTORIAL", "TERMINAL"]
        (self.tab_generate, self.tab_templates, self.tab_groups,
         self.tab_group_rules, self.tab_settings, self.tab_history,
         self.tab_terminal) = [self.notebook.add(name) for name in names]
        self.notebook.configure(command=self._refresh_active_checkboxes)

        self._build_generate_tab()
        self._build_group_rules_tab()
        self._build_groups_tab()
        self._build_templates_tab()
        self._build_settings_tab()
        self._build_terminal_tab()
        self._build_history_tab()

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
        self.tab_generate.grid_columnconfigure(0, weight=1)
        self.tab_generate.grid_rowconfigure(0, weight=1)
        body = ctk.CTkScrollableFrame(self.tab_generate, fg_color="transparent")
        body.grid(row=0, column=0, sticky="nsew")
        body.grid_columnconfigure((0, 1), weight=1, uniform="col")

        self.input_var = ctk.StringVar(value=self.config.get("input_path", ""))
        self.case_var = ctk.StringVar(value=self.config.get("case_template", DEFAULT_CASE_TEMPLATE))
        self.output_field_var = ctk.StringVar(value=self.config.get("output_field", "Ninguno"))
        self.group_generation_vars = {}

        def card(title, row, column, span=1):
            frame = ctk.CTkFrame(body, corner_radius=8)
            frame.grid(row=row, column=column, columnspan=span, sticky="nsew", padx=6, pady=6)
            frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(frame, text=title, font=(FONT_FAMILY, 12, "bold")).grid(
                row=0, column=0, sticky="w", padx=12, pady=(10, 4))
            return frame

        source = card("ARCHIVO DE ENTRADA", 0, 0, 2)
        entry = self._entry(source, self.input_var, 1)
        entry.bind("<Return>", lambda _e: self._load_headers())
        entry.bind("<FocusOut>", lambda _e: self._load_headers())
        self._button(source, "SELECCIONAR EXCEL", self._select_input, width=160).grid(row=1, column=1, padx=10)
        self._label(source, "Columna Caso ID (plantilla)", 2)
        self._entry(source, self.case_var, 3)
        self._label(source, "Campo para el nombre del archivo", 4)
        self.output_combo = ctk.CTkComboBox(source, variable=self.output_field_var,
                                            values=["Ninguno"], state="readonly")
        self.output_combo.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 10))

        self.active_frame = card("GRUPOS A GENERAR", 1, 0)
        self.check_frame = card("¿LISTO PARA GENERAR?", 1, 1)

        result = card("VISTA PREVIA", 2, 0, 2)
        self.preview_box = ctk.CTkTextbox(result, height=150, wrap="word")
        self.preview_box.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        self._show_preview("Pulsa VISTA PREVIA para revisar las notas sin crear archivos.")

        actions = ctk.CTkFrame(self.tab_generate, fg_color="transparent")
        actions.grid(row=1, column=0, sticky="ew", padx=6, pady=6)
        actions.grid_columnconfigure(1, weight=1)
        self.preview_button = self._button(actions, "VISTA PREVIA", self._preview, width=180, height=43)
        self.preview_button.grid(row=0, column=0, padx=(0, 8))
        self.generate_button = self._button(actions, "GENERAR EXCEL", self._generate, height=43,
                                            fg_color=COLORS["success"], font=(FONT_FAMILY, 13, "bold"))
        self.generate_button.grid(row=0, column=1, sticky="ew")

    def _refresh_active_checkboxes(self):
        """Repinta los grupos conservando la selección del usuario."""
        if not hasattr(self, "active_frame"):
            return
        previous = {key: var.get() for key, var in self.group_generation_vars.items()}
        for widget in self.active_frame.grid_slaves():
            if int(widget.grid_info()["row"]) > 0:
                widget.destroy()
        self.group_generation_vars = {}
        for index, group in enumerate(self.database.get_groups(), start=1):
            count = len(json.loads(group["template_ids"]))
            key = int(group["id"])
            var = ctk.BooleanVar(value=previous.get(key, count > 0))
            self.group_generation_vars[key] = var
            ctk.CTkCheckBox(self.active_frame, text=f'{group["name"]}  ·  {count} plantillas',
                            variable=var, command=self._refresh_checklist,
                            state="normal" if count else "disabled").grid(
                row=index, column=0, sticky="w", padx=12, pady=4)
        self._refresh_checklist()

    def _checks(self):
        """Devuelve (cumplido, texto, pestaña donde se corrige)."""
        selected = {k for k, v in self.group_generation_vars.items() if v.get()}
        rules = [r for r in self.database.get_rules()
                 if r["active"] and int(r["group_id"]) in selected]
        missing = sorted({r["column_name"] for r in rules} - set(self.available_headers))
        checks = [
            (Path(self.input_var.get()).is_file(), "Excel seleccionado", None),
            (bool(selected), "Al menos un grupo marcado", "2 · GRUPOS"),
            (bool(rules), "Reglas activas en los grupos marcados", "3 · REGLAS"),
            (bool(self.config.get("group_rules_enabled", False)),
             "Asignación por reglas activada", "3 · REGLAS"),
        ]
        if self.available_headers and missing:
            checks.append((False, "Faltan columnas: " + ", ".join(missing), "3 · REGLAS"))
        return checks

    def _refresh_checklist(self):
        for widget in self.check_frame.grid_slaves():
            if int(widget.grid_info()["row"]) > 0:
                widget.destroy()
        checks = self._checks()
        for index, (ok, text, tab) in enumerate(checks, start=1):
            ctk.CTkLabel(self.check_frame, text=("✓  " if ok else "✗  ") + text,
                         text_color=COLORS["success" if ok else "danger"],
                         wraplength=330, justify="left").grid(
                row=index, column=0, sticky="w", padx=12, pady=3)
            if not ok and tab:
                self._button(self.check_frame, "IR", lambda t=tab: self._go(t),
                             width=45, height=24).grid(row=index, column=1, padx=8)
        state = "normal" if all(c[0] for c in checks) and not self.running else "disabled"
        self.generate_button.configure(state=state)
        self.preview_button.configure(state=state)

    def _go(self, tab):
        self.notebook.set(tab)

    def _show_preview(self, text):
        self.preview_box.configure(state="normal")
        self.preview_box.delete("1.0", "end")
        self.preview_box.insert("1.0", text)
        self.preview_box.configure(state="disabled")

    def _selected_groups(self):
        return [k for k, v in self.group_generation_vars.items() if v.get()]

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

    def _resize_template_sidebar(self, event):
        """Ajusta el ancho del panel lateral de plantillas al arrastrar el separador."""
        try:
            requested_width = max(190, min(520, event.x_root - self.template_list.winfo_rootx()))
            self.template_list.configure(width=requested_width)
            self.tab_templates.grid_columnconfigure(0, minsize=requested_width)
        except Exception:
            LOGGER.exception("ERROR REDIMENSIONANDO SIDEBAR DE PLANTILLAS")

    # --------------------------------------------------------
    # TEMPLATE TAB
    # --------------------------------------------------------

    def _build_templates_tab(self):

        tab = self.tab_templates

        tab.grid_columnconfigure(0, weight=0, minsize=240)
        tab.grid_columnconfigure(1, weight=0, minsize=7)
        tab.grid_columnconfigure(2, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        self.template_list = ctk.CTkScrollableFrame(
            tab,
            width=300,
        )

        self.template_list.grid(
            row=0,
            column=0,
            rowspan=2,
            sticky="nsew",
            padx=(5, 12),
            pady=5,
        )

        self.template_sidebar_grip = ctk.CTkFrame(
            tab,
            width=7,
            corner_radius=3,
            fg_color=("#C7D0D9", "#465564"),
            cursor="sb_h_double_arrow",
        )
        self.template_sidebar_grip.grid(
            row=0, column=1, rowspan=2, sticky="ns", pady=8
        )
        self.template_sidebar_grip.bind("<B1-Motion>", self._resize_template_sidebar)

        editor = ctk.CTkFrame(
            tab,
            fg_color="transparent",
        )

        editor.grid(
            row=0,
            column=2,
            rowspan=2,
            sticky="nsew",
            padx=5,
            pady=5,
        )

        editor.grid_columnconfigure(
            0,
            weight=1,
        )

        editor.grid_rowconfigure(
            8,
            weight=1,
        )

        self.template_name_var = ctk.StringVar()
        self.template_type_var = ctk.StringVar()

        self.template_mode_var = ctk.StringVar(
            value="ALL"
        )

        self.condition_column_var = ctk.StringVar()

        self.template_active_var = ctk.BooleanVar(
            value=True
        )

        self._label(
            editor,
            "NOMBRE DE PLANTILLA",
            0,
        )

        self._entry(
            editor,
            self.template_name_var,
            0,
            0,
        )

        self._label(
            editor,
            "VALOR DE LA COLUMNA TIPO",
            1,
        )

        self._entry(
            editor,
            self.template_type_var,
            1,
            0,
        )

        self._label(
            editor,
            "MODO DE GENERACIÓN",
            2,
        )

        mode_frame = ctk.CTkFrame(
            editor,
            fg_color="transparent",
        )

        mode_frame.grid(
            row=3,
            column=0,
            sticky="ew",
            padx=8,
        )

        ctk.CTkRadioButton(
            mode_frame,
            text="MODO 1 | TODAS LAS FILAS",
            variable=self.template_mode_var,
            value="ALL",
            command=self._update_mode_controls,
        ).pack(
            anchor="w",
            pady=4,
        )

        ctk.CTkRadioButton(
            mode_frame,
            text="MODO 2 | CONDICIÓN",
            variable=self.template_mode_var,
            value="CONDITION",
            command=self._update_mode_controls,
        ).pack(
            anchor="w",
            pady=4,
        )

        self._label(
            editor,
            "COLUMNA: {MERGEFIELD}",
            4,
        )

        self.condition_entry = ctk.CTkComboBox(editor, variable=self.condition_column_var, values=[""])
        self.condition_entry.grid(row=5, column=0, sticky="ew", padx=8)

        self.condition_help = ctk.CTkLabel(
            editor,
            text=(
                "Escribe el encabezado entre llaves. "
                "Ejemplo: {TELEFONO}"
            ),
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
        )

        self.condition_help.grid(
            row=6,
            column=0,
            sticky="w",
            padx=8,
        )

        self._label(
            editor,
            "PLANTILLA DE COMENTARIOS",
            7,
        )

        self.template_comments = ctk.CTkTextbox(
            editor,
            height=190,
            wrap="word",
            undo=True,
        )

        self.template_comments.grid(
            row=8,
            column=0,
            sticky="nsew",
            padx=8,
            pady=5,
        )

        ctk.CTkCheckBox(
            editor,
            text="PLANTILLA ACTIVA",
            variable=self.template_active_var,
        ).grid(
            row=9,
            column=0,
            sticky="w",
            padx=8,
            pady=5,
        )

        buttons = ctk.CTkFrame(
            editor,
            fg_color="transparent",
        )

        buttons.grid(
            row=10,
            column=0,
            sticky="ew",
            padx=8,
            pady=10,
        )

        self._button(
            buttons,
            "NUEVA",
            self._new_template,
            width=90,
        ).pack(
            side="left",
            padx=(0, 6),
        )

        self._button(
            buttons,
            "GUARDAR",
            self._save_template,
            width=100,
        ).pack(
            side="left",
            padx=6,
        )

        self._button(
            buttons,
            "ELIMINAR",
            self._delete_template,
            width=100,
            fg_color=COLORS["danger"],
            hover_color="#A52E2E",
        ).pack(
            side="left",
            padx=6,
        )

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

        self._refresh_groups_and_rules()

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
                    f'REGLAS: {item.get("rules_used", "[]")}\n'
                    f'FILAS CON GRUPO: {item.get("rows_matched", 0)} | SIN GRUPO: {item.get("rows_unmatched", 0)}\n'
                    f'GRUPOS: {item.get("groups_used", "{}")}\n'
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

        path = Path(self.input_var.get())

        if not path.is_file():
            self.available_headers = []
            self._refresh_checklist()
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

            fields = ["{" + name + "}" for name in self.available_headers] or [""]
            self.condition_entry.configure(values=fields)
            self.rule_column_combo.configure(values=fields)
            self._refresh_checklist()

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
        self._start(preview=False)

    def _preview(self):
        self._start(preview=True)

    def _start(self, preview):
        if self.running:
            return
        self._load_headers()
        if not all(check[0] for check in self._checks()):
            return
        self._save_settings()
        self.running = True
        self._refresh_checklist()
        self.status_var.set("Calculando vista previa..." if preview else "Generación en progreso.")
        args = (Path(self.input_var.get()), self._selected_groups(), preview)
        threading.Thread(target=self._generation_worker, args=args, daemon=True).start()

    def _generation_worker(self, input_path, group_ids, preview):
        try:
            if preview:
                result = self.service.preview(input_path, group_ids)
                done = self._preview_success
            else:
                result = self.service.execute(input_path, selected_group_ids=group_ids)
                done = self._generation_success
            self.root.after(0, lambda: done(result))
        except Exception as error:
            LOGGER.exception("ERROR EN GENERACIÓN")
            save_error_logs(error)
            self.root.after(0, lambda message=str(error): self._generation_error(message))

    def _finish(self, status):
        self.running = False
        self.status_var.set(status)
        self._refresh_checklist()

    def _preview_success(self, result):
        notes, skipped, rows = result
        text = f"{rows} filas  →  {len(notes)} notas  ·  {skipped} filas sin notas\n\n"
        for _, note in notes.head(5).iterrows():
            text += f'{note["Caso ID"]} | {note["Tipo"]}\n{note["Comentarios"]}\n\n'
        self._show_preview(text)
        self._finish("Vista previa lista. No se creó ningún archivo.")

    def _generation_success(self, result):
        self._finish("Generación completada.")
        self._refresh_history()
        path = Path(result["output_path"])
        self._show_preview(f'{result["generated_notes"]} notas de {result["input_rows"]} filas '
                           f'({result["skipped_rows"]} sin notas)\n{path}')
        if hasattr(os, "startfile") and messagebox.askyesno(
                "Generación completada", "¿Abrir el Excel generado?"):
            os.startfile(path)

    def _generation_error(self, error):
        self._finish("Error durante la generación.")
        self._show_preview("No se pudo completar:\n" + error)
        messagebox.showerror("Error", error)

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


    # --------------------------------------------------------
    # GROUPS TAB
    # --------------------------------------------------------

    def _build_groups_tab(self):
        tab = self.tab_groups
        tab.grid_columnconfigure(0, weight=0, minsize=205)
        tab.grid_columnconfigure(1, weight=3)
        tab.grid_columnconfigure(2, weight=0, minsize=230)
        tab.grid_rowconfigure(0, weight=1)

        groups_panel = ctk.CTkFrame(tab, corner_radius=8)
        groups_panel.grid(row=0, column=0, sticky="nsew", padx=7, pady=7)
        groups_panel.grid_columnconfigure(0, weight=1)
        groups_panel.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            groups_panel,
            text="GRUPOS GUARDADOS",
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=8)

        self.groups_list = ctk.CTkScrollableFrame(groups_panel, height=300)
        self.groups_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=5)

        group_editor = ctk.CTkFrame(groups_panel, fg_color="transparent")
        group_editor.grid(row=2, column=0, sticky="ew", padx=8, pady=8)
        group_editor.grid_columnconfigure(0, weight=1)

        self.group_name_var = ctk.StringVar()
        ctk.CTkLabel(
            group_editor,
            text="NOMBRE DEL GRUPO",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkEntry(
            group_editor,
            textvariable=self.group_name_var,
            height=32,
            placeholder_text="Ej. INVESTIGACIONES CON TELÉFONO",
        ).grid(row=1, column=0, sticky="ew", pady=(4, 10))

        ctk.CTkLabel(
            group_editor,
            text="PLANTILLAS INCLUIDAS",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=2, column=0, sticky="w")
        ctk.CTkLabel(
            group_editor,
            text="Cada casilla es un interruptor independiente para este grupo: ON = la genera; OFF = el grupo no la valida, no revisa sus columnas ni mergefields y no la procesa.",
            text_color=COLORS["muted"],
            wraplength=360,
            justify="left",
        ).grid(row=3, column=0, sticky="w", pady=(2, 5))

        self.group_template_frame = ctk.CTkFrame(
            group_editor,
            fg_color="transparent",
        )
        self.group_template_frame.grid(row=4, column=0, sticky="ew")
        self.group_template_vars = {}

        group_buttons = ctk.CTkFrame(group_editor, fg_color="transparent")
        group_buttons.grid(row=5, column=0, sticky="ew", pady=(10, 2))
        self._button(group_buttons, "NUEVO", self._new_group, width=82).pack(side="left", padx=(0, 5))
        self._button(group_buttons, "GUARDAR", self._save_group, width=92).pack(side="left", padx=5)
        self._button(
            group_buttons,
            "ELIMINAR",
            self._delete_group,
            width=92,
            fg_color=COLORS["danger"],
        ).pack(side="left", padx=5)

        info_panel = ctk.CTkFrame(tab, corner_radius=8)
        info_panel.grid(row=0, column=1, sticky="nsew", padx=7, pady=7)
        info_panel.grid_columnconfigure(0, weight=1)
        info_panel.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(
            info_panel,
            text="REGLAS DEL GRUPO",
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 7))
        ctk.CTkLabel(
            info_panel,
            text=(
                "Un grupo es un conjunto guardado de plantillas. Las reglas se "
                "configuran por separado en la pestaña REGLAS DE GRUPOS.\n\n"
                "Cada casilla de PLANTILLAS INCLUIDAS es un interruptor ON/OFF "
                "propio del grupo. Una plantilla OFF es completamente invisible "
                "para ese grupo: no se valida, no se inspeccionan sus mergefields "
                "ni su columna condicionante y no genera notas. La misma plantilla "
                "puede estar ON en un grupo y OFF en otro.\n\n"
                "Cuando una regla coincide, el grupo procesa únicamente sus "
                "plantillas ON. Si ninguna regla coincide, el grupo ignora la fila.\n\n"
                "Hasta tres grupos distintos pueden coincidir y generar notas "
                "para una misma fila del Excel."
            ),
            justify="left",
            anchor="nw",
            wraplength=560,
            text_color=COLORS["muted"],
        ).grid(row=1, column=0, sticky="new", padx=12, pady=5)

        ctk.CTkLabel(
            info_panel,
            text="REGLAS ASOCIADAS",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=2, column=0, sticky="w", padx=10, pady=(8, 3))
        self.group_rules_sidebar = ctk.CTkScrollableFrame(info_panel, height=150)
        self.group_rules_sidebar.grid(row=3, column=0, sticky="nsew", padx=7, pady=4)
        ctk.CTkLabel(
            info_panel,
            text="PLANTILLAS DISPONIBLES",
            font=(FONT_FAMILY, 10, "bold"),
        ).grid(row=4, column=0, sticky="w", padx=10, pady=(8, 3))
        self.group_templates_sidebar = ctk.CTkScrollableFrame(info_panel, height=170)
        self.group_templates_sidebar.grid(row=5, column=0, sticky="nsew", padx=7, pady=4)

        self.selected_group_id = None
        self._refresh_groups_and_rules()

    # --------------------------------------------------------
    # GROUP RULES TAB
    # --------------------------------------------------------

    def _build_group_rules_tab(self):
        tab = self.tab_group_rules
        tab.grid_columnconfigure(0, weight=0, minsize=210)
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        groups_sidebar = ctk.CTkFrame(tab, corner_radius=8)
        groups_sidebar.grid(row=0, column=0, sticky="nsew", padx=(7, 5), pady=7)
        groups_sidebar.grid_columnconfigure(0, weight=1)
        groups_sidebar.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            groups_sidebar,
            text="GRUPOS DISPONIBLES",
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=9)
        self.rules_groups_sidebar = ctk.CTkScrollableFrame(groups_sidebar, width=190)
        self.rules_groups_sidebar.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)

        rules_content = ctk.CTkFrame(tab, fg_color="transparent")
        rules_content.grid(row=0, column=1, sticky="nsew")
        rules_content.grid_columnconfigure(0, weight=1)
        rules_content.grid_rowconfigure(2, weight=1)

        self.rules_enabled_var = ctk.BooleanVar(
            value=bool(self.config.get("group_rules_enabled", False))
        )
        ctk.CTkCheckBox(
            tab,
            text="ACTIVAR ASIGNACIÓN AUTOMÁTICA DE GRUPOS POR REGLAS",
            variable=self.rules_enabled_var,
            command=self._toggle_group_rules,
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(8, 8))

        ctk.CTkLabel(
            rules_content,
            text=(
                "Cada grupo se evalúa independientemente. Dentro de cada grupo, "
                "la primera regla coincidente por prioridad lo activa. Si ninguna "
                "regla coincide, ese grupo omite la fila. Hasta tres grupos "
                "distintos pueden generar notas para la misma fila."
            ),
            text_color=COLORS["muted"],
            justify="left",
            wraplength=900,
        ).grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 8))

        rules_panel = ctk.CTkFrame(rules_content, corner_radius=8)
        rules_panel.grid(row=2, column=0, sticky="nsew", padx=7, pady=7)
        rules_panel.grid_columnconfigure(0, weight=1)
        rules_panel.grid_rowconfigure(0, weight=1)

        self.rules_list = ctk.CTkScrollableFrame(rules_panel, height=220)
        self.rules_list.grid(row=0, column=0, sticky="nsew", padx=8, pady=7)

        rule_editor = ctk.CTkFrame(rules_panel, fg_color="transparent")
        rule_editor.grid(row=1, column=0, sticky="ew", padx=8, pady=8)
        rule_editor.grid_columnconfigure(1, weight=1)

        self.rule_name_var = ctk.StringVar()
        self.rule_type_var = ctk.StringVar(value="VALUE_EQUALS")
        self.rule_column_var = ctk.StringVar()
        self.rule_value_var = ctk.StringVar()
        self.rule_group_var = ctk.StringVar()
        self.rule_priority_var = ctk.StringVar(value="100")
        self.rule_active_var = ctk.BooleanVar(value=True)
        self.selected_rule_id = None

        fields = [
            ("NOMBRE DE LA REGLA", self.rule_name_var),
            ("COLUMNA {MERGEFIELD}", self.rule_column_var),
            ("VALOR DE COMPARACIÓN", self.rule_value_var),
            ("PRIORIDAD (MENOR = PRIMERO)", self.rule_priority_var),
        ]
        for index, (label, variable) in enumerate(fields):
            ctk.CTkLabel(rule_editor, text=label).grid(
                row=index, column=0, sticky="w", padx=4, pady=3
            )
            if variable is self.rule_column_var:
                entry = self.rule_column_combo = ctk.CTkComboBox(rule_editor, variable=variable, values=[""])
            else:
                entry = ctk.CTkEntry(rule_editor, textvariable=variable, height=30)
            entry.grid(row=index, column=1, sticky="ew", padx=4, pady=3)
            if label == "VALOR DE COMPARACIÓN":
                self.rule_value_entry = entry

        ctk.CTkLabel(rule_editor, text="TIPO DE REGLA").grid(
            row=4, column=0, sticky="w", padx=4, pady=3
        )
        self.rule_type_menu = ctk.CTkOptionMenu(
            rule_editor,
            variable=self.rule_type_var,
            values=[
                "VALUE_EQUALS",
                "VALUE_CONTAINS",
                "COLUMN_EMPTY",
                "COLUMN_IS_NOT_EMPTY",
            ],
            command=self._rule_type_changed,
            width=220,
        )
        self.rule_type_menu.grid(row=4, column=1, sticky="w", padx=4, pady=3)

        ctk.CTkLabel(rule_editor, text="GRUPO DESTINO").grid(
            row=5, column=0, sticky="w", padx=4, pady=3
        )
        self.rule_group_menu = ctk.CTkOptionMenu(
            rule_editor,
            variable=self.rule_group_var,
            values=["(sin grupos)"],
            width=260,
        )
        self.rule_group_menu.grid(row=5, column=1, sticky="w", padx=4, pady=3)

        ctk.CTkCheckBox(
            rule_editor,
            text="REGLA ACTIVA",
            variable=self.rule_active_var,
        ).grid(row=6, column=1, sticky="w", padx=4, pady=3)

        rule_buttons = ctk.CTkFrame(rule_editor, fg_color="transparent")
        rule_buttons.grid(row=7, column=0, columnspan=2, sticky="ew", pady=6)
        self._button(rule_buttons, "NUEVA REGLA", self._new_rule, width=110).pack(side="left", padx=4)
        self._button(rule_buttons, "GUARDAR REGLA", self._save_rule, width=130).pack(side="left", padx=4)
        self._button(
            rule_buttons,
            "ELIMINAR REGLA",
            self._delete_rule,
            width=130,
            fg_color=COLORS["danger"],
        ).pack(side="left", padx=4)

        self._refresh_groups_and_rules()
        self._rule_type_changed()

    def _toggle_group_rules(self):
        self.config.set(
            "group_rules_enabled",
            bool(self.rules_enabled_var.get()),
        )
        self.status_var.set(
            "Asignación automática por reglas "
            + ("activada." if self.rules_enabled_var.get() else "desactivada.")
        )
        self._refresh_active_checkboxes()

    def _rebuild_group_widgets(self):
        groups = self.database.get_groups()
        templates = self.database.get_templates()

        if hasattr(self, "groups_list"):
            for widget in self.groups_list.winfo_children():
                widget.destroy()
            for widget in self.group_template_frame.winfo_children():
                widget.destroy()
            self.group_template_vars.clear()

            for group in groups:
                ctk.CTkButton(
                    self.groups_list,
                    text=group["name"],
                    anchor="w",
                    height=30,
                    fg_color="transparent",
                    text_color=(COLORS["primary"], "#E6EDF4"),
                    command=lambda item=group: self._select_group(item),
                ).pack(fill="x", padx=2, pady=2)

            for item in templates:
                variable = ctk.BooleanVar(value=False)
                self.group_template_vars[int(item["id"])] = variable
                ctk.CTkCheckBox(
                    self.group_template_frame,
                    text=item["name"],
                    variable=variable,
                    font=(FONT_FAMILY, 10),
                ).pack(anchor="w", pady=2)

        if hasattr(self, "rules_groups_sidebar"):
            for widget in self.rules_groups_sidebar.winfo_children():
                widget.destroy()
            for group in groups:
                ctk.CTkLabel(
                    self.rules_groups_sidebar,
                    text=group["name"],
                    anchor="w",
                    justify="left",
                    wraplength=170,
                ).pack(fill="x", padx=5, pady=5)

        if hasattr(self, "group_templates_sidebar"):
            for widget in self.group_templates_sidebar.winfo_children():
                widget.destroy()
            for template in templates:
                ctk.CTkLabel(
                    self.group_templates_sidebar,
                    text=template["name"],
                    anchor="w",
                    justify="left",
                    wraplength=200,
                ).pack(fill="x", padx=5, pady=4)

        if hasattr(self, "rules_list"):
            for widget in self.rules_list.winfo_children():
                widget.destroy()

            group_values = [
                f'{item["id"]} | {item["name"]}' for item in groups
            ] or ["(sin grupos)"]
            self.rule_group_menu.configure(values=group_values)
            if groups and self.rule_group_var.get() not in group_values:
                self.rule_group_var.set(group_values[0])

            all_rules = self.database.get_rules()
            if hasattr(self, "group_rules_sidebar"):
                for widget in self.group_rules_sidebar.winfo_children():
                    widget.destroy()
                selected_rules = [
                    item for item in all_rules
                    if self.selected_group_id is not None
                    and int(item["group_id"]) == int(self.selected_group_id)
                ]
                for item in selected_rules:
                    ctk.CTkLabel(
                        self.group_rules_sidebar,
                        text=(f'{item["name"]} | {item["rule_type"]} | '
                              f'{{{item["column_name"]}}}'),
                        anchor="w",
                        justify="left",
                        wraplength=205,
                    ).pack(fill="x", padx=4, pady=4)
                if not selected_rules:
                    ctk.CTkLabel(
                        self.group_rules_sidebar,
                        text="Selecciona un grupo para consultar sus reglas.",
                        text_color=COLORS["muted"],
                        wraplength=205,
                    ).pack(fill="x", padx=4, pady=4)

            for rule in all_rules:
                status = "ACTIVA" if rule["active"] else "INACTIVA"
                label = (
                    f'{rule["priority"]:>3} | {status} | {rule["name"]} | '
                    f'{{{rule["column_name"]}}} | {rule["rule_type"]} | '
                    f'{rule["group_name"]}'
                )
                ctk.CTkButton(
                    self.rules_list,
                    text=label,
                    anchor="w",
                    height=30,
                    fg_color="transparent",
                    text_color=(COLORS["primary"], "#E6EDF4"),
                    command=lambda item=rule: self._select_rule(item),
                ).pack(fill="x", padx=2, pady=2)

    def _refresh_groups_and_rules(self):
        checked = {k for k, v in getattr(self, "group_template_vars", {}).items() if v.get()}
        self._rebuild_group_widgets()
        for key, var in getattr(self, "group_template_vars", {}).items():
            var.set(key in checked)
        self._refresh_active_checkboxes()

    def _new_group(self):
        self.selected_group_id = None
        self.group_name_var.set("")
        for variable in self.group_template_vars.values():
            variable.set(False)

    def _select_group(self, group):
        self.selected_group_id = int(group["id"])
        self.group_name_var.set(group["name"])
        ids = set(json.loads(group["template_ids"]))
        if hasattr(self, "group_rules_sidebar"):
            for widget in self.group_rules_sidebar.winfo_children():
                widget.destroy()
            matching_rules = [
                rule for rule in self.database.get_rules()
                if int(rule["group_id"]) == self.selected_group_id
            ]
            for rule in matching_rules:
                ctk.CTkLabel(
                    self.group_rules_sidebar,
                    text=f'{rule["name"]} | {rule["rule_type"]} | {{{rule["column_name"]}}}',
                    anchor="w",
                    justify="left",
                    wraplength=205,
                ).pack(fill="x", padx=4, pady=4)
            if not matching_rules:
                ctk.CTkLabel(
                    self.group_rules_sidebar,
                    text="Este grupo todavía no tiene reglas.",
                    text_color=COLORS["muted"],
                ).pack(fill="x", padx=4, pady=4)
        for template_id, variable in self.group_template_vars.items():
            variable.set(template_id in ids)

    def _save_group(self):
        try:
            ids = [
                template_id
                for template_id, variable in self.group_template_vars.items()
                if variable.get()
            ]
            self.selected_group_id = self.database.save_group(
                self.selected_group_id,
                self.group_name_var.get(),
                ids,
            )
            self._refresh_groups_and_rules()
            saved = next(
                (
                    item for item in self.database.get_groups()
                    if int(item["id"]) == self.selected_group_id
                ),
                None,
            )
            if saved:
                self._select_group(saved)
            self.status_var.set("Grupo guardado.")
        except Exception as error:
            LOGGER.exception("ERROR GUARDANDO GRUPO")
            messagebox.showerror("Grupo", str(error))

    def _delete_group(self):
        if self.selected_group_id is None:
            messagebox.showwarning("Grupo", "Selecciona un grupo.")
            return
        if not messagebox.askyesno(
            "Eliminar grupo",
            "Las reglas asociadas también se eliminarán. ¿Continuar?",
        ):
            return
        self.database.delete_group(self.selected_group_id)
        self.selected_group_id = None
        self._new_group()
        self._refresh_groups_and_rules()

    def _rule_type_changed(self, _value=None):
        if self.rule_type_var.get() in {"COLUMN_EMPTY", "COLUMN_IS_NOT_EMPTY"}:
            self.rule_value_var.set("")
            if hasattr(self, "rule_value_entry"):
                self.rule_value_entry.configure(state="disabled")
        elif hasattr(self, "rule_value_entry"):
            self.rule_value_entry.configure(state="normal")

    def _new_rule(self):
        self.selected_rule_id = None
        self.rule_name_var.set("")
        self.rule_type_var.set("VALUE_EQUALS")
        self.rule_column_var.set("")
        self.rule_value_var.set("")
        self.rule_priority_var.set("100")
        self.rule_active_var.set(True)
        self._rule_type_changed()

    def _select_rule(self, rule):
        self.selected_rule_id = int(rule["id"])
        self.rule_name_var.set(rule["name"])
        self.rule_type_var.set(rule["rule_type"])
        self.rule_column_var.set("{" + rule["column_name"] + "}")
        self.rule_value_var.set(rule["match_value"])
        self.rule_priority_var.set(str(rule["priority"]))
        self.rule_active_var.set(bool(rule["active"]))
        self.rule_group_var.set(f'{rule["group_id"]} | {rule["group_name"]}')
        self._rule_type_changed()

    def _save_rule(self):
        try:
            group_text = self.rule_group_var.get()
            group_id = int(group_text.split(" | ", 1)[0])
            priority = int(self.rule_priority_var.get().strip())
            self.selected_rule_id = self.database.save_rule(
                self.selected_rule_id,
                self.rule_name_var.get(),
                self.rule_type_var.get(),
                self.rule_column_var.get(),
                self.rule_value_var.get(),
                group_id,
                priority,
                self.rule_active_var.get(),
            )
            self._refresh_groups_and_rules()
            self.status_var.set("Regla guardada.")
        except Exception as error:
            LOGGER.exception("ERROR GUARDANDO REGLA")
            messagebox.showerror("Regla", str(error))

    def _delete_rule(self):
        if self.selected_rule_id is None:
            messagebox.showwarning("Regla", "Selecciona una regla.")
            return
        if not messagebox.askyesno("Eliminar regla", "¿Eliminar la regla seleccionada?"):
            return
        self.database.delete_rule(self.selected_rule_id)
        self.selected_rule_id = None
        self._new_rule()
        self._refresh_groups_and_rules()

# ============================================================
# -- CLI
# ============================================================

def run_cli(args):

    service = GenerationService()

    if args.list_groups:
        for item in service.database.get_groups():
            print(f'{item["id"]} | {item["name"]} | TEMPLATES={item["template_ids"]}')
        return 0

    if args.list_rules:
        for item in service.database.get_rules():
            print(
                f'{item["id"]} | PRIORITY={item["priority"]} | '
                f'{item["rule_type"]} | {{{item["column_name"]}}} | '
                f'{item["match_value"]} | GROUP={item["group_name"]} | ACTIVE={item["active"]}'
            )
        return 0

    if args.enable_rules:
        service.config.set("group_rules_enabled", True)
        print("Evaluación por reglas activada en config.json.")
        return 0

    if args.disable_rules:
        service.config.set("group_rules_enabled", False)
        print("Evaluación por reglas desactivada en config.json.")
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

    if args.input and args.dry_run:
        notes, skipped, rows = service.preview(args.input)
        print(f"[DRY-RUN] FILAS={rows} | NOTAS={len(notes)} | OMITIDAS={skipped}")
        return 0

    if args.input:

        result = service.execute(
            input_path=args.input,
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

    parser.add_argument("--list-groups", action="store_true", help="Listar grupos de plantillas.")
    parser.add_argument("--list-rules", action="store_true", help="Listar reglas de grupos.")
    parser.add_argument("--enable-rules", action="store_true", help="Activar reglas de grupos.")
    parser.add_argument("--disable-rules", action="store_true", help="Desactivar reglas de grupos.")

    parser.add_argument(
        "--list-templates",
        action="store_true",
        help="Mostrar plantillas guardadas.",
    )

    parser.add_argument("--dry-run", action="store_true", help="Calcular sin escribir archivos.")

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
