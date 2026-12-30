"""Validated, persistent format and field output configuration."""
import json
import re
import copy

from learning import now, query


def contract_for(profile):
    contract=profile.get("output_contract")
    if contract:
        return json.loads(json.dumps(contract))
    fields=profile.get("fields",[])
    columns=["PDF FILENAME",*[field["name"] for field in fields]]
    metadata={"PDF FILENAME":{"position":1,"type":"string","source":"metadata",
                              "allow_empty":False,"default":"PDF_BASENAME"}}
    for position,field in enumerate(fields,2):
        metadata[field["name"]]={"position":position,"type":"string","source":"extraction",
                                 "field":field["name"],"field_id":field["id"],
                                 "allow_empty":True,"default":""}
    return {"format":"xlsx","worksheet":"Resultados","max_cell_characters":500,
            "columns":columns,"column_metadata":metadata}


def validate_contract(contract, field_names):
    from template_schema import OUTPUT_TYPES
    if not isinstance(contract,dict):
        raise ValueError("El contrato de salida debe ser un objeto.")
    columns=contract.get("columns")
    if not isinstance(columns,list) or not columns or any(not isinstance(c,str) or not c.strip() for c in columns):
        raise ValueError("Añade al menos una columna con nombre.")
    if len({name.casefold() for name in columns})!=len(columns):
        raise ValueError("Los nombres de columna deben ser únicos.")
    limit=contract.get("max_cell_characters",500)
    if not isinstance(limit,int) or isinstance(limit,bool) or not 3<=limit<=500:
        raise ValueError("El límite por celda debe estar entre 3 y 500.")
    worksheet=contract.get("worksheet","Resultados")
    if not isinstance(worksheet,str) or not worksheet.strip() or len(worksheet)>31 or re.search(r"[\[\]:*?/\\]",worksheet):
        raise ValueError("El nombre de hoja debe tener entre 1 y 31 caracteres y no incluir \\ / ? * [ ] :.")
    metadata=contract.setdefault("column_metadata",{})
    if not isinstance(metadata,dict):
        raise ValueError("Los metadatos de columnas deben ser un objeto.")
    mapped=set()
    for position,name in enumerate(columns,1):
        item=metadata.setdefault(name,{})
        if not isinstance(item,dict):
            raise ValueError(f"Metadatos inválidos para {name}.")
        item["position"]=position
        source=item.get("source","extraction" if name in field_names else "metadata")
        if source not in ("extraction","metadata","diagnostic"):
            raise ValueError(f"Origen de columna inválido para {name}.")
        item["source"]=source
        if source=="extraction":
            field=item.get("field",name)
            if field not in field_names:
                raise ValueError(f"La columna {name} apunta a un campo inexistente: {field}.")
            if field in mapped:
                raise ValueError(f"El campo {field} no puede alimentar más de una columna.")
            mapped.add(field)
            item["field"]=field
        if item.get("type","string") not in OUTPUT_TYPES:
            raise ValueError(f"Tipo de dato inválido en {name}.")
        for key in ("allow_empty",):
            if key in item and not isinstance(item[key],bool):
                raise ValueError(f"{name}.{key} debe ser booleano.")
        if "default" in item and item["default"] is not None:
            value=item["default"]
            expected=item.get("type","string")
            valid=(isinstance(value,str) if expected=="string" else
                   isinstance(value,int) and not isinstance(value,bool) if expected=="integer" else
                   isinstance(value,(int,float)) and not isinstance(value,bool) if expected=="number" else
                   isinstance(value,bool))
            if not valid:
                raise ValueError(f"El valor predeterminado de {name} debe ser {expected}.")
    styles=contract.get("styles",{})
    if not isinstance(styles,dict):
        raise ValueError("Los estilos de salida deben ser un objeto.")
    for key in ("header_fill","header_font","not_detected_fill","detected_fill"):
        if key in styles and (not isinstance(styles[key],str) or
                              not re.fullmatch(r"(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})",styles[key])):
            raise ValueError(f"El color {key} debe ser hexadecimal de 6 u 8 dígitos.")
    if "max_column_width" in styles:
        width=styles["max_column_width"]
        if not isinstance(width,int) or isinstance(width,bool) or not 10<=width<=100:
            raise ValueError("El ancho máximo de columna debe estar entre 10 y 100.")
    return contract


