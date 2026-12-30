
"""
=== GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN ===
PROGRAM: GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN
FILE: generador_notas_resultados_actualizado_v1.22.0.py
VERSION: 1.22.0
STAGE: Experimental
AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
DESCRIPTION:
    Generador de notas de investigación desde un único Excel.
    Admite una cantidad ilimitada de plantillas y grupos, reglas independientes
    por grupo y coincidencias simultáneas sin un máximo artificial, además de dos modos de generación:
    1. Una nota por cada fila.
    2. Una nota cuando su columna condicionante contiene un valor.
    Incluye memoria SQLite, configuración JSON, GUI y CLI.
DATE: 2026-12-30

DEPENDENCIES:
    py -3.13 -m pip install customtkinter pandas openpyxl cairosvg pillow

CHANGELOG:
- 1.22.0: Eliminada la pestaña SETTINGS. Todos sus controles de configuración de salida (nombre base, destino CACHE/SOURCE/CUSTOM, carpeta personalizada y guardado) se integran en GENERACIÓN, conservando las mismas variables, claves de configuración y persistencia.
- 1.21.0: Añadida la acción DUPLICAR GRUPO en el panel GRUPOS y en el menú contextual. La duplicación crea un grupo independiente en la misma carpeta, copia todas las membresías con sus estados ON/OFF y duplica las reglas asociadas; asigna automáticamente un nombre único y selecciona la copia para continuar editándola. La operación se ejecuta en una transacción SQLite.
- 1.20.0: Rediseñado el panel GRUPOS para que la asignación de plantillas sea visible y operable desde el mismo tab. Corregidas las filas Grid superpuestas del panel derecho; organizados buscador, árbol de plantillas, selección múltiple, acción AGREGAR SELECCIONADAS y detalles en filas independientes. Actualizadas las instrucciones para eliminar referencias a una pestaña Biblioteca inexistente. Se preservan las membresías, estados ON/OFF y reglas existentes.
- 1.19.0: Separadas las carpetas de GRUPOS de las carpetas de PLANTILLAS. Nuevo árbol persistente group_folders con jerarquía propia; organización de grupos independiente; GRUPOS y REGLAS DE GRUPOS muestran vistas distintas del mismo ámbito de carpetas de grupos, sin reutilizar ni modificar template_folders.
- 1.18.0: Sidebar jerárquico compartido de carpetas/plantillas en GRUPOS y REGLAS DE GRUPOS; GENERACIÓN simplificada y selección de grupos persistente.
- 1.17.0: Eliminados los límites artificiales de plantillas y grupos: creación ilimitada de plantillas/grupos, selección ilimitada de grupos por ejecución y evaluación de todos los grupos coincidentes por fila. El selector de grupos de GENERACIÓN ahora es desplazable.
- 1.16.0: Rediseñados los controles de GRUPOS: creación/edición diferenciadas, búsqueda y selección múltiple de plantillas, asignación por lote, indicadores de pertenencia y preservación de estados existentes.
- 1.15.1: Corregida la interacción de GRUPOS: el box del miembro conmuta ON/OFF, el nombre abre los detalles y se elimina el botón visible QUITAR; quitar del grupo queda en el menú contextual.
- 1.15.0: Eliminado el estado global de las plantillas; ON/OFF persistente por miembro de grupo; panel de inspección de plantilla en GRUPOS; jerarquía visual del árbol corregida.
- 1.14.4: Indicador flotante del elemento durante el arrastre, resaltado visual del destino y autoexpansión de carpetas al mantener el puntero sobre ellas; soltar sobre plantillas no mueve el elemento a Root.
- 1.14.3: Corregido el drag-and-drop accidental al seleccionar plantillas; ahora exige movimiento real del puntero (umbral de 7 px) antes de ejecutar un traslado.
- 1.14.2: Menú contextual también en el espacio vacío del sidebar; drag & drop global para mover plantillas y carpetas sobre carpetas o Root.
- 1.14.0: Unificada la biblioteca en un único árbol tipo Explorador de Windows. Carpetas anidadas expandibles, plantillas dentro/fuera de carpetas y movimiento por drag-and-drop; migración SQLite parent_id.
- 1.13.0: Rediseñada la biblioteca como explorador visual con navegación por carpetas, iconografía Lucide, acciones contextuales y movimiento explícito de plantillas. Corregida importación de simpledialog.
- 1.12.0: Añadida organización de la biblioteca de plantillas mediante carpetas persistentes en SQLite. Las carpetas no alteran asignaciones a grupos ni estados ON/OFF.
    1.11.1:
        - Ampliado el MANUAL DE USUARIO con seis secciones dedicadas al flujo LEGACY:
          relación por CONTROL, plantillas, mergefields, origen de campos,
          OUTPUT FILENAME, procedimiento y validación de resultados.
    1.11.0:
        - Añadido tab LEGACY con el flujo independiente de notas de investigación
          basado en dos libros Excel relacionados por CONTROL.
        - Incluye selección de Casos e Investigaciones, mapeo de mergefields,
          elección de origen, OUTPUT FILENAME y exportación XLSX.
    1.10.0:
        - PLANTILLAS identifica cada campo con su función y ejemplos de uso.
        - Añadido el tab MANUAL DE USUARIO como última sección, con instrucciones
          de generación, grupos, reglas, plantillas, presets, salida e historial.
    1.9.0:
        - Corregida la superposición entre el selector de asignación automática
          y el sidebar de grupos en REGLAS DE GRUPOS.
        - Reorganizada la jerarquía del editor de reglas para separar
          activación global, explicación, listado y edición.
        - Ajustada la densidad y el ancho mínimo del sidebar para lectura
          de nombres de grupos y navegación consistente.
    1.8.0:
        - Rediseño del selector de grupos con tarjetas, límite visual de tres y resumen dinámico.
        - REGLAS DE GRUPOS permite filtrar reglas seleccionando un grupo en el sidebar.
        - GRUPOS reorganizado en tres paneles: grupos, plantillas y reglas.
        - PLANTILLAS incorpora búsqueda y sidebar con ancho ajustable.
        - Añadida vista previa de configuración de generación antes de ejecutar.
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
          TERMINAL e HISTORIAL.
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
import cairosvg
from PIL import Image

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from openpyxl.styles import Alignment, Font, PatternFill


# ============================================================
# -- PROGRAM CONFIGURATION
# ============================================================

PROGRAM_NAME = "GASPAR OS | GENERADOR DE NOTAS DE INVESTIGACIÓN"
VERSION = "1.19.0"

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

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
TITLE_FONT = (FONT_FAMILY, 11, "bold")
SECTION_FONT = (FONT_FAMILY, 12, "bold")
BODY_FONT = (FONT_FAMILY, 11)
SMALL_FONT = (FONT_FAMILY, 10)
BUTTON_FONT = (FONT_FAMILY, 13, "bold")

def grid_colors():
    """Return alternating row colors for the active appearance mode."""
    if ctk.get_appearance_mode() == "Dark":
        return {"even": "#202B38", "odd": "#263342", "selected": "#254B70",
                "text": "#E6EDF4", "muted": "#A5B3C0"}
    return {"even": "#FFFFFF", "odd": "#F3F6FA", "selected": "#DCEBFA",
            "text": "#263746", "muted": "#718292"}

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
        "generation_selected_group_ids": [],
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
                CREATE TABLE IF NOT EXISTS template_folders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE,
                    parent_id INTEGER REFERENCES template_folders(id) ON DELETE SET NULL,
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
                CREATE TABLE IF NOT EXISTS group_members (
                    group_id INTEGER NOT NULL,
                    template_id INTEGER NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(group_id, template_id),
                    FOREIGN KEY(group_id) REFERENCES template_groups(id) ON DELETE CASCADE,
                    FOREIGN KEY(template_id) REFERENCES templates(id) ON DELETE CASCADE
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS group_folders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE,
                    parent_id INTEGER REFERENCES group_folders(id) ON DELETE SET NULL,
                    position INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            group_columns = {row["name"] for row in connection.execute("PRAGMA table_info(template_groups)")}
            if "folder_id" not in group_columns:
                connection.execute("ALTER TABLE template_groups ADD COLUMN folder_id INTEGER REFERENCES group_folders(id) ON DELETE SET NULL")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_group_folders_parent ON group_folders(parent_id, position, id)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_template_groups_folder ON template_groups(folder_id, name COLLATE NOCASE)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_group_members_template ON group_members(template_id, group_id)")
            # Migrate legacy group membership: IDs previously stored in template_ids
            # represented ON members. Preserve every existing group assignment.
            legacy_groups = connection.execute("SELECT id, template_ids FROM template_groups").fetchall()
            migration_now = datetime.now().isoformat(timespec="seconds")
            for legacy_group in legacy_groups:
                try:
                    legacy_ids = json.loads(legacy_group["template_ids"] or "[]")
                except (TypeError, ValueError, json.JSONDecodeError):
                    legacy_ids = []
                for legacy_id in legacy_ids:
                    connection.execute(
                        "INSERT OR IGNORE INTO group_members(group_id, template_id, active, created_at, updated_at) VALUES(?,?,?,?,?)",
                        (int(legacy_group["id"]), int(legacy_id), 1, migration_now, migration_now),
                    )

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

            template_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(templates)")
            }
            if "folder_id" not in template_columns:
                connection.execute(
                    "ALTER TABLE templates ADD COLUMN folder_id INTEGER REFERENCES template_folders(id) ON DELETE SET NULL"
                )
            folder_columns = {row["name"] for row in connection.execute("PRAGMA table_info(template_folders)")}
            if "parent_id" not in folder_columns:
                connection.execute("ALTER TABLE template_folders ADD COLUMN parent_id INTEGER REFERENCES template_folders(id) ON DELETE SET NULL")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_template_folders_parent ON template_folders(parent_id, position, id)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_templates_folder ON templates(folder_id, position, id)")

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

    def get_template_folders(self):
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM template_folders ORDER BY position, name COLLATE NOCASE, id").fetchall()
        return [dict(row) for row in rows]

    def save_template_folder(self, folder_id, name, parent_id=None):
        name = str(name).strip()
        if not name:
            raise ValueError("El nombre de la carpeta es obligatorio.")
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            if parent_id is not None and folder_id is not None:
                if int(parent_id) == int(folder_id):
                    raise ValueError("Una carpeta no puede contenerse a sí misma.")
                descendants = {int(folder_id)}
                changed = True
                while changed:
                    rows = connection.execute("SELECT id FROM template_folders WHERE parent_id IN (%s)" % ",".join("?" for _ in descendants), tuple(descendants)).fetchall()
                    new_ids = {int(row[0]) for row in rows} - descendants
                    changed = bool(new_ids)
                    descendants.update(new_ids)
                if int(parent_id) in descendants:
                    raise ValueError("No puedes mover una carpeta dentro de su propia descendencia.")
            if folder_id is None:
                position = connection.execute("SELECT COALESCE(MAX(position),0)+1 FROM template_folders WHERE parent_id IS ?", (parent_id,)).fetchone()[0]
                cursor = connection.execute("INSERT INTO template_folders(name,parent_id,position,created_at,updated_at) VALUES(?,?,?,?,?)", (name,parent_id,position,now,now))
                return int(cursor.lastrowid)
            connection.execute("UPDATE template_folders SET name=?, parent_id=?, updated_at=? WHERE id=?", (name,parent_id,now,folder_id))
        return int(folder_id)

    def move_template_to_folder(self, template_id, folder_id):
        with self.connect() as connection:
            connection.execute("UPDATE templates SET folder_id=?, updated_at=? WHERE id=?", (folder_id, datetime.now().isoformat(timespec="seconds"), template_id))

    def delete_template_folder(self, folder_id):
        with self.connect() as connection:
            children = connection.execute("SELECT id FROM template_folders WHERE parent_id=?", (folder_id,)).fetchall()
            connection.execute("UPDATE template_folders SET parent_id=NULL, updated_at=? WHERE parent_id=?", (datetime.now().isoformat(timespec="seconds"), folder_id))
            connection.execute("UPDATE templates SET folder_id=NULL, updated_at=? WHERE folder_id=?", (datetime.now().isoformat(timespec="seconds"), folder_id))
            connection.execute("DELETE FROM template_folders WHERE id=?", (folder_id,))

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
        folder_id=None,
    ):

        now = datetime.now().isoformat()

        with self.connect() as connection:

            if template_id is None:

                position = connection.execute(
                    "SELECT COALESCE(MAX(position),0)+1 "
                    "FROM templates"
                ).fetchone()[0]

                cursor = connection.execute(
                    """
                    INSERT INTO templates (
                        name, note_type, comments,
                        mode, condition_column, active, folder_id,
                        position, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        note_type,
                        comments,
                        mode,
                        condition_column,
                        1,
                        folder_id,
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
                    folder_id=?,
                    updated_at=?
                WHERE id=?
                """,
                (
                    name,
                    note_type,
                    comments,
                    mode,
                    condition_column,
                    1,
                    folder_id,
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

            connection.execute("DELETE FROM group_members WHERE template_id=?", (template_id,))
            group_rows = connection.execute(
                "SELECT id, template_ids FROM template_groups"
            ).fetchall()
            for group_row in group_rows:
                remaining = [
                    int(item) for item in json.loads(group_row["template_ids"])
                    if int(item) != int(template_id)
                ]
                connection.execute(
                    "UPDATE template_groups SET template_ids=?, updated_at=? WHERE id=?",
                    (json.dumps(remaining), datetime.now().isoformat(timespec="seconds"), group_row["id"]),
                )

            connection.execute(
                "DELETE FROM templates WHERE id=?",
                (template_id,),
            )

    def get_group_folders(self):
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM group_folders ORDER BY position, name COLLATE NOCASE, id").fetchall()
        return [dict(row) for row in rows]

    def save_group_folder(self, folder_id, name, parent_id=None):
        name = str(name).strip()
        if not name:
            raise ValueError("El nombre de la carpeta es obligatorio.")
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            if folder_id is not None:
                descendants = {int(folder_id)}
                while True:
                    if not descendants:
                        break
                    marks = ",".join("?" for _ in descendants)
                    found = {int(row[0]) for row in connection.execute(f"SELECT id FROM group_folders WHERE parent_id IN ({marks})", tuple(descendants)).fetchall()}
                    new = found - descendants
                    if not new:
                        break
                    descendants.update(new)
                if parent_id is not None and int(parent_id) in descendants:
                    raise ValueError("No puedes mover una carpeta dentro de su propia descendencia.")
            if folder_id is None:
                position = connection.execute("SELECT COALESCE(MAX(position),0)+1 FROM group_folders WHERE parent_id IS ?", (parent_id,)).fetchone()[0]
                cursor = connection.execute("INSERT INTO group_folders(name,parent_id,position,created_at,updated_at) VALUES(?,?,?,?,?)", (name,parent_id,position,now,now))
                return int(cursor.lastrowid)
            connection.execute("UPDATE group_folders SET name=?, parent_id=?, updated_at=? WHERE id=?", (name,parent_id,now,int(folder_id)))
        return int(folder_id)

    def move_group_to_folder(self, group_id, folder_id):
        with self.connect() as connection:
            connection.execute("UPDATE template_groups SET folder_id=?, updated_at=? WHERE id=?", (folder_id, datetime.now().isoformat(timespec="seconds"), int(group_id)))

    def delete_group_folder(self, folder_id):
        with self.connect() as connection:
            connection.execute("UPDATE group_folders SET parent_id=NULL, updated_at=? WHERE parent_id=?", (datetime.now().isoformat(timespec="seconds"), int(folder_id)))
            connection.execute("UPDATE template_groups SET folder_id=NULL, updated_at=? WHERE folder_id=?", (datetime.now().isoformat(timespec="seconds"), int(folder_id)))
            connection.execute("DELETE FROM group_folders WHERE id=?", (int(folder_id),))

    def get_groups(self):
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM template_groups ORDER BY name COLLATE NOCASE, id"
            ).fetchall()
            member_rows = connection.execute(
                "SELECT group_id, template_id, active FROM group_members ORDER BY group_id, template_id"
            ).fetchall()
        members_by_group = {}
        for member in member_rows:
            members_by_group.setdefault(int(member["group_id"]), {})[int(member["template_id"])] = bool(member["active"])
        result = []
        for row in rows:
            item = dict(row)
            states = members_by_group.get(int(item["id"]), {})
            item["template_states"] = states
            item["template_ids"] = json.dumps(sorted(states))
            item["active_template_ids"] = sorted(template_id for template_id, enabled in states.items() if enabled)
            result.append(item)
        return result

    def save_group(self, group_id, name, template_ids=None):
        name = str(name).strip()
        if not name:
            raise ValueError("El grupo necesita un nombre.")
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            if group_id is None:
                cursor = connection.execute(
                    "INSERT INTO template_groups(name, template_ids, created_at, updated_at) VALUES(?,?,?,?)",
                    (name, "[]", now, now),
                )
                group_id = int(cursor.lastrowid)
            else:
                connection.execute(
                    "UPDATE template_groups SET name=?, updated_at=? WHERE id=?",
                    (name, now, group_id),
                )
            if template_ids is not None:
                # Compatibility path for callers using the old list API.
                ids = sorted({int(value) for value in template_ids})
                if ids:
                    existing = {row[0] for row in connection.execute(
                        "SELECT id FROM templates WHERE id IN (%s)" % ",".join("?" for _ in ids), ids
                    )}
                    if existing != set(ids):
                        raise ValueError("Una o más plantillas seleccionadas ya no existen.")
                connection.execute("DELETE FROM group_members WHERE group_id=?", (group_id,))
                for template_id in ids:
                    connection.execute(
                        "INSERT INTO group_members(group_id, template_id, active, created_at, updated_at) VALUES(?,?,?,?,?)",
                        (group_id, template_id, 1, now, now),
                    )
                connection.execute(
                    "UPDATE template_groups SET template_ids=?, updated_at=? WHERE id=?",
                    (json.dumps(ids), now, group_id),
                )
        return group_id

    def duplicate_group(self, group_id):
        """Create an independent copy of a group, its member states and rules."""
        group_id = int(group_id)
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            source = connection.execute(
                "SELECT * FROM template_groups WHERE id=?", (group_id,)
            ).fetchone()
            if source is None:
                raise ValueError("El grupo seleccionado ya no existe.")

            original_name = str(source["name"]).strip()
            base_name = f"{original_name} (COPIA)"
            candidate = base_name
            suffix = 2
            while connection.execute(
                "SELECT 1 FROM template_groups WHERE name=? COLLATE NOCASE",
                (candidate,),
            ).fetchone():
                candidate = f"{original_name} (COPIA {suffix})"
                suffix += 1

            folder_id = source["folder_id"] if "folder_id" in source.keys() else None
            cursor = connection.execute(
                "INSERT INTO template_groups(name, template_ids, created_at, updated_at, folder_id) "
                "VALUES(?,?,?,?,?)",
                (candidate, source["template_ids"] or "[]", now, now, folder_id),
            )
            new_group_id = int(cursor.lastrowid)

            members = connection.execute(
                "SELECT template_id, active FROM group_members WHERE group_id=? ORDER BY template_id",
                (group_id,),
            ).fetchall()
            for member in members:
                connection.execute(
                    "INSERT INTO group_members(group_id, template_id, active, created_at, updated_at) "
                    "VALUES(?,?,?,?,?)",
                    (new_group_id, int(member["template_id"]), int(member["active"]), now, now),
                )

            rules = connection.execute(
                "SELECT name, rule_type, column_name, match_value, priority, active "
                "FROM group_rules WHERE group_id=? ORDER BY priority, id",
                (group_id,),
            ).fetchall()
            for rule in rules:
                connection.execute(
                    "INSERT INTO group_rules(name, rule_type, column_name, match_value, group_id, "
                    "priority, active, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (
                        rule["name"], rule["rule_type"], rule["column_name"],
                        rule["match_value"], new_group_id, int(rule["priority"]),
                        int(rule["active"]), now, now,
                    ),
                )

        return new_group_id, candidate

    def set_group_member(self, group_id, template_id, active=True):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            if not connection.execute("SELECT 1 FROM template_groups WHERE id=?", (group_id,)).fetchone():
                raise ValueError("El grupo seleccionado ya no existe.")
            if not connection.execute("SELECT 1 FROM templates WHERE id=?", (template_id,)).fetchone():
                raise ValueError("La plantilla seleccionada ya no existe.")
            connection.execute(
                "INSERT INTO group_members(group_id, template_id, active, created_at, updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(group_id, template_id) DO UPDATE SET active=excluded.active, updated_at=excluded.updated_at",
                (int(group_id), int(template_id), int(bool(active)), now, now),
            )
            ids = [int(row[0]) for row in connection.execute(
                "SELECT template_id FROM group_members WHERE group_id=? ORDER BY template_id", (group_id,)
            )]
            connection.execute(
                "UPDATE template_groups SET template_ids=?, updated_at=? WHERE id=?",
                (json.dumps(ids), now, group_id),
            )

    def remove_group_member(self, group_id, template_id):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute("DELETE FROM group_members WHERE group_id=? AND template_id=?", (group_id, template_id))
            ids = [int(row[0]) for row in connection.execute(
                "SELECT template_id FROM group_members WHERE group_id=? ORDER BY template_id", (group_id,)
            )]
            connection.execute(
                "UPDATE template_groups SET template_ids=?, updated_at=? WHERE id=?",
                (json.dumps(ids), now, group_id),
            )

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
        """Devuelve todos los grupos distintos que coincidan con sus reglas.

        Dentro de cada grupo gana su primera regla activa por prioridad e ID.
        La evaluación de un grupo nunca impide evaluar los demás.
        No existe un máximo artificial de grupos coincidentes.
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
        # Group-member state is authoritative. Template definitions have no global ON/OFF state.
        enabled_templates_by_group = {}
        eligible_group_ids = set()
        validation_templates = {}
        for group in groups:
            try:
                member_ids = group.get("active_template_ids", [])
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
            templates = all_templates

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


# ============================================================
# -- GUI
# ============================================================

def lucide_icon(name: str, color: str = "#64748B", size: int = 17):
    """Renderiza iconos Lucide SVG como CTkImage, sin archivos externos."""
    paths = {
        "folder": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2Z"/>',
        "folder-open": '<path d="m6 14 1.5-2h14l-2 8H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h6l2 2h6a2 2 0 0 1 2 2v1"/><path d="M7.5 12H22"/>',
        "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
        "folder-plus": '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2Z"/><path d="M12 11v6m-3-3h6"/>',
        "pencil": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/>',
        "trash-2": '<path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6"/>',
        "chevron-right": '<path d="m9 18 6-6-6-6"/>',
        "chevron-down": '<path d="m6 9 6 6 6-6"/>',
        "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>',
        "arrow-left-right": '<path d="M17 3l4 4-4 4M3 7h18M7 21l-4-4 4-4m14 4H3"/>',
    }
    body = paths.get(name, paths["file-text"])
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=size*2, output_height=size*2)
    import io
    image = Image.open(io.BytesIO(png)).convert("RGBA")
    return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))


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
            "1120x850"
        )

        self.root.minsize(
            950,
            720,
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
        self.tab_generate = self.notebook.add("GENERACIÓN")
        self.tab_group_rules = self.notebook.add("REGLAS DE GRUPOS")
        self.tab_groups = self.notebook.add("GRUPOS")
        self.tab_templates = self.notebook.add("PLANTILLAS")
        self.tab_terminal = self.notebook.add("TERMINAL")
        self.tab_history = self.notebook.add("HISTORIAL")
        self.tab_manual = self.notebook.add("MANUAL DE USUARIO")
        self.tab_legacy = self.notebook.add("LEGACY")

        self._build_generate_tab()
        self._build_group_rules_tab()
        self._build_groups_tab()
        self._build_templates_tab()
        self._build_terminal_tab()
        self._build_history_tab()
        self._build_manual_tab()
        self._build_legacy_tab()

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

        # OUTPUT SETTINGS (formerly SETTINGS tab)
        self.prefix_var = ctk.StringVar(
            value=self.config.get("output_prefix", "notas_investigacion")
        )
        self.destination_var = ctk.StringVar(
            value=self.config.get("output_destination", "CACHE")
        )
        self.custom_folder_var = ctk.StringVar(
            value=self.config.get("output_folder", "")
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

        # ACTIVE TEMPLATES

        self.active_frame = ctk.CTkScrollableFrame(
            tab,
            corner_radius=8,
            height=210,
        )

        self.active_frame.grid(
            row=3,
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
            text="GRUPOS DISPONIBLES PARA GENERACIÓN",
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
            row=4, column=0, columnspan=3, sticky="ew", padx=10, pady=(5, 3),
        )

        # OUTPUT SETTINGS
        output_settings = ctk.CTkFrame(tab, corner_radius=8)
        output_settings.grid(
            row=5, column=0, columnspan=3, sticky="ew", padx=8, pady=(3, 6),
        )
        output_settings.grid_columnconfigure(1, weight=1)
        output_settings.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            output_settings, text="CONFIGURACIÓN DE SALIDA",
            font=(FONT_FAMILY, 11, "bold"), anchor="w",
        ).grid(row=0, column=0, columnspan=4, sticky="ew", padx=10, pady=(8, 3))

        ctk.CTkLabel(
            output_settings, text="OUTPUT FILE NAME", font=SMALL_FONT, anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=(10, 5), pady=4)
        ctk.CTkEntry(
            output_settings, textvariable=self.prefix_var, height=30,
        ).grid(row=1, column=1, sticky="ew", padx=5, pady=4)

        ctk.CTkLabel(
            output_settings, text="OUTPUT DESTINATION", font=SMALL_FONT, anchor="w",
        ).grid(row=1, column=2, sticky="w", padx=(10, 5), pady=4)
        ctk.CTkOptionMenu(
            output_settings, variable=self.destination_var,
            values=["CACHE", "SOURCE", "CUSTOM"],
            command=self._update_destination, height=30, width=130,
        ).grid(row=1, column=3, sticky="ew", padx=(5, 10), pady=4)

        ctk.CTkLabel(
            output_settings, text="CUSTOM FOLDER", font=SMALL_FONT, anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=(10, 5), pady=4)
        ctk.CTkEntry(
            output_settings, textvariable=self.custom_folder_var, height=30,
        ).grid(row=2, column=1, columnspan=2, sticky="ew", padx=5, pady=4)
        self._button(
            output_settings, "SELECCIONAR", self._select_custom_folder,
            width=110, height=30,
        ).grid(row=2, column=3, sticky="e", padx=10, pady=4)

        ctk.CTkLabel(
            output_settings,
            text="CACHE: cache/program/files  |  SOURCE: carpeta files junto al Excel  |  CUSTOM: carpeta seleccionada. Los archivos incluyen timestamp.",
            font=SMALL_FONT, text_color=COLORS["muted"], anchor="w",
            wraplength=1000,
        ).grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(2, 8))
        self._button(
            output_settings, "GUARDAR CONFIGURACIÓN", self._save_settings,
            width=190, height=30,
        ).grid(row=3, column=3, sticky="e", padx=10, pady=(2, 8))

        self.preview_button = self._button(
            tab, "VISTA PREVIA", self._preview_generation,
            width=145, fg_color="#526779", hover_color="#3D5061",
        )
        self.preview_button.grid(row=6, column=0, sticky="w", padx=8, pady=(2, 5))

        # MAIN ACTION

        self.generate_button = self._button(
            tab,
            "GENERAR EXCEL",
            self._generate,
            height=43,
            font=(FONT_FAMILY, 13, "bold"),
        )

        self.generate_button.grid(
            row=7, column=0, columnspan=3, sticky="ew", padx=8, pady=10,
        )

        self._refresh_active_checkboxes()

    def _refresh_active_checkboxes(self):
        """Render a compact group checklist and restore its persisted selection."""
        if not hasattr(self, "active_frame"):
            return
        previous = {
            int(group_id)
            for group_id, variable in getattr(self, "group_generation_vars", {}).items()
            if variable.get()
        }
        if not previous:
            try:
                previous = {int(value) for value in self.config.get("generation_selected_group_ids", [])}
            except (TypeError, ValueError):
                previous = set()
        for widget in self.active_frame.winfo_children():
            if int(widget.grid_info().get("row", 0)) != 0:
                widget.destroy()

        self.templates = self.database.get_templates()
        groups = self.database.get_groups()
        valid_ids = {
            int(group["id"]) for group in groups
            if len(group.get("active_template_ids", [])) > 0
        }
        previous.intersection_update(valid_ids)
        self.group_generation_vars = {}
        self.active_vars = {}

        if not groups:
            ctk.CTkLabel(
                self.active_frame,
                text="No hay grupos creados. Configura los grupos en GRUPOS.",
                text_color=COLORS["muted"], anchor="w",
            ).grid(row=1, column=0, sticky="ew", padx=10, pady=8)
            self.config.set("generation_selected_group_ids", [])
            self._update_generation_summary()
            return

        for index, group in enumerate(groups, start=1):
            group_id = int(group["id"])
            enabled_count = len(group.get("active_template_ids", []))
            variable = ctk.BooleanVar(value=group_id in previous)
            self.group_generation_vars[group_id] = variable
            row = ctk.CTkFrame(self.active_frame, corner_radius=5, fg_color="transparent")
            row.grid(row=index, column=0, sticky="ew", padx=5, pady=1)
            row.grid_columnconfigure(0, weight=1)
            check = ctk.CTkCheckBox(
                row, text=group["name"], variable=variable,
                state="disabled" if enabled_count == 0 else "normal",
                command=self._on_generation_group_toggle,
                font=BODY_FONT, height=29, checkbox_width=17, checkbox_height=17,
            )
            check.grid(row=0, column=0, sticky="w", padx=(7, 5), pady=3)
            ctk.CTkLabel(
                row, text=str(enabled_count), width=34, anchor="e",
                text_color=COLORS["muted"], font=SMALL_FONT,
            ).grid(row=0, column=1, sticky="e", padx=(2, 9))

        self._persist_generation_selection()
        self._update_generation_summary()

    def _persist_generation_selection(self):
        selected = [
            int(group_id) for group_id, variable in
            getattr(self, "group_generation_vars", {}).items() if variable.get()
        ]
        self.config.set("generation_selected_group_ids", selected)

    def _on_generation_group_toggle(self):
        """Persist selection immediately so it survives tab changes and restarts."""
        self._persist_generation_selection()
        self._update_generation_summary()

    def _update_generation_summary(self):
        selected = [key for key, value in getattr(self, "group_generation_vars", {}).items() if value.get()]
        groups = {int(item["id"]): item for item in self.database.get_groups()}
        names = [groups[key]["name"] for key in selected if key in groups]
        total = 0
        for key in selected:
            group = groups.get(key)
            if not group:
                continue
            total += len(group.get("active_template_ids", []))
        text = f"GRUPOS SELECCIONADOS: {len(names)}  |  PLANTILLAS DISPONIBLES: {total}"
        if names:
            text += "\n" + "  •  ".join(names)
        else:
            text += "\nSelecciona uno o más grupos para evaluar sus reglas."
        self.generation_summary.configure(text=text)

    def _preview_generation(self):
        """Show the selected groups, their active rules and enabled templates."""
        selected = [key for key, value in self.group_generation_vars.items() if value.get()]
        if not selected:
            messagebox.showinfo("Vista previa", "Selecciona al menos un grupo.")
            return
        groups = {int(item["id"]): item for item in self.database.get_groups()}
        templates = {int(item["id"]): item for item in self.database.get_templates()}
        rules = self.database.get_rules()
        lines = ["RESUMEN DE CONFIGURACIÓN", "=" * 34, ""]
        for group_id in selected:
            group = groups.get(group_id)
            if not group:
                continue
            enabled = [templates[item] for item in group.get("active_template_ids", []) if item in templates]
            group_rules = [r for r in rules if int(r["group_id"]) == group_id and r["active"]]
            lines.extend([f"GRUPO: {group['name']}", f"Plantillas ON: {len(enabled)}", f"Reglas activas: {len(group_rules)}"])
            lines.extend([f"  • {item['name']}" for item in enabled] or ["  • Sin plantillas activas"])
            lines.extend([f"  - {r['name']}: {{{r['column_name']}}} / {r['rule_type']} / {r['match_value']}" for r in group_rules] or ["  - Sin reglas activas"])
            lines.append("")
        window = ctk.CTkToplevel(self.root)
        window.title("Vista previa de generación")
        window.geometry("720x560")
        window.transient(self.root)
        window.grid_columnconfigure(0, weight=1)
        window.grid_rowconfigure(0, weight=1)
        box = ctk.CTkTextbox(window, wrap="word", font=("Consolas", 11))
        box.grid(row=0, column=0, sticky="nsew", padx=12, pady=12)
        box.insert("1.0", "\n".join(lines))
        box.configure(state="disabled")
        self._button(window, "CERRAR", window.destroy, width=110).grid(row=1, column=0, sticky="e", padx=12, pady=(0, 12))

    def _resize_template_sidebar(self, event):
        """Ajusta el ancho del panel lateral de plantillas al arrastrar el separador."""
        try:
            requested_width = max(190, min(520, event.x_root - self.template_tree.winfo_rootx()))
            self.template_tree.configure(width=requested_width)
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

        sidebar = ctk.CTkFrame(tab, corner_radius=8)
        sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(5, 8), pady=5)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(sidebar, text="BIBLIOTECA DE PLANTILLAS", font=TITLE_FONT).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 5))
        self.template_search_var = ctk.StringVar()
        self.template_search_var.trace_add("write", lambda *_: self._refresh_templates())
        ctk.CTkEntry(sidebar, textvariable=self.template_search_var, placeholder_text="Buscar carpeta o plantilla...").grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 5))
        toolbar = ctk.CTkFrame(sidebar, fg_color="transparent")
        toolbar.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 4))
        toolbar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(toolbar, text="EXPLORADOR", font=SECTION_FONT).grid(row=0, column=0, sticky="w", padx=4)
        ctk.CTkButton(toolbar, text="", image=lucide_icon("folder-plus", size=16), width=29, height=27, command=self._create_template_folder).grid(row=0, column=1, padx=2)
        ctk.CTkButton(toolbar, text="", image=lucide_icon("pencil", size=15), width=29, height=27, command=self._rename_template_folder).grid(row=0, column=2, padx=2)
        ctk.CTkButton(toolbar, text="", image=lucide_icon("trash-2", size=15), width=29, height=27, command=self._delete_template_folder).grid(row=0, column=3, padx=2)
        self.template_tree = ctk.CTkScrollableFrame(sidebar, corner_radius=6)
        self.template_tree.grid(row=3, column=0, sticky="nsew", padx=6, pady=(0, 6))
        self.template_tree.grid_columnconfigure(0, weight=1)
        self.template_folder_var = ctk.StringVar(value="Todas las carpetas")
        self.expanded_template_folders = set()
        self._tree_drag_source = None
        self._tree_drag_active = False
        self._tree_drag_start = None
        self._tree_drag_ghost = None
        self._tree_drop_target_widget = None
        self._tree_hover_expand_after = None
        self.root.bind_all("<B1-Motion>", self._tree_drag_motion, add="+")
        self.template_tree.bind("<Button-3>", self._root_context_menu)
        for surface_name in ("_parent_canvas", "_scrollable_frame"):
            surface = getattr(self.template_tree, surface_name, None)
            if surface is not None:
                surface.bind("<Button-3>", self._root_context_menu)
        self.root.bind_all("<ButtonRelease-1>", self._tree_global_release, add="+")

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
            12,
            weight=1,
        )

        self.template_name_var = ctk.StringVar()
        self.template_type_var = ctk.StringVar()

        self.template_mode_var = ctk.StringVar(
            value="ALL"
        )

        self.condition_column_var = ctk.StringVar()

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
        self._field_help(
            editor,
            "Identifica esta plantilla en la biblioteca y al asignarla a grupos. No aparece como texto de la nota.",
            1,
        )

        self._label(
            editor,
            "TIPO DE NOTA | VALOR PARA LA COLUMNA TIPO",
            2,
        )

        self._entry(
            editor,
            self.template_type_var,
            3,
            0,
        )
        self._field_help(
            editor,
            "Texto que se escribirá en la columna TIPO del Excel generado. Puede incluir {MERGEFIELD}.",
            4,
        )

        self._label(
            editor,
            "MODO DE GENERACIÓN",
            5,
        )

        mode_frame = ctk.CTkFrame(
            editor,
            fg_color="transparent",
        )

        mode_frame.grid(
            row=6,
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

        self._field_help(
            editor,
            "TODAS LAS FILAS: genera una nota por cada registro. CONDICIÓN: solo genera la nota si la columna indicada tiene un valor.",
            7,
        )

        self._label(
            editor,
            "COLUMNA CONDICIONANTE | FORMATO {MERGEFIELD}",
            8,
        )

        self.condition_entry = self._entry(
            editor,
            self.condition_column_var,
            9,
            0,
            placeholder_text="Ejemplo: {TELEFONO}",
        )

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
            row=10,
            column=0,
            sticky="w",
            padx=8,
        )

        self._label(
            editor,
            "CONTENIDO DE LA NOTA | COMENTARIOS",
            11,
        )

        self.template_comments = ctk.CTkTextbox(
            editor,
            height=190,
            wrap="word",
            undo=True,
        )

        self.template_comments.grid(
            row=12,
            column=0,
            sticky="nsew",
            padx=8,
            pady=5,
        )

        buttons = ctk.CTkFrame(
            editor,
            fg_color="transparent",
        )

        buttons.grid(
            row=13,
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

    def _field_help(self, parent, text, row):
        """Render concise explanatory copy below a related template field."""
        label = ctk.CTkLabel(
            parent,
            text=text,
            justify="left",
            anchor="w",
            wraplength=900,
            text_color=COLORS["muted"],
            font=(FONT_FAMILY, 10),
        )
        label.grid(
            row=row,
            column=0,
            sticky="ew",
            padx=10,
            pady=(0, 6),
        )
        return label

    # --------------------------------------------------------
    # LEGACY RESEARCH NOTES GENERATOR
    # --------------------------------------------------------

    def _build_legacy_tab(self):
        """Independent legacy workflow: join Casos and Investigaciones by CONTROL."""
        tab = self.tab_legacy
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(2, weight=1)

        self.legacy_cases_path = ctk.StringVar(value="")
        self.legacy_investigations_path = ctk.StringVar(value="")
        self.legacy_output_folder = ctk.StringVar(value="")
        self.legacy_filename_field = ctk.StringVar(value="Ninguno")
        self.legacy_filename_source = ctk.StringVar(value="Casos")
        self.legacy_case_template = ctk.StringVar(value="{CASO ID}")
        self.legacy_comment_default = (
            '{FECHA}: -SE ENVIA A INVESTIGAR A COOPERATIVA "{COOPERATIVA}". '
            'RECIBIDO POR {RECIPIENTE} - HAMILTON - {CONTROL}'
        )
        self.legacy_sources = {"Casos": set(), "Investigaciones": set()}
        self.legacy_source_choices = {"CONTROL": "Investigaciones"}
        self.legacy_source_vars = {}

        header = ctk.CTkFrame(tab, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(9, 3))
        ctk.CTkLabel(
            header,
            text="GENERACIÓN LEGACY | CASOS + INVESTIGACIONES",
            font=SECTION_FONT,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Relaciona ambos libros mediante CONTROL y genera notas de investigación con sus propias plantillas.",
            font=SMALL_FONT,
            text_color=COLORS["muted"],
            anchor="w",
            wraplength=1000,
        ).pack(anchor="w", pady=(3, 0))

        files = ctk.CTkFrame(tab, corner_radius=8)
        files.grid(row=1, column=0, sticky="ew", padx=9, pady=6)
        files.grid_columnconfigure(1, weight=1)
        self._legacy_file_row(files, 0, "EXCEL DE CASOS", self.legacy_cases_path, self._legacy_select_cases)
        self._legacy_file_row(files, 1, "EXCEL DE INVESTIGACIONES", self.legacy_investigations_path, self._legacy_select_investigations)
        self._legacy_file_row(files, 2, "CARPETA DE SALIDA", self.legacy_output_folder, self._legacy_select_output)

        body = ctk.CTkFrame(tab, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", padx=9, pady=5)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        template_panel = ctk.CTkFrame(body, corner_radius=8)
        template_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        template_panel.grid_columnconfigure(0, weight=1)
        template_panel.grid_rowconfigure(4, weight=1)
        ctk.CTkLabel(template_panel, text="PLANTILLAS LEGACY", font=SECTION_FONT, anchor="w").grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        ctk.CTkLabel(template_panel, text="PLANTILLA PARA CASO ID", font=SMALL_FONT, anchor="w").grid(row=1, column=0, sticky="w", padx=10, pady=(5, 1))
        case_entry = ctk.CTkEntry(template_panel, textvariable=self.legacy_case_template, height=32)
        case_entry.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 7))
        case_entry.bind("<KeyRelease>", lambda _event: self._legacy_refresh_mappings())
        ctk.CTkLabel(template_panel, text="PLANTILLA DE COMENTARIOS", font=SMALL_FONT, anchor="w").grid(row=3, column=0, sticky="w", padx=10, pady=(2, 1))
        self.legacy_comment_text = ctk.CTkTextbox(template_panel, height=130, wrap="word")
        self.legacy_comment_text.grid(row=4, column=0, sticky="nsew", padx=10, pady=(0, 7))
        self.legacy_comment_text.insert("1.0", self.legacy_comment_default)
        self.legacy_comment_text.bind("<KeyRelease>", lambda _event: self._legacy_refresh_mappings())
        ctk.CTkLabel(template_panel, text="Usa {ENCABEZADO} para insertar valores de cualquiera de los dos libros.", font=SMALL_FONT, text_color=COLORS["muted"], wraplength=430, justify="left").grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 10))

        mapping_panel = ctk.CTkFrame(body, corner_radius=8)
        mapping_panel.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        mapping_panel.grid_columnconfigure(0, weight=1)
        mapping_panel.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(mapping_panel, text="ORIGEN DE LOS MERGEFIELDS", font=SECTION_FONT, anchor="w").grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 3))
        ctk.CTkLabel(mapping_panel, text="Si un encabezado existe en ambos Excel, selecciona su origen. AUTO solo funciona cuando es único.", font=SMALL_FONT, text_color=COLORS["muted"], wraplength=440, justify="left").grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 5))
        self.legacy_mapping_scroll = ctk.CTkScrollableFrame(mapping_panel, corner_radius=6)
        self.legacy_mapping_scroll.grid(row=2, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.legacy_mapping_scroll.grid_columnconfigure(1, weight=1)

        bottom = ctk.CTkFrame(tab, corner_radius=8)
        bottom.grid(row=3, column=0, sticky="ew", padx=9, pady=(3, 8))
        bottom.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bottom, text="OUTPUT FILENAME | CAMPO", font=SMALL_FONT).grid(row=0, column=0, sticky="w", padx=10, pady=8)
        self.legacy_filename_combo = ctk.CTkComboBox(bottom, variable=self.legacy_filename_field, values=["Ninguno"], state="readonly", width=210, command=lambda _v: self._legacy_filename_changed())
        self.legacy_filename_combo.grid(row=0, column=1, sticky="w", padx=7, pady=8)
        self.legacy_filename_source_combo = ctk.CTkComboBox(bottom, variable=self.legacy_filename_source, values=["Casos", "Investigaciones"], state="readonly", width=150)
        self.legacy_filename_source_combo.grid(row=0, column=2, sticky="w", padx=7, pady=8)
        self.legacy_generate_button = self._button(bottom, "GENERAR NOTAS LEGACY", self._legacy_generate, width=190)
        self.legacy_generate_button.grid(row=0, column=3, sticky="e", padx=10, pady=8)
        self.legacy_status = ctk.CTkLabel(tab, text="Selecciona ambos libros Excel y una carpeta de salida.", font=SMALL_FONT, text_color=COLORS["muted"], anchor="w")
        self.legacy_status.grid(row=4, column=0, sticky="ew", padx=12, pady=(0, 7))

    def _legacy_file_row(self, parent, row, label, variable, command):
        ctk.CTkLabel(parent, text=label, font=SMALL_FONT, anchor="w").grid(row=row, column=0, sticky="w", padx=10, pady=5)
        ctk.CTkEntry(parent, textvariable=variable, height=30).grid(row=row, column=1, sticky="ew", padx=7, pady=5)
        self._button(parent, "SELECCIONAR", command, width=105, height=30).grid(row=row, column=2, padx=9, pady=5)

    def _legacy_select_excel(self, variable, source, title):
        path = filedialog.askopenfilename(title=title, filetypes=[("Excel", "*.xlsx *.xlsm"), ("Todos", "*.*")])
        if not path:
            return
        variable.set(path)
        try:
            self.legacy_sources[source] = {str(x).strip().upper() for x in pd.read_excel(path, nrows=0).columns}
            self._legacy_refresh_mappings()
            self._legacy_refresh_filename_fields()
            self.legacy_status.configure(text=f"Encabezados de {source} cargados.")
        except Exception as error:
            self.legacy_sources[source] = set()
            self._legacy_refresh_mappings()
            messagebox.showerror("LEGACY | Error al leer Excel", str(error))

    def _legacy_select_cases(self):
        self._legacy_select_excel(self.legacy_cases_path, "Casos", "Selecciona el Excel de Casos")

    def _legacy_select_investigations(self):
        self._legacy_select_excel(self.legacy_investigations_path, "Investigaciones", "Selecciona el Excel de Investigaciones")

    def _legacy_select_output(self):
        path = filedialog.askdirectory(title="Selecciona la carpeta de salida LEGACY")
        if path:
            self.legacy_output_folder.set(path)

    def _legacy_tokens(self):
        text = self.legacy_case_template.get() + " " + self.legacy_comment_text.get("1.0", "end-1c")
        return list(dict.fromkeys(x.strip().upper() for x in re.findall(r"\{([^{}]+)\}", text) if x.strip()))

    def _legacy_refresh_mappings(self):
        if not hasattr(self, "legacy_mapping_scroll"):
            return
        for child in self.legacy_mapping_scroll.winfo_children():
            child.destroy()
        self.legacy_source_vars.clear()
        for row, token in enumerate(self._legacy_tokens()):
            found = [src for src in ("Casos", "Investigaciones") if token in self.legacy_sources[src]]
            ctk.CTkLabel(self.legacy_mapping_scroll, text="{" + token + "}", font=SMALL_FONT, anchor="w").grid(row=row, column=0, sticky="w", padx=5, pady=4)
            ctk.CTkLabel(self.legacy_mapping_scroll, text=(" + ".join(found) if found else "No detectado"), font=SMALL_FONT, text_color=COLORS["muted"], anchor="w").grid(row=row, column=1, sticky="w", padx=5, pady=4)
            initial = self.legacy_source_choices.get(token, "Auto")
            if initial not in {"Auto", "Casos", "Investigaciones"}:
                initial = "Auto"
            var = ctk.StringVar(value=initial)
            self.legacy_source_vars[token] = var
            ctk.CTkComboBox(
                self.legacy_mapping_scroll,
                variable=var,
                values=["Auto", "Casos", "Investigaciones"],
                state="readonly",
                width=145,
                command=lambda choice, field=token: self.legacy_source_choices.__setitem__(field, choice),
            ).grid(row=row, column=2, sticky="e", padx=5, pady=3)

    def _legacy_refresh_filename_fields(self):
        fields = sorted(self.legacy_sources["Casos"] | self.legacy_sources["Investigaciones"])
        values = ["Ninguno", *fields]
        self.legacy_filename_combo.configure(values=values)
        if self.legacy_filename_field.get() not in values:
            self.legacy_filename_field.set("Ninguno")
        self._legacy_filename_changed()

    def _legacy_filename_changed(self):
        field = self.legacy_filename_field.get()
        shared = field != "Ninguno" and field in self.legacy_sources["Casos"] and field in self.legacy_sources["Investigaciones"]
        self.legacy_filename_source_combo.configure(state="readonly" if shared else "disabled")

    def _legacy_normalize_control(self, value):
        if pd.isna(value):
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value).strip()

    def _legacy_resolve_source(self, token, choice, case_headers, investigation_headers):
        in_cases, in_investigations = token in case_headers, token in investigation_headers
        if choice == "Casos":
            if not in_cases:
                raise ValueError(f"El encabezado {{{token}}} no existe en el Excel de Casos.")
            return "Casos"
        if choice == "Investigaciones":
            if not in_investigations:
                raise ValueError(f"El encabezado {{{token}}} no existe en el Excel de Investigaciones.")
            return "Investigaciones"
        if in_cases and in_investigations:
            raise ValueError(f"El encabezado {{{token}}} existe en ambos libros. Selecciona su origen en ORIGEN DE LOS MERGEFIELDS.")
        if in_cases:
            return "Casos"
        if in_investigations:
            return "Investigaciones"
        raise ValueError(f"No se encontró el encabezado {{{token}}} en ninguno de los libros.")

    def _legacy_format_value(self, token, value):
        if pd.isna(value):
            return ""
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return value.strftime("%m/%d/%Y")
        text = str(value).strip()
        if token == "FECHA":
            return pd.to_datetime(value, errors="raise", dayfirst=False).strftime("%m/%d/%Y")
        if token in {"COOPERATIVA", "RECIPIENTE", "CONTROL"}:
            return text.upper()
        return text

    def _legacy_generate(self):
        cases_path, investigations_path = Path(self.legacy_cases_path.get()), Path(self.legacy_investigations_path.get())
        output_folder = Path(self.legacy_output_folder.get())
        if not cases_path.is_file() or not investigations_path.is_file():
            messagebox.showerror("LEGACY | Faltan archivos", "Selecciona los dos libros Excel.")
            return
        if not output_folder.is_dir():
            messagebox.showerror("LEGACY | Falta carpeta", "Selecciona una carpeta de salida válida.")
            return
        self.legacy_generate_button.configure(state="disabled")
        self.legacy_status.configure(text="Relacionando registros por CONTROL y generando notas…")
        self.root.update_idletasks()
        try:
            cases = pd.read_excel(cases_path)
            investigations = pd.read_excel(investigations_path)
            cases.columns = [str(c).strip().upper() for c in cases.columns]
            investigations.columns = [str(c).strip().upper() for c in investigations.columns]
            case_headers, investigation_headers = set(cases.columns), set(investigations.columns)
            for source_name, headers in (("Casos", case_headers), ("Investigaciones", investigation_headers)):
                if "CONTROL" not in headers:
                    raise ValueError(f"Falta la columna CONTROL en el Excel de {source_name}.")
            cases = cases.dropna(subset=["CONTROL"]).copy()
            investigations = investigations.dropna(subset=["CONTROL"]).copy()
            cases["_CONTROL_KEY"] = cases["CONTROL"].map(self._legacy_normalize_control)
            investigations["_CONTROL_KEY"] = investigations["CONTROL"].map(self._legacy_normalize_control)
            cases = cases[cases["_CONTROL_KEY"].ne("")]
            investigations = investigations[investigations["_CONTROL_KEY"].ne("")]
            joined = cases.merge(investigations, on="_CONTROL_KEY", how="inner", sort=False, suffixes=("_CASE", "_INV"))
            tokens = self._legacy_tokens()
            source_choices = {token: var.get() for token, var in self.legacy_source_vars.items()}
            self.legacy_source_choices.update(source_choices)
            resolved = {token: self._legacy_resolve_source(token, source_choices.get(token, "Auto"), case_headers, investigation_headers) for token in tokens}
            shared = case_headers & investigation_headers
            def value_for(row, token):
                source = resolved[token]
                column = f"{token}_{'CASE' if source == 'Casos' else 'INV'}" if token in shared else token
                return row[column]
            case_template = self.legacy_case_template.get()
            comment_template = self.legacy_comment_text.get("1.0", "end-1c")
            rows = []
            for _, row in joined.iterrows():
                raw = re.findall(r"\{([^{}]+)\}", case_template)
                if len(raw) == 1 and case_template.strip() == "{" + raw[0] + "}":
                    case_id = value_for(row, raw[0].strip().upper())
                else:
                    case_id = re.sub(r"\{([^{}]+)\}", lambda m: self._legacy_format_value(m.group(1).strip().upper(), value_for(row, m.group(1).strip().upper())), case_template)
                comments = re.sub(r"\{([^{}]+)\}", lambda m: self._legacy_format_value(m.group(1).strip().upper(), value_for(row, m.group(1).strip().upper())), comment_template)
                rows.append({"Caso ID": case_id, "Tipo": "INVESTIGACION DE COOPERATIVA", "Asunto": "", "Fecha": date.today(), "Comentarios": comments})
            frame = pd.DataFrame(rows, columns=["Caso ID", "Tipo", "Asunto", "Fecha", "Comentarios"])
            filename_field = self.legacy_filename_field.get()
            base = f"notas_investigacion_{date.today():%Y%m%d}"
            if filename_field != "Ninguno":
                selected_source = self.legacy_filename_source.get() if filename_field in shared else self._legacy_resolve_source(filename_field, "Auto", case_headers, investigation_headers)
                col = f"{filename_field}_{'CASE' if selected_source == 'Casos' else 'INV'}" if filename_field in shared else filename_field
                vals = []
                seen = set()
                for v in joined[col].tolist():
                    if pd.isna(v):
                        continue
                    if isinstance(v, (pd.Timestamp, datetime, date)):
                        part = v.strftime("%Y%m%d")
                    elif isinstance(v, float) and v.is_integer():
                        part = str(int(v))
                    else:
                        part = str(v).strip()
                    part = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", part)
                    part = re.sub(r"\s+", "_", part)
                    part = re.sub(r"_+", "_", part).strip(" ._")
                    if part and part.casefold() not in seen:
                        seen.add(part.casefold())
                        vals.append(part)
                if vals:
                    base += "_" + "_".join(vals)[:max(1, 220-len(base)-1)].rstrip(" ._")
            output_path = output_folder / f"{base}.xlsx"
            counter = 2
            while output_path.exists():
                output_path = output_folder / f"{base}_{counter}.xlsx"
                counter += 1
            with pd.ExcelWriter(output_path, engine="openpyxl", date_format="mm/dd/yyyy") as writer:
                frame.to_excel(writer, index=False, sheet_name="Notas")
                sheet = writer.sheets["Notas"]
                sheet.freeze_panes = "A2"
                sheet.auto_filter.ref = sheet.dimensions
                for col, width in {"A":18,"B":34,"C":18,"D":14,"E":105}.items():
                    sheet.column_dimensions[col].width = width
                for cell in sheet[1]:
                    cell.fill = PatternFill("solid", fgColor="17365D")
                    cell.font = Font(color="FFFFFF", bold=True)
                    cell.alignment = Alignment(vertical="center")
                for cell in sheet["D"][1:]:
                    cell.number_format = "mm/dd/yyyy"
                for row_cells in sheet.iter_rows(min_row=2, min_col=5, max_col=5):
                    row_cells[0].alignment = Alignment(wrap_text=True, vertical="top")
            self.legacy_status.configure(text=f"Completado: {len(frame)} notas | {output_path}")
            messagebox.showinfo("LEGACY | Proceso terminado", f"Se generaron {len(frame)} notas.\n\nArchivo:\n{output_path}")
        except Exception as error:
            LOGGER.exception("LEGACY generation failed")
            self.legacy_status.configure(text="No se pudo completar la generación LEGACY.")
            messagebox.showerror("LEGACY | Error al generar", str(error))
        finally:
            self.legacy_generate_button.configure(state="normal")

    def _build_manual_tab(self):
        """Build the in-app Spanish operating manual."""
        tab = self.tab_manual
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            tab,
            text="MANUAL DE USUARIO",
            font=TITLE_FONT,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))

        content = ctk.CTkScrollableFrame(tab, corner_radius=8)
        content.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        content.grid_columnconfigure(0, weight=1)

        sections = [
            ("1. FLUJO GENERAL", "El programa toma un único archivo Excel, evalúa las reglas de los grupos seleccionados y genera las notas de las plantillas habilitadas. La salida es un nuevo archivo Excel; el archivo fuente no se modifica."),
            ("2. GENERACIÓN", "Selecciona el Excel de entrada y marca todos los grupos que participarán. No hay un límite fijo de grupos por ejecución ni de grupos coincidentes por fila. La selección determina qué conjuntos de reglas y plantillas se evaluarán. Revisa el resumen o la vista previa disponible antes de generar."),
            ("3. GRUPOS Y REGLAS", "Un grupo reúne plantillas y define en qué filas puede trabajar. Las reglas se evalúan por fila: VALUE_EQUALS compara un valor exacto; VALUE_CONTAINS busca texto dentro del valor; COLUMN_EMPTY acepta celdas vacías; COLUMN_IS_NOT_EMPTY acepta celdas con contenido. Si una fila no cumple las reglas de un grupo, ese grupo no genera notas para esa fila."),
            ("4. PLANTILLAS DENTRO DE LOS GRUPOS", "Toda la asignación se administra desde el tab GRUPOS. Selecciona un grupo y utiliza el panel AGREGAR PLANTILLAS AL GRUPO: busca, marca una o varias plantillas disponibles y pulsa AGREGAR SELECCIONADAS. Las plantillas asignadas aparecen en PLANTILLAS DEL GRUPO; activa o apaga cada una con su casilla y utiliza el menú contextual para quitarla. No existe un tab separado llamado BIBLIOTECA. Cada grupo tiene interruptores ON/OFF independientes para sus plantillas. ON permite que el grupo utilice esa plantilla; OFF la excluye por completo en ese grupo: no la evalúa ni intenta resolver sus campos. Una misma plantilla puede estar habilitada en varios grupos."),
            ("5. EDITOR DE PLANTILLAS", "NOMBRE DE PLANTILLA: nombre interno para reconocerla y asignarla. TIPO DE NOTA: texto que se coloca en la columna TIPO del resultado; admite mergefields. MODO DE GENERACIÓN: TODAS LAS FILAS genera una nota por registro; CONDICIÓN exige que la columna indicada tenga un valor. COLUMNA CONDICIONANTE: escribe el encabezado entre llaves, por ejemplo {TELEFONO}. COMENTARIOS: cuerpo de la nota; escribe los mergefields entre llaves, por ejemplo {FECHA} o {NUMERO DE CUENTA}. La plantilla es una definición; su activación se configura dentro de cada grupo."),
            ("6. MERGEFIELDS", "Los nombres entre llaves deben corresponder a encabezados del Excel. Ejemplo: si el encabezado es TELEFONO, utiliza {TELEFONO}. El nombre debe coincidir con la columna, ignorando mayúsculas/minúsculas y espacios externos. Los campos de la plantilla se sustituyen por el valor de la fila que se está procesando."),
            ("7. PRESETS Y COMBINACIONES", "Los presets o grupos de plantillas permiten reutilizar combinaciones guardadas. Antes de generar, confirma qué grupos seleccionaste y qué plantillas están ON dentro de cada grupo. La pertenencia de una plantilla a varios grupos no implica que se active en todos: cada asignación conserva su propio interruptor."),
            ("8. ARCHIVOS DE SALIDA", "El destino puede ser CACHE, SOURCE o CUSTOM según la CONFIGURACIÓN DE SALIDA en GENERACIÓN. Los archivos generados incluyen timestamp para evitar confusiones entre ejecuciones. CACHE guarda dentro de la carpeta de archivos del programa; SOURCE utiliza la ubicación asociada al archivo fuente; CUSTOM utiliza la carpeta elegida por el usuario."),
            ("9. TERMINAL E HISTORIAL", "TERMINAL muestra los eventos y errores de la ejecución. Si ocurre un error, consulta el registro para identificar la causa y corregir el archivo o la configuración. HISTORIAL conserva los datos de ejecuciones anteriores y la ruta del archivo generado."),
            ("10. RECOMENDACIONES", "Prueba primero con una copia pequeña del Excel. Verifica que los encabezados estén escritos correctamente, que las columnas condicionantes contengan los valores esperados y que las plantillas estén ON en los grupos correctos. Comprueba una muestra del Excel generado antes de utilizarlo como resultado definitivo."),
            ("11. LEGACY | PROPÓSITO Y DIFERENCIA", "LEGACY es un generador independiente del flujo principal. En lugar de utilizar un solo Excel con grupos y reglas, trabaja con dos libros: Casos e Investigaciones. Relaciona sus registros mediante la columna CONTROL y genera notas de investigación de cooperativa con la estructura histórica. La configuración de plantillas, grupos y reglas del generador principal no controla este módulo."),
            ("12. LEGACY | ARCHIVOS DE ENTRADA Y RELACIÓN", "Selecciona el Excel de Casos y el Excel de Investigaciones. Ambos deben contener una columna CONTROL. El programa normaliza ese valor para relacionar los registros y utiliza una relación interna (INNER JOIN): solo se procesan las claves CONTROL que tengan correspondencia en ambos libros. Las filas con CONTROL vacío se excluyen. Si una clave aparece varias veces en cualquiera de los libros, la relación puede producir varias combinaciones de filas; revisa que CONTROL identifique los registros como esperas."),
            ("13. LEGACY | PLANTILLAS Y MERGEFIELDS", "PLANTILLA PARA CASO ID define el contenido de la columna Caso ID del resultado. Si contiene únicamente un mergefield, se conserva el valor original de esa celda; si combina texto y mergefields, se construye un texto con los valores sustituidos. PLANTILLA DE COMENTARIOS define el contenido de Comentarios. Escribe cada encabezado como {NOMBRE DE COLUMNA}. Los mergefields se buscan en los dos libros seleccionados. La plantilla inicial de comentarios utiliza {FECHA}, {COOPERATIVA}, {RECIPIENTE} y {CONTROL}; puedes modificarla según los encabezados disponibles."),
            ("14. LEGACY | ORIGEN DE LOS CAMPOS", "La sección ORIGEN DE LOS MERGEFIELDS muestra los campos detectados y permite indicar de dónde debe obtenerse cada uno: AUTO, CASOS o INVESTIGACIONES. AUTO resuelve el campo cuando existe en un solo libro. Si el mismo encabezado existe en ambos, debes elegir explícitamente su origen; si seleccionas un libro que no contiene el encabezado, la generación informa el error. FECHA se presenta en formato MM/DD/AAAA. Los valores de COOPERATIVA, RECIPIENTE y CONTROL se convierten a mayúsculas; los demás valores conservan su texto."),
            ("15. LEGACY | OUTPUT FILENAME Y RESULTADO", "En OUTPUT FILENAME | CAMPO puedes elegir Ninguno o un encabezado de los libros para incorporar sus valores únicos al nombre del archivo. Si el campo existe en ambos libros, selecciona también el origen. Los valores vacíos se omiten y los caracteres no permitidos en nombres de archivo se sustituyen. El nombre comienza con notas_investigacion_YYYYMMDD; si el archivo ya existe, se añade una numeración para no sobrescribirlo. El resultado es un Excel con las columnas Caso ID, Tipo, Asunto, Fecha y Comentarios. Tipo se establece como INVESTIGACION DE COOPERATIVA, Asunto queda vacío y Fecha corresponde al día de ejecución. El archivo fuente no se modifica."),
            ("16. LEGACY | PROCEDIMIENTO Y ERRORES", "Selecciona ambos libros, selecciona la carpeta de salida, revisa las plantillas y confirma el origen de los campos compartidos. Configura OUTPUT FILENAME si deseas incluir valores en el nombre y pulsa GENERAR NOTAS LEGACY. Si falta CONTROL, un mergefield no existe o no tiene un origen válido, corrige los encabezados o el mapeo indicado y vuelve a ejecutar. Verifica el número de notas y abre el Excel resultante para comprobar una muestra de Caso ID y Comentarios."),
        ]

        for index, (heading, body) in enumerate(sections):
            card = ctk.CTkFrame(content, corner_radius=7)
            card.grid(row=index, column=0, sticky="ew", padx=6, pady=5)
            card.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(
                card,
                text=heading,
                font=SECTION_FONT,
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))
            ctk.CTkLabel(
                card,
                text=body,
                font=BODY_FONT,
                justify="left",
                anchor="w",
                wraplength=1050,
            ).grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 10))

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
        if not hasattr(self, "template_tree"):
            return
        for widget in self.template_tree.winfo_children():
            widget.destroy()
        self.templates = self.database.get_templates()
        self.template_folders = self.database.get_template_folders()
        self.folder_by_id = {int(f["id"]): f for f in self.template_folders}
        self.templates_by_folder = {}
        for template in self.templates:
            self.templates_by_folder.setdefault(template.get("folder_id"), []).append(template)
        self.folder_children = {}
        for folder in self.template_folders:
            self.folder_children.setdefault(folder.get("parent_id"), []).append(folder)
        query = self.template_search_var.get().strip().casefold()
        if query:
            self.expanded_template_folders.update(int(f["id"]) for f in self.template_folders)
        self.template_folder_lookup = {f["name"]: f["id"] for f in self.template_folders}
        self.folder_name_by_id = {f["id"]: f["name"] for f in self.template_folders}

        def add_template(template, depth):
            if query and query not in template["name"].casefold():
                return
            row = ctk.CTkFrame(self.template_tree, fg_color="transparent", corner_radius=5)
            row.pack(fill="x", padx=2, pady=1)
            row.pack_configure(padx=(depth * 17 + 18, 2))
            button = ctk.CTkButton(row, text=template["name"], image=lucide_icon("file-text", size=16), compound="left", anchor="w", height=29, fg_color="transparent", text_color=(COLORS["primary"], COLORS["light"]), hover_color=COLORS["dark"], command=lambda item=template: self._select_template(item))
            button.pack(fill="x")
            for widget in (row, button):
                widget._gaspar_tree_target = ("template", int(template["id"]))
                widget.bind("<ButtonPress-1>", lambda event, item=template: self._tree_drag_begin("template", item["id"], event))
            button.bind("<Button-3>", lambda event, item=template: self._template_context_menu(event, item))

        def add_folder(folder, depth=0):
            folder_id = int(folder["id"])
            children = self.folder_children.get(folder_id, [])
            templates = self.templates_by_folder.get(folder_id, [])
            expanded = folder_id in self.expanded_template_folders or bool(query)
            row = ctk.CTkFrame(self.template_tree, fg_color=("#E8F0F8", "#26394B") if self.template_folder_var.get() == str(folder_id) else "transparent", corner_radius=5)
            row.pack(fill="x", padx=2, pady=1)
            row.pack_configure(padx=(depth * 17 + 2, 2))
            arrow = "chevron-down" if expanded else "chevron-right"
            toggle = ctk.CTkButton(row, text="", image=lucide_icon(arrow, size=13), width=22, height=28, fg_color="transparent", hover_color=COLORS["dark"], command=lambda fid=folder_id: self._toggle_template_folder(fid))
            toggle.pack(side="left", padx=(2, 0))
            label = ctk.CTkButton(row, text=f'{folder["name"]}  ({len(templates)})', image=lucide_icon("folder-open" if expanded else "folder", size=16), compound="left", anchor="w", height=29, fg_color="transparent", hover_color=COLORS["dark"], text_color=(COLORS["primary"], COLORS["light"]), command=lambda fid=folder_id: self._open_template_folder(fid))
            label.pack(side="left", fill="x", expand=True)
            for widget in (row, label, toggle):
                widget._gaspar_tree_target = ("folder", folder_id)
                widget.bind("<ButtonPress-1>", lambda event, fid=folder_id: self._tree_drag_begin("folder", fid, event))
                widget.bind("<Button-3>", lambda event, f=folder: self._folder_context_menu(event, f))
            if expanded:
                for child in children:
                    add_folder(child, depth + 1)
                for template in templates:
                    add_template(template, depth + 1)

        root_row = ctk.CTkFrame(self.template_tree, fg_color=("#E8F0F8", "#26394B") if self.template_folder_var.get() == "root" else "transparent", corner_radius=5)
        root_row.pack(fill="x", padx=2, pady=(2, 4))
        root_label = ctk.CTkButton(root_row, text=f'Sin carpeta  ({len(self.templates_by_folder.get(None, []))})', image=lucide_icon("folder-open", size=16), compound="left", anchor="w", height=30, fg_color="transparent", hover_color=COLORS["dark"], command=lambda: self._open_template_folder(None))
        root_label.pack(fill="x")
        root_row._gaspar_tree_target = ("root", None)
        root_label._gaspar_tree_target = ("root", None)
        root_label.bind("<Button-3>", self._root_context_menu)
        for template in self.templates_by_folder.get(None, []):
            add_template(template, 1)
        for folder in self.folder_children.get(None, []):
            add_folder(folder, 0)
        self._refresh_active_checkboxes()

    def _toggle_template_folder(self, folder_id):
        if folder_id in self.expanded_template_folders:
            self.expanded_template_folders.remove(folder_id)
        else:
            self.expanded_template_folders.add(folder_id)
        self._refresh_templates()

    def _open_template_folder(self, folder_id):
        self.template_folder_var.set("root" if folder_id is None else str(folder_id))
        if folder_id is not None:
            self.expanded_template_folders.add(int(folder_id))
        self._refresh_templates()

    def _tree_drag_begin(self, item_type, item_id, event=None):
        self._tree_drag_source = (item_type, int(item_id))
        self._tree_drag_active = True
        self._tree_drag_start = (event.x_root, event.y_root) if event is not None else None

    def _tree_drop_target_at(self, x_root, y_root):
        widget = self.root.winfo_containing(x_root, y_root)
        while widget is not None:
            target = getattr(widget, "_gaspar_tree_target", None)
            if target:
                kind, item_id = target
                if kind == "folder":
                    return widget, int(item_id)
                if kind == "root":
                    return widget, None
                # Dropping over a template is not a move destination.
                return None, "INVALID"
            if widget is self.template_tree:
                return widget, None
            try:
                widget = widget.master
            except Exception:
                break
        return None, "OUTSIDE"

    def _tree_drag_motion(self, event):
        if not self._tree_drag_active or not self._tree_drag_source or self._tree_drag_start is None:
            return
        sx, sy = self._tree_drag_start
        if max(abs(event.x_root - sx), abs(event.y_root - sy)) < 7:
            return
        if self._tree_drag_ghost is None:
            item_type, item_id = self._tree_drag_source
            if item_type == "template":
                item = next((x for x in self.templates if int(x["id"]) == item_id), None)
                label = item["name"] if item else "Plantilla"
                icon = "📄"
            else:
                item = self.folder_by_id.get(item_id, {})
                label = item.get("name", "Carpeta")
                icon = "📁"
            ghost = tk.Toplevel(self.root)
            ghost.overrideredirect(True)
            ghost.attributes("-topmost", True)
            ghost.attributes("-alpha", 0.88)
            frame = tk.Frame(ghost, bg="#193F5C", padx=10, pady=6, bd=1, relief="solid")
            frame.pack()
            tk.Label(frame, text=f"{icon}  {label}", bg="#193F5C", fg="#FFFFFF", font=("Segoe UI", 10, "bold")).pack()
            self._tree_drag_ghost = ghost
        self._tree_drag_ghost.geometry(f"+{event.x_root + 14}+{event.y_root + 14}")
        target_widget, target_id = self._tree_drop_target_at(event.x_root, event.y_root)
        if target_widget is not self._tree_drop_target_widget:
            self._tree_clear_drop_highlight()
            self._tree_drop_target_widget = target_widget
            if target_widget is not None:
                try:
                    target_widget.configure(fg_color=("#DCEBFA", "#315D7D"))
                except Exception:
                    pass
        if self._tree_hover_expand_after is not None:
            self.root.after_cancel(self._tree_hover_expand_after)
            self._tree_hover_expand_after = None
        if target_id not in (None, "INVALID", "OUTSIDE"):
            self._tree_hover_expand_after = self.root.after(650, lambda fid=target_id: self._tree_auto_expand_drop_target(fid))

    def _tree_auto_expand_drop_target(self, folder_id):
        self._tree_hover_expand_after = None
        if not self._tree_drag_active or folder_id in self.expanded_template_folders:
            return
        self.expanded_template_folders.add(folder_id)
        self._refresh_templates()
        # Refresh recreates widgets; the drop highlight will be recalculated on next motion.
        self._tree_drop_target_widget = None

    def _tree_clear_drop_highlight(self):
        widget = self._tree_drop_target_widget
        if widget is not None:
            try:
                widget.configure(fg_color="transparent")
            except Exception:
                pass
        self._tree_drop_target_widget = None

    def _tree_destroy_drag_ghost(self):
        if self._tree_drag_ghost is not None:
            try:
                self._tree_drag_ghost.destroy()
            except Exception:
                pass
            self._tree_drag_ghost = None
        self._tree_clear_drop_highlight()
        if self._tree_hover_expand_after is not None:
            self.root.after_cancel(self._tree_hover_expand_after)
            self._tree_hover_expand_after = None

    def _tree_global_release(self, event):
        if not self._tree_drag_active:
            return
        if self._tree_drag_start is not None:
            sx, sy = self._tree_drag_start
            distance = max(abs(event.x_root - sx), abs(event.y_root - sy))
            if distance < 7:
                self._tree_drag_source = None
                self._tree_drag_active = False
                self._tree_drag_start = None
                self._tree_destroy_drag_ghost()
                return
        _target_widget, target_id = self._tree_drop_target_at(event.x_root, event.y_root)
        self._tree_destroy_drag_ghost()
        if target_id not in ("INVALID", "OUTSIDE"):
            self._tree_drag_end(target_id)
        else:
            self._tree_drag_source = None
            self._tree_drag_active = False
            self._tree_drag_start = None

    def _tree_drag_end(self, target_folder_id):
        source = self._tree_drag_source
        self._tree_drag_source = None
        self._tree_drag_active = False
        self._tree_drag_start = None
        self._tree_destroy_drag_ghost()
        if not source:
            return
        item_type, item_id = source
        if item_type == "folder" and target_folder_id == item_id:
            return
        try:
            if item_type == "template":
                self.database.move_template_to_folder(item_id, target_folder_id)
            else:
                folder = self.folder_by_id[item_id]
                self.database.save_template_folder(item_id, folder["name"], target_folder_id)
            if target_folder_id is not None:
                self.expanded_template_folders.add(int(target_folder_id))
            self._refresh_templates()
            self.status_var.set("Elemento movido correctamente.")
        except Exception as error:
            messagebox.showerror("No se pudo mover", str(error))

    def _root_context_menu(self, event):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Nueva plantilla", command=self._new_template)
        menu.add_command(label="Nueva carpeta en Root", command=lambda: self._create_template_folder(force_root=True))
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    def _folder_context_menu(self, event, folder):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Abrir / expandir", command=lambda: self._open_template_folder(folder["id"]))
        menu.add_command(label="Nueva subcarpeta", command=lambda: self._create_template_folder(folder["id"]))
        menu.add_command(label="Renombrar", command=lambda: self._rename_template_folder(folder["id"]))
        menu.add_command(label="Eliminar", command=lambda: self._delete_template_folder(folder["id"]))
        menu.tk_popup(event.x_root, event.y_root)

    def _template_context_menu(self, event, template):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Abrir plantilla", command=lambda: self._select_template(template))
        menu.add_command(label="Mover a Sin carpeta", command=lambda: self._move_template_to_folder(template, None))
        move_menu = tk.Menu(menu, tearoff=False)
        for folder in self.template_folders:
            move_menu.add_command(label=folder["name"], command=lambda fid=folder["id"]: self._move_template_to_folder(template, fid))
        menu.add_cascade(label="Mover a carpeta", menu=move_menu)
        menu.tk_popup(event.x_root, event.y_root)

    def _move_template_to_folder(self, template, folder_id):
        self.database.move_template_to_folder(template["id"], folder_id)
        if folder_id is not None:
            self.expanded_template_folders.add(int(folder_id))
        self._refresh_templates()
        self.status_var.set(f'Plantilla movida: {template["name"]}')

    def _create_template_folder(self, parent_id=None, force_root=False):
        if force_root:
            parent_id = None
        elif parent_id is None:
            selected = self.template_folder_var.get()
            if selected not in {"root", "Todas las carpetas"}:
                try:
                    parent_id = int(selected)
                except (TypeError, ValueError):
                    parent_id = None
        name = simpledialog.askstring("Nueva carpeta", "Nombre de la carpeta:", parent=self.root)
        if name is None:
            return
        try:
            folder_id = self.database.save_template_folder(None, name, parent_id)
            if parent_id is not None:
                self.expanded_template_folders.add(int(parent_id))
            self.expanded_template_folders.add(int(folder_id))
            self.template_folder_var.set(str(folder_id))
            self._refresh_templates()
            self.status_var.set(f"Carpeta creada: {name.strip()}")
        except Exception as error:
            messagebox.showerror("No se pudo crear la carpeta", str(error))

    def _rename_template_folder(self, folder_id=None):
        if folder_id is None:
            try:
                folder_id = int(self.template_folder_var.get())
            except (TypeError, ValueError):
                messagebox.showinfo("Selecciona una carpeta", "Selecciona una carpeta específica para renombrarla.")
                return
        folder = self.folder_by_id.get(int(folder_id))
        if not folder:
            return
        name = simpledialog.askstring("Renombrar carpeta", "Nuevo nombre:", initialvalue=folder["name"], parent=self.root)
        if name is None:
            return
        try:
            self.database.save_template_folder(folder_id, name, folder.get("parent_id"))
            self._refresh_templates()
        except Exception as error:
            messagebox.showerror("No se pudo renombrar", str(error))

    def _delete_template_folder(self, folder_id=None):
        if folder_id is None:
            try:
                folder_id = int(self.template_folder_var.get())
            except (TypeError, ValueError):
                messagebox.showinfo("Selecciona una carpeta", "Selecciona una carpeta específica para eliminarla.")
                return
        folder = self.folder_by_id.get(int(folder_id))
        if not folder:
            return
        if not messagebox.askyesno("Eliminar carpeta", f'¿Eliminar "{folder["name"]}"? Su contenido pasará a "Sin carpeta".'):
            return
        self.database.delete_template_folder(folder_id)
        self.template_folder_var.set("root")
        self._refresh_templates()

    def _select_template(self, template):

        self.selected_template_id = template["id"]
        self.selected_template_folder_id = template.get("folder_id")
        if template.get("folder_id") is not None:
            self.template_folder_var.set(str(template["folder_id"]))
            self.expanded_template_folders.add(int(template["folder_id"]))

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

        self.selected_template_id = None
        try:
            self.selected_template_folder_id = int(self.template_folder_var.get())
        except (TypeError, ValueError):
            self.selected_template_folder_id = None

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

        try:

            template_id = self.database.save_template(
                template_id=self.selected_template_id,
                name=name,
                note_type=note_type,
                comments=comments,
                mode=mode,
                condition_column=condition_column,
                active=True,
                folder_id=self.selected_template_folder_id,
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
    # GENERATION OUTPUT SETTINGS ACTIONS
    # --------------------------------------------------------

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

        use_group_rules = bool(self.config.get("group_rules_enabled", False))
        if not use_group_rules:
            messagebox.showerror(
                "Reglas de grupos",
                "Activa la asignación automática en REGLAS DE GRUPOS para generar mediante grupos.",
            )
            return

        selected_group_ids = [
            group_id for group_id, variable in self.group_generation_vars.items()
            if variable.get()
        ]
        if not selected_group_ids:
            messagebox.showerror("Grupos", "Selecciona al menos un grupo para generar.")
            return
        templates = self.database.get_templates()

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
            args=(input_path, templates, selected_group_ids),
            daemon=True,
        )

        worker.start()

    def _generation_worker(
        self,
        input_path,
        templates,
        selected_group_ids,
    ):

        try:

            result = self.service.execute(
                input_path,
                templates,
                selected_group_ids=selected_group_ids,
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
                lambda error_message=str(error): self._generation_error(error_message),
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


    # --------------------------------------------------------
    # GROUPS TAB
    # --------------------------------------------------------

    def _build_groups_tab(self):
        """Build the group workspace with explicit lifecycle and bulk assignment controls."""
        tab = self.tab_groups
        tab.grid_columnconfigure(0, weight=0, minsize=235)
        tab.grid_columnconfigure(1, weight=2, minsize=300)
        tab.grid_columnconfigure(2, weight=1, minsize=300)
        tab.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(tab, corner_radius=8)
        left.grid(row=0, column=0, sticky="nsew", padx=6, pady=7)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(left, text="CARPETAS DE GRUPOS", font=TITLE_FONT).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 5))
        folder_tools = ctk.CTkFrame(left, fg_color="transparent")
        folder_tools.grid(row=1, column=0, sticky="ew", padx=7, pady=(0, 3))
        for col in range(3): folder_tools.grid_columnconfigure(col, weight=1)
        ctk.CTkButton(folder_tools, text="+", width=30, height=26, command=self._create_group_folder).grid(row=0,column=0,sticky="ew",padx=1)
        ctk.CTkButton(folder_tools, text="RENOMBRAR", height=26, command=self._rename_group_folder).grid(row=0,column=1,sticky="ew",padx=1)
        ctk.CTkButton(folder_tools, text="ELIMINAR", height=26, command=self._delete_group_folder).grid(row=0,column=2,sticky="ew",padx=1)
        self.group_search_var = ctk.StringVar(value="")
        self.group_search_entry = ctk.CTkEntry(left, textvariable=self.group_search_var, height=30, placeholder_text="Buscar grupo...")
        self.group_search_entry.grid(row=2, column=0, sticky="ew", padx=8, pady=(2, 5))
        self.group_search_entry.bind("<KeyRelease>", lambda _event: self._refresh_groups_and_rules())
        self.groups_list = ctk.CTkScrollableFrame(left)
        self.groups_list.grid(row=3, column=0, sticky="nsew", padx=6, pady=4)
        self.group_folder_selected_var = ctk.StringVar(value="root")
        self.group_folder_expanded = set()
        self.groups_list.bind("<Button-3>", self._group_folder_root_context_menu)
        self.group_name_var = ctk.StringVar()
        self.group_editor_title = ctk.CTkLabel(left, text="NUEVO GRUPO", font=SECTION_FONT, anchor="w")
        self.group_editor_title.grid(row=4, column=0, sticky="ew", padx=9, pady=(10, 2))
        ctk.CTkLabel(left, text="NOMBRE", font=SMALL_FONT).grid(row=5, column=0, sticky="w", padx=9, pady=(5, 1))
        self.group_name_entry = ctk.CTkEntry(left, textvariable=self.group_name_var, height=34, placeholder_text="Ej. INVESTIGACIONES")
        self.group_name_entry.grid(row=6, column=0, sticky="ew", padx=8, pady=4)
        self.group_name_entry.bind("<Return>", lambda _event: self._save_group())
        group_buttons = ctk.CTkFrame(left, fg_color="transparent")
        group_buttons.grid(row=7, column=0, sticky="ew", padx=6, pady=(5, 9))
        group_buttons.grid_columnconfigure((0, 1), weight=1)
        self._button(group_buttons, "NUEVO", self._new_group, height=32).grid(row=0, column=0, sticky="ew", padx=2, pady=2)
        self._button(group_buttons, "GUARDAR CAMBIOS", self._save_group, height=32).grid(row=0, column=1, sticky="ew", padx=2, pady=2)
        self._button(group_buttons, "DUPLICAR GRUPO", self._duplicate_group, height=30).grid(row=1, column=0, sticky="ew", padx=2, pady=(4, 2))
        self._button(group_buttons, "ELIMINAR GRUPO", self._delete_group, height=30, fg_color=COLORS["danger"]).grid(row=1, column=1, sticky="ew", padx=2, pady=(4, 2))
        self.group_form_hint = ctk.CTkLabel(left, text="Crea un grupo y luego asígnale plantillas.", text_color=COLORS["muted"], font=SMALL_FONT, justify="left", wraplength=205)
        self.group_form_hint.grid(row=8, column=0, sticky="ew", padx=9, pady=(0, 9))

        middle = ctk.CTkFrame(tab, corner_radius=8)
        middle.grid(row=0, column=1, sticky="nsew", padx=6, pady=7)
        middle.grid_columnconfigure(0, weight=1)
        middle.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(middle, text="PLANTILLAS DEL GRUPO", font=TITLE_FONT).grid(row=0, column=0, sticky="w", padx=11, pady=(10, 4))
        ctk.CTkLabel(middle, text="Activa o apaga cada plantilla con su casilla. Selecciona el nombre para ver sus detalles. Clic derecho para quitarla.", text_color=COLORS["muted"], wraplength=480, justify="left", font=SMALL_FONT).grid(row=1, column=0, sticky="ew", padx=11, pady=(0, 7))
        self.group_template_frame = ctk.CTkScrollableFrame(middle)
        self.group_template_frame.grid(row=2, column=0, sticky="nsew", padx=8, pady=5)
        self.group_template_vars = {}

        right = ctk.CTkFrame(tab, corner_radius=8)
        right.grid(row=0, column=2, sticky="nsew", padx=6, pady=7)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        right.grid_rowconfigure(5, weight=3)
        right.grid_rowconfigure(8, weight=2)
        ctk.CTkLabel(right, text="REGLAS ASOCIADAS", font=TITLE_FONT).grid(row=0, column=0, sticky="w", padx=10, pady=8)
        self.group_rules_sidebar = ctk.CTkScrollableFrame(right, height=100)
        self.group_rules_sidebar.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)

        ctk.CTkLabel(right, text="AGREGAR PLANTILLAS AL GRUPO", font=TITLE_FONT).grid(row=2, column=0, sticky="w", padx=10, pady=(9, 3))
        ctk.CTkLabel(
            right,
            text="Marca una o varias plantillas disponibles y pulsa AGREGAR SELECCIONADAS. Las ya asignadas aparecen identificadas y no se duplican.",
            text_color=COLORS["muted"], font=SMALL_FONT, justify="left", wraplength=285,
        ).grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 4))
        self.group_template_search_var = ctk.StringVar(value="")
        self.group_template_search_entry = ctk.CTkEntry(right, textvariable=self.group_template_search_var, height=30, placeholder_text="Buscar plantilla por nombre o tipo...")
        self.group_template_search_entry.grid(row=4, column=0, sticky="ew", padx=8, pady=(2, 4))
        self.group_template_search_entry.bind("<KeyRelease>", lambda _event: self._refresh_group_template_picker())
        self.group_templates_sidebar = ctk.CTkScrollableFrame(right)
        self.group_templates_sidebar.grid(row=5, column=0, sticky="nsew", padx=6, pady=4)
        picker_actions = ctk.CTkFrame(right, fg_color="transparent")
        picker_actions.grid(row=6, column=0, sticky="ew", padx=7, pady=(3, 5))
        picker_actions.grid_columnconfigure(0, weight=1)
        self.group_picker_count = ctk.CTkLabel(picker_actions, text="0 seleccionadas", font=SMALL_FONT, text_color=COLORS["muted"])
        self.group_picker_count.grid(row=0, column=0, sticky="w", padx=2)
        self._button(picker_actions, "SELECCIONAR VISIBLES", self._select_visible_group_templates, height=28, width=150).grid(row=1, column=0, sticky="ew", pady=(4, 3))
        self._button(picker_actions, "AGREGAR SELECCIONADAS", self._add_selected_group_members, height=36).grid(row=2, column=0, sticky="ew", pady=2)
        ctk.CTkLabel(right, text="DETALLES DE PLANTILLA", font=TITLE_FONT).grid(row=7, column=0, sticky="w", padx=10, pady=(8, 2))
        self.group_template_details = ctk.CTkFrame(right, corner_radius=7)
        self.group_template_details.grid(row=8, column=0, sticky="nsew", padx=6, pady=(2, 6))
        right.grid_rowconfigure(7, weight=2)
        self.group_template_picker_vars = {}
        self.pending_group_template_ids = set()
        self.group_template_expanded_folders = set()
        self.selected_group_template_id = None
        self.selected_group_id = None
        self._refresh_groups_and_rules()

    # --------------------------------------------------------
    # GROUP RULES TAB
    # --------------------------------------------------------

    def _build_group_rules_tab(self):
        tab = self.tab_group_rules
        tab.grid_columnconfigure(0, weight=0, minsize=225)
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        groups_sidebar = ctk.CTkFrame(tab, corner_radius=8)
        groups_sidebar.grid(row=0, column=0, sticky="nsew", padx=(7, 5), pady=7)
        groups_sidebar.grid_columnconfigure(0, weight=1)
        groups_sidebar.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            groups_sidebar,
            text="CARPETAS DE GRUPOS",
            font=(FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(9, 3))
        self.rules_template_search_var = ctk.StringVar(value="")
        rules_template_search = ctk.CTkEntry(
            groups_sidebar, textvariable=self.rules_template_search_var,
            height=29, placeholder_text="Buscar grupo...",
        )
        rules_template_search.grid(row=1, column=0, sticky="ew", padx=7, pady=3)
        rules_template_search.bind("<KeyRelease>", lambda _event: self._refresh_rules_template_sidebar())
        self.rules_groups_sidebar = ctk.CTkScrollableFrame(groups_sidebar, width=205)
        self.rules_groups_sidebar.grid(row=2, column=0, sticky="nsew", padx=6, pady=6)
        self.rules_group_folder_var = ctk.StringVar(value="root")
        self.rules_group_expanded_folders = set()
        self.rules_group_filter_ids = None

        rules_content = ctk.CTkFrame(tab, fg_color="transparent")
        rules_content.grid(row=0, column=1, sticky="nsew", padx=(5, 7), pady=7)
        rules_content.grid_columnconfigure(0, weight=1)
        rules_content.grid_rowconfigure(2, weight=1)

        self.rules_enabled_var = ctk.BooleanVar(
            value=bool(self.config.get("group_rules_enabled", False))
        )
        ctk.CTkCheckBox(
            rules_content,
            text="ACTIVAR ASIGNACIÓN AUTOMÁTICA DE GRUPOS POR REGLAS",
            variable=self.rules_enabled_var,
            command=self._toggle_group_rules,
            font=SECTION_FONT,
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(3, 10))

        ctk.CTkLabel(
            rules_content,
            text=(
                "Cada grupo se evalúa por separado. La regla coincidente con menor prioridad "
                "numérica determina si ese grupo procesa la fila. Si ninguna coincide, "
                "el grupo la omite. Todos los grupos cuyas reglas coincidan pueden procesar la misma fila."
            ),
            text_color=COLORS["muted"],
            justify="left",
            anchor="w",
            wraplength=900,
            font=SMALL_FONT,
        ).grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 7))

        rules_panel = ctk.CTkFrame(rules_content, corner_radius=8)
        rules_panel.grid(row=2, column=0, sticky="nsew", padx=3, pady=5)
        rules_panel.grid_columnconfigure(0, weight=1)
        rules_panel.grid_rowconfigure(1, weight=1)

        self.rules_filter_label = ctk.CTkLabel(rules_panel, text="MOSTRANDO: TODOS LOS GRUPOS", text_color=COLORS["muted"], anchor="w")
        self.rules_filter_label.grid(row=0, column=0, sticky="ew", padx=10, pady=(7, 0))
        self._button(rules_panel, "MOSTRAR TODAS", self._clear_rules_filter, width=130, height=28).grid(row=0, column=1, padx=8, pady=5)
        self.rules_list = ctk.CTkScrollableFrame(rules_panel, height=220)
        self.rules_list.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=8, pady=7)
        rules_panel.grid_columnconfigure(1, weight=0)

        rule_editor = ctk.CTkFrame(rules_panel, fg_color="transparent")
        rule_editor.grid(row=2, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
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

    def _render_group_folder_tree(self, groups):
        folders=self.database.get_group_folders()
        by_folder={}; children={}
        for group in groups: by_folder.setdefault(group.get("folder_id"),[]).append(group)
        for folder in folders: children.setdefault(folder.get("parent_id"),[]).append(folder)
        query=self.group_search_var.get().strip().casefold()
        self.group_folder_expanded.update(int(f["id"]) for f in folders if query)
        def add_group(group,depth):
            if query and query not in group["name"].casefold(): return
            selected=self.selected_group_id is not None and int(group["id"])==int(self.selected_group_id)
            group_button=ctk.CTkButton(self.groups_list,text=f'{group["name"]}  ·  {len(group.get("template_states",{}))}',anchor="w",height=31,corner_radius=5,
                fg_color=COLORS["primary"] if selected else "transparent",hover_color=COLORS["hover"],text_color="#FFFFFF" if selected else (COLORS["primary"],"#E6EDF4"),
                command=lambda item=group:self._select_group(item))
            group_button.pack(fill="x",padx=(depth*15+19,2),pady=1)
            group_button.bind("<Button-3>",lambda event,item=group:self._group_context_menu(event,item))
        def add_folder(folder,depth=0):
            fid=int(folder["id"]); own=[g for g in by_folder.get(fid,[]) if not query or query in g["name"].casefold()]
            child=[f for f in children.get(fid,[]) if not query or self._group_folder_has_match(int(f["id"]),children,by_folder,query)]
            if query and not own and not child:return
            expanded=fid in self.group_folder_expanded or bool(query)
            row=ctk.CTkFrame(self.groups_list,fg_color=("#E8F0F8","#26394B") if self.group_folder_selected_var.get()==str(fid) else "transparent",corner_radius=5)
            row.pack(fill="x",padx=(depth*15+2,2),pady=1)
            ctk.CTkButton(row,text="",image=lucide_icon("chevron-down" if expanded else "chevron-right",size=13),width=20,height=26,fg_color="transparent",command=lambda x=fid:self._toggle_group_folder(x)).pack(side="left")
            label=ctk.CTkButton(row,text=f'{folder["name"]}  ({len(own)})',image=lucide_icon("folder-open" if expanded else "folder",size=15),compound="left",anchor="w",height=27,fg_color="transparent",text_color=(COLORS["primary"],COLORS["light"]),command=lambda x=fid:self._select_group_folder(x))
            label.pack(side="left",fill="x",expand=True); label.bind("<Button-3>",lambda event,f=folder:self._group_folder_context_menu(event,f))
            row.bind("<Button-3>",lambda event,f=folder:self._group_folder_context_menu(event,f))
            if expanded:
                for sub in child:add_folder(sub,depth+1)
                for group in own:add_group(group,depth+1)
        root=by_folder.get(None,[])
        ctk.CTkLabel(self.groups_list,text=f"SIN CARPETA  ({len(root)})",font=SMALL_FONT,text_color=COLORS["muted"],anchor="w").pack(fill="x",padx=8,pady=(3,2))
        for group in root:add_group(group,0)
        for folder in children.get(None,[]):add_folder(folder,0)
        if not groups:ctk.CTkLabel(self.groups_list,text="Todavía no hay grupos.",text_color=COLORS["muted"]).pack(fill="x",padx=7,pady=8)

    def _toggle_group_folder(self,folder_id):
        if folder_id in self.group_folder_expanded:self.group_folder_expanded.remove(folder_id)
        else:self.group_folder_expanded.add(folder_id)
        self._refresh_groups_and_rules()

    def _select_group_folder(self,folder_id):
        self.group_folder_selected_var.set(str(folder_id)); self.group_folder_expanded.add(int(folder_id)); self._refresh_groups_and_rules()

    def _refresh_groups_and_rules(self):
        groups = self.database.get_groups()
        templates = self.database.get_templates()

        if hasattr(self, "groups_list"):
            for widget in self.groups_list.winfo_children():
                widget.destroy()
            for widget in self.group_template_frame.winfo_children():
                widget.destroy()
            self.group_template_vars.clear()

            self._render_group_folder_tree(groups)
            if hasattr(self, "group_editor_title"):
                editing = self.selected_group_id is not None
                self.group_editor_title.configure(text="EDITAR GRUPO" if editing else "NUEVO GRUPO")
                self.group_form_hint.configure(text=("Los cambios de nombre no alteran las plantillas, sus estados ni las reglas." if editing else "Selecciona o crea un grupo. Después agrega sus plantillas desde el panel derecho, sin salir de GRUPOS."))

            selected_group = next((g for g in groups if self.selected_group_id is not None and int(g["id"]) == int(self.selected_group_id)), None)
            member_states = selected_group.get("template_states", {}) if selected_group else {}
            member_ids = set(member_states)
            for item in templates:
                template_id = int(item["id"])
                if template_id not in member_ids:
                    continue
                is_active = bool(member_states[template_id])
                variable = ctk.BooleanVar(value=is_active)
                self.group_template_vars[template_id] = variable
                is_selected = self.selected_group_template_id == template_id
                member_row = ctk.CTkFrame(
                    self.group_template_frame,
                    height=40,
                    corner_radius=6,
                    border_width=2 if is_selected else 1,
                    border_color=COLORS["primary"] if is_selected else COLORS["muted"],
                    fg_color="transparent",
                )
                member_row.pack(fill="x", padx=3, pady=3)
                member_row._gaspar_template_id = template_id
                member_row.grid_columnconfigure(1, weight=1)
                member_row.grid_rowconfigure(0, weight=1)
                toggle_command = lambda tid=template_id, state=is_active: self._toggle_group_member(tid, not state)
                member_row.bind("<Button-1>", lambda event, command=toggle_command: command())
                toggle_box = ctk.CTkCheckBox(
                    member_row,
                    text="",
                    variable=variable,
                    width=24,
                    height=24,
                    checkbox_width=18,
                    checkbox_height=18,
                    command=lambda tid=template_id, var=variable: self._toggle_group_member(tid, var.get()),
                )
                toggle_box.grid(row=0, column=0, padx=(8, 4), pady=5)
                name_label = ctk.CTkLabel(
                    member_row,
                    text=item["name"],
                    anchor="w",
                    font=(FONT_FAMILY, 10),
                    text_color=(COLORS["primary"], "#E6EDF4"),
                )
                name_label.grid(row=0, column=1, sticky="ew", padx=(4, 6), pady=5)
                name_label.bind(
                    "<Button-1>",
                    lambda event, template=item: self._inspect_group_template(template),
                )
                state_label = ctk.CTkLabel(
                    member_row,
                    text="ON" if is_active else "OFF",
                    width=42,
                    height=24,
                    corner_radius=5,
                    fg_color=COLORS["success"] if is_active else COLORS["dark"],
                    text_color="#FFFFFF",
                    font=(FONT_FAMILY, 9, "bold"),
                )
                state_label.grid(row=0, column=2, padx=(3, 8), pady=5)
                state_label.bind("<Button-1>", lambda event, command=toggle_command: command())
                toggle_box.bind(
                    "<Button-3>",
                    lambda event, tid=template_id: self._show_group_member_context_menu(event, tid),
                )
                member_row.bind(
                    "<Button-3>",
                    lambda event, tid=template_id: self._show_group_member_context_menu(event, tid),
                )
                name_label.bind(
                    "<Button-3>",
                    lambda event, tid=template_id: self._show_group_member_context_menu(event, tid),
                )
                state_label.bind(
                    "<Button-3>",
                    lambda event, tid=template_id: self._show_group_member_context_menu(event, tid),
                )
            if not member_ids:
                ctk.CTkLabel(
                    self.group_template_frame,
                    text="Este grupo todavía no tiene plantillas. En el panel derecho, marca las plantillas disponibles y pulsa AGREGAR SELECCIONADAS.",
                    text_color=COLORS["muted"], justify="left", wraplength=420,
                ).pack(fill="x", padx=8, pady=8)

        if hasattr(self, "rules_groups_sidebar"):
            self._refresh_rules_template_sidebar()

        if hasattr(self, "group_templates_sidebar"):
            self._refresh_group_template_picker()
            self._render_group_template_details()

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
            selected_filter = getattr(self, "rules_group_filter_id", None)
            if hasattr(self, "rules_filter_label"):
                selected_name = getattr(self, "rules_group_filter_name", "")
                folder_filter_active = getattr(self, "rules_group_filter_ids", None) is not None
                if selected_filter is not None:
                    filter_text = f"MOSTRANDO: {selected_name.upper()}"
                elif folder_filter_active:
                    filter_text = "MOSTRANDO REGLAS DE LOS GRUPOS EN LA CARPETA SELECCIONADA"
                else:
                    filter_text = "MOSTRANDO: TODOS LOS GRUPOS"
                self.rules_filter_label.configure(text=filter_text)
            visible_rules = [r for r in all_rules if selected_filter is None or int(r["group_id"]) == int(selected_filter)]
            group_folder_filter_ids = getattr(self, "rules_group_filter_ids", None)
            if group_folder_filter_ids is not None:
                visible_rules = [rule for rule in visible_rules if int(rule["group_id"]) in group_folder_filter_ids]

            for rule in visible_rules:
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

    def _template_folder_index(self):
        """Compatibility helper retained for callers outside the group-folder navigator."""
        templates = self.database.get_templates()
        folders = self.database.get_template_folders()
        by_folder = {}
        for template in templates:
            by_folder.setdefault(template.get("folder_id"), []).append(template)
        children = {}
        folder_by_id = {}
        for folder in folders:
            fid = int(folder["id"])
            folder_by_id[fid] = folder
            children.setdefault(folder.get("parent_id"), []).append(folder)
        return templates, folders, by_folder, children, folder_by_id

    def _refresh_rules_template_sidebar(self):
        """Rules tab has its own group-folder tree; it never reads template_folders."""
        if not hasattr(self, "rules_groups_sidebar"):
            return
        tree = self.rules_groups_sidebar
        for widget in tree.winfo_children():
            widget.destroy()
        groups = self.database.get_groups()
        folders = self.database.get_group_folders()
        by_folder = {}
        children = {}
        for group in groups:
            by_folder.setdefault(group.get("folder_id"), []).append(group)
        for folder in folders:
            children.setdefault(folder.get("parent_id"), []).append(folder)
        query = self.rules_template_search_var.get().strip().casefold()
        self.rules_group_expanded_folders.update(int(f["id"]) for f in folders if query)

        def add_group(group, depth):
            if query and query not in group["name"].casefold():
                return
            selected = getattr(self, "rules_group_filter_id", None) == int(group["id"])
            ctk.CTkButton(tree, text=f'{group["name"]}  ·  {len(group.get("template_states", {}))}', anchor="w", height=28,
                fg_color=COLORS["primary"] if selected else "transparent", text_color="#FFFFFF" if selected else (COLORS["primary"], "#E6EDF4"),
                command=lambda item=group: self._filter_rules_by_group(item)).pack(fill="x", padx=(depth*15+20,3), pady=1)

        def add_folder(folder, depth=0):
            fid=int(folder["id"])
            own=[g for g in by_folder.get(fid,[]) if not query or query in g["name"].casefold()]
            child=[f for f in children.get(fid,[]) if not query or self._group_folder_has_match(int(f["id"]), children, by_folder, query)]
            if query and not own and not child: return
            expanded=fid in self.rules_group_expanded_folders or bool(query)
            row=ctk.CTkFrame(tree,fg_color=("#E8F0F8","#26394B") if self.rules_group_folder_var.get()==str(fid) else "transparent",corner_radius=5)
            row.pack(fill="x",padx=2,pady=1); row.pack_configure(padx=(depth*15+2,2))
            ctk.CTkButton(row,text="",image=lucide_icon("chevron-down" if expanded else "chevron-right",size=13),width=20,height=26,fg_color="transparent",command=lambda x=fid:self._toggle_rules_group_folder(x)).pack(side="left")
            ctk.CTkButton(row,text=f'{folder["name"]}  ({len(own)})',image=lucide_icon("folder-open" if expanded else "folder",size=15),compound="left",anchor="w",height=27,fg_color="transparent",text_color=(COLORS["primary"],COLORS["light"]),command=lambda x=fid:self._filter_rules_by_group_folder(x)).pack(side="left",fill="x",expand=True)
            if expanded:
                for child_folder in child: add_folder(child_folder,depth+1)
                for group in own: add_group(group,depth+1)

        root_groups=[g for g in by_folder.get(None,[]) if not query or query in g["name"].casefold()]
        ctk.CTkButton(tree,text=f"TODOS LOS GRUPOS  ({len(groups)})",anchor="w",height=29,fg_color="transparent",text_color=(COLORS["primary"],"#E6EDF4"),command=self._clear_rules_filter).pack(fill="x",padx=4,pady=(3,4))
        ctk.CTkLabel(tree,text=f"SIN CARPETA  ({len(root_groups)})",font=SMALL_FONT,text_color=COLORS["muted"],anchor="w").pack(fill="x",padx=8,pady=(2,2))
        for group in root_groups: add_group(group,0)
        for folder in children.get(None,[]): add_folder(folder,0)
        if not groups: ctk.CTkLabel(tree,text="Todavía no hay grupos.",text_color=COLORS["muted"]).pack(fill="x",padx=8,pady=8)

    def _group_folder_has_match(self, folder_id, children, by_folder, query):
        if any(query in g["name"].casefold() for g in by_folder.get(folder_id, [])): return True
        return any(self._group_folder_has_match(int(child["id"]),children,by_folder,query) for child in children.get(folder_id,[]))

    def _toggle_rules_group_folder(self, folder_id):
        if folder_id in self.rules_group_expanded_folders: self.rules_group_expanded_folders.remove(folder_id)
        else: self.rules_group_expanded_folders.add(folder_id)
        self._refresh_rules_template_sidebar()

    def _filter_rules_by_group_folder(self, folder_id):
        folders=self.database.get_group_folders(); groups=self.database.get_groups()
        children={}
        for f in folders: children.setdefault(f.get("parent_id"),[]).append(f)
        descendants={int(folder_id)}; pending=[int(folder_id)]
        while pending:
            current=pending.pop()
            for child in children.get(current,[]):
                cid=int(child["id"])
                if cid not in descendants: descendants.add(cid); pending.append(cid)
        ids={int(g["id"]) for g in groups if g.get("folder_id") in descendants}
        self.rules_group_filter_ids=ids; self.rules_group_filter_id=None
        self.rules_group_folder_var.set(str(folder_id)); self._refresh_groups_and_rules()
        folder=next((f for f in folders if int(f["id"])==int(folder_id)),None)
        self.status_var.set(f'Reglas filtradas por carpeta de grupos: {folder["name"] if folder else "CARPETA"}')

    def _group_context_menu(self, event, group):
        menu=tk.Menu(self.root,tearoff=0)
        move_menu=tk.Menu(menu,tearoff=0)
        move_menu.add_command(label="Sin carpeta",command=lambda:self._move_group_to_folder_ui(group,None))
        folders=self.database.get_group_folders()
        by_id={int(f["id"]):f for f in folders}
        def label_for(folder):
            parts=[folder["name"]]; parent=folder.get("parent_id")
            while parent is not None and int(parent) in by_id:
                item=by_id[int(parent)]; parts.insert(0,item["name"]); parent=item.get("parent_id")
            return " / ".join(parts)
        for folder in folders:
            move_menu.add_command(label=label_for(folder),command=lambda fid=int(folder["id"]):self._move_group_to_folder_ui(group,fid))
        menu.add_cascade(label="Mover a carpeta",menu=move_menu)
        menu.add_command(label="Seleccionar grupo",command=lambda:self._select_group(group))
        menu.add_separator()
        menu.add_command(label="Duplicar grupo",command=lambda item=group:self._duplicate_group(item))
        menu.tk_popup(event.x_root,event.y_root)

    def _move_group_to_folder_ui(self, group, folder_id):
        self.database.move_group_to_folder(int(group["id"]),folder_id)
        self._refresh_groups_and_rules()
        self.status_var.set(f'Grupo "{group["name"]}" reorganizado.')

    def _group_folder_context_menu(self, event, folder):
        menu=tk.Menu(self.root,tearoff=0)
        menu.add_command(label="Nueva subcarpeta",command=lambda:self._create_group_folder(int(folder["id"])))
        menu.add_command(label="Renombrar",command=lambda:self._rename_group_folder(int(folder["id"])))
        menu.add_command(label="Eliminar",command=lambda:self._delete_group_folder(int(folder["id"])))
        menu.tk_popup(event.x_root,event.y_root)

    def _group_folder_root_context_menu(self, event):
        menu=tk.Menu(self.root,tearoff=0)
        menu.add_command(label="Nueva carpeta",command=lambda:self._create_group_folder(force_root=True))
        menu.tk_popup(event.x_root,event.y_root)

    def _create_group_folder(self, parent_id=None, force_root=False):
        if force_root: parent_id=None
        elif parent_id is None:
            try: parent_id=int(self.group_folder_selected_var.get())
            except (ValueError,TypeError): parent_id=None
        name=simpledialog.askstring("Nueva carpeta de grupos","Nombre de la carpeta:",parent=self.root)
        if not name: return
        try:
            fid=self.database.save_group_folder(None,name,parent_id)
            self.group_folder_expanded.add(fid)
            self.group_folder_selected_var.set(str(fid))
            self._refresh_groups_and_rules()
        except Exception as error: messagebox.showerror("Carpetas de grupos",str(error))

    def _rename_group_folder(self, folder_id=None):
        if folder_id is None:
            try: folder_id=int(self.group_folder_selected_var.get())
            except (ValueError,TypeError): return
        folder=next((f for f in self.database.get_group_folders() if int(f["id"])==int(folder_id)),None)
        if not folder: return
        name=simpledialog.askstring("Renombrar carpeta","Nuevo nombre:",initialvalue=folder["name"],parent=self.root)
        if name:
            self.database.save_group_folder(folder_id,name,folder.get("parent_id")); self._refresh_groups_and_rules()

    def _delete_group_folder(self, folder_id=None):
        if folder_id is None:
            try: folder_id=int(self.group_folder_selected_var.get())
            except (ValueError,TypeError): return
        folder=next((f for f in self.database.get_group_folders() if int(f["id"])==int(folder_id)),None)
        if not folder: return
        if not messagebox.askyesno("Eliminar carpeta",f'¿Eliminar "{folder["name"]}"? Los grupos y subcarpetas pasarán a Sin carpeta.'):
            return
        self.database.delete_group_folder(folder_id); self.group_folder_selected_var.set("root"); self._refresh_groups_and_rules()

    def _clear_rules_filter(self):
        self.rules_group_filter_id = None
        self.rules_group_filter_ids = None
        self.rules_group_folder_var.set("root")
        self._refresh_groups_and_rules()
        self.status_var.set("Mostrando reglas de todos los grupos.")

    def _filter_rules_by_group(self, group):
        """Filter the rules workspace to one selected group."""
        self.rules_group_filter_id = int(group["id"])
        self.rules_group_filter_ids = None
        self.rules_group_filter_name = group["name"]
        self._refresh_groups_and_rules()
        self.status_var.set(f"Reglas filtradas: {group['name']}")

    def _new_group(self):
        self.selected_group_id = None
        self.selected_group_template_id = None
        self.group_name_var.set("")
        self.pending_group_template_ids = set()
        self.group_template_vars.clear()
        if hasattr(self, "group_template_picker_vars"):
            for variable in self.group_template_picker_vars.values():
                variable.set(False)
        self._refresh_groups_and_rules()
        self.group_name_entry.focus_set()
        self.status_var.set("Nuevo grupo: escribe un nombre y guarda para crearlo.")

    def _select_group(self, group):
        self.selected_group_id = int(group["id"])
        self.selected_group_template_id = None
        self.pending_group_template_ids = set()
        self.group_name_var.set(group["name"])
        for variable in getattr(self, "group_template_picker_vars", {}).values():
            variable.set(False)
        self._refresh_groups_and_rules()
        self.status_var.set(f'Grupo seleccionado: {group["name"]}')

    def _save_group(self):
        name = self.group_name_var.get().strip()
        if not name:
            messagebox.showwarning("Grupo", "Escribe un nombre para el grupo.")
            self.group_name_entry.focus_set()
            return
        try:
            was_new = self.selected_group_id is None
            self.selected_group_id = self.database.save_group(self.selected_group_id, name, None)
            if was_new:
                try:
                    selected_folder = self.group_folder_selected_var.get()
                    folder_id = None if selected_folder == "root" else int(selected_folder)
                    self.database.move_group_to_folder(self.selected_group_id, folder_id)
                except (AttributeError, ValueError, TypeError):
                    pass
            self._refresh_groups_and_rules()
            saved = next((item for item in self.database.get_groups() if int(item["id"]) == self.selected_group_id), None)
            if saved:
                self.group_name_var.set(saved["name"])
            self._refresh_active_checkboxes()
            self.status_var.set(f'Grupo {"creado" if was_new else "actualizado"}: {name}')
        except sqlite3.IntegrityError:
            messagebox.showwarning("Nombre duplicado", "Ya existe un grupo con ese nombre. Usa un nombre diferente.")
            self.group_name_entry.focus_set()
        except Exception as error:
            LOGGER.exception("ERROR GUARDANDO GRUPO")
            messagebox.showerror("Grupo", str(error))

    def _refresh_group_template_picker(self):
        if not hasattr(self, "group_templates_sidebar"):
            return
        previously_selected = set(getattr(self, "pending_group_template_ids", set()))
        previously_selected.update(
            int(tid) for tid, variable in getattr(self, "group_template_picker_vars", {}).items()
            if variable.get()
        )
        self.pending_group_template_ids = previously_selected
        tree = self.group_templates_sidebar
        for widget in tree.winfo_children():
            widget.destroy()
        groups = self.database.get_groups()
        selected_group = next((g for g in groups if self.selected_group_id is not None and int(g["id"]) == int(self.selected_group_id)), None)
        member_states = selected_group.get("template_states", {}) if selected_group else {}
        self.group_template_assigned_ids = {int(tid) for tid in member_states}
        query = self.group_template_search_var.get().strip().casefold() if hasattr(self, "group_template_search_var") else ""
        templates, folders, by_folder, children, _folder_by_id = self._template_folder_index()
        visible_ids = {int(t["id"]) for t in templates if query in t["name"].casefold() or query in t["note_type"].casefold()}
        self.group_template_expanded_folders.update(int(f["id"]) for f in folders if query)
        self.group_template_picker_vars = {}
        if self.selected_group_id is None:
            ctk.CTkLabel(tree, text="Crea o selecciona un grupo para asignarle plantillas.", text_color=COLORS["muted"], justify="left", wraplength=240).pack(fill="x", padx=7, pady=8)
        else:
            def add_template(template, depth):
                tid = int(template["id"])
                if tid not in visible_ids:
                    return
                assigned = tid in member_states
                row = ctk.CTkFrame(tree, corner_radius=5, fg_color="transparent")
                row.pack(fill="x", padx=2, pady=1)
                row.pack_configure(padx=(depth * 15 + 18, 2))
                row.grid_columnconfigure(1, weight=1)
                var = ctk.BooleanVar(value=tid in previously_selected)
                self.group_template_picker_vars[tid] = var
                ctk.CTkCheckBox(
                    row, text="", variable=var, width=22, checkbox_width=16, checkbox_height=16,
                    state="disabled" if assigned else "normal", command=self._on_group_picker_selection_changed,
                ).grid(row=0, column=0, padx=(3, 1), pady=3)
                label = ctk.CTkLabel(
                    row, text=template["name"], anchor="w", justify="left", font=SMALL_FONT,
                    text_color=COLORS["muted"] if assigned else (COLORS["primary"], "#E6EDF4"), wraplength=185,
                )
                label.grid(row=0, column=1, sticky="ew", padx=2, pady=3)
                label.bind("<Button-1>", lambda _event, item=template: self._inspect_group_template(item))
                status = "YA ASIGNADA" if assigned else ("CONDICIONAL" if template["mode"] == "CONDITION" else "DISPONIBLE")
                ctk.CTkLabel(row, text=status, font=(FONT_FAMILY, 8, "bold"), text_color=COLORS["muted"], width=72).grid(row=0, column=2, padx=(1, 3))

            def add_folder(folder, depth=0):
                fid = int(folder["id"])
                own = [t for t in by_folder.get(fid, []) if int(t["id"]) in visible_ids]
                child_folders = [child for child in children.get(fid, []) if not query or self._templates_in_folder_subtree(int(child["id"]), children, by_folder) & visible_ids]
                if query and not own and not child_folders:
                    return
                expanded = fid in self.group_template_expanded_folders or bool(query)
                row = ctk.CTkFrame(tree, fg_color=("#E8F0F8", "#26394B") if expanded else "transparent", corner_radius=5)
                row.pack(fill="x", padx=2, pady=1)
                row.pack_configure(padx=(depth * 15 + 2, 2))
                ctk.CTkButton(
                    row, text="", image=lucide_icon("chevron-down" if expanded else "chevron-right", size=13),
                    width=20, height=27, fg_color="transparent", hover_color=COLORS["dark"],
                    command=lambda folder_id=fid: self._toggle_group_template_folder(folder_id),
                ).pack(side="left", padx=(1, 0))
                ctk.CTkButton(
                    row, text=f'{folder["name"]}  ({len(own)})',
                    image=lucide_icon("folder-open" if expanded else "folder", size=15), compound="left",
                    anchor="w", height=28, fg_color="transparent", hover_color=COLORS["dark"],
                    text_color=(COLORS["primary"], COLORS["light"]),
                    command=lambda folder_id=fid: self._toggle_group_template_folder(folder_id),
                ).pack(side="left", fill="x", expand=True)
                if expanded:
                    for child in child_folders:
                        add_folder(child, depth + 1)
                    for template in own:
                        add_template(template, depth + 1)

            root_templates = [t for t in by_folder.get(None, []) if int(t["id"]) in visible_ids]
            ctk.CTkLabel(tree, text=f'SIN CARPETA  ({len(root_templates)})', font=(FONT_FAMILY, 9, "bold"), text_color=COLORS["muted"], anchor="w").pack(fill="x", padx=7, pady=(5, 2))
            for template in root_templates:
                add_template(template, 0)
            for folder in children.get(None, []):
                add_folder(folder, 0)
            if not visible_ids:
                ctk.CTkLabel(tree, text="No hay plantillas que coincidan.", text_color=COLORS["muted"]).pack(fill="x", padx=7, pady=8)
        self._update_group_picker_count()

    def _toggle_group_template_folder(self, folder_id):
        if folder_id in self.group_template_expanded_folders:
            self.group_template_expanded_folders.remove(folder_id)
        else:
            self.group_template_expanded_folders.add(folder_id)
        self._refresh_group_template_picker()

    def _on_group_picker_selection_changed(self):
        """Update visible selections without discarding selections in collapsed folders."""
        pending = set(getattr(self, "pending_group_template_ids", set()))
        assigned_ids = getattr(self, "group_template_assigned_ids", set())
        for template_id, variable in self.group_template_picker_vars.items():
            if int(template_id) in assigned_ids:
                pending.discard(int(template_id))
            elif variable.get():
                pending.add(int(template_id))
            else:
                pending.discard(int(template_id))
        self.pending_group_template_ids = pending
        self._update_group_picker_count()

    def _update_group_picker_count(self):
        if not hasattr(self, "group_picker_count"):
            return
        count = len(getattr(self, "pending_group_template_ids", set()))
        self.group_picker_count.configure(text=f"{count} seleccionada(s)")

    def _select_visible_group_templates(self):
        assigned_ids = getattr(self, "group_template_assigned_ids", set())
        for template_id, variable in self.group_template_picker_vars.items():
            if int(template_id) in assigned_ids:
                continue
            variable.set(True)
            self.pending_group_template_ids.add(int(template_id))
        self._update_group_picker_count()

    def _add_selected_group_members(self):
        if self.selected_group_id is None:
            messagebox.showinfo("Grupo", "Crea o selecciona un grupo antes de agregar plantillas.")
            return
        selected_ids = sorted(
            int(tid) for tid in self.pending_group_template_ids
            if int(tid) not in getattr(self, "group_template_assigned_ids", set())
        )
        if not selected_ids:
            messagebox.showinfo("Plantillas", "Selecciona al menos una plantilla disponible.")
            return
        try:
            for template_id in selected_ids:
                self.database.set_group_member(self.selected_group_id, template_id, True)
            self.selected_group_template_id = selected_ids[-1]
            self.pending_group_template_ids.difference_update(selected_ids)
            self._refresh_groups_and_rules()
            self._refresh_active_checkboxes()
            self.status_var.set(f"Se agregaron {len(selected_ids)} plantilla(s) al grupo.")
        except Exception as error:
            LOGGER.exception("ERROR AGREGANDO PLANTILLAS AL GRUPO")
            messagebox.showerror("Plantillas", str(error))

    def _inspect_group_template(self, template):
        """Select a template for inspection without changing its membership."""
        self.selected_group_template_id = int(template["id"])
        if hasattr(self, "group_template_frame"):
            for member_row in self.group_template_frame.winfo_children():
                is_selected = getattr(member_row, "_gaspar_template_id", None) == self.selected_group_template_id
                member_row.configure(
                    border_width=2 if is_selected else 1,
                    border_color=COLORS["primary"] if is_selected else COLORS["muted"],
                )
        self._render_group_template_details(template)

    def _show_group_member_context_menu(self, event, template_id):
        """Expose the secondary remove action without a permanent row button."""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(
            label="Quitar del grupo",
            command=lambda tid=template_id: self._remove_group_member(tid),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _render_group_template_details(self, template=None):
        if not hasattr(self, "group_template_details"):
            return
        for widget in self.group_template_details.winfo_children():
            widget.destroy()
        if template is None and self.selected_group_template_id is not None:
            template = next((item for item in self.database.get_templates() if int(item["id"]) == self.selected_group_template_id), None)
        if template is None:
            ctk.CTkLabel(self.group_template_details, text="Selecciona una plantilla para consultar su configuración y comentario.", text_color=COLORS["muted"], justify="left", wraplength=225).pack(fill="x", padx=9, pady=10)
            return
        group = next((item for item in self.database.get_groups() if self.selected_group_id is not None and int(item["id"]) == int(self.selected_group_id)), None)
        states = group.get("template_states", {}) if group else {}
        template_id = int(template["id"])
        membership = states.get(template_id, None)
        if group is None:
            status = "SIN GRUPO SELECCIONADO"
        else:
            status = "ON" if membership is True else "OFF" if membership is False else "NO ASIGNADA"
        mode = "TODAS LAS FILAS" if template["mode"] == "ALL" else "CONDICIONAL"
        details = [
            ("PLANTILLA", template["name"]),
            ("TIPO DE NOTA", template["note_type"]),
            ("MODO DE GENERACIÓN", mode),
            ("ESTADO EN EL GRUPO", status),
        ]
        if template["mode"] == "CONDITION":
            details.append(("COLUMNA CONDICIONANTE", "{" + template["condition_column"] + "}"))
        for label, value in details:
            ctk.CTkLabel(self.group_template_details, text=label, font=SMALL_FONT, text_color=COLORS["muted"], anchor="w").pack(fill="x", padx=9, pady=(5, 0))
            ctk.CTkLabel(self.group_template_details, text=value, font=BODY_FONT, anchor="w", justify="left", wraplength=245).pack(fill="x", padx=9, pady=(0, 2))
        ctk.CTkLabel(self.group_template_details, text="COMENTARIO COMPLETO", font=SMALL_FONT, text_color=COLORS["muted"], anchor="w").pack(fill="x", padx=9, pady=(7, 1))
        comment_box = ctk.CTkTextbox(self.group_template_details, height=125, wrap="word", font=SMALL_FONT)
        comment_box.pack(fill="both", expand=True, padx=8, pady=(0, 7))
        comment_box.insert("1.0", template["comments"])
        comment_box.configure(state="disabled")
        if self.selected_group_id is not None and membership is None:
            ctk.CTkButton(
                self.group_template_details,
                text="AÑADIR AL GRUPO",
                height=29,
                command=lambda tid=template_id: self._add_group_member(tid),
            ).pack(fill="x", padx=8, pady=(0, 8))

    def _add_group_member(self, template_id):
        if self.selected_group_id is None:
            messagebox.showinfo("Grupo", "Guarda o selecciona un grupo antes de añadir miembros.")
            return
        try:
            self.database.set_group_member(self.selected_group_id, int(template_id), True)
            self._refresh_groups_and_rules()
            self._refresh_active_checkboxes()
            self._render_group_template_details()
        except Exception as error:
            LOGGER.exception("ERROR AÑADIENDO MIEMBRO")
            messagebox.showerror("Grupo", str(error))

    def _toggle_group_member(self, template_id, active):
        if self.selected_group_id is None:
            return
        self.database.set_group_member(self.selected_group_id, int(template_id), bool(active))
        self._refresh_groups_and_rules()
        self._refresh_active_checkboxes()
        self.status_var.set(
            f"Plantilla {'ON' if active else 'OFF'} en el grupo seleccionado."
        )

    def _remove_group_member(self, template_id):
        if self.selected_group_id is None:
            return
        if not messagebox.askyesno("Miembro del grupo", "¿Quitar esta plantilla del grupo? La plantilla no se eliminará de la biblioteca."):
            return
        self.database.remove_group_member(self.selected_group_id, int(template_id))
        self._refresh_groups_and_rules()
        self._refresh_active_checkboxes()

    def _duplicate_group(self, group=None):
        """Duplicate the selected group or the group invoked from its context menu."""
        source_group = group
        if source_group is None:
            if self.selected_group_id is None:
                messagebox.showwarning("Duplicar grupo", "Selecciona el grupo que deseas duplicar.")
                return
            source_group = next(
                (item for item in self.database.get_groups()
                 if int(item["id"]) == int(self.selected_group_id)),
                None,
            )
        if source_group is None:
            messagebox.showwarning("Duplicar grupo", "El grupo seleccionado ya no existe.")
            self._refresh_groups_and_rules()
            return

        try:
            new_group_id, new_name = self.database.duplicate_group(int(source_group["id"]))
            self.selected_group_id = int(new_group_id)
            self.selected_group_template_id = None
            self.pending_group_template_ids = set()
            self.group_name_var.set(new_name)
            for variable in getattr(self, "group_template_picker_vars", {}).values():
                variable.set(False)
            folder_id = source_group.get("folder_id")
            if folder_id is not None:
                self.group_folder_expanded.add(int(folder_id))
            self._refresh_groups_and_rules()
            self._refresh_active_checkboxes()
            self.status_var.set(
                f'Grupo duplicado: "{source_group["name"]}" → "{new_name}". '
                "Se copiaron plantillas, estados y reglas."
            )
        except sqlite3.IntegrityError:
            LOGGER.exception("CONFLICTO AL DUPLICAR GRUPO")
            messagebox.showerror("Duplicar grupo", "No se pudo crear la copia por un conflicto de datos.")
        except Exception as error:
            LOGGER.exception("ERROR DUPLICANDO GRUPO")
            messagebox.showerror("Duplicar grupo", str(error))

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
        self.selected_group_template_id = None
        self._new_group()
        self._refresh_groups_and_rules()
        self._refresh_active_checkboxes()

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
