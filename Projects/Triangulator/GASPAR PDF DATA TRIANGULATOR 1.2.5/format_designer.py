"""Visual editors for format fields, rules, and Excel output contracts."""
import copy
import json
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import customtkinter as ctk

from format_config import (contract_for, save_field_configuration,
                           save_output_contract)


OUTPUT_TYPES = ("string", "integer", "number", "boolean")
NORMALIZATIONS = ("PRESERVE", "UPPER", "LOWER", "TITLE", "COMPACT")


def _parse_value(text, value_type, label):
    if value_type == "string":
        return text
    if text == "":
        return ""
    try:
        if value_type == "integer":
            return int(text)
        if value_type == "number":
            return float(text)
        if value_type == "boolean":
            normalized = text.strip().casefold()
            if normalized in ("true", "1", "sí", "si"):
                return True
            if normalized in ("false", "0", "no"):
                return False
    except ValueError as exc:
        raise ValueError(f"{label} debe ser de tipo {value_type}.") from exc
    raise ValueError(f"{label} debe ser true o false.")


class FieldDesigner:
    def __init__(self, app):
        self.app = app
        self.profile = app.profile_model()
        if not self.profile or not self.profile["fields"]:
            messagebox.showinfo("Diseñador de campos", "Añade al menos un campo al formato.", parent=app)
            return
        self.win = ctk.CTkToplevel(app)
        self.win.title(f"Diseñador de campos · {self.profile['name']}")
        self.win.geometry("700x650")
        self.win.grid_columnconfigure(1, weight=1)
        self.fields = self.profile["fields"]
        self.field_by_name = {field["name"]: field for field in self.fields}
        self.field_var = tk.StringVar(value=self.fields[0]["name"])
        self.row = 0

        ttk.Label(self.win, text="Campo").grid(row=0, column=0, sticky="w", padx=10, pady=8)
        self.field_picker = ttk.Combobox(self.win, textvariable=self.field_var,
            values=list(self.field_by_name), state="readonly")
        self.field_picker.grid(row=0, column=1, sticky="ew", padx=10, pady=8)
        self.field_picker.bind("<<ComboboxSelected>>", lambda _: self.load_field())
        self.form = ttk.Frame(self.win, padding=10)
        self.form.grid(row=1, column=0, columnspan=2, sticky="nsew")
        self.form.grid_columnconfigure(1, weight=1)
        self.win.grid_rowconfigure(1, weight=1)

        self.required = tk.BooleanVar()
        self.enabled = tk.BooleanVar()
        self.allow_empty = tk.BooleanVar()
        self.cardinality = tk.StringVar()
        self.position = tk.StringVar()
        self.value_type = tk.StringVar()
        self.normalization = tk.StringVar()
        self.default = tk.StringVar()
        self.not_detected = tk.StringVar()
        self.positive_value = tk.StringVar()
        self.validation = tk.StringVar()
        self._add_combo("Cardinalidad", self.cardinality, ("SINGLE", "MULTIPLE"))
        self._add_check("Campo obligatorio", self.required)
        self._add_check("Habilitar extracción", self.enabled)
        self.type_combo = self._add_combo("Tipo de salida", self.value_type, OUTPUT_TYPES)
        self.position_combo = self._add_combo("Posición Excel", self.position, ())
        self.allow_empty_check = self._add_check("Permitir valor vacío", self.allow_empty)
        self.default_entry = self._add_entry("Valor predeterminado", self.default)
        self.not_detected_entry = self._add_entry("Valor si no se detecta", self.not_detected)
        self._add_entry("Valor positivo", self.positive_value)
        self._add_combo("Normalización", self.normalization, NORMALIZATIONS)
        self._add_entry("Validación (expresión regular)", self.validation)
        ttk.Label(self.form, text="Los cambios de posición se reflejan en el contrato Excel.").grid(
            row=self.row, column=0, columnspan=2, sticky="w", pady=(10, 4))
        bar = ttk.Frame(self.win, padding=10)
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Button(bar, text="Guardar cambios", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="Cerrar", command=self.win.destroy).pack(side="right", padx=4)
        self.historical_contract = self.profile.get("output_contract", {}).get(
            "legacy_source", {}).get("file") == (
                "legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py")
        if self.historical_contract:
            for widget in (self.type_combo, self.position_combo, self.allow_empty_check,
                           self.default_entry, self.not_detected_entry):
                widget.configure(state="disabled")
            ttk.Label(self.win, text="Esquema Excel histórico protegido.",
                      foreground="#a33").grid(row=3, column=0, columnspan=2, sticky="w", padx=10)
        self.load_field()

    def _add_entry(self, label, variable):
        ttk.Label(self.form, text=label).grid(row=self.row, column=0, sticky="w", pady=4)
        widget = ttk.Entry(self.form, textvariable=variable)
        widget.grid(row=self.row, column=1, sticky="ew", pady=4)
        self.row += 1
        return widget

    def _add_combo(self, label, variable, values):
        ttk.Label(self.form, text=label).grid(row=self.row, column=0, sticky="w", pady=4)
        widget = ttk.Combobox(self.form, textvariable=variable, values=values,
                              state="readonly" if values else "normal")
        widget.grid(row=self.row, column=1, sticky="ew", pady=4)
        if label == "Tipo de salida":
            widget.bind("<<ComboboxSelected>>", lambda _: self.load_values_for_type())
        self.row += 1
        return widget

    def _add_check(self, label, variable):
        ttk.Label(self.form, text=label).grid(row=self.row, column=0, sticky="w", pady=4)
        widget = ttk.Checkbutton(self.form, variable=variable)
        widget.grid(row=self.row, column=1, sticky="w", pady=4)
        self.row += 1
        return widget

    def load_field(self):
        field = self.field_by_name[self.field_var.get()]
        output = field.get("output", {})
        contract = contract_for(self.profile)
        count = len(contract["columns"])
        positions = ["No exportar"] + [str(index) for index in range(1, count + 2)]
        self.field_picker["values"] = list(self.field_by_name)
        self.position_combo.configure(values=positions)
        self.cardinality.set(field.get("cardinality", "SINGLE"))
        self.required.set(bool(field.get("required", False)))
        self.enabled.set(output.get("enabled", True) is not False)
        self.value_type.set(output.get("type", "string"))
        position = output.get("position")
        if position is None:
            position = next((index for index, name in enumerate(contract["columns"], 1)
                             if contract.get("column_metadata", {}).get(name, {}).get("source") == "extraction"
                             and contract.get("column_metadata", {}).get(name, {}).get("field", name)
                             == field["name"]), None)
        self.position.set(str(position) if position is not None else "No exportar")
        self.allow_empty.set(output.get("allow_empty", True))
        self.default.set(str(output.get("default", "")))
        self.not_detected.set(str(output.get("not_detected", "")))
        self.positive_value.set(str(output.get("positive_value", "")))
        self.normalization.set(output.get("normalization", "PRESERVE"))
        self.validation.set(field.get("validation_pattern") or "")

    def load_values_for_type(self):
        field = self.field_by_name[self.field_var.get()]
        output = field.get("output", {})
        value_type = self.value_type.get()
        for variable, key in ((self.default, "default"), (self.not_detected, "not_detected"),
                              (self.positive_value, "positive_value")):
            value = output.get(key, "")
            if isinstance(value, bool):
                variable.set(str(value).lower())
            else:
                variable.set(str(value))

    def save(self):
        field = self.field_by_name[self.field_var.get()]
        try:
            position = self.position.get()
            output = dict(field.get("output", {}))
            output.update({
                "enabled": self.enabled.get(),
                "type": self.value_type.get(),
                "position": None if position == "No exportar" else int(position),
                "allow_empty": self.allow_empty.get(),
                "normalization": self.normalization.get(),
            })
            for key, variable in (("default", self.default), ("not_detected", self.not_detected),
                                  ("positive_value", self.positive_value)):
                if variable.get() == "":
                    output.pop(key, None)
                else:
                    output[key] = _parse_value(variable.get(), self.value_type.get(), key)
            save_field_configuration(self.app.repository, self.profile["id"], field["id"],
                output=output, required=self.required.get(), cardinality=self.cardinality.get(),
                validation_pattern=self.validation.get().strip())
            self.profile = self.app.profile_model()
            self.fields = self.profile["fields"]
            self.field_by_name = {item["name"]: item for item in self.fields}
            self.app.refresh_fields()
            self.app.refresh_format_manager()
            self.load_field()
            messagebox.showinfo("Diseñador de campos", "Configuración guardada.", parent=self.win)
        except Exception as exc:
            messagebox.showerror("Diseñador de campos", str(exc), parent=self.win)