def _validate_empty_policies(contract, fields):
    by_name={field["name"]:field for field in fields}
    for name in contract["columns"]:
        metadata=contract["column_metadata"][name]
        if metadata.get("allow_empty",True):
            continue
        default=metadata.get("default")
        if default is None and metadata.get("source")=="extraction":
            output=by_name[metadata["field"]].get("output",{})
            default=output.get("not_detected",output.get("default"))
        if default is None or default=="":
            raise ValueError(f"{name} no permite valores vacíos y requiere un valor predeterminado.")


def ensure_field_output(repo, profile_id, field_id):
    """Create a default output mapping for newly-created fields without changing protected contracts."""
    from core12 import models
    profile=next((item for item in models(repo,True) if item["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    field=next((item for item in profile["fields"] if item["id"]==field_id),None)
    if not field:
        raise ValueError("Campo no encontrado.")
    contract=contract_for(profile)
    protected=contract.get("legacy_source",{}).get("file")=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py"
    metadata=contract.setdefault("column_metadata",{})
    mapped_name=next((name for name in contract["columns"]
                      if metadata.get(name,{}).get("source","extraction")=="extraction"
                      and (metadata[name].get("field_id")==field_id
                           or (metadata[name].get("field_id") is None
                               and metadata[name].get("field")==field["name"]))),None)
    output=dict(field.get("output",{}))
    if not protected and mapped_name is None:
        mapped_name=field["name"]
        if mapped_name in contract["columns"]:
            raise ValueError(f"Ya existe una columna llamada {mapped_name}.")
        contract["columns"].append(mapped_name)
        metadata[mapped_name]={"source":"extraction","field":field["name"],
                               "field_id":field_id,"type":output.get("type","string"),
                               "allow_empty":output.get("allow_empty",True)}
        if "not_detected" in output:
            metadata[mapped_name]["default"]=output["not_detected"]
        elif "default" in output:
            metadata[mapped_name]["default"]=output["default"]
        contract=validate_contract(contract,{item["name"] for item in profile["fields"]})
        output["position"]=len(contract["columns"])
    elif mapped_name is not None:
        metadata[mapped_name]["field"]=field["name"]
        metadata[mapped_name]["field_id"]=field_id
        output["position"]=contract["columns"].index(mapped_name)+1
    output.setdefault("enabled",True)
    output.setdefault("type","string")
    output.setdefault("allow_empty",True)
    output.setdefault("normalization","PRESERVE")
    if mapped_name is not None:
        output["position"]=contract["columns"].index(mapped_name)+1
    with repo.lock,repo.connection:
        db=repo.connection
        if not protected:
            db.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                       (profile_id,json.dumps(contract,ensure_ascii=False)))
        db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                   (field_id,json.dumps(output,ensure_ascii=False)))
        if not protected:
            for index,name in enumerate(contract["columns"],1):
                column=contract["column_metadata"][name]
                if column["source"]!="extraction":
                    continue
                mapped=next((item for item in profile["fields"]
                             if item["id"]==column.get("field_id")
                             or (column.get("field_id") is None
                                 and item["name"]==column.get("field"))),None)
                if not mapped:
                    continue
                column["field"]=mapped["name"]
                column["field_id"]=mapped["id"]
                current=(output if mapped["id"]==field_id
                         else dict(mapped.get("output",{})))
                current["position"]=index
                current.setdefault("type",column.get("type","string"))
                current.setdefault("allow_empty",column.get("allow_empty",True))
                db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                           (mapped["id"],json.dumps(current,ensure_ascii=False)))
        db.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(profile_id,))


