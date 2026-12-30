"""Independent engine runs, durable comparison records and Excel export."""
import hashlib
import ast
import json
import os
import re
import subprocess
import sys
import time
import csv
import datetime
import tempfile
from collections import Counter
from pathlib import Path
from excel_cells import EXCEL_CELL_MAX_CHARS, sanitize_excel_cell, write_diagnostics
from rules122 import normalize

LEGACY_FIELDS=("Disponible","NUMERO SUPERIOR 1","NUMERO SUPERIOR 2","NUMERO CONTROL","DIAS",
    "TIPO DOCUMENTO","CASO CIVIL","DEMANDADO","MUNICIPIO","PATRONO","CRIM","BANCA",
    "CONGELACION","HACIENDA","AAA","LUMA","TRABAJO","DTOP")

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"legacy_reference"/"OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py"
EXPECTED_SHA="655830b721597c205f12240adb8004cdafe1fb41d26a1a19b5ae926fbb98c45f"


def load_v832_contract():
    """Read V8.3.2 output constants and names without importing or executing LEGACY."""
    tree=ast.parse(SOURCE.read_text(encoding="utf-8"),filename=str(SOURCE))
    env={}
    wanted={"EXCEL_HEADERS","MASTER_HEADERS","MANDATORY_ORDER_COLUMNS",
            "OUTPUT_MASTER","OUTPUT_ACCEPTED_PREFIX","OUTPUT_FAILURE_PREFIX"}
    for node in tree.body:
        if not isinstance(node,(ast.Assign,ast.AnnAssign)):
            continue
        target=node.targets[0] if isinstance(node,ast.Assign) else node.target
        if not isinstance(target,ast.Name) or target.id not in wanted:
            continue
        value_node=node.value
        if isinstance(value_node,ast.Name):
            if value_node.id=="EXCEL_HEADERS":
                value=list(env["EXCEL_HEADERS"])
            else:
                continue
        elif isinstance(value_node,ast.BinOp) and isinstance(value_node.op,ast.Add):
            left=ast.literal_eval(value_node.left) if isinstance(value_node.left,(ast.List,ast.Tuple)) else env.get(value_node.left.id)
            right=ast.literal_eval(value_node.right) if isinstance(value_node.right,(ast.List,ast.Tuple)) else env.get(value_node.right.id)
            value=list(left)+list(right)
        else:
            value=ast.literal_eval(value_node)
        env[target.id]=value
    required={"EXCEL_HEADERS","MASTER_HEADERS","MANDATORY_ORDER_COLUMNS",
              "OUTPUT_MASTER","OUTPUT_ACCEPTED_PREFIX","OUTPUT_FAILURE_PREFIX"}
    missing=required-env.keys()
    if missing:
        raise ValueError("Contrato V8.3.2 incompleto: "+", ".join(sorted(missing)))
    env["EXCEL_HEADERS"]=list(env["EXCEL_HEADERS"])
    env["MASTER_HEADERS"]=list(env["MASTER_HEADERS"])
    env["MANDATORY_ORDER_COLUMNS"]=tuple(env["MANDATORY_ORDER_COLUMNS"])
    return env