class TemplateRuleDesigner:
    def __init__(self, app):
        self.app = app
        self.profile = app.profile_model()
        if not self.profile:
            return
        self.win = ctk.CTkToplevel(app)
        self.win.title(f"Reglas del formato · {self.profile['name']}")
        self.win.geometry("1050x650")
        ttk.Label(self.win,
            text="Inspección de reglas efectivas. Las reglas de estrategia estándar se editan visualmente; "
                 "TEMPLATE_RULE y configuraciones combinadas avanzadas se editan como JSON declarativo.",
            wraplength=1000).grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=(8, 2))
        self.win.grid_columnconfigure(1, weight=1)
        self.win.grid_rowconfigure(1, weight=1)
        self.fields = self.profile["fields"]
        self.tree = ttk.Treeview(self.win, columns=("strategy", "status"), show="tree headings")
        self.tree.heading("#0", text="Campo / regla")
        self.tree.heading("strategy", text="Tipo")
        self.tree.heading("status", text="Estado")
        self.tree.column("strategy", width=190)
        self.tree.column("status", width=130)
        self.tree.grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
        self.details = ctk.CTkTextbox(self.win, wrap="none")
        self.details.grid(row=1, column=1, sticky="nsew", padx=8, pady=8)
        self.rule_map = {}
        for field in self.fields:
            parent = self.tree.insert("", "end", text=field["name"], values=("Campo", ""))
            for index, rule in enumerate(field.get("rules", [])):
                config = rule.get("config", {})
                if not config and rule.get("config_json"):
                    config = json.loads(rule["config_json"])
                migration = config.get("migration", {})
                status = migration.get("migration_status", "PENDING")
                node = self.tree.insert(parent, "end", text=f"Regla {index + 1}",
                    values=(rule.get("strategy", ""), status))
                self.rule_map[node] = (field, rule, config)
            self.tree.item(parent, open=True)
        self.tree.bind("<<TreeviewSelect>>", self.show_rule)
        bar = ttk.Frame(self.win, padding=8)
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Button(bar, text="Editar reglas", command=app.rule_window).pack(side="left", padx=4)
        ttk.Button(bar, text="Cerrar", command=self.win.destroy).pack(side="right", padx=4)
        first = self.tree.get_children("")
        if first:
            self.tree.selection_set(first[0])
            self.show_rule()

    def show_rule(self, _=None):
        selection = self.tree.selection()
        if not selection:
            return
        node = selection[0]
        if node not in self.rule_map:
            field = next((item for item in self.fields if item["name"] == self.tree.item(node, "text")), None)
            text = f"Campo: {field['name']}\nReglas configuradas: {len(field.get('rules', []))}" if field else ""
        else:
            field, rule, config = self.rule_map[node]
            migration = config.get("migration", {})
            text = (f"Campo de salida: {field['name']}\n"
                    f"Tipo: {config.get('extraction_type', rule.get('strategy'))}\n"
                    f"Prioridad: {config.get('priority', 'No declarada')}\n"
                    f"Migración: {migration.get('migration_status', 'PENDING')}\n"
                    f"Validación: {migration.get('validation_status', 'PENDING')}\n"
                    f"Procedencia: {migration.get('provenance', config.get('source_script', 'No declarada'))}\n\n"
                    f"Configuración efectiva consumida por el motor:\n"
                    f"{json.dumps(config, ensure_ascii=False, indent=2)}")
        self.details.delete("1.0", "end")
        self.details.insert("1.0", text)


