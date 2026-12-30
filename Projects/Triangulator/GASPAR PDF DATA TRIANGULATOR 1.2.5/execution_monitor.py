"""Observable execution of existing engine adapters. No extraction rules live here."""
import hashlib
import os
import queue
import threading
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from engine_compare import (run_engines, compare_field, comparison_values, document_id,
                            LEGACY_FIELDS, native_output_contract)
from rules122 import normalize as normalize_compare

STAGES=("INPUT DISCOVERY","PDF VALIDATION","WORKER INITIALIZATION","PDF PROCESSING",
        "OCR EXECUTION","TEXT EXTRACTION","RULE EVALUATION","RESULT VALIDATION",
        "EXCEL RENDERING","FINALIZATION")


@dataclass
class ExecutionState:
    mode: str
    total: int = 0
    completed: int = 0
    errors: int = 0
    active: int = 0
    cancelled: int = 0
    known_pages: int = 0
    discovered: int = 0
    validated: int = 0
    document_total: int = 0
    documents_finished: int = 0
    document_outcomes: dict = field(default_factory=dict)
    completed_document_pages: int = 0
    ocr_passes: int = 0
    ocr_pages_processed: int = 0
    started: float = field(default_factory=time.monotonic)
    workers: dict = field(default_factory=dict)
    stages: dict = field(default_factory=lambda:{s:{"status":"PENDING"} for s in STAGES})
    engines: dict = field(default_factory=dict)
    status: str = "INITIALIZING"
    finished: float | None = None

    def apply(self,event):
        kind=event["kind"]; engine=event["engine"]; stamp=event["timestamp"]
        if kind=="DISCOVERY": self.discovered=event["count"]
        if kind=="VALIDATION": self.validated=event["count"]
        if kind=="TOTAL":
            self.total=event["total"]; self.known_pages=event["pages"]; self.status="RUNNING"
            self.document_total=event["documents"]
        if kind=="STAGE":
            stage=self.stages[event["stage"]]; status=event["status"]
            if status=="ACTIVE": stage["start"]=stamp
            elif status in ("COMPLETED","ERROR","WARNING","SKIPPED"): stage["end"]=stamp
            stage.update(status=status,message=event["message"])
        if kind=="CONTROL":
            self.status=event.get("status",self.status)
        if event.get("worker") and kind=="WORKER":
            old=self.workers.get(event["worker"],{})
            start=stamp if event["status"] in ("INITIALIZING","RUNNING","WAITING") else old.get("start",stamp)
            self.workers[event["worker"]]=dict(engine=engine,status=event["status"],document=event.get("document"),
                page=None,progress=None,start=start,last=stamp,message=event["message"],
                error=event.get("error") or old.get("error"))
        engine_id=event.get("engine_id",engine)
        if engine_id not in ("NATIVE","LEGACY"):
            if kind=="FINISHED":
                self.status="ERROR" if event.get("error") else "CANCELLED" if event.get("cancelled") else "COMPLETED"
                self.finished=time.monotonic()
            return
        e=self.engines.setdefault(engine_id,dict(completed=0,errors=0,active=0,cancelled=0))
        if kind=="START": self.active+=1; e["active"]+=1
        if kind in ("DONE","ERROR") and event.get("document"):
            self.active=max(0,self.active-1); e["active"]=max(0,e["active"]-1)
            self.completed+=1; e["completed"]+=1
            if kind=="ERROR": self.errors+=1; e["errors"]+=1
            self.completed_document_pages+=event.get("pages",0)
            self.ocr_passes+=int(event.get("ocr_attempts",0) or 0)
            self.ocr_pages_processed+=int(event.get("ocr_pages_processed",0) or 0)
        if kind=="CANCELLED": self.cancelled+=1; e["cancelled"]+=1
        if kind in ("DONE","ERROR","CANCELLED") and event.get("document"):
            done=self.document_outcomes.setdefault(event["document"],set())
            before=len(done)
            done.add(event.get("option_key",engine))
            required=int(event.get("required_options",2 if self.mode in ("COMPARE BOTH","COMPARE OPTIONS") else 1))
            if before<required and len(done)==required: self.documents_finished+=1

    @property
    def percent(self):
        return min(100,100*(self.completed+self.cancelled)/self.total) if self.total else None

    @property
    def eta(self):
        done=self.completed
        return ((time.monotonic()-self.started)/done*(self.total-done-self.cancelled)
                if done>=2 and self.active and self.total>done+self.cancelled else None)


