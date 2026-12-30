"""Install or upgrade the bundled editable template. Never used during extraction."""
import json
import re
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

SEED=Path(__file__).parent/"templates"/"orden_y_mandamiento_v1.json"


def _field_metadata(field):
    for rule in field.get("rules",[]):
        try:
            config=rule.get("config") or json.loads(rule.get("config_json","{}"))
        except json.JSONDecodeError:
            continue
        migration=config.get("migration",{})
        if migration or config.get("extraction_type"):
            return dict(extraction_type=config.get("extraction_type",rule.get("strategy")),
                        priority=config.get("priority",0),
                        validation_pattern=config.get("validation_pattern"),
                        migration_status=migration.get("migration_status","PENDING"),
                        validation_status=migration.get("validation_status","PENDING"),
                        provenance=migration.get("provenance",""))
    return {}


def export_template(repo,profile_id,path):
    from core12 import models
    from template_schema import validate_template_document
    profile=next((p for p in models(repo,True) if p["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    field_specs=[]
    metadata={}
    output_contract=profile.get("output_contract")
    source_script=None
    template_version=1
    for index,field in enumerate(profile["fields"],1):
        active_rules=[]
        anchors=[]
        output=field.get("output",{})
        field_id=f"gaspar.field.{re.sub(r'[^a-z0-9]+','_',field['name'].casefold()).strip('_')}"
        for rule in field.get("rules",[]):
            config=json.loads(rule["config_json"])
            if not output:
                output=config.get("output",output)
            field_id=config.get("field_id",field_id)
            output_contract=config.get("template_output",output_contract)
            source_script=config.get("source_script",source_script)
            template_version=max(template_version,int(config.get("template_version",1)))
            if rule["strategy"]=="TEMPLATE_RULE":
                field_specs.append(dict(name=field["name"],field_id=field_id,
                    config=config,output=output,required=field["required"],
                    cardinality=field["cardinality"],validation_pattern=field["validation_pattern"]))
                active_rules=[]
                break
            active_rules.append(dict(strategy=rule["strategy"],config=config,active=True))
        else:
            for anchor in field.get("anchors",[]):
                active_rules.append(dict(strategy="ANCHOR",
                    config={"anchor":anchor["text"],"direction":anchor["direction"]},active=True))
            if active_rules:
                for rule in active_rules:
                    rule["config"].setdefault("output",output)
                field_specs.append(dict(name=field["name"],field_id=field_id,rules=active_rules,
                    output=output,required=field["required"],cardinality=field["cardinality"],
                    validation_pattern=field["validation_pattern"]))
            else:
                field_specs.append(dict(name=field["name"],field_id=field_id,rules=[],output=output,
                    required=field["required"],cardinality=field["cardinality"],
                    validation_pattern=field["validation_pattern"]))
        meta=_field_metadata(field)
        if meta:
            metadata[field_id]=meta
    if not output_contract:
        output_contract={"format":"xlsx","worksheet":"Resultados","max_cell_characters":500,
                         "columns":["PDF FILENAME",*[f["name"] for f in field_specs]]}
    slug=re.sub(r"[^a-z0-9]+","_",profile["name"].casefold()).strip("_") or f"profile_{profile_id}"
    payload={"schema_version":"1.0.0","format_id":slug,"name":profile["name"],
             "description":profile["description"],"version":template_version,
             "status":"ACTIVE" if profile.get("published_version")==profile["version"] else "DRAFT",
             "document_type":profile["name"],"source_script":source_script,
             "output_contract":output_contract,"field_metadata":metadata,"fields":field_specs}
    validate_template_document(payload)
    Path(path).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return payload


def import_template(repo,path):
    from learning import RuleStore
    from template_schema import load_template
    payload=load_template(path)
    name=payload["name"]
    existing={p["name"].casefold() for p in repo.profiles()}
    if name.casefold() in existing:
        base=name
        number=2
        while f"{base} ({number})".casefold() in existing:
            number+=1
        name=f"{base} ({number})"
    profile_id=repo.create_profile(name,payload.get("description",""))
    store=RuleStore(repo)
    try:
        if payload.get("output_contract"):
            with repo.lock,repo.connection:
                repo.connection.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                    (profile_id,json.dumps(payload["output_contract"],ensure_ascii=False)))
        for field in payload["fields"]:
            field_name=field["name"]
            repo.save_field(profile_id,field_name,"","",[],sync_output=False)
            db_field=next(f for f in repo.get_fields(profile_id) if f["name"]==field_name)
            output=field.get("output",{})
            required=field.get("required",output.get("required",False))
            with repo.lock,repo.connection:
                repo.connection.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                    (db_field["id"],json.dumps(output,ensure_ascii=False)))
            if "required" in field or "required" in output or "cardinality" in field:
                cardinality=field.get("cardinality","SINGLE")
                if cardinality not in ("SINGLE","MULTIPLE"):
                    raise ValueError(f"Cardinality inválida para {field_name}.")
                with repo.lock,repo.connection:
                    repo.connection.execute("INSERT OR REPLACE INTO field_options(field_id,cardinality,required) VALUES(?,?,?)",
                        (db_field["id"],cardinality,int(bool(required))))
            if field.get("validation_pattern"):
                import re
                re.compile(field["validation_pattern"])
                with repo.lock,repo.connection:
                    repo.connection.execute("INSERT OR REPLACE INTO field_validators(field_id,pattern) VALUES(?,?)",
                        (db_field["id"],field["validation_pattern"]))
            if isinstance(field.get("config"),dict):
                rule_specs=[dict(strategy="TEMPLATE_RULE",config=field["config"],active=True)]
            else:
                rule_specs=field["rules"]
            for rule in rule_specs:
                strategy=rule["strategy"]
                config=dict(rule.get("config",{}))
                config.update({"template_name":payload["name"],"template_version":payload["version"],
                    "format_id":payload["format_id"],"schema_version":payload["schema_version"],
                    "field_id":field.get("field_id",field_name),"output_name":field_name,
                    "output":output,"template_output":payload.get("output_contract"),
                    "source_script":payload.get("source_script")})
                if "default" in output:
                    config["default"]=output["default"]
                meta=payload.get("field_metadata",{}).get(field.get("field_id"),{})
                config["extraction_type"]=meta.get("extraction_type",config.get("extraction_type",strategy))
                config["priority"]=meta.get("priority",config.get("priority",0))
                config["validation_pattern"]=field.get("validation_pattern",
                    meta.get("validation_pattern",config.get("validation_pattern")))
                config["migration"]={k:meta[k] for k in
                    ("migration_status","validation_status","provenance") if k in meta}
                if payload.get("source_script"):
                    config["migration"]["source_file"]=payload["source_script"]
                rid=store.save(db_field["id"],strategy,config)
                if not rule.get("active",True):
                    with repo.lock,repo.connection:
                        repo.connection.execute("UPDATE extraction_rules SET active=0 WHERE id=?",(rid,))
        if payload.get("output_contract"):
            from format_config import validate_contract
            contract=json.loads(json.dumps(payload["output_contract"]))
            by_name={field["name"]:field["id"] for field in repo.get_fields(profile_id)}
            metadata=contract.setdefault("column_metadata",{})
            for column in contract["columns"]:
                item=metadata.get(column,{})
                if item.get("source","extraction")=="extraction":
                    mapped=item.get("field",column)
                    if mapped in by_name:
                        item["field_id"]=by_name[mapped]
            contract=validate_contract(contract,set(by_name))
            with repo.lock,repo.connection:
                repo.connection.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                    (profile_id,json.dumps(contract,ensure_ascii=False)))
    except Exception:
        repo.delete_profile(profile_id)
        raise
    return profile_id