class OutputContractDesigner:
    def __init__(self, app):
        self.app = app
        self.profile = app.profile_model()
        if not self.profile:
            return
        self.contract = contract_for(self.profile)
        self.locked = self.contract.get("legacy_source", {}).get("file") == (
            "legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py")
        self.win = ctk.CTkToplevel(app)
        self.win.title(f"Contrato Excel · {self.profile['name']}")
        self.win.geometry("930x610")
        self.win.grid_columnconfigure(0, weight=1)
        self.win.grid_rowconfigure(1, weight=1)
        config = ttk.Frame(self.win, padding=8)
        config.grid(row=0, column=0, sticky="ew")
        self.worksheet = tk.StringVar(value=self.contract.get("worksheet", "Resultados"))
        self.max_chars = tk.StringVar(value=str(self.contract.get("max_cell_characters", 500)))
        styles = self.contract.get("styles", {})
        self.header_fill = tk.StringVar(value=styles.get("header_fill", "1F4E78"))
        self.header_font = tk.StringVar(value=styles.get("header_font", "FFFFFF"))
        self.missing_fill = tk.StringVar(value=styles.get("not_detected_fill", "FCE4D6"))
        self.detected_fill = tk.StringVar(value=styles.get("detected_fill", "E2F0D9"))
        self.max_width = tk.StringVar(value=str(styles.get("max_column_width", 42)))
        ttk.Label(config, text="Nombre de hoja").grid(row=0, column=0, sticky="w")
        ttk.Entry(config, textvariable=self.worksheet, width=28).grid(row=0, column=1, padx=5)
        ttk.Label(config, text="Máximo de caracteres por celda (hasta 500)").grid(row=0, column=2, sticky="w")
        ttk.Entry(config, textvariable=self.max_chars, width=8).grid(row=0, column=3, padx=5)
        for column, (label, variable, width) in enumerate((
                ("Color encabezado", self.header_fill, 9), ("Texto encabezado", self.header_font, 9),
                ("Color no detectado", self.missing_fill, 9), ("Color detectado", self.detected_fill, 9),
                ("Ancho máximo", self.max_width, 6))):
            ttk.Label(config, text=label).grid(row=1, column=column * 2, sticky="w", pady=(8, 0))
            ttk.Entry(config, textvariable=variable, width=width).grid(
                row=1, column=column * 2 + 1, padx=3, pady=(8, 0))
        self.tree = ttk.Treeview(self.win, columns=("source", "field", "type", "empty"),
                                 show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Posición / columna")
        for column, title in (("source", "Origen"), ("field", "Campo"), ("type", "Tipo"), ("empty", "Admite vacío")):
            self.tree.heading(column, text=title)
        self.tree.column("source", width=110)
        self.tree.column("field", width=170)
        self.tree.column("type", width=90)
        self.tree.column("empty", width=100)
        self.tree.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        self._refresh()
        bar = ttk.Frame(self.win, padding=8)
        bar.grid(row=2, column=0, sticky="ew")
        self.buttons = []
        for label, command in (("Añadir columna", self.add_column), ("Editar columna", self.edit_column),
                               ("Eliminar", self.remove_column), ("Subir", lambda: self.move(-1)),
                               ("Bajar", lambda: self.move(1)), ("Guardar contrato", self.save)):
            button = ttk.Button(bar, text=label, command=command)
            button.pack(side="left", padx=3)
            self.buttons.append(button)
        ttk.Button(bar, text="Cerrar", command=self.win.destroy).pack(side="right", padx=3)
        if self.locked:
            for button in self.buttons:
                button.configure(state="disabled")
            ttk.Label(self.win, text="Contrato histórico protegido: no se puede modificar.",
                      foreground="#a33").grid(row=3, column=0, sticky="w", padx=10, pady=4)

    def _refresh(self, select=None):
        self.tree.delete(*self.tree.get_children())
        metadata = self.contract.get("column_metadata", {})
        for index, name in enumerate(self.contract["columns"], 1):
            item = metadata.get(name, {})
            node = self.tree.insert("", "end", text=f"{index}. {name}",
                values=(item.get("source", "metadata"), item.get("field", ""),
                        item.get("type", "string"), "Sí" if item.get("allow_empty", True) else "No"))
            if name == select:
                self.tree.selection_set(node)

    def _selected_name(self):
        selection = self.tree.selection()
        return self.tree.item(selection[0], "text").split(". ", 1)[1] if selection else None

    def _edit(self, name=None):
        editor = _ColumnDialog(self.win, self.profile, self.contract, name)
        self.win.wait_window(editor.win)
        if editor.result:
            self.contract = editor.result
            self._refresh(editor.selected_name)

    def add_column(self):
        self._edit()

    def edit_column(self):
        name = self._selected_name()
        if name:
            self._edit(name)

    def remove_column(self):
        name = self._selected_name()
        if not name:
            return
        if len(self.contract["columns"]) <= 1:
            messagebox.showerror("Contrato Excel", "El contrato debe conservar al menos una columna.", parent=self.win)
            return
        self.contract["columns"].remove(name)
        self.contract.get("column_metadata", {}).pop(name, None)
        self._refresh()

    def move(self, direction):
        name = self._selected_name()
        if not name:
            return
        index = self.contract["columns"].index(name)
        target = index + direction
        if target < 0 or target >= len(self.contract["columns"]):
            return
        columns = self.contract["columns"]
        columns[index], columns[target] = columns[target], columns[index]
        self._refresh(name)

    def save(self):
        try:
            self.contract["worksheet"] = self.worksheet.get().strip()
            self.contract["max_cell_characters"] = int(self.max_chars.get())
            styles = dict(self.contract.get("styles", {}))
            styles.update({
                "header_fill": self.header_fill.get().strip().lstrip("#"),
                "header_font": self.header_font.get().strip().lstrip("#"),
                "not_detected_fill": self.missing_fill.get().strip().lstrip("#"),
                "detected_fill": self.detected_fill.get().strip().lstrip("#"),
                "max_column_width": int(self.max_width.get()),
            })
            self.contract["styles"] = styles
            save_output_contract(self.app.repository, self.profile["id"], self.contract)
            self.profile = self.app.profile_model()
            self.contract = contract_for(self.profile)
            self.app.refresh_format_manager()
            self._refresh()
            messagebox.showinfo("Contrato Excel", "Contrato guardado y sincronizado.", parent=self.win)
        except Exception as exc:
            messagebox.showerror("Contrato Excel", str(exc), parent=self.win)


class _ColumnDialog:
    def __init__(self, parent, profile, contract, name=None):
        self.win = ctk.CTkToplevel(parent)
        self.win.title("Editar columna" if name else "Añadir columna")
        self.win.geometry("480x430")
        self.win.transient(parent)
        self.win.grab_set()
        self.result = None
        self.selected_name = name
        self.profile = profile
        self.contract = copy.deepcopy(contract)
        metadata = self.contract.setdefault("column_metadata", {})
        item = dict(metadata.get(name, {}))
        self.name = tk.StringVar(value=name or "")
        self.source = tk.StringVar(value=item.get("source", "metadata"))
        self.field = tk.StringVar(value=item.get("field", ""))
        self.value_type = tk.StringVar(value=item.get("type", "string"))
        self.allow_empty = tk.BooleanVar(value=item.get("allow_empty", True))
        self.default = tk.StringVar(value=str(item.get("default", "")))
        self.field_names = [field["name"] for field in profile["fields"]]
        self.win.grid_columnconfigure(1, weight=1)
        self._row("Encabezado", ttk.Entry(self.win, textvariable=self.name))
        source_combo = ttk.Combobox(self.win, textvariable=self.source,
            values=("extraction", "metadata", "diagnostic"), state="readonly")
        self._row("Origen", source_combo)
        field_combo = ttk.Combobox(self.win, textvariable=self.field,
            values=self.field_names, state="readonly")
        self._row("Campo asociado", field_combo)
        self._row("Tipo", ttk.Combobox(self.win, textvariable=self.value_type,
            values=OUTPUT_TYPES, state="readonly"))
        self._row("Valor predeterminado", ttk.Entry(self.win, textvariable=self.default))
        self._row("Admite vacío", ttk.Checkbutton(self.win, variable=self.allow_empty))
        ttk.Label(self.win, text="Origen extraction requiere seleccionar un campo.").grid(
            row=6, column=0, columnspan=2, sticky="w", padx=10, pady=8)
        bar = ttk.Frame(self.win, padding=10)
        bar.grid(row=7, column=0, columnspan=2, sticky="ew")
        ttk.Button(bar, text="Aplicar", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bar, text="Cancelar", command=self.win.destroy).pack(side="right", padx=4)
        self._existing_metadata = item

    def _row(self, label, widget):
        row = len(self.win.grid_slaves()) // 2
        ttk.Label(self.win, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=6)
        widget.grid(row=row, column=1, sticky="ew", padx=10, pady=6)

    def apply(self):
        try:
            new_name = self.name.get().strip()
            if not new_name:
                raise ValueError("El encabezado no puede estar vacío.")
            columns = self.contract["columns"]
            old_name = self.selected_name
            if any(column.casefold() == new_name.casefold() and column != old_name for column in columns):
                raise ValueError("Ya existe una columna con ese encabezado.")
            source = self.source.get()
            if source == "extraction" and self.field.get() not in self.field_names:
                raise ValueError("Selecciona el campo que alimentará esta columna.")
            item = dict(self._existing_metadata)
            item.update({"source": source, "type": self.value_type.get(),
                         "allow_empty": self.allow_empty.get()})
            if self.default.get() == "":
                item.pop("default", None)
            else:
                item["default"] = _parse_value(self.default.get(), self.value_type.get(),
                                               "Valor predeterminado")
            if source == "extraction":
                item["field"] = self.field.get()
            else:
                item.pop("field", None)
            if old_name:
                index = columns.index(old_name)
                columns[index] = new_name
                self.contract["column_metadata"].pop(old_name, None)
            else:
                columns.append(new_name)
            self.contract["column_metadata"][new_name] = item
            self.result = self.contract
            self.selected_name = new_name
            self.win.destroy()
        except Exception as exc:
            messagebox.showerror("Columna Excel", str(exc), parent=self.win)
