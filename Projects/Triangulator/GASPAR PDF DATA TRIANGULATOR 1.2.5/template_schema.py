"""Versioned validation for declarative GASPAR template JSON files."""
import json
import re
from pathlib import Path


SCHEMA_VERSION = "1.0.0"
OUTPUT_TYPES = {"string", "integer", "number", "boolean"}


def _check_output_type(value, output_type, label):
    if value is None:
        return
    valid = {
        "string": lambda item: isinstance(item, str),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
        "number": lambda item: isinstance(item, (int, float)) and not isinstance(item, bool),
        "boolean": lambda item: isinstance(item, bool),
    }[output_type]
    if not valid(value):
        raise ValueError(f"{label} debe ser de tipo {output_type}.")


def _validate_rule(strategy, config, field_name):
    from learning import RuleStore
    from rules122 import TYPED, validate as validate_typed

    if strategy not in RuleStore.STRATEGIES:
        raise ValueError(f"Estrategia desconocida en {field_name}: {strategy}.")
    if strategy == "TEMPLATE_RULE":
        from template_rules import validate
        validate(config)
    elif strategy in TYPED:
        validate_typed(strategy, config)
    elif strategy == "REGEX":
        re.compile(config["pattern"])
    elif strategy in ("ANCHOR", "CONTEXT"):
        if not str(config.get("anchor", "")).strip() or config.get("direction", "AFTER") not in ("AFTER", "BEFORE"):
            raise ValueError(f"{strategy} en {field_name} requiere ancla y dirección válida.")
    elif strategy == "POSITION":
        if int(config.get("page", 1)) < 1 or not 0 <= int(config["start"]) < int(config["end"]):
            raise ValueError(f"Posición inválida en {field_name}.")
    elif strategy == "SPATIAL":
        box = config["box"]
        if len(box) != 4 or not (box[0] < box[2] and box[1] < box[3]) or int(config.get("page", 1)) < 1:
            raise ValueError(f"Coordenadas inválidas en {field_name}.")
    elif strategy == "COMBINED":
        parts = config.get("strategies", [])
        if config.get("mode", "INTERSECTION") not in ("INTERSECTION", "UNION") or len(parts) < 2:
            raise ValueError(f"COMBINED en {field_name} requiere dos estrategias.")
        for part in parts:
            if part.get("strategy") not in ("ANCHOR", "REGEX", "CONTEXT", "POSITION", "SPATIAL", "MULTI_EXAMPLE"):
                raise ValueError(f"Estrategia combinada inválida en {field_name}.")
            if part["strategy"] == "REGEX":
                re.compile(part["config"]["pattern"])
    if config.get("validation_pattern"):
        re.compile(config["validation_pattern"])