def copy_format_output(repo, source_profile_id, target_profile_id):
    from core12 import models
    profiles={item["id"]:item for item in models(repo,True)}
    source=profiles.get(source_profile_id)
    target=profiles.get(target_profile_id)
    if not source or not target:
        raise ValueError("No se pudo copiar la configuración de salida del formato.")
    source_fields={field["name"]:field for field in source["fields"]}
    target_fields={field["name"]:field for field in target["fields"]}
    contract=contract_for(source)
    old_to_new={source_fields[name]["id"]:target_fields[name]["id"]
                for name in source_fields.keys() & target_fields.keys()}
    metadata=contract.get("column_metadata",{})
    for column in contract["columns"]:
        item=metadata.get(column,{})
        if item.get("source")!="extraction":
            continue
        old_id=item.get("field_id")
        old_field=next((field for field in source["fields"]
                        if field["id"]==old_id or field["name"]==item.get("field")),None)
        if not old_field or old_field["name"] not in target_fields:
            raise ValueError(f"No se pudo conservar la asignación de la columna {column}.")
        item["field"]=old_field["name"]
        item["field_id"]=target_fields[old_field["name"]]["id"]
    contract=validate_contract(contract,{field["name"] for field in target["fields"]})
    with repo.lock,repo.connection:
        db=repo.connection
        db.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                   (target_profile_id,json.dumps(contract,ensure_ascii=False)))
        for old_id,new_id in old_to_new.items():
            old_output=next((field.get("output",{}) for field in source["fields"]
                             if field["id"]==old_id),{})
            db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                       (new_id,json.dumps(old_output,ensure_ascii=False)))


def _rewrite_field_references(value, old_name, new_name):
    if isinstance(value,dict):
        for key,item in list(value.items()):
            if key in ("field","exclude_field","output_name") and item==old_name:
                value[key]=new_name
            elif key=="depends_on" and isinstance(item,list):
                value[key]=[new_name if name==old_name else name for name in item]
            else:
                _rewrite_field_references(item,old_name,new_name)
    elif isinstance(value,list):
        for item in value:
            _rewrite_field_references(item,old_name,new_name)


