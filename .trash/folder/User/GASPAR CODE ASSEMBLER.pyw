
# ================================================================
# GASPAR CODE ASSEMBLER
# VERSION: 1.0.1
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PYTHON: 3.10+
# DEPENDENCIES: Python Standard Library
# ================================================================

from __future__ import annotations

import re
import sys
import traceback
import tkinter as tk

from pathlib import Path
from datetime import datetime
from tkinter import ttk, filedialog, messagebox


# ================================================================
# CONFIGURATION
# ================================================================

APP_NAME = "GASPAR CODE ASSEMBLER"
APP_VERSION = "1.0.1"

COLOR_PRIMARY = "#245A81"
COLOR_PRIMARY_DARK = "#193F5C"
COLOR_BACKGROUND = "#F2F4F7"
COLOR_PANEL = "#FFFFFF"
COLOR_TEXT = "#202833"
COLOR_MUTED = "#657383"
COLOR_ERROR = "#B42318"
COLOR_WARNING = "#9A6700"
COLOR_SUCCESS = "#18794E"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 15, "bold")
FONT_CODE = ("Consolas", 10)

TAB_SPACES = 4
MAX_RECOVERY_ERRORS = 30


# ================================================================
# DATA CLASSES
# ================================================================

class SourcePart:

    def __init__(self, path: Path, number: int | None):
        self.path = path
        self.number = number
        self.content = ""
        self.error = None


class Diagnostic:

    def __init__(
        self,
        level: str,
        message: str,
        line: int | None = None,
        column: int | None = None,
        source: str = "",
        recovered: bool = False,
    ):
        self.level = level
        self.message = message
        self.line = line
        self.column = column
        self.source = source
        self.recovered = recovered


# ================================================================
# FILE ORDERING
# ================================================================

def natural_file_key(path: Path):

    match = re.fullmatch(
        r"(\d+)",
        path.stem.strip()
    )

    if match:
        return (0, int(match.group(1)), path.name.lower())

    return (1, path.name.lower())


def get_part_number(path: Path):

    match = re.fullmatch(
        r"(\d+)",
        path.stem.strip()
    )

    if match:
        return int(match.group(1))

    return None


# ================================================================
# FILE READING
# ================================================================

def read_text_file(path: Path):

    encodings = (
        "utf-8-sig",
        "utf-8",
        "cp1252",
    )

    last_error = None

    for encoding in encodings:

        try:
            return path.read_text(encoding=encoding)

        except UnicodeDecodeError as exc:
            last_error = exc

    if last_error:
        raise last_error

    raise OSError(f"No fue posible leer {path.name}")


def clean_markdown_wrappers(content: str):

    lines = content.splitlines()

    if len(lines) >= 2:

        first = lines[0].strip()
        last = lines[-1].strip()

        opening = re.fullmatch(
            r"```(?:python|py)?",
            first,
            flags=re.IGNORECASE
        )

        if opening and last == "```":
            lines = lines[1:-1]

    return "\n".join(lines)


# ================================================================
# ASSEMBLY ENGINE
# ================================================================

def load_parts(paths: list[Path]):

    parts = []

    for path in sorted(paths, key=natural_file_key):

        part = SourcePart(
            path,
            get_part_number(path)
        )

        try:
            part.content = read_text_file(path)

        except Exception as exc:
            part.error = str(exc)

        parts.append(part)

    return parts


def assemble_parts(parts: list[SourcePart]):

    valid_parts = [
        part for part in parts
        if part.error is None
    ]

    diagnostics = []
    output = []

    numbers = [
        part.number
        for part in valid_parts
        if part.number is not None
    ]

    if numbers:

        duplicates = sorted({
            number
            for number in numbers
            if numbers.count(number) > 1
        })

        if duplicates:

            diagnostics.append(
                Diagnostic(
                    "ERROR",
                    "Numeración duplicada: "
                    + ", ".join(map(str, duplicates))
                )
            )

        unique_numbers = sorted(set(numbers))

        expected = set(
            range(
                min(unique_numbers),
                max(unique_numbers) + 1
            )
        )

        missing = sorted(
            expected - set(unique_numbers)
        )

        if missing:

            diagnostics.append(
                Diagnostic(
                    "WARNING",
                    "Faltan bloques numerados: "
                    + ", ".join(map(str, missing))
                )
            )

    for part in valid_parts:

        content = clean_markdown_wrappers(
            part.content
        )

        if content and not content.endswith("\n"):
            content += "\n"

        output.append(content)

    for part in parts:

        if part.error:

            diagnostics.append(
                Diagnostic(
                    "ERROR",
                    f"No se pudo leer {part.path.name}: {part.error}"
                )
            )

    return "\n".join(output), diagnostics