def validate_template_document(payload):
    if not isinstance(payload, dict):
        raise ValueError("La raíz del template debe ser un objeto JSON.")
    required = ("schema_version", "format_id", "name", "version", "fields")
    missing = [key for key in required if key not in payload]
    if missing:
        raise ValueError("Faltan propiedades: " + ", ".join(missing))
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(payload["schema_version"])):
        raise ValueError("schema_version debe usar el formato X.Y.Z.")
    if int(str(payload["schema_version"]).split(".",1)[0]) != int(SCHEMA_VERSION.split(".",1)[0]):
        raise ValueError(f"Versión de esquema incompatible: {payload['schema_version']}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", str(payload["format_id"])):
        raise ValueError("format_id solo puede contener minúsculas, números, guiones y guiones bajos.")
    if not str(payload["name"]).strip():
        raise ValueError("El nombre del template no puede estar vacío.")
    try:
        version = int(payload["version"])
    except (TypeError, ValueError) as exc:
        raise ValueError("version debe ser un entero positivo.") from exc
    if version < 1:
        raise ValueError("version debe ser un entero positivo.")
    fields = payload["fields"]
    if not isinstance(fields, list) or not fields:
        raise ValueError("El template debe declarar al menos un campo.")
    names = []
    ids = []
    output_positions = {}
    for field in fields:
        if not isinstance(field, dict) or not str(field.get("name", "")).strip():
            raise ValueError("Cada campo debe ser un objeto con name.")
        names.append(field["name"])
        if field.get("field_id"):
            ids.append(field["field_id"])
        config = field.get("config")
        rule_specs = field.get("rules")
        if isinstance(config, dict) and isinstance(rule_specs, list):
            raise ValueError(f"El campo {field['name']} no puede definir config y rules a la vez.")
        if isinstance(config, dict) and not isinstance(rule_specs, list):
            from template_rules import dependencies, validate
            validate(config)
            unknown = dependencies(config) - {f.get("name") for f in fields}
            if unknown:
                raise ValueError(f"Dependencias sin campo declarado en {field['name']}: " + ", ".join(sorted(unknown)))
        elif isinstance(rule_specs, list):
            for rule in rule_specs:
                if not isinstance(rule, dict) or not isinstance(rule.get("strategy"), str):
                    raise ValueError(f"Cada regla de {field['name']} debe declarar strategy.")
                if not isinstance(rule.get("config", {}), dict):
                    raise ValueError(f"config de regla inválida en {field['name']}.")
                if not isinstance(rule.get("active", True), bool):
                    raise ValueError(f"active de regla inválido en {field['name']}.")
                _validate_rule(rule["strategy"], rule.get("config", {}), field["name"])
        else:
            raise ValueError(f"El campo {field['name']} debe definir config o rules.")
        if not isinstance(field.get("output", {}), dict):
            raise ValueError(f"output de {field['name']} debe ser un objeto.")
        output = field.get("output", {})
        if output.get("type", "string") not in OUTPUT_TYPES:
            raise ValueError(f"Tipo de salida inválido en {field['name']}.")
        if output.get("normalization","PRESERVE") not in ("PRESERVE","UPPER","LOWER","TITLE","COMPACT"):
            raise ValueError(f"Normalización de salida inválida en {field['name']}.")
        for flag in ("enabled", "required", "allow_empty"):
            if flag in output and not isinstance(output[flag], bool):
                raise ValueError(f"{field['name']}.output.{flag} debe ser booleano.")
        for key in ("default", "not_detected", "positive_value"):
            if key in output:
                _check_output_type(output[key], output.get("type", "string"),
                                   f"{field['name']}.output.{key}")
        if output.get("position") is not None and (
                not isinstance(output["position"], int) or output["position"] < 1):
            raise ValueError(f"Posición Excel inválida en {field['name']}.")
        if output.get("position") is not None:
            output_positions[output["position"]] = field["name"]
        if field.get("validation_pattern"):
            re.compile(field["validation_pattern"])
        if "required" in field and not isinstance(field["required"], bool):
            raise ValueError(f"{field['name']}.required debe ser booleano.")
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Los nombres de campo deben ser únicos.")
    if len(set(ids)) != len(ids):
        raise ValueError("Los field_id deben ser únicos.")
    contract = payload.get("output_contract")
    if contract is not None:
        if not isinstance(contract, dict):
            raise ValueError("output_contract debe ser un objeto.")
        columns = contract.get("columns")
        if not isinstance(columns, list) or not columns or not all(isinstance(c, str) and c for c in columns):
            raise ValueError("output_contract.columns debe ser una lista no vacía de encabezados.")
        if len({c.casefold() for c in columns}) != len(columns):
            raise ValueError("Los encabezados del contrato deben ser únicos.")
        limit = contract.get("max_cell_characters", 500)
        if not isinstance(limit, int) or not 3 <= limit <= 500:
            raise ValueError("max_cell_characters debe estar entre 3 y 500.")
        metadata = contract.get("column_metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("column_metadata debe ser un objeto por encabezado.")
        for index, name in enumerate(columns, 1):
            item = metadata.get(name)
            if item is not None:
                if not isinstance(item, dict):
                    raise ValueError(f"Metadatos de columna inválidos: {name}.")
                if item.get("position", index) != index:
                    raise ValueError(f"La posición declarada de {name} no coincide con columns.")
                if item.get("type", "string") not in OUTPUT_TYPES:
                    raise ValueError(f"Tipo de columna inválido: {name}.")
                if item.get("source","extraction") not in ("extraction","metadata","diagnostic"):
                    raise ValueError(f"Origen de columna inválido: {name}.")
                if item.get("field") is not None and not isinstance(item["field"],str):
                    raise ValueError(f"El campo asociado a {name} debe ser texto.")
                if "allow_empty" in item and not isinstance(item["allow_empty"], bool):
                    raise ValueError(f"{name}.allow_empty debe ser booleano.")
                _check_output_type(item.get("default"), item.get("type", "string"),
                                   f"{name}.default")
        positions = [field.get("output", {}).get("position") for field in fields
                     if field.get("output", {}).get("position") is not None]
        if len(set(positions)) != len(positions):
            raise ValueError("Las posiciones de salida de los campos deben ser únicas.")
        field_names={f["name"] for f in fields}
        fields_by_name={f["name"]:f for f in fields}
        for name in columns:
            item=metadata.get(name,{})
            if item.get("allow_empty",True) or item.get("default") is not None:
                continue
            field_name=item.get("field",name if name in field_names else None)
            field=fields_by_name.get(field_name,{})
            output=field.get("output",{})
            default=output.get("not_detected",output.get("default"))
            if default is None:
                config=field.get("config",{})
                rule_specs=field.get("rules",[])
                configs=[config] if config else [rule.get("config",{}) for rule in rule_specs]
                default=next((candidate.get("output",{}).get(
                    "not_detected",candidate.get("output",{}).get("default",candidate.get("default")))
                    for candidate in configs
                    if candidate.get("output",{}).get("not_detected",
                        candidate.get("output",{}).get("default",candidate.get("default"))) is not None),None)
            if default is None or default=="":
                raise ValueError(f"{name} no permite valores vacíos y requiere un valor predeterminado.")
        for position, field_name in output_positions.items():
            if position > len(columns):
                raise ValueError(f"La posición de salida de {field_name} no coincide con output_contract.columns.")
            column=columns[position-1]
            item=metadata.get(column,{})
            mapped=item.get("field",column if column in field_names else None)
            if mapped!=field_name:
                raise ValueError(f"La posición de salida de {field_name} no está asociada a su columna en el contrato.")
        styles = contract.get("styles", {})
        if not isinstance(styles, dict):
            raise ValueError("output_contract.styles debe ser un objeto.")
    return payload


def load_template(path):
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"No se pudo leer el template JSON: {exc}") from exc
    return validate_template_document(payload)