def document_id(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def compare_field(native,legacy,native_error=False,legacy_error=False):
    if native_error: return "NATIVE_ERROR"
    if legacy_error: return "LEGACY_ERROR"
    a,b=normalize(native),normalize(legacy)
    if not a and not b: return "BOTH_EMPTY"
    if not a: return "LEGACY_ONLY"
    if not b: return "NATIVE_ONLY"
    return "MATCH" if a==b else "DIFFERENT"


def comparison_values(record):
    """Return unpresented NATIVE field values so display defaults are not compared as OCR."""
    field_results=record.get("field_results")
    if isinstance(field_results,list):
        return {item["field"]:item.get("value") or "" for item in field_results}
    return record.get("result",{})


def run_engines(paths,config,mode="COMPARE BOTH",profile=None):
    if mode not in ("NATIVE","LEGACY","COMPARE BOTH"):
        raise ValueError("Modo inválido")
    if mode!="LEGACY" and not profile:
        raise ValueError("Selecciona un formato NATIVE.")
    fields=[f["name"] for f in profile["fields"]] if profile else list(LEGACY_FIELDS)
    items={}
    for p in paths:
        p=Path(p).resolve()
        did=document_id(p)
        items.setdefault(did,dict(id=did,path=str(p)))
    items=list(items.values())
    native={}; legacy={}; metrics={}
    if mode!="LEGACY":
        start=time.monotonic()
        for item in items:
            try:
                from learning import DocumentReader, ExtractionEngine
                doc=DocumentReader(config).read(item["path"],profile=profile)
                results=ExtractionEngine().extract(doc,profile)
                values={r["field"]:r.get("output_value",r["value"]) or "" for r in results}
                case_ok=bool(values.get("CASO CIVIL",""))
                normalized_doc=normalize(doc.text)
                tribunal_ok=bool(normalize("TRIBUNAL DE PRIMERA INSTANCIA") in normalized_doc
                                  or normalize("TRIBUNAL DE APELACIONES") in normalized_doc
                                  or normalize("TRIBUNAL SUPREMO") in normalized_doc)
                if case_ok and tribunal_ok:
                    estado="ACEPTADO"
                elif not case_ok:
                    estado="FALTA CASO CIVIL"
                elif not tribunal_ok:
                    estado="FALTA TRIBUNAL"
                else:
                    estado="INCOMPLETO"
                failed=[r["field"] for r in results if r["status"] not in ("EXTRACTED","")]
                ocr_errors=doc.metadata.get("ocr_errors",[])
                diagnosis=[]
                if not values.get("TIPO DOCUMENTO",""):
                    diagnosis.append("No se identificó un título documental inequívoco")
                if not values.get("DEMANDADO",""):
                    diagnosis.append("No se identificó el demandado")
                if ocr_errors:
                    diagnosis.append("Errores OCR: "+"; ".join(str(e) for e in ocr_errors))
                attempts=int(doc.metadata.get("ocr_attempts",0))
                values.update({
                    "Filename":Path(item["path"]).name,
                    "Estado":estado,
                    "Intentos OCR":attempts,
                    "Diagnóstico":"; ".join(diagnosis),
                })
                evidence={r["field"]:[{k:c.get(k) for k in ("page","start","end","evidence","rule_id","rule_version")}
                          for c in r["candidates"]] for r in results}
                native[item["id"]]=dict(result=values,evidence=evidence,field_results=results,
                    metadata=dict(doc.metadata),diagnostics={
                        "ocr_attempts":attempts,
                        "ocr_psms":doc.metadata.get("ocr_psms",[]),
                        "ocr_pages_processed":doc.metadata.get("ocr_pages_processed",0),
                        "failed_fields":failed,
                    })
            except Exception as exc: native[item["id"]]=dict(error=str(exc))
        metrics["native_seconds"]=time.monotonic()-start
    if mode!="NATIVE":
        start=time.monotonic()
        try:
            checksum=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
            metrics["script_sha256"]=checksum
            if checksum!=EXPECTED_SHA:
                raise ValueError("El script original cambió. Verifica su identidad antes de ejecutarlo.")
            from ocr12 import PRIMARY
            env=os.environ.copy()
            executable=Path(config.get("tesseract_path") or PRIMARY)
            if executable.is_file():
                env["PATH"]=str(executable.parent)+os.pathsep+env.get("PATH","")
            env["PYTHONIOENCODING"]="utf-8"
            proc=subprocess.run([sys.executable,str(ROOT/"legacy_worker.py")],
                input=json.dumps(items,ensure_ascii=False).encode("utf-8"),capture_output=True,check=True,env=env)
            payload=json.loads(proc.stdout)
            legacy={r["id"]:r for r in payload["records"]}
            metrics.update(payload["metrics"])
        except Exception as exc:
            message=exc.stderr.decode("utf-8",errors="replace") if isinstance(exc,subprocess.CalledProcessError) else str(exc)
            legacy={i["id"]:dict(error=message) for i in items}
        metrics["legacy_seconds"]=time.monotonic()-start
    rows=[]
    if mode=="COMPARE BOTH":
        for item in items:
            n,l=native.get(item["id"],{}),legacy.get(item["id"],{})
            native_values={k.casefold():v for k,v in comparison_values(n).items()}
            legacy_values={k.casefold():v for k,v in comparison_values(l).items()}
            for field in fields:
                a,b=native_values.get(field.casefold(),""),legacy_values.get(field.casefold(),"")
                rows.append(dict(document_id=item["id"],pdf=Path(item["path"]).name,field=field,
                    native=a,legacy=b,status=compare_field(a,b,bool(n.get("error")),bool(l.get("error")))))
    metrics["pdf_count"]=len(items)
    if rows:
        metrics.update({"fields_"+k.lower():v for k,v in Counter(r["status"] for r in rows).items()})
    options=[]
    option_results={}
    if mode!="LEGACY":
        options.append(dict(key="NATIVE",engine="NATIVE",label=f"NATIVE · {profile['name']}",
                            profile=dict(id=profile["id"],name=profile["name"],
                                         fields=[dict(name=f["name"]) for f in profile["fields"]],
                                         output_contract=native_output_contract(profile)),
                            output_policies=_native_output_policies(profile)))
        option_results["NATIVE"]=native
    if mode!="NATIVE":
        options.append(dict(key="LEGACY",engine="LEGACY",label="LEGACY 8.3.2",profile=None))
        option_results["LEGACY"]=legacy
    return dict(mode=mode,fields=fields,profile_id=profile.get("id") if profile else None,
                profile_version=profile.get("version") if profile else None,
                documents=items,native=native,legacy=legacy,comparison=rows,metrics=metrics,
                options=options,option_results=option_results)


def store_run(repo,run):
    import uuid
    rid=str(uuid.uuid4())
    with repo.lock,repo.connection:
        repo.connection.execute("CREATE TABLE IF NOT EXISTS engine_comparisons123(id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        repo.connection.execute("INSERT INTO engine_comparisons123 VALUES(?,?)",(rid,json.dumps(run,ensure_ascii=False)))
    return rid


def record_discrepancy(repo,profile_id,version,row):
    """Save a review opportunity without changing any extraction rule."""
    import uuid
    from datetime import datetime, timezone
    if not profile_id or row.get("status") not in ("DIFFERENT","NATIVE_ONLY","LEGACY_ONLY"):
        raise ValueError("Selecciona una discrepancia de un formato NATIVE.")
    rid=str(uuid.uuid4())
    with repo.lock,repo.connection:
        repo.connection.execute("""CREATE TABLE IF NOT EXISTS template_improvements(
            id TEXT PRIMARY KEY, profile_id INTEGER NOT NULL, profile_version TEXT,
            status TEXT NOT NULL, evidence_json TEXT NOT NULL, created_at TEXT NOT NULL)""")
        repo.connection.execute("INSERT INTO template_improvements VALUES(?,?,?,?,?,?)",
            (rid,profile_id,version,"PENDING REVIEW",json.dumps(row,ensure_ascii=False),
             datetime.now(timezone.utc).isoformat()))
    return rid


def list_discrepancies(repo,profile_id):
    with repo.lock:
        db=repo.connection
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='template_improvements'").fetchone():
            return []
        rows=db.execute("""SELECT id,profile_version,status,evidence_json,created_at FROM template_improvements
                           WHERE profile_id=? ORDER BY created_at DESC LIMIT 50""",(profile_id,)).fetchall()
    return [dict(id=r["id"],version=r["profile_version"],status=r["status"],
                 evidence=json.loads(r["evidence_json"]),created_at=r["created_at"]) for r in rows]


def operational_row(run,engine,item):
    contract=load_v832_contract()
    option=next((o for o in run.get("options",[]) if o["key"]==engine),None)
    records=run.get("option_results",{}).get(engine,{}) if option else run.get(engine.lower(),{})
    record=records.get(item["id"],{})
    result=record.get("result",{}) if isinstance(record,dict) else {}
    if engine=="LEGACY" and not result:
        result={}
    row={header:"" for header in contract["MASTER_HEADERS"]}
    for header in LEGACY_FIELDS:
        row[header]=result.get(header,"")
    row["Filename"]=result.get("Filename") or Path(item["path"]).name
    row["Estado"]=result.get("Estado","")
    row["Intentos OCR"]=result.get("Intentos OCR",0)
    row["Diagnóstico"]=result.get("Diagnóstico","")
    if engine=="NATIVE" and not row["Estado"]:
        case_ok=bool(row["CASO CIVIL"])
        tribunal_text=run.get("_native_text","")
        row["Estado"]="ACEPTADO" if case_ok and bool(normalize(tribunal_text)) else (
            "FALTA CASO CIVIL" if not case_ok else "FALTA TRIBUNAL")
    return row


def native_output_contract(profile):
    if profile.get("output_contract"):
        return profile["output_contract"]
    for field in profile.get("fields",[]):
        for rule in field.get("rules",[]):
            config=rule.get("config",{})
            if not config and rule.get("config_json"):
                config=json.loads(rule["config_json"])
            contract=config.get("template_output")
            if contract:
                return contract
    return {"columns":["PDF FILENAME",*[f["name"] for f in profile.get("fields",[])]]}


def _native_output_policies(profile):
    policies={}
    for field in profile.get("fields",[]):
        if field.get("output"):
            policies[field["name"]]=field["output"]
            continue
        for rule in field.get("rules",[]):
            config=rule.get("config",{})
            if not config and rule.get("config_json"):
                config=json.loads(rule["config_json"])
            if isinstance(config.get("output"),dict):
                policies[field["name"]]=config["output"]
                break
    return policies


def _typed_excel_value(value,metadata,header):
    value_type=metadata.get("type","string")
    if value is None or value=="":
        if not metadata.get("allow_empty",True):
            if "default" not in metadata:
                raise ValueError(f"La columna {header} no permite valores vacíos y no tiene valor predeterminado.")
            value=metadata["default"]
        else:
            return value
    if value_type=="string":
        return str(value)
    if value_type=="integer":
        if isinstance(value,bool):
            raise ValueError(f"Valor booleano inválido para la columna {header}.")
        try:
            return int(value)
        except (TypeError,ValueError) as exc:
            raise ValueError(f"Valor entero inválido para la columna {header}: {value!r}.") from exc
    if value_type=="number":
        if isinstance(value,bool):
            raise ValueError(f"Valor booleano inválido para la columna {header}.")
        try:
            return float(value)
        except (TypeError,ValueError) as exc:
            raise ValueError(f"Valor numérico inválido para la columna {header}: {value!r}.") from exc
    if value_type=="boolean":
        if isinstance(value,bool):
            return value
        normalized=str(value).strip().casefold()
        if normalized in ("true","1","si","sí"):
            return True
        if normalized in ("false","0","no"):
            return False
        raise ValueError(f"Valor booleano inválido para la columna {header}: {value!r}.")
    raise ValueError(f"Tipo de columna desconocido para {header}: {value_type}.")


def add_operational_sheets(wb,run,truncations):
    """Add one contract-preserving result sheet for each selected execution option."""
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    contract=load_v832_contract()
    legacy_headers=contract["MASTER_HEADERS"]
    mandatory=set(contract["MANDATORY_ORDER_COLUMNS"])
    options=run.get("options") or (
        dict(key="LEGACY",engine="LEGACY",profile=None,label="LEGACY 8.3.2"),
        dict(key="NATIVE",engine="NATIVE",profile=None,label="NATIVE FORMAT"),
    )

    def unique_sheet_name(label,used):
        cleaned=re.sub(r"[\[\]:*?/\\]"," ",str(label)).strip() or "RESULT"
        candidate=cleaned[:31]
        base=candidate
        suffix=2
        while candidate.casefold() in used:
            marker=f" ({suffix})"
            candidate=base[:31-len(marker)]+marker
            suffix+=1
        used.add(candidate.casefold())
        return candidate

    def append_sheet(name,headers,rows,legacy=False,max_chars=EXCEL_CELL_MAX_CHARS,mandatory_fields=(),
                     column_metadata=None,styles=None):
        column_metadata=column_metadata or {}
        styles=styles or {}
        header_fill=styles.get("header_fill","1F4E78")
        header_font=styles.get("header_font","FFFFFF")
        missing_fill=styles.get("not_detected_fill","FCE4D6")
        detected_fill=styles.get("detected_fill","E2F0D9")
        ws=wb.create_sheet(name)
        ws.append([sanitize_excel_cell(h,truncations,worksheet=name,field=h,max_chars=max_chars)
                   for h in headers])
        header_positions={str(cell.value or "").strip().upper():cell.column for cell in ws[1]}
        for cell in ws[1]:
            cell.fill=PatternFill(fill_type="solid",fgColor=header_fill)
            cell.font=Font(bold=True,color=header_font)
            cell.alignment=Alignment(vertical="center",wrap_text=True)
        for doc,values in rows:
            rendered=[]
            for header,value in zip(headers,values):
                if legacy and header in mandatory and not str(value or "").strip():
                    value="NO DETECTADO"
                if not legacy:
                    value=_typed_excel_value(value,column_metadata.get(header,{}),header)
                rendered.append(sanitize_excel_cell(value,truncations,document=doc,
                                                   worksheet=name,field=header,max_chars=max_chars))
            ws.append(rendered)
        highlighted_fields=mandatory if legacy else set(mandatory_fields)
        mandatory_positions={header_positions[field] for field in highlighted_fields if field in header_positions}
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if cell.column not in mandatory_positions:
                    continue
                value=str(cell.value or "").strip().upper()
                if value=="NO DETECTADO":
                    cell.fill=PatternFill(fill_type="solid",fgColor=missing_fill)
                elif value and value not in {"","NO","FALSE","0"}:
                    cell.fill=PatternFill(fill_type="solid",fgColor=detected_fill)
        ws.freeze_panes=styles.get("freeze_panes","A2")
        if styles.get("auto_filter",True):
            ws.auto_filter.ref=ws.dimensions
        for column_cells in ws.columns:
            letter=get_column_letter(column_cells[0].column)
            max_length=0
            for cell in column_cells[:500]:
                max_length=max(max_length,len(str(cell.value or "")))
            max_width=int(styles.get("max_column_width",42))
            ws.column_dimensions[letter].width=min(max(max_length+2,12),max_width)

    used=set(wb.sheetnames)
    for option in options:
        rows=[]
        records=run.get("option_results",{}).get(option["key"],{})
        if not records:
            records=run.get(option["engine"].lower(),{})
        if option["engine"]=="LEGACY":
            headers=legacy_headers
            sheet_name=unique_sheet_name(
                "LEGACY 8.3.2" if len(options)==2 and option["label"].startswith("LEGACY") else option["label"],used)
            for item in run["documents"]:
                filename=Path(item["path"]).name
                result=records.get(item["id"],{}).get("result",{})
                values={h:result.get(h,filename if h=="Filename" else "") for h in headers}
                rows.append((filename,[values[h] for h in headers]))
            append_sheet(sheet_name,headers,rows,legacy=True)
        else:
            profile=option.get("profile")
            contract=native_output_contract(profile) if profile else {
                "columns":["PDF FILENAME",*run.get("fields",[])]}
            output_policies=option.get("output_policies") or (
                _native_output_policies(profile) if profile else {})
            mandatory_fields=set(contract.get("legacy_source",{}).get("mandatory_fields",[]))
            mandatory_fields.update(name for name,policy in output_policies.items()
                                    if policy.get("positive_value") is not None)
            headers=contract["columns"]
            column_metadata=contract.get("column_metadata",{})
            column_metadata={name:dict(metadata) for name,metadata in column_metadata.items()}
            for field,policy in output_policies.items():
                column_name=next((name for name in headers
                                  if column_metadata.get(name,{}).get("source","extraction")=="extraction"
                                  and column_metadata.get(name,{}).get("field",name)==field),None)
                if column_name is None:
                    continue
                metadata=column_metadata.setdefault(column_name,{})
                metadata["type"]=policy.get("type",metadata.get("type","string"))
                metadata["allow_empty"]=policy.get("allow_empty",metadata.get("allow_empty",True))
                if "not_detected" in policy:
                    metadata["default"]=policy["not_detected"]
                elif "default" in policy:
                    metadata["default"]=policy["default"]
            styles=contract.get("styles",{})
            native_name=(contract.get("worksheet","NATIVE FORMAT") if len(options)==1 else
                         f"NATIVE · {option['profile']['name']}" if option.get("profile") else option["label"])
            sheet_name=unique_sheet_name(native_name,used)
            for item in run["documents"]:
                filename=Path(item["path"]).name
                record=records.get(item["id"],{})
                result=record.get("result",{})
                error_default="ERROR" if record.get("error") else ""
                values=[]
                for field in headers:
                    column=column_metadata.get(field,{})
                    if field=="PDF FILENAME":
                        value=filename
                    elif field=="Filename":
                        value=result.get(field,column.get("default",filename))
                    elif column.get("source","extraction")=="extraction":
                        field_name=column.get("field",field)
                        policy=output_policies.get(field_name,{})
                        fallback=policy.get("not_detected",policy.get("default",
                                  column.get("default","NO DETECTADO" if field_name in mandatory_fields else "")))
                        value=result.get(field_name,fallback)
                    else:
                        policy=output_policies.get(field,{})
                        fallback=policy.get("not_detected",policy.get("default",column.get("default","")))
                        if field=="Estado":
                            fallback=error_default
                        elif field=="Intentos OCR":
                            fallback=record.get("metadata",{}).get("ocr_attempts",column.get("default",0))
                        elif field=="Diagnóstico":
                            fallback=record.get("error",column.get("default",""))
                        value=result.get(field,fallback)
                    values.append(value)
                rows.append((filename,values))
            max_chars=min(EXCEL_CELL_MAX_CHARS,int(contract.get("max_cell_characters",EXCEL_CELL_MAX_CHARS)))
            append_sheet(sheet_name,headers,rows,legacy=False,max_chars=max_chars,
                         mandatory_fields=mandatory_fields,column_metadata=column_metadata,styles=styles)


def export_legacy_outputs(run,destination):
    """Create the original V8.3.2 master, accepted and failure output files."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    contract=load_v832_contract()
    excel_headers=contract["EXCEL_HEADERS"]
    master_headers=contract["MASTER_HEADERS"]
    mandatory=contract["MANDATORY_ORDER_COLUMNS"]
    output=Path(destination).resolve()
    output.mkdir(parents=True,exist_ok=True)
    paths=[Path(d["path"]) for d in run.get("documents",[])]
    root=(paths[0].parent.name if paths else "CARPETA_ORIGEN")
    root=re.sub(r'[<>:"/\\|?*]',"_",re.sub(r"\s+"," ",root).strip(" .-")) or "CARPETA_ORIGEN"
    timestamp=datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    master=output/f"OCR_PDF_MAESTRO - {root}.xlsx"
    accepted=output/f"{contract['OUTPUT_ACCEPTED_PREFIX']}_{timestamp} - {root}.xlsx"
    failure=output/f"{contract['OUTPUT_FAILURE_PREFIX']}_{timestamp} - {root}.xlsx"
    records=run.get("option_results",{}).get("LEGACY",run.get("legacy",{}))
    rows=[]
    for item in run.get("documents",[]):
        record=records.get(item["id"],{})
        result=record.get("result",{}) if isinstance(record,dict) else {}
        if not result and record.get("error"):
            raise RuntimeError(f"LEGACY falló para {Path(item['path']).name}: {record['error']}")
        rows.append({header:result.get(header,Path(item["path"]).name if header=="Filename" else "")
                     for header in master_headers})

    def save(path,selected_rows,headers):
        truncations=[]
        wb=Workbook()
        ws=wb.active
        ws.title="Resultados"
        ws.append(headers)
        header_positions={}
        for cell in ws[1]:
            header_positions[str(cell.value or "").strip().upper()]=cell.column
            cell.fill=PatternFill(fill_type="solid",fgColor="1F4E78")
            cell.font=Font(bold=True,color="FFFFFF")
            cell.alignment=Alignment(vertical="center",wrap_text=True)
        mandatory_positions={header_positions[n] for n in mandatory if n in header_positions}
        for row in selected_rows:
            values=[]
            for header in headers:
                value=row.get(header,"")
                if header in mandatory and not str(value or "").strip():
                    value="NO DETECTADO"
                values.append(sanitize_excel_cell(value,truncations,document=row.get("Filename"),
                                                  worksheet=ws.title,field=header))
            ws.append(values)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if cell.column not in mandatory_positions:
                    continue
                value=str(cell.value or "").strip().upper()
                if value=="NO DETECTADO":
                    cell.fill=PatternFill(fill_type="solid",fgColor="FCE4D6")
                elif value and value not in {"","NO","FALSE","0"}:
                    cell.fill=PatternFill(fill_type="solid",fgColor="E2F0D9")
        ws.freeze_panes="A2"
        ws.auto_filter.ref=ws.dimensions
        for column in ws.columns:
            letter=get_column_letter(column[0].column)
            max_length=max((len(str(cell.value or "")) for cell in column[:500]),default=0)
            ws.column_dimensions[letter].width=min(max(max_length+2,12),42)
        fd,temp_name=tempfile.mkstemp(prefix=path.stem+"_",suffix=".tmp.xlsx",dir=str(output))
        os.close(fd)
        try:
            wb.save(temp_name)
            os.replace(temp_name,path)
        except Exception:
            try:
                os.remove(temp_name)
            except OSError:
                pass
            raise
        finally:
            wb.close()
        write_diagnostics(path,truncations)

    save(master,rows,master_headers)
    save(accepted,[r for r in rows if r.get("Estado")=="ACEPTADO"],excel_headers)
    failures=[r for r in rows if r.get("Estado")!="ACEPTADO"]
    save(failure,failures,master_headers)
    csv_path=failure.with_suffix(".csv")
    with csv_path.open("w",newline="",encoding="utf-8-sig") as stream:
        writer=csv.DictWriter(stream,fieldnames=master_headers,extrasaction="ignore")
        writer.writeheader()
        for row in failures:
            writer.writerow({key:sanitize_excel_cell(value,field=key,document=row.get("Filename"))
                             for key,value in row.items()})
    return [master,accepted,failure,csv_path]


def export_operational_workbooks(run,destination):
    """Export independent LEGACY and NATIVE operational sheets in one workbook."""
    from openpyxl import Workbook
    truncations=[]
    wb=Workbook()
    wb.remove(wb.active)
    add_operational_sheets(wb,run,truncations)
    wb.save(destination)
    write_diagnostics(destination,truncations)


def export_comparison(run,path):
    from openpyxl import Workbook
    if run.get("mode")=="LEGACY":
        export_legacy_outputs(run,Path(path).resolve().parent)
        return
    wb=Workbook()
    wb.remove(wb.active)
    truncations=[]
    def sheet(name,headers,rows):
        ws=wb.create_sheet(name)
        ws.append([sanitize_excel_cell(h,truncations,worksheet=name,field=h) for h in headers])
        for doc,values in rows:
            from openpyxl.cell import Cell
            cells=[]
            for h,v in zip(headers,values):
                v=sanitize_excel_cell(v,truncations,document=doc,worksheet=name,field=h)
                c=Cell(ws,value=v)
                if isinstance(v,str): c.data_type="s"
                cells.append(c)
            ws.append(cells)
        ws.freeze_panes="A2"
    options=run.get("options")
    if options:
        option_results=run.get("option_results",{})
        labels=[o["label"] for o in options]
        safe_headers=[re.sub(r"\s+"," ",label).strip()[:31] or f"OPTION {i+1}"
                      for i,label in enumerate(labels)]
        sheet("DOCUMENT SUMMARY",["DOCUMENT ID","PDF FILENAME",
              *[f"{label} ERROR"[:31] for label in labels]],
            ((d["id"],[d["id"],Path(d["path"]).name,
              *[option_results.get(o["key"],{}).get(d["id"],{}).get("error","") for o in options]])
             for d in run["documents"]))
        comparison_headers=["DOCUMENT ID","PDF FILENAME","FIELD NAME",f"{safe_headers[0]} VALUE"]
        if len(safe_headers)>1:
            comparison_headers.append(f"{safe_headers[1]} VALUE")
        comparison_headers.append("COMPARISON STATUS")
        sheet("FIELD COMPARISON",comparison_headers,
            ((r["document_id"],[r["document_id"],r["pdf"],r["field"],r.get("left",""),
                                *([r.get("right","")] if len(safe_headers)>1 else []),r["status"]])
             for r in run["comparison"]))
    else:
        sheet("DOCUMENT SUMMARY",["DOCUMENT ID","PDF FILENAME","NATIVE ERROR","LEGACY ERROR"],
            ((d["id"],[d["id"],Path(d["path"]).name,run["native"].get(d["id"],{}).get("error",""),
                        run["legacy"].get(d["id"],{}).get("error","")]) for d in run["documents"]))
        sheet("FIELD COMPARISON",["DOCUMENT ID","PDF FILENAME","FIELD NAME","NATIVE VALUE","LEGACY VALUE","COMPARISON STATUS"],
            ((r["document_id"],[r[k] for k in ("document_id","pdf","field","native","legacy","status")]) for r in run["comparison"]))
        for name,key in (("NATIVE RESULTS","native"),("LEGACY RESULTS","legacy")):
            fields=run.get("fields",LEGACY_FIELDS) if key=="native" else LEGACY_FIELDS
            sheet(name,["DOCUMENT ID",*fields,"ERROR"],((d["id"],[d["id"],*
                (run[key].get(d["id"],{}).get("result",{}).get(f,"") for f in fields),
                run[key].get(d["id"],{}).get("error","")]) for d in run["documents"]))
    sheet("ENGINE METRICS",["METRIC","VALUE"],((None,[k,v]) for k,v in run["metrics"].items()))
    add_operational_sheets(wb,run,truncations)
    wb.save(path)
    write_diagnostics(path,truncations)