# ================================================================
# SYNTAX DIAGNOSTICS
# ================================================================

def syntax_error_to_diagnostic(
    exc: SyntaxError,
    source_lines: list[str],
    recovered: bool = False,
):

    line_number = exc.lineno
    column = exc.offset

    source = ""

    if (
        line_number
        and 1 <= line_number <= len(source_lines)
    ):
        source = source_lines[line_number - 1].rstrip()

    return Diagnostic(
        level="ERROR",
        message=exc.msg or "Error de sintaxis",
        line=line_number,
        column=column,
        source=source,
        recovered=recovered,
    )


def diagnose_syntax(code: str):

    diagnostics = []

    if not code.strip():

        diagnostics.append(
            Diagnostic(
                "WARNING",
                "El editor está vacío. No hay código para analizar."
            )
        )

        return diagnostics

    original_lines = code.splitlines()

    # ------------------------------------------------------------
    # FIRST PASS: ORIGINAL CODE
    # ------------------------------------------------------------

    try:

        compile(
            code,
            "<GASPAR CODE ASSEMBLER>",
            "exec",
            dont_inherit=True
        )

        diagnostics.append(
            Diagnostic(
                "SUCCESS",
                "Sintaxis válida. El código pudo compilarse."
            )
        )

        return diagnostics

    except SyntaxError as exc:

        diagnostics.append(
            syntax_error_to_diagnostic(
                exc,
                original_lines,
                recovered=False
            )
        )

    except Exception as exc:

        diagnostics.append(
            Diagnostic(
                "ERROR",
                f"Error durante el análisis: {exc}"
            )
        )

        return diagnostics

    # ------------------------------------------------------------
    # RECOVERY PASS
    #
    # Uses a temporary copy.
    # Never modifies the original editor content.
    # ------------------------------------------------------------

    working_lines = original_lines.copy()

    discovered_signatures = set()

    if diagnostics and diagnostics[0].line:

        discovered_signatures.add(
            (
                diagnostics[0].line,
                diagnostics[0].message
            )
        )

    recovered_count = 0

    for _ in range(MAX_RECOVERY_ERRORS):

        try:

            working_code = "\n".join(
                working_lines
            )

            compile(
                working_code,
                "<GASPAR RECOVERY ANALYSIS>",
                "exec",
                dont_inherit=True
            )

            break

        except SyntaxError as exc:

            line_number = exc.lineno

            if not line_number:
                break

            if not (
                1 <= line_number <= len(working_lines)
            ):
                break

            signature = (
                line_number,
                exc.msg or "Error de sintaxis"
            )

            if signature in discovered_signatures:
                break

            discovered_signatures.add(signature)

            diagnostics.append(
                syntax_error_to_diagnostic(
                    exc,
                    working_lines,
                    recovered=True
                )
            )

            recovered_count += 1

            original_line = working_lines[
                line_number - 1
            ]

            indentation = re.match(
                r"[ \t]*",
                original_line
            ).group(0)

            # Neutralize only the temporary analysis copy.
            working_lines[line_number - 1] = (
                indentation + "pass"
            )

        except Exception:
            break

    if recovered_count:

        diagnostics.append(
            Diagnostic(
                "WARNING",
                (
                    f"Se encontraron {recovered_count} errores "
                    "adicionales mediante recuperación temporal. "
                    "Algunos podrían ser consecuencias de errores "
                    "anteriores."
                )
            )
        )

    diagnostics.append(
        Diagnostic(
            "WARNING",
            (
                "La recuperación es orientativa. Revisa el código "
                "original y vuelve a ejecutar el diagnóstico."
            )
        )
    )

    return diagnostics