class EventLogger:
    def __init__(self, events): self.events=events
    def emit(self, engine, kind, message, worker=None, document=None, **data):
        self.events.put(dict(timestamp=time.time(),engine=engine,kind=kind,message=message,
                             worker=worker,document=document,**data))


class EngineAdapter:
    """One existing engine invocation per document; LEGACY remains an isolated process."""
    def __init__(self, engine, config, profile=None): self.engine,self.config,self.profile=engine,config,profile
    def execute(self, item):
        run=run_engines([item["path"]],self.config,self.engine,self.profile)
        key=self.engine.lower()
        record=run[key].get(item["id"])
        meta=dict(run["metrics"])
        if isinstance(record,dict) and record.get("metadata"):
            meta.update({
                "ocr_attempts":record["metadata"].get("ocr_attempts",0),
                "ocr_pages_processed":record["metadata"].get("ocr_pages_processed",0),
                "ocr_psms":record["metadata"].get("ocr_psms",[]),
            })
        return record or {"error":"El motor terminó sin entregar un resultado."},meta


class ProgressTracker:
    def __init__(self): self.lock=threading.Lock(); self.done=Counter()
    def finish(self, engine):
        with self.lock:
            self.done[engine]+=1
            return self.done[engine]


class WorkerMonitor:
    def __init__(self, logger): self.log=logger
    def update(self, engine, worker, status, document=None, error=None):
        self.log.emit(engine,"WORKER",status,worker,document,status=status,error=error,
                      page=None,progress=None)