def rename_field(repo, profile_id, field_id, new_name):
    from core12 import models
    new_name=" ".join(str(new_name).split()).upper()
    if not new_name:
        raise ValueError("El nombre del campo es obligatorio.")
    profile=next((item for item in models(repo,True) if item["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    field=next((item for item in profile["fields"] if item["id"]==field_id),None)
    if not field:
        raise ValueError("Campo no encontrado.")
    old_name=field["name"]
    if old_name==new_name:
        return
    contract=contract_for(profile)
    if contract.get("legacy_source",{}).get("file")=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py":
        raise ValueError("Los campos del formato histórico no se pueden renombrar.")
    if any(item["name"].casefold()==new_name.casefold() for item in profile["fields"]):
        raise ValueError("Ya existe un campo con ese nombre.")
    metadata=contract.setdefault("column_metadata",{})
    for name in list(contract["columns"]):
        item=metadata.get(name,{})
        if item.get("field_id")==field_id or (
                item.get("field_id") is None and item.get("source")=="extraction"
                and item.get("field")==old_name):
            item["field"]=new_name
            item["field_id"]=field_id
            if name==old_name:
                if new_name in contract["columns"]:
                    raise ValueError(f"Ya existe una columna llamada {new_name}.")
                index=contract["columns"].index(name)
                contract["columns"][index]=new_name
                metadata[new_name]=metadata.pop(name)
    contract=validate_contract(contract,{new_name if item["id"]==field_id else item["name"]
                                         for item in profile["fields"]})
    with repo.lock,repo.connection:
        db=repo.connection
        owner=db.execute("SELECT profile_id FROM fields WHERE id=?",(field_id,)).fetchone()
        if not owner or owner["profile_id"]!=profile_id:
            raise ValueError("El campo no pertenece al formato seleccionado.")
        db.execute("UPDATE fields SET name=?,updated_at=? WHERE id=?",(new_name,now(),field_id))
        db.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                   (profile_id,json.dumps(contract,ensure_ascii=False)))
        for row in db.execute("""SELECT id,config_json FROM extraction_rules
                                 WHERE field_id IN (SELECT id FROM fields WHERE profile_id=?)""",
                              (profile_id,)).fetchall():
            config=json.loads(row["config_json"])
            _rewrite_field_references(config,old_name,new_name)
            db.execute("UPDATE extraction_rules SET config_json=? WHERE id=?",
                       (json.dumps(config,ensure_ascii=False),row["id"]))
        db.execute("UPDATE profiles SET updated_at=? WHERE id=?",(now(),profile_id))
        db.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(profile_id,))


def field_delete_dependencies(repo, profile_id, field_id):
    from core12 import models
    profile=next((item for item in models(repo,True) if item["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    field=next((item for item in profile["fields"] if item["id"]==field_id),None)
    if not field:
        raise ValueError("Campo no encontrado.")
    contract=contract_for(profile)
    metadata=contract.get("column_metadata",{})
    columns=[name for name in contract["columns"]
             if metadata.get(name,{}).get("source")=="extraction"
             and (metadata[name].get("field_id")==field_id
                  or (metadata[name].get("field_id") is None
                      and metadata[name].get("field")==field["name"]))]
    rules=[]
    rows=query(repo,"""SELECT r.id,r.strategy,r.config_json,f.name AS field_name
        FROM extraction_rules r JOIN fields f ON f.id=r.field_id
        WHERE f.profile_id=? AND f.id<>?""",(profile_id,field_id))
    for rule in rows:
        config=json.loads(rule["config_json"])
        dependencies=set(config.get("depends_on",[]))
        def visit(value):
            if isinstance(value,dict):
                for key,item in value.items():
                    if key in ("field","exclude_field") and isinstance(item,str):
                        dependencies.add(item)
                    elif isinstance(item,(dict,list)):
                        visit(item)
            elif isinstance(value,list):
                for item in value:
                    visit(item)
        visit(config)
        if field["name"] in dependencies:
            rules.append({"field":rule["field_name"],"rule":rule["strategy"],"id":rule["id"]})
    return {"field":field["name"],"columns":columns,"rules":rules,
            "protected":contract.get("legacy_source",{}).get("file")=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py"}


def delete_field_configuration(repo, profile_id, field_id):
    dependencies=field_delete_dependencies(repo,profile_id,field_id)
    if dependencies["protected"]:
        raise ValueError("Los campos del formato histórico no se pueden eliminar.")
    if dependencies["rules"]:
        labels=", ".join(f"{item['field']} ({item['rule']})" for item in dependencies["rules"])
        raise ValueError("No se puede eliminar el campo porque estas reglas dependen de él: "
                         +labels+". Actualiza o elimina primero esas dependencias.")
    from core12 import models
    profile=next(item for item in models(repo,True) if item["id"]==profile_id)
    field=next(item for item in profile["fields"] if item["id"]==field_id)
    contract=contract_for(profile)
    metadata=contract.get("column_metadata",{})
    for name in dependencies["columns"]:
        contract["columns"].remove(name)
        metadata.pop(name,None)
    contract=validate_contract(contract,{item["name"] for item in profile["fields"] if item["id"]!=field_id})
    with repo.lock,repo.connection:
        db=repo.connection
        db.execute("DELETE FROM format_output_settings WHERE profile_id=?",(profile_id,))
        db.execute("DELETE FROM field_output_settings WHERE field_id=?",(field_id,))
        db.execute("DELETE FROM fields WHERE id=? AND profile_id=?",(field_id,profile_id))
        db.execute("INSERT INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                   (profile_id,json.dumps(contract,ensure_ascii=False)))
        remaining=[item for item in profile["fields"] if item["id"]!=field_id]
        by_name={item["name"]:item for item in remaining}
        for index,name in enumerate(contract["columns"],1):
            column=contract["column_metadata"][name]
            if column["source"]!="extraction":
                continue
            mapped=next((item for item in remaining if item["id"]==column.get("field_id")
                         or item["name"]==column.get("field")),None)
            if not mapped:
                raise ValueError(f"La columna {name} apunta a un campo eliminado.")
            output=dict(mapped.get("output",{}))
            output["position"]=index
            db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                       (mapped["id"],json.dumps(output,ensure_ascii=False)))
        db.execute("UPDATE profiles SET updated_at=? WHERE id=?",(now(),profile_id))
        db.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(profile_id,))
    return dependencies


def save_field_configuration(repo,profile_id,field_id,*,output,required,cardinality,validation_pattern):
    if cardinality not in ("SINGLE","MULTIPLE"):
        raise ValueError("Selecciona una cardinalidad válida.")
    if not isinstance(required,bool):
        raise ValueError("La opción de campo obligatorio debe ser booleana.")
    if not isinstance(output,dict):
        raise ValueError("La configuración de salida del campo debe ser un objeto.")
    if output.get("type","string") not in ("string","integer","number","boolean"):
        raise ValueError("Selecciona un tipo de dato de salida válido.")
    if output.get("normalization","PRESERVE") not in ("PRESERVE","UPPER","LOWER","TITLE","COMPACT"):
        raise ValueError("Selecciona una normalización válida.")
    position=output.get("position")
    if position is not None and (not isinstance(position,int) or isinstance(position,bool) or position<1):
        raise ValueError("La posición de salida debe ser un entero positivo.")
    if validation_pattern:
        re.compile(validation_pattern)
    from core12 import models
    profile=next((p for p in models(repo,True) if p["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    field=next((item for item in profile["fields"] if item["id"]==field_id),None)
    if not field:
        raise ValueError("Campo no encontrado.")
    previous_position=field.get("output",{}).get("position")
    contract=contract_for(profile)
    source=contract.get("legacy_source",{}).get("file")
    if position!=previous_position and source=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py":
        raise ValueError("Las posiciones del contrato histórico no se pueden modificar.")
    contract=copy.deepcopy(contract)
    metadata=contract.setdefault("column_metadata",{})
    old_index=next((i for i,name in enumerate(contract["columns"])
                    if metadata.get(name,{}).get("field_id")==field_id or
                    (metadata.get(name,{}).get("field_id") is None
                     and metadata.get(name,{}).get("field")==field["name"]) or
                    (name==field["name"] and metadata.get(name,{}).get("source","extraction")=="extraction")),None)
    old_name=contract["columns"][old_index] if old_index is not None else field["name"]
    old_metadata=metadata.get(old_name,{})
    target_metadata={"source":"extraction","field":field["name"],"type":output["type"],
                     "allow_empty":output.get("allow_empty",True)}
    if source!="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py":
        target_metadata["field_id"]=field_id
    if "not_detected" in output:
        target_metadata["default"]=output["not_detected"]
    elif "default" in output:
        target_metadata["default"]=output["default"]
    contract_changed=position!=previous_position or any(
        old_metadata.get(key)!=value for key,value in target_metadata.items())
    if source=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py":
        contract_changed=False
    if old_index is not None and (position!=previous_position or position is None):
        contract["columns"].pop(old_index)
        metadata.pop(old_name,None)
    if position is not None:
        if old_index is None:
            contract["columns"].insert(min(position-1,len(contract["columns"])),field["name"])
        elif position!=previous_position:
            contract["columns"].insert(min(position-1,len(contract["columns"])),old_name)
        metadata[old_name]=target_metadata
        output["position"]=contract["columns"].index(old_name)+1
    else:
        output["position"]=None
    if contract_changed:
        contract=validate_contract(contract,{item["name"] for item in profile["fields"]})
        fields_for_validation=[]
        for item in profile["fields"]:
            field_copy=dict(item)
            field_copy["output"]=output if item["id"]==field_id else dict(item.get("output",{}))
            fields_for_validation.append(field_copy)
        _validate_empty_policies(contract,fields_for_validation)
        for index,name in enumerate(contract["columns"],1):
            column=contract["column_metadata"][name]
            if column["source"]=="extraction":
                mapped=column["field"]
                mapped_field=next(item for item in profile["fields"] if item["name"]==mapped)
                field_output=output if mapped_field["id"]==field_id else dict(mapped_field.get("output",{}))
                field_output["position"]=index
                if mapped_field["id"]==field_id:
                    output=field_output
    with repo.lock,repo.connection:
        db=repo.connection
        owner=db.execute("SELECT profile_id FROM fields WHERE id=?",(field_id,)).fetchone()
        if not owner or owner["profile_id"]!=profile_id:
            raise ValueError("El campo no pertenece al formato seleccionado.")
        db.execute("INSERT OR REPLACE INTO field_options(field_id,cardinality,required) VALUES(?,?,?)",
                   (field_id,cardinality,int(required)))
        db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                   (field_id,json.dumps(output,ensure_ascii=False)))
        if validation_pattern:
            db.execute("INSERT OR REPLACE INTO field_validators(field_id,pattern) VALUES(?,?)",
                       (field_id,validation_pattern))
        else:
            db.execute("DELETE FROM field_validators WHERE field_id=?",(field_id,))
        db.execute("UPDATE profiles SET updated_at=? WHERE id=?",(now(),profile_id))
        db.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(profile_id,))
        if contract_changed:
            db.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                       (profile_id,json.dumps(contract,ensure_ascii=False)))
            for item in profile["fields"]:
                item_output=output if item["id"]==field_id else dict(item.get("output",{}))
                mapped=next((i for i,name in enumerate(contract["columns"],1)
                             if contract["column_metadata"][name].get("source")=="extraction" and
                             contract["column_metadata"][name].get("field",name)==item["name"]),None)
                item_output["position"]=mapped
                db.execute("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                           (item["id"],json.dumps(item_output,ensure_ascii=False)))


def save_output_contract(repo,profile_id,contract):
    from core12 import models
    profile=next((p for p in models(repo,True) if p["id"]==profile_id),None)
    if not profile:
        raise ValueError("Formato no encontrado.")
    current=contract_for(profile)
    source=current.get("legacy_source",{}).get("file")
    if source=="legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py":
        if contract!=current:
            raise ValueError("El contrato histórico de ORDEN Y MANDAMIENTO V1 no se puede modificar.")
        return
    contract=validate_contract(json.loads(json.dumps(contract)),{f["name"] for f in profile["fields"]})
    field_outputs={f["id"]:dict(f.get("output",{})) for f in profile["fields"]}
    by_name={f["name"]:f["id"] for f in profile["fields"]}
    by_id={f["id"]:f["id"] for f in profile["fields"]}
    for output in field_outputs.values():
        output["position"]=None
    for position,name in enumerate(contract["columns"],1):
        metadata=contract["column_metadata"][name]
        if metadata["source"]=="extraction":
            mapped_id=metadata.get("field_id")
            field_id=(mapped_id if mapped_id in by_id
                      and by_name.get(metadata.get("field"))==mapped_id
                      else by_name.get(metadata.get("field")))
            if field_id is None:
                raise ValueError(f"La columna {name} apunta a un campo inexistente.")
            metadata["field_id"]=field_id
            field_outputs[field_id]["position"]=position
            field_outputs[field_id]["type"]=metadata.get("type","string")
            field_outputs[field_id]["allow_empty"]=metadata.get("allow_empty",True)
            field_outputs[field_id].pop("default",None)
            field_outputs[field_id].pop("not_detected",None)
            if "default" in metadata:
                field_outputs[field_id]["not_detected"]=metadata["default"]
    fields_for_validation=[]
    for field in profile["fields"]:
        field_copy=dict(field)
        field_copy["output"]=field_outputs[field["id"]]
        fields_for_validation.append(field_copy)
    _validate_empty_policies(contract,fields_for_validation)
    with repo.lock,repo.connection:
        db=repo.connection
        db.execute("INSERT OR REPLACE INTO format_output_settings(profile_id,contract_json) VALUES(?,?)",
                   (profile_id,json.dumps(contract,ensure_ascii=False)))
        db.executemany("INSERT OR REPLACE INTO field_output_settings(field_id,output_json) VALUES(?,?)",
                       ((field_id,json.dumps(output,ensure_ascii=False))
                        for field_id,output in field_outputs.items()))
        db.execute("UPDATE profiles SET updated_at=? WHERE id=?",(now(),profile_id))
        db.execute("UPDATE format_settings SET published_version=NULL WHERE profile_id=?",(profile_id,))