# ================================================================
# MAIN APPLICATION
# ================================================================

class GasparCodeAssembler:

    def __init__(self, root):

        self.root = root

        self.parts = []
        self.current_diagnostics = []
        self.current_code = ""

        self.root.title(
            f"{APP_NAME} | v{APP_VERSION}"
        )

        self.root.configure(
            background=COLOR_BACKGROUND
        )

        self.root.minsize(850, 580)

        self.center_window()
        self.build_interface()

        self.update_status(
            "LISTO | CARGA LOS BLOQUES TXT PARA COMENZAR"
        )

    # ------------------------------------------------------------
    # WINDOW
    # ------------------------------------------------------------

    def center_window(self):

        self.root.update_idletasks()

        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        width = min(
            1180,
            int(screen_width * 0.88)
        )

        height = min(
            820,
            int(screen_height * 0.88)
        )

        x = max(
            0,
            (screen_width - width) // 2
        )

        y = max(
            0,
            (screen_height - height) // 2
        )

        self.root.geometry(
            f"{width}x{height}+{x}+{y}"
        )

    # ------------------------------------------------------------
    # INTERFACE
    # ------------------------------------------------------------

    def build_interface(self):

        style = ttk.Style()

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Treeview",
            font=("Segoe UI", 9),
            rowheight=25,
            background="white",
            fieldbackground="white"
        )

        style.configure(
            "Treeview.Heading",
            font=FONT_BOLD
        )

        style.configure(
            "TButton",
            font=FONT_BOLD,
            padding=(9, 6)
        )

        # HEADER

        header = tk.Frame(
            self.root,
            bg=COLOR_PRIMARY_DARK,
            padx=18,
            pady=13
        )

        header.pack(fill="x")

        tk.Label(
            header,
            text=APP_NAME,
            bg=COLOR_PRIMARY_DARK,
            fg="white",
            font=FONT_TITLE
        ).pack(anchor="w")

        tk.Label(
            header,
            text=(
                "TXT ASSEMBLY  |  CODE PREVIEW  |  "
                "SYNTAX DIAGNOSTICS"
            ),
            bg=COLOR_PRIMARY_DARK,
            fg="#D9E8F4",
            font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))

        # TOOLBAR

        toolbar = tk.Frame(
            self.root,
            bg=COLOR_BACKGROUND,
            padx=12,
            pady=10
        )

        toolbar.pack(fill="x")

        self.add_button(
            toolbar,
            "CARGAR ARCHIVOS",
            self.select_files
        )

        self.add_button(
            toolbar,
            "CARGAR CARPETA",
            self.select_folder
        )

        self.add_button(
            toolbar,
            "ENSAMBLAR",
            self.assemble
        )

        self.add_button(
            toolbar,
            "DIAGNOSTICAR",
            self.run_diagnostics
        )

        self.add_button(
            toolbar,
            "LIMPIAR ENVOLTURAS",
            self.clean_editor
        )

        self.add_button(
            toolbar,
            "EXPORTAR PY",
            self.export_python
        )

        self.add_button(
            toolbar,
            "EXPORTAR INFORME",
            self.export_report
        )

        # MAIN PANED WINDOW

        main = ttk.Panedwindow(
            self.root,
            orient=tk.VERTICAL
        )

        main.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=(0, 8)
        )

        # EDITOR

        editor_frame = ttk.Frame(main)

        main.add(
            editor_frame,
            weight=4
        )

        editor_header = tk.Frame(
            editor_frame,
            bg=COLOR_PANEL,
            padx=8,
            pady=6
        )

        editor_header.pack(fill="x")

        tk.Label(
            editor_header,
            text="CODE PREVIEW / EDITOR",
            bg=COLOR_PANEL,
            fg=COLOR_TEXT,
            font=FONT_BOLD
        ).pack(side="left")

        self.editor_info = tk.Label(
            editor_header,
            text="0 LÍNEAS",
            bg=COLOR_PANEL,
            fg=COLOR_MUTED,
            font=("Segoe UI", 9)
        )

        self.editor_info.pack(side="right")

        editor_container = tk.Frame(
            editor_frame,
            bg=COLOR_PANEL
        )

        editor_container.pack(
            fill="both",
            expand=True
        )

        # IMPORTANT:
        # Do not pass a string of spaces to the Tk "tabs" option.
        # It expects valid screen-distance values, not indentation.
        # Tab indentation is implemented through a key binding below.

        self.editor = tk.Text(
            editor_container,
            font=FONT_CODE,
            wrap="none",
            undo=True,
            maxundo=-1,
            bg="#FFFFFF",
            fg="#202833",
            insertbackground="#202833",
            selectbackground="#C9DDF0",
            relief="flat",
            bd=0,
            padx=10,
            pady=8
        )

        vertical_scroll = ttk.Scrollbar(
            editor_container,
            orient="vertical",
            command=self.editor.yview
        )

        horizontal_scroll = ttk.Scrollbar(
            editor_container,
            orient="horizontal",
            command=self.editor.xview
        )

        self.editor.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set
        )

        self.editor.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        vertical_scroll.grid(
            row=0,
            column=1,
            sticky="ns"
        )

        horizontal_scroll.grid(
            row=1,
            column=0,
            sticky="ew"
        )

        editor_container.grid_rowconfigure(
            0,
            weight=1
        )

        editor_container.grid_columnconfigure(
            0,
            weight=1
        )

        # KEY BINDINGS

        self.editor.bind(
            "<KeyRelease>",
            self.update_editor_info
        )

        self.editor.bind(
            "<Tab>",
            self.insert_indentation
        )

        self.editor.bind(
            "<Shift-Tab>",
            self.remove_indentation
        )

        # DIAGNOSTICS

        diagnostic_frame = ttk.Frame(main)

        main.add(
            diagnostic_frame,
            weight=2
        )

        diagnostic_header = tk.Frame(
            diagnostic_frame,
            bg=COLOR_BACKGROUND,
            padx=4,
            pady=5
        )

        diagnostic_header.pack(fill="x")

        tk.Label(
            diagnostic_header,
            text="DIAGNOSTIC REPORT",
            bg=COLOR_BACKGROUND,
            fg=COLOR_TEXT,
            font=FONT_BOLD
        ).pack(side="left")

        self.diagnostic_summary = tk.Label(
            diagnostic_header,
            text="SIN ANALIZAR",
            bg=COLOR_BACKGROUND,
            fg=COLOR_MUTED,
            font=FONT_BOLD
        )

        self.diagnostic_summary.pack(side="right")

        columns = (
            "level",
            "line",
            "column",
            "message",
            "source"
        )

        self.diagnostic_tree = ttk.Treeview(
            diagnostic_frame,
            columns=columns,
            show="headings"
        )

        headings = {
            "level": "TIPO",
            "line": "LÍNEA",
            "column": "COLUMNA",
            "message": "DESCRIPCIÓN",
            "source": "CÓDIGO",
        }

        for column, heading in headings.items():

            self.diagnostic_tree.heading(
                column,
                text=heading
            )

        self.diagnostic_tree.column(
            "level",
            width=115,
            stretch=False
        )

        self.diagnostic_tree.column(
            "line",
            width=65,
            stretch=False
        )

        self.diagnostic_tree.column(
            "column",
            width=75,
            stretch=False
        )

        self.diagnostic_tree.column(
            "message",
            width=420
        )

        self.diagnostic_tree.column(
            "source",
            width=380
        )

        self.diagnostic_tree.pack(
            fill="both",
            expand=True
        )

        self.diagnostic_tree.tag_configure(
            "ERROR",
            foreground=COLOR_ERROR
        )

        self.diagnostic_tree.tag_configure(
            "WARNING",
            foreground=COLOR_WARNING
        )

        self.diagnostic_tree.tag_configure(
            "SUCCESS",
            foreground=COLOR_SUCCESS
        )

        self.diagnostic_tree.bind(
            "<Double-1>",
            self.jump_to_diagnostic
        )

        # STATUS BAR

        self.status = tk.Label(
            self.root,
            text="",
            bg=COLOR_PRIMARY_DARK,
            fg="white",
            anchor="w",
            padx=12,
            pady=7,
            font=("Segoe UI", 9)
        )

        self.status.pack(fill="x")

    # ------------------------------------------------------------
    # BUTTON HELPER
    # ------------------------------------------------------------

    def add_button(self, parent, text, command):

        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLOR_PRIMARY,
            fg="white",
            activebackground=COLOR_PRIMARY_DARK,
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=10,
            pady=7,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2"
        )

        button.pack(
            side="left",
            padx=(0, 5)
        )

        return button

    # ------------------------------------------------------------
    # EDITOR INDENTATION
    # ------------------------------------------------------------

    def insert_indentation(self, event=None):

        self.editor.insert(
            tk.INSERT,
            " " * TAB_SPACES
        )

        self.update_editor_info()

        return "break"

    def remove_indentation(self, event=None):

        current_line = self.editor.index(
            "insert"
        ).split(".")[0]

        line_start = f"{current_line}.0"

        line_content = self.editor.get(
            line_start,
            f"{current_line}.end"
        )

        leading_spaces = len(
            line_content
        ) - len(
            line_content.lstrip(" ")
        )

        if leading_spaces:

            remove_count = min(
                TAB_SPACES,
                leading_spaces
            )

            self.editor.delete(
                line_start,
                f"{current_line}.{remove_count}"
            )

        self.update_editor_info()

        return "break"

    # ------------------------------------------------------------
    # STATUS
    # ------------------------------------------------------------

    def update_status(self, message):

        self.status.configure(
            text=f" {message}"
        )

        self.root.update_idletasks()

    # ------------------------------------------------------------
    # FILE SELECTION
    # ------------------------------------------------------------

    def select_files(self):

        selected = filedialog.askopenfilenames(
            title="Seleccionar bloques TXT",
            filetypes=[
                ("Archivos TXT", "*.txt"),
                ("Todos los archivos", "*.*")
            ]
        )

        if not selected:
            return

        self.parts = load_parts([
            Path(path)
            for path in selected
        ])

        self.update_status(
            f"{len(self.parts)} ARCHIVOS CARGADOS"
        )

    def select_folder(self):

        folder = filedialog.askdirectory(
            title="Seleccionar carpeta de bloques"
        )

        if not folder:
            return

        paths = list(
            Path(folder).glob("*.txt")
        )

        if not paths:

            messagebox.showwarning(
                APP_NAME,
                "No se encontraron archivos TXT en la carpeta."
            )

            return

        self.parts = load_parts(paths)

        self.update_status(
            f"{len(self.parts)} ARCHIVOS CARGADOS DESDE CARPETA"
        )

    # ------------------------------------------------------------
    # ASSEMBLY
    # ------------------------------------------------------------

    def assemble(self):

        if not self.parts:

            messagebox.showwarning(
                APP_NAME,
                "Primero debes cargar los archivos TXT."
            )

            return

        self.update_status(
            "ENSAMBLANDO BLOQUES..."
        )

        code, diagnostics = assemble_parts(
            self.parts
        )

        self.current_code = code
        self.current_diagnostics = diagnostics

        self.editor.delete(
            "1.0",
            tk.END
        )

        self.editor.insert(
            "1.0",
            code
        )

        self.display_diagnostics(
            diagnostics
        )

        self.update_editor_info()

        self.update_status(
            f"ENSAMBLAJE COMPLETADO | {len(self.parts)} BLOQUES"
        )

    # ------------------------------------------------------------
    # EDITOR
    # ------------------------------------------------------------

    def get_editor_code(self):

        return self.editor.get(
            "1.0",
            "end-1c"
        )

    def update_editor_info(self, event=None):

        code = self.get_editor_code()

        lines = len(
            code.splitlines()
        )

        self.editor_info.configure(
            text=(
                f"{lines} LÍNEAS | "
                f"{len(code):,} CARACTERES"
            )
        )

    def clean_editor(self):

        code = self.get_editor_code()

        cleaned = clean_markdown_wrappers(
            code
        )

        if cleaned == code:

            messagebox.showinfo(
                APP_NAME,
                "No se encontraron envolturas Markdown exteriores."
            )

            return

        if not messagebox.askyesno(
            APP_NAME,
            "¿Eliminar las envolturas Markdown exteriores?"
        ):
            return

        self.editor.delete(
            "1.0",
            tk.END
        )

        self.editor.insert(
            "1.0",
            cleaned
        )

        self.update_editor_info()

        self.update_status(
            "ENVOLTURAS MARKDOWN ELIMINADAS"
        )

    # ------------------------------------------------------------
    # DIAGNOSTICS
    # ------------------------------------------------------------

    def run_diagnostics(self):

        code = self.get_editor_code()

        self.update_status(
            "ANALIZANDO SINTAXIS..."
        )

        diagnostics = diagnose_syntax(code)

        self.current_code = code
        self.current_diagnostics = diagnostics

        self.display_diagnostics(
            diagnostics
        )

        errors = sum(
            1 for item in diagnostics
            if item.level == "ERROR"
        )

        if errors == 0:

            self.update_status(
                "DIAGNÓSTICO COMPLETADO | SIN ERRORES DE SINTAXIS"
            )

        else:

            self.update_status(
                f"DIAGNÓSTICO COMPLETADO | {errors} ERRORES REGISTRADOS"
            )

        self.update_editor_info()

    def display_diagnostics(self, diagnostics):

        for item in self.diagnostic_tree.get_children():

            self.diagnostic_tree.delete(item)

        for item in diagnostics:

            level = item.level

            if item.recovered:
                level = "RECUPERACIÓN"

            self.diagnostic_tree.insert(
                "",
                tk.END,
                values=(
                    level,
                    item.line or "-",
                    item.column or "-",
                    item.message,
                    item.source
                ),
                tags=(item.level,)
            )

        errors = sum(
            1 for item in diagnostics
            if item.level == "ERROR"
        )

        warnings = sum(
            1 for item in diagnostics
            if item.level == "WARNING"
        )

        successes = sum(
            1 for item in diagnostics
            if item.level == "SUCCESS"
        )

        self.diagnostic_summary.configure(
            text=(
                f"ERRORES: {errors} | "
                f"ADVERTENCIAS: {warnings} | "
                f"ÉXITOS: {successes}"
            ),
            fg=COLOR_ERROR if errors else COLOR_SUCCESS
        )

    # ------------------------------------------------------------
    # JUMP TO ERROR
    # ------------------------------------------------------------

    def jump_to_diagnostic(self, event=None):

        selection = self.diagnostic_tree.selection()

        if not selection:
            return

        values = self.diagnostic_tree.item(
            selection[0],
            "values"
        )

        if not values:
            return

        line = values[1]

        if not str(line).isdigit():
            return

        self.editor.mark_set(
            tk.INSERT,
            f"{line}.0"
        )

        self.editor.see(
            f"{line}.0"
        )

        self.editor.focus_set()

        self.editor.tag_remove(
            "error_line",
            "1.0",
            tk.END
        )

        self.editor.tag_add(
            "error_line",
            f"{line}.0",
            f"{line}.end"
        )

        self.editor.tag_configure(
            "error_line",
            background="#FCE8E6"
        )

    # ------------------------------------------------------------
    # EXPORT PYTHON
    # ------------------------------------------------------------

    def export_python(self):

        code = self.get_editor_code()

        if not code.strip():

            messagebox.showwarning(
                APP_NAME,
                "No hay código para exportar."
            )

            return

        destination = filedialog.asksaveasfilename(
            title="Guardar programa Python",
            defaultextension=".py",
            filetypes=[
                ("Python", "*.py"),
                ("Todos los archivos", "*.*")
            ],
            initialfile="GASPAR_ASSEMBLED.py"
        )

        if not destination:
            return

        try:

            Path(destination).write_text(
                code,
                encoding="utf-8",
                newline="\n"
            )

            self.update_status(
                f"PROGRAMA EXPORTADO | {Path(destination).name}"
            )

            messagebox.showinfo(
                APP_NAME,
                "El programa Python fue exportado correctamente."
            )

        except Exception as exc:

            messagebox.showerror(
                APP_NAME,
                f"No fue posible guardar el programa:\n\n{exc}"
            )

    # ------------------------------------------------------------
    # EXPORT DIAGNOSTIC REPORT
    # ------------------------------------------------------------

    def export_report(self):

        code = self.get_editor_code()

        if not code.strip():

            messagebox.showwarning(
                APP_NAME,
                "No hay código para generar un informe."
            )

            return

        if not self.current_diagnostics:

            if not messagebox.askyesno(
                APP_NAME,
                "Todavía no hay diagnóstico. ¿Ejecutarlo ahora?"
            ):
                return

            self.run_diagnostics()

        destination = filedialog.asksaveasfilename(
            title="Guardar informe de diagnóstico",
            defaultextension=".txt",
            filetypes=[
                ("Informe TXT", "*.txt"),
                ("Todos los archivos", "*.*")
            ],
            initialfile="GASPAR_DIAGNOSTIC_REPORT.txt"
        )

        if not destination:
            return

        lines = [
            "=" * 72,
            APP_NAME,
            f"VERSION: {APP_VERSION}",
            f"DATE: {datetime.now().isoformat(timespec='seconds')}",
            "=" * 72,
            "",
            "DIAGNOSTICS",
            "-" * 72,
        ]

        for index, item in enumerate(
            self.current_diagnostics,
            start=1
        ):

            lines.append(
                f"{index}. [{item.level}] {item.message}"
            )

            if item.line:
                lines.append(
                    f"   LINE: {item.line}"
                )

            if item.column:
                lines.append(
                    f"   COLUMN: {item.column}"
                )

            if item.source:
                lines.append(
                    f"   CODE: {item.source}"
                )

            if item.recovered:
                lines.append(
                    "   NOTE: FOUND DURING TEMPORARY RECOVERY"
                )

            lines.append("")

        lines.extend([
            "",
            "IMPORTANT",
            "-" * 72,
            "The recovery analysis uses a temporary copy.",
            "It does not modify the original editor content.",
            "Recovered errors may be cascading errors.",
            "A clean syntax check does not guarantee runtime correctness.",
            "",
        ])

        try:

            Path(destination).write_text(
                "\n".join(lines),
                encoding="utf-8"
            )

            messagebox.showinfo(
                APP_NAME,
                "Informe exportado correctamente."
            )

            self.update_status(
                f"INFORME EXPORTADO | {Path(destination).name}"
            )

        except Exception as exc:

            messagebox.showerror(
                APP_NAME,
                f"No fue posible guardar el informe:\n\n{exc}"
            )