def install(repo):
    from learning import RuleStore
    seed=json.loads(SEED.read_text(encoding="utf-8"))
    from template_schema import validate_template_document
    validate_template_document(seed)
    with repo.lock:
        retired=repo.connection.execute("SELECT 1 FROM extraction_rules WHERE strategy='ORDEN_NATIVE' LIMIT 1").fetchone()
        db_path=repo.connection.execute("PRAGMA database_list").fetchone()["file"]
        if retired and db_path:
            folder=Path(db_path).parent/"backups"; folder.mkdir(parents=True,exist_ok=True)
            with closing(sqlite3.connect(folder/("before_template125_"+uuid.uuid4().hex+".sqlite3"))) as backup:
                repo.connection.backup(backup)
                if backup.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise RuntimeError("No se pudo verificar el respaldo previo a la conversión.")
    with repo.lock:
        row=repo.connection.execute("SELECT id FROM profiles WHERE name IN (?,?) ORDER BY id LIMIT 1",
            (seed["name"],seed["format_name"])).fetchone()
    pid=row[0] if row else repo.create_profile(seed["name"],"Template V1 · reglas editables")
    store=RuleStore(repo)
    template_upgrade=not row
    for field in seed["fields"]:
        name=field["name"]
        metadata=seed.get("field_metadata",{}).get(field["field_id"],{})
        existing=next((f for f in repo.get_fields(pid) if f["name"]==name),None)
        if not existing:
            if row: continue
            repo.save_field(pid,name,"","",[],sync_output=False)
            existing=next(f for f in repo.get_fields(pid) if f["name"]==name)
        with repo.lock:
            rules=repo.connection.execute("SELECT * FROM extraction_rules WHERE field_id=?",(existing["id"],)).fetchall()
        config={**field["config"],"template_name":seed["name"],"template_version":seed["version"],
                "field_id":field["field_id"],"output_name":name,
                "format_id":seed["format_id"],"schema_version":seed["schema_version"],
                "output":field.get("output",{}),
                "extraction_type":metadata.get("extraction_type","TEMPLATE_RULE"),
                "priority":metadata.get("priority",0),
                "validation_pattern":metadata.get("validation_pattern"),
                "migration":{key:metadata[key] for key in
                             ("migration_status","validation_status","provenance") if key in metadata},
                "template_output":seed.get("output_contract"),
                "source_script":seed.get("source_script"),
                "ocr_config":seed.get("ocr_config")}
        if "default" in field.get("output",{}):
            config["default"]=field["output"]["default"]
        config["migration"]["source_file"]=seed.get("source_script")
        if not row:
            store.save(existing["id"],"TEMPLATE_RULE",config)
        else:
            template_rules=[old for old in rules if old["strategy"]=="TEMPLATE_RULE"]
            if template_rules:
                old=template_rules[0]
                old_config=json.loads(old["config_json"])
                if int(old_config.get("template_version",1)) < int(seed["version"]):
                    template_upgrade=True
                    store.save(existing["id"],"TEMPLATE_RULE",config,old["id"],expected_version=old["version"])
                    with repo.lock,repo.connection:
                        repo.connection.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(pid,))
            # Convert only the former built-in implementation, preserving its rule history.
            for old in rules:
                if old["strategy"]=="ORDEN_NATIVE":
                    template_upgrade=True
                    store.save(existing["id"],"TEMPLATE_RULE",config,old["id"],expected_version=old["version"])
                    with repo.lock,repo.connection:
                        repo.connection.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(pid,))
    if row:
        with repo.lock,repo.connection:
            legacy=repo.connection.execute("SELECT name,description FROM profiles WHERE id=?",(pid,)).fetchone()
            if legacy["name"]==seed["format_name"] and legacy["description"].startswith("Native V8.3.2-BANCA-FRASE conversion"):
                repo.connection.execute("UPDATE profiles SET name=?,description=? WHERE id=?",
                    (seed["name"],"Template V1 · reglas editables",pid))
                # Previously published snapshots may contain the retired runtime strategy.
                # Keep history intact and require a new validation/publication.
                repo.connection.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(pid,))
    with repo.lock,repo.connection:
        for field in seed["fields"]:
            row_field=repo.connection.execute("SELECT id FROM fields WHERE profile_id=? AND name=?",
                                              (pid,field["name"])).fetchone()
            if row_field:
                if template_upgrade:
                    repo.connection.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                        (row_field["id"],json.dumps(field.get("output",{}),ensure_ascii=False)))
                else:
                    repo.connection.execute("INSERT OR IGNORE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                        (row_field["id"],json.dumps(field.get("output",{}),ensure_ascii=False)))
        runtime_contract=json.loads(json.dumps(seed["output_contract"]))
        field_ids={field["name"]:field["id"] for field in repo.get_fields(pid)}
        for column in runtime_contract["columns"]:
            metadata=runtime_contract.get("column_metadata",{}).get(column,{})
            if metadata.get("source","extraction")=="extraction":
                mapped=metadata.get("field",column)
                if mapped in field_ids:
                    metadata["field"]=mapped
                    metadata["field_id"]=field_ids[mapped]
        contract_json=json.dumps(runtime_contract,ensure_ascii=False)
        if template_upgrade:
            repo.connection.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                                    (pid,contract_json))
        else:
            repo.connection.execute("INSERT OR IGNORE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                                    (pid,contract_json))
    by_name={f["name"]:f["config"] for f in seed["fields"]}
    with repo.lock:
        retired=repo.connection.execute("""SELECT r.*,f.name AS field_name,f.profile_id
            FROM extraction_rules r JOIN fields f ON f.id=r.field_id
            WHERE r.strategy='ORDEN_NATIVE'""").fetchall()
    for old in retired:
        previous=json.loads(old["config_json"])
        spec=by_name.get(previous.get("field_name",old["field_name"]))
        if spec is None:
            continue
        store.save(old["field_id"],"TEMPLATE_RULE",{**spec,"template_name":seed["name"],
            "template_version":1},old["id"],expected_version=old["version"])
        with repo.lock,repo.connection:
            repo.connection.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",
                                    (old["profile_id"],))
    return pid
