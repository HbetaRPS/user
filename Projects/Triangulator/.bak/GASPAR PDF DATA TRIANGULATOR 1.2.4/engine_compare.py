"""Independent engine runs, durable comparison records and Excel export."""
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from excel_cells import sanitize_excel_cell, write_diagnostics
from orden_format import FIELDS, native_result
from rules122 import normalize

ROOT=Path(__file__).resolve().parent
SOURCE=next((ROOT/"legacy_reference").glob("*.py"))
EXPECTED_SHA="655830b721597c205f12240adb8004cdafe1fb41d26a1a19b5ae926fbb98c45f"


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


def run_engines(paths,config,mode="COMPARE BOTH"):
    if mode not in ("NATIVE","LEGACY","COMPARE BOTH"):
        raise ValueError("Modo inválido")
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
                from orden_format import evaluate, native_text
                import fitz
                values=evaluate(native_text(item["path"],config))
                evidence={}
                with fitz.open(item["path"]) as pdf:
                    for index,page in enumerate(pdf,1):
                        text=page.get_text()
                        for field,value in values.items():
                            if not value or field in evidence: continue
                            pos=text.casefold().find(str(value).casefold())
                            if pos>=0:
                                evidence[field]=dict(page=index,start=pos,context=text[max(0,pos-100):pos+len(str(value))+100])
                native[item["id"]]=dict(result=values,evidence=evidence)
            except Exception as exc: native[item["id"]]=dict(error=str(exc))
        metrics["native_seconds"]=time.monotonic()-start
    if mode!="NATIVE":
        start=time.monotonic()
        checksum=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        metrics["script_sha256"]=checksum
        if checksum!=EXPECTED_SHA:
            raise ValueError("El script original cambió. Verifica su identidad antes de ejecutarlo.")
        try:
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
            for field in FIELDS:
                a,b=n.get("result",{}).get(field,""),l.get("result",{}).get(field,"")
                rows.append(dict(document_id=item["id"],pdf=Path(item["path"]).name,field=field,
                    native=a,legacy=b,status=compare_field(a,b,bool(n.get("error")),bool(l.get("error")))))
    metrics["pdf_count"]=len(items)
    if rows:
        metrics.update({"fields_"+k.lower():v for k,v in Counter(r["status"] for r in rows).items()})
    return dict(mode=mode,documents=items,native=native,legacy=legacy,comparison=rows,metrics=metrics)


def store_run(repo,run):
    import uuid
    rid=str(uuid.uuid4())
    with repo.lock,repo.connection:
        repo.connection.execute("CREATE TABLE IF NOT EXISTS engine_comparisons123(id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        repo.connection.execute("INSERT INTO engine_comparisons123 VALUES(?,?)",(rid,json.dumps(run,ensure_ascii=False)))
    return rid


def export_comparison(run,path):
    from openpyxl import Workbook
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
    sheet("DOCUMENT SUMMARY",["DOCUMENT ID","PDF FILENAME","NATIVE ERROR","LEGACY ERROR"],
        ((d["id"],[d["id"],Path(d["path"]).name,run["native"].get(d["id"],{}).get("error",""),
                    run["legacy"].get(d["id"],{}).get("error","")]) for d in run["documents"]))
    sheet("FIELD COMPARISON",["DOCUMENT ID","PDF FILENAME","FIELD NAME","NATIVE VALUE","LEGACY VALUE","COMPARISON STATUS"],
        ((r["document_id"],[r[k] for k in ("document_id","pdf","field","native","legacy","status")]) for r in run["comparison"]))
    for name,key in (("NATIVE RESULTS","native"),("LEGACY RESULTS","legacy")):
        sheet(name,["DOCUMENT ID",*FIELDS,"ERROR"],((d["id"],[d["id"],*
            (run[key].get(d["id"],{}).get("result",{}).get(f,"") for f in FIELDS),
            run[key].get(d["id"],{}).get("error","")]) for d in run["documents"]))
    sheet("ENGINE METRICS",["METRIC","VALUE"],((None,[k,v]) for k,v in run["metrics"].items()))
    wb.save(path)
    write_diagnostics(path,truncations)