# ================================================================
# ERROR HANDLING
# ================================================================

def show_startup_error(root, exc_type, exc_value, exc_traceback):

    details = "".join(
        traceback.format_exception(
            exc_type,
            exc_value,
            exc_traceback
        )
    )

    try:

        messagebox.showerror(
            APP_NAME,
            (
                "No fue posible iniciar la aplicación.\n\n"
                f"{exc_value}\n\n"
                f"{details[-3000:]}"
            ),
            parent=root
        )

    except Exception:

        print(details, file=sys.stderr)


def handle_callback_exception(
    exc_type,
    exc_value,
    exc_traceback
):

    details = "".join(
        traceback.format_exception(
            exc_type,
            exc_value,
            exc_traceback
        )
    )

    try:

        messagebox.showerror(
            APP_NAME,
            (
                "Ocurrió un error durante una operación.\n\n"
                f"{exc_value}\n\n"
                f"{details[-2500:]}"
            )
        )

    except Exception:

        print(details, file=sys.stderr)


# ================================================================
# APPLICATION ENTRY POINT
# ================================================================

def main():

    root = None

    try:

        root = tk.Tk()

        root.report_callback_exception = (
            handle_callback_exception
        )

        # Initialize application only after the root exists.
        try:

            app = GasparCodeAssembler(root)

        except Exception:

            exc_type, exc_value, exc_traceback = sys.exc_info()

            show_startup_error(
                root,
                exc_type,
                exc_value,
                exc_traceback
            )

            root.destroy()
            return

        root.mainloop()

    except Exception:

        exc_type, exc_value, exc_traceback = sys.exc_info()

        if root is not None:

            try:
                show_startup_error(
                    root,
                    exc_type,
                    exc_value,
                    exc_traceback
                )

                root.destroy()

            except Exception:
                pass

        else:

            traceback.print_exception(
                exc_type,
                exc_value,
                exc_traceback
            )


if __name__ == "__main__":
    main()