class ExecutionController:
    def __init__(self, paths, config, mode="COMPARE BOTH", workers=2, profile=None, selections=None):
        if mode not in ("NATIVE","LEGACY","COMPARE BOTH","COMPARE OPTIONS"): raise ValueError(mode)
        self.paths=list(paths); self.config=dict(config); self.mode=mode
        self.profile=profile
        if selections is not None:
            if len(selections)!=2:
                raise ValueError("COMPARE requiere exactamente dos opciones.")
            normalized=[]
            for index,selection in enumerate(selections):
                engine=selection.get("engine")
                if engine not in ("NATIVE","LEGACY"):
                    raise ValueError("Motor de comparación inválido.")
                selected_profile=selection.get("profile")
                if engine=="NATIVE" and not selected_profile:
                    raise ValueError("Cada opción NATIVE requiere un template.")
                if engine=="LEGACY" and selected_profile is not None:
                    raise ValueError("LEGACY no puede tener un template NATIVE.")
                key=str(selection.get("key") or f"OPTION_{index+1}")
                normalized.append(dict(key=key,engine=engine,profile=selected_profile,
                                       label=str(selection.get("label") or engine)))
            identities=[(s["engine"],s["profile"].get("id") if s["profile"] else None) for s in normalized]
            if identities[0]==identities[1]:
                raise ValueError("Selecciona dos combinaciones motor/template distintas.")
            self.options=tuple(normalized)
            self.mode="COMPARE OPTIONS"
        else:
            if mode!="LEGACY" and not profile:
                raise ValueError("Selecciona un formato NATIVE.")
            if mode=="COMPARE BOTH":
                self.options=(
                    dict(key="NATIVE",engine="NATIVE",profile=profile,label=f"NATIVE · {profile['name']}"),
                    dict(key="LEGACY",engine="LEGACY",profile=None,label="LEGACY 8.3.2"),
                )
            else:
                self.options=(dict(key=mode,engine=mode,profile=profile if mode=="NATIVE" else None,
                                   label=profile["name"] if mode=="NATIVE" else "LEGACY 8.3.2"),)
        self.option_by_key={o["key"]:o for o in self.options}
        self.engines=tuple(o["key"] for o in self.options)
        field_names=[]
        for option in self.options:
            if option["engine"]=="NATIVE":
                field_names.extend(f["name"] for f in option["profile"]["fields"])
            else:
                field_names.extend(LEGACY_FIELDS)
        self.fields=[]
        field_keys=set()
        for name in field_names:
            key=name.casefold()
            if key not in field_keys:
                field_keys.add(key)
                self.fields.append(name)
        self.compare_options=len(self.options)==2
        self.worker_count=max(1,min(8,int(workers)))
        self.events=queue.Queue(maxsize=4096)
        self.log=EventLogger(self.events); self.monitor=WorkerMonitor(self.log)
        self.progress=ProgressTracker(); self.stop_event=threading.Event()
        self.pause_event=threading.Event(); self.pause_event.set()
        # Native OCR uses the shared process-wide OCR lock in ocr12.
        self.native_slot=threading.Semaphore(1)
        self.thread=None; self.result=None; self.error=None
        self.documents={}

    def stage(self, stage, status, message=""):
        self.log.emit("SYSTEM","STAGE",message,stage=stage,status=status)

    def start(self):
        if self.thread and self.thread.is_alive(): raise RuntimeError("Ejecución activa")
        self.thread=threading.Thread(target=self._run,name="execution-controller",daemon=True)
        self.thread.start()

    def cancel(self):
        self.stop_event.set()
        self.pause_event.set()
        self.log.emit("SYSTEM","WARNING","Cancelación solicitada. Los documentos activos terminarán.")

    def pause(self):
        if not self.stop_event.is_set() and self.pause_event.is_set():
            self.pause_event.clear()
            self.log.emit("SYSTEM","CONTROL","Pausa solicitada.",status="PAUSED")

    def resume(self):
        if not self.stop_event.is_set() and not self.pause_event.is_set():
            self.pause_event.set()
            self.log.emit("SYSTEM","CONTROL","Ejecución reanudada.",status="RUNNING")

    def _run(self):
        started=time.monotonic()
        records={e.lower():{} for e in self.engines}; metrics={}
        items=[]; pages={}; tasks=queue.Queue(); threads=[]
        try:
            self.stage("INPUT DISCOVERY","ACTIVE","Identificando archivos")
            seen=set()
            def discover():
                for source in self.paths:
                    path=Path(source).resolve()
                    if path.is_dir():
                        for root,_,files in os.walk(path,onerror=lambda exc:self.log.emit("SYSTEM","WARNING",str(exc))):
                            for name in files:
                                if name.lower().endswith(".pdf"): yield Path(root)/name
                    else: yield path
            for p in discover():
                if self.stop_event.is_set(): break
                path=Path(p).resolve()
                try:
                    did=document_id(path)
                    if did in seen: continue
                    seen.add(did); items.append(dict(id=did,path=str(path)))
                    if len(items)%25==0:
                        self.log.emit("SYSTEM","DISCOVERY",f"{len(items)} PDF encontrados",count=len(items))
                except OSError as exc:
                    did=hashlib.sha256(str(path).encode()).hexdigest()
                    if did not in seen:
                        seen.add(did); items.append(dict(id=did,path=str(path),error=str(exc)))
            self.stage("INPUT DISCOVERY","COMPLETED",f"{len(items)} PDF únicos")
            self.log.emit("SYSTEM","DISCOVERY",f"{len(items)} archivos identificados",count=len(items))
            self.stage("PDF VALIDATION","ACTIVE")
            import fitz
            for index,item in enumerate(items,1):
                try:
                    if item.get("error"): raise OSError(item["error"])
                    with fitz.open(item["path"]) as pdf: pages[item["id"]]=len(pdf)
                except Exception as exc: item["error"]=str(exc)
                if index%25==0 or index==len(items):
                    self.log.emit("SYSTEM","VALIDATION",f"{index} PDF revisados",count=index)
            self.stage("PDF VALIDATION","WARNING" if any(i.get("error") for i in items) else "COMPLETED",
                       f"{sum(pages.values())} páginas conocidas")
            self.documents={i["id"]:i for i in items}
            self.log.emit("SYSTEM","TOTAL","Archivos validados",total=len(items)*len(self.engines),
                          documents=len(items),pages=sum(pages.values()),engine_count=len(self.engines))
            for stage in ("OCR EXECUTION","TEXT EXTRACTION","RULE EVALUATION"):
                self.stage(stage,"WARNING","Detalle interno no disponible en tiempo real para ambos motores.")
            self.stage("WORKER INITIALIZATION","ACTIVE")
            for item in items:
                for option_key in self.engines: tasks.put((option_key,item))
            def worker(option_key,index):
                option=self.option_by_key[option_key]
                engine=option["engine"]
                label=option["label"]
                wid=f"{option_key}-{index:02d}"
                adapter=EngineAdapter(engine,self.config,option["profile"])
                self.monitor.update(engine,wid,"INITIALIZING")
                while True:
                    if not self.pause_event.is_set():
                        self.monitor.update(engine,wid,"PAUSED")
                        while not self.stop_event.is_set() and not self.pause_event.wait(.1):
                            pass
                    if self.stop_event.is_set(): break
                    try: _,item=tasks_by_engine[option_key].get_nowait()
                    except queue.Empty: break
                    if self.stop_event.is_set():
                        self.log.emit(engine,"CANCELLED","Documento pendiente cancelado",wid,item["id"],
                                      option_key=option_key,engine_id=engine,required_options=len(self.options))
                        records[option_key.lower()][item["id"]]={"error":"CANCELLED"}
                        continue
                    acquired=False
                    if engine=="NATIVE":
                        acquired=self.native_slot.acquire(blocking=False)
                        if not acquired:
                            self.monitor.update(engine,wid,"WAITING",item["id"])
                            while not self.stop_event.is_set() and not acquired:
                                acquired=self.native_slot.acquire(timeout=.1)
                        if not acquired or self.stop_event.is_set():
                            if acquired: self.native_slot.release()
                            self.log.emit(engine,"CANCELLED","Documento pendiente cancelado",wid,item["id"],
                                          option_key=option_key,engine_id=engine,required_options=len(self.options))
                            records[option_key.lower()][item["id"]]={"error":"CANCELLED"}
                            continue
                    self.monitor.update(engine,wid,"RUNNING",item["id"])
                    self.log.emit(engine,"START",f"{label}: procesando "+Path(item["path"]).name,wid,item["id"],
                                  option_key=option_key,engine_id=engine)
                    try:
                        if item.get("error"): raise ValueError(item["error"])
                        record,meta=adapter.execute(item)
                    except Exception as exc: record,meta={"error":str(exc)},{}
                    finally:
                        if acquired: self.native_slot.release()
                    records[option_key.lower()][item["id"]]=record
                    metrics.setdefault(option_key.lower(),{})[item["id"]]=meta
                    self.progress.finish(engine)
                    error=record.get("error")
                    self.log.emit(engine,"ERROR" if error else "DONE",str(error) if error else "Documento terminado",
                                  wid,item["id"],pages=pages.get(item["id"],0),record=record,
                                  ocr_attempts=(record.get("metadata",{}).get("ocr_attempts",0)
                                                if engine=="NATIVE" and isinstance(record,dict) else 0),
                                  ocr_pages_processed=(record.get("metadata",{}).get("ocr_pages_processed",0)
                                                       if engine=="NATIVE" and isinstance(record,dict) else 0),
                                  option_key=option_key,option_label=label,engine_id=engine,
                                  required_options=len(self.options))
                    self.monitor.update(engine,wid,"ERROR" if error else "COMPLETED",item["id"],error)
                self.monitor.update(engine,wid,"CANCELLED" if self.stop_event.is_set() else "COMPLETED")
            tasks_by_engine={e:queue.Queue() for e in self.engines}
            while not tasks.empty():
                e,i=tasks.get_nowait(); tasks_by_engine[e].put((e,i))
            self.stage("PDF PROCESSING","ACTIVE")
            for e in self.engines:
                for n in range(min(self.worker_count,len(items))):
                    t=threading.Thread(target=worker,args=(e,n+1),name=f"{e}-worker-{n+1}",daemon=True)
                    threads.append(t); t.start()
            self.stage("WORKER INITIALIZATION","COMPLETED")
            for t in threads: t.join()
            if self.stop_event.is_set():
                for option_key,pending in tasks_by_engine.items():
                    engine=self.option_by_key[option_key]["engine"]
                    while True:
                        try:
                            _,item=pending.get_nowait()
                        except queue.Empty:
                            break
                        records[option_key.lower()][item["id"]]={"error":"CANCELLED"}
                        self.log.emit(engine,"CANCELLED","Documento pendiente cancelado",None,item["id"],
                                      option_key=option_key,engine_id=engine,
                                      required_options=len(self.options))
            self.stage("PDF PROCESSING","WARNING" if self.stop_event.is_set() else "COMPLETED",
                       "Cancelado" if self.stop_event.is_set() else "Procesamiento terminado")
            self.stage("RESULT VALIDATION","ACTIVE")
            rows=[]
            if self.compare_options:
                left,right=self.options
                for item in items:
                    a_record=records[left["key"].lower()].get(item["id"],{})
                    b_record=records[right["key"].lower()].get(item["id"],{})
                    a_values={k.casefold():v for k,v in comparison_values(a_record).items()}
                    b_values={k.casefold():v for k,v in comparison_values(b_record).items()}
                    for f in self.fields:
                        a,b=a_values.get(f.casefold(),""),b_values.get(f.casefold(),"")
                        if left["engine"]=="NATIVE" and right["engine"]=="LEGACY":
                            status=compare_field(a,b,bool(a_record.get("error")),bool(b_record.get("error")))
                        elif left["engine"]=="LEGACY" and right["engine"]=="NATIVE":
                            status=compare_field(b,a,bool(b_record.get("error")),bool(a_record.get("error")))
                        elif a_record.get("error") or b_record.get("error"):
                            status="OPTION_ERROR"
                        elif not normalize_compare(a) and not normalize_compare(b):
                            status="BOTH_EMPTY"
                        elif not normalize_compare(a):
                            status="OPTION_B_ONLY"
                        elif not normalize_compare(b):
                            status="OPTION_A_ONLY"
                        else:
                            status="MATCH" if normalize_compare(a)==normalize_compare(b) else "DIFFERENT"
                        rows.append(dict(document_id=item["id"],pdf=Path(item["path"]).name,field=f,
                            native=a,legacy=b,left=a,right=b,left_option=left["label"],right_option=right["label"],
                            status=status))
            self.stage("RESULT VALIDATION","COMPLETED")
            self.stage("FINALIZATION","ACTIVE")
            summary={"pdf_count":len(items)}
            for engine,per_doc in metrics.items():
                for meta in per_doc.values():
                    for key,value in meta.items():
                        if key.endswith("_seconds") and isinstance(value,(int,float)):
                            summary[key]=summary.get(key,0)+value
                        elif key not in ("pdf_count","seconds") and not isinstance(value,(dict,list)):
                            summary.setdefault(key,value)
            summary["elapsed_seconds"]=time.monotonic()-started
            summary.update({"fields_"+k.lower():v for k,v in Counter(r["status"] for r in rows).items()})
            option_results={o["key"]:records[o["key"].lower()] for o in self.options}
            result_options=[dict(key=o["key"],engine=o["engine"],label=o["label"],
                                 profile=(dict(id=o["profile"]["id"],name=o["profile"]["name"],
                                               fields=[dict(name=f["name"]) for f in o["profile"]["fields"]],
                                               output_contract=native_output_contract(o["profile"]))
                                          if o["profile"] else None))
                            for o in self.options]
            self.result=dict(mode=self.mode,fields=self.fields,profile_id=self.profile.get("id") if self.profile else None,
                profile_version=self.profile.get("version") if self.profile else None,
                documents=items,native=records.get("native",{}),legacy=records.get("legacy",{}),
                comparison=rows,metrics=summary,options=result_options,option_results=option_results)
            self.stage("FINALIZATION","WARNING" if self.stop_event.is_set() else "COMPLETED")
        except Exception as exc:
            self.error=str(exc)
            self.log.emit("SYSTEM","ERROR",self.error)
        finally:
            self.log.emit("SYSTEM","FINISHED","Cancelado" if self.stop_event.is_set() else "Ejecución finalizada",
                          cancelled=self.stop_event.is_set(),error=self.error)
