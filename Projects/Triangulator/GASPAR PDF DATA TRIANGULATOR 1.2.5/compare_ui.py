"""Integrated execution monitor. All Tk updates occur on the main thread."""
import json
import copy
import os
import time
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk

from engine_compare import (compare_field, comparison_values, export_comparison, store_run,
                            record_discrepancy, list_discrepancies)
from execution_monitor import ExecutionController, ExecutionState, STAGES
from core12 import models


def duration(seconds):
    if seconds is None: return "—"
    seconds=max(0,int(seconds))
    return f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}"


def open_comparison(app, initial_mode=None):
    panel=ctk.CTkFrame(app,corner_radius=8)
    panel.place(relx=.02,rely=.02,relwidth=.96,relheight=.96)
    panel.lift()
    panel.grid_columnconfigure(0,weight=1)
    panel.grid_rowconfigure(3,weight=1)
    bar=ttk.Frame(panel,padding=8); bar.grid(row=0,column=0,sticky="ew")
    ttk.Label(bar,text="OCR READER",font=("Segoe UI",15,"bold")).pack(side="left",padx=5)
    profile_list=models(app.repository)
    profiles={p["id"]:p for p in profile_list}
    placeholder="— Seleccionar opción —"
    choice_map={"LEGACY 8.3.2":dict(key="LEGACY",engine="LEGACY",profile=None,label="LEGACY 8.3.2")}
    native_choices=[]
    for p in profile_list:
        label=f"NATIVE · {p['name']} [{p['id']}]"
        choice_map[label]=dict(key=f"NATIVE_{p['id']}",engine="NATIVE",profile=p,label=label)
        native_choices.append(label)
    options=(*native_choices,"LEGACY 8.3.2")
    initial_a=("LEGACY 8.3.2" if initial_mode=="LEGACY" else
               next((label for label in native_choices
                     if choice_map[label]["profile"]["id"]==app.current_profile_id),
                    native_choices[0] if native_choices else placeholder))
    initial_b=next((label for label in native_choices if label!=initial_a),
                   placeholder)
    option_a=tk.StringVar(value=initial_a)
    option_b=tk.StringVar(value=initial_b)
    ttk.Label(bar,text="Opción A").pack(side="left",padx=(8,2))
    ttk.Combobox(bar,textvariable=option_a,values=options,state="readonly",width=27).pack(side="left",padx=3)
    ttk.Label(bar,text="Opción B").pack(side="left",padx=(6,2))
    ttk.Combobox(bar,textvariable=option_b,values=(placeholder,*options),state="readonly",width=27).pack(side="left",padx=3)
    try: default_workers=int(app.config_data.get("execution_workers",2))
    except (TypeError,ValueError): default_workers=2
    workers=tk.IntVar(value=max(1,min(8,default_workers)))
    ttk.Label(bar,text="Workers por motor").pack(side="left",padx=4)
    ttk.Spinbox(bar,from_=1,to=8,textvariable=workers,width=3).pack(side="left")
    paths=[]; controller=None; state=None; result=None; closing=False
    logs=deque(maxlen=2000); partial={}; ready=deque(); rendered=set()
    if not hasattr(app,"execution_controllers"): app.execution_controllers=set()
    info=tk.StringVar(value="Selecciona PDF o carpeta.")
    def choose(kind):
        if kind=="folder":
            folder=filedialog.askdirectory(parent=panel)
            selected=[Path(folder)] if folder else []
        elif kind=="single":
            p=filedialog.askopenfilename(parent=panel,filetypes=[("PDF","*.pdf")])
            selected=[Path(p)] if p else []
        else:
            selected=[Path(p) for p in filedialog.askopenfilenames(parent=panel,filetypes=[("PDF","*.pdf")])]
        if selected:
            paths[:]=selected; info.set("Carpeta seleccionada" if kind=="folder" else f"{len(paths)} archivos seleccionados")
    for label,kind in (("Un PDF","single"),("Varios","multi"),("Carpeta","folder")):
        ttk.Button(bar,text=label,command=lambda k=kind:choose(k)).pack(side="left",padx=3)
    def close():
        nonlocal closing
        if controller and controller.thread and controller.thread.is_alive():
            closing=True; controller.cancel(); info.set("Cancelando. Esperando documentos activos…")
        else:
            if controller: app.execution_controllers.discard(controller)
            panel.destroy()
    ttk.Button(bar,text="Cerrar",command=close).pack(side="right")
    actions=ttk.Frame(panel,padding=5); actions.grid(row=1,column=0,sticky="ew")
    def start(mode,selections=None,profile=None):
        nonlocal controller,state,result,closing
        if not paths: return
        if controller: app.execution_controllers.discard(controller)
        if selections:
            profile=(selections[0]["profile"] if len(selections)==1 and selections[0]["engine"]=="NATIVE" else None)
        try: controller=ExecutionController(paths,app.config_data,mode,workers.get(),
                                            profile=copy.deepcopy(profile) if profile else None,
                                            selections=copy.deepcopy(selections) if mode=="COMPARE OPTIONS" else None)
        except (ValueError,tk.TclError) as exc:
            messagebox.showerror("Ejecución",str(exc),parent=panel); return
        app.execution_controllers.add(controller)
        state=ExecutionState(mode); result=None; closing=False
        logs.clear(); partial.clear(); ready.clear(); rendered.clear(); result_rows.clear()
        for tree in (flow_tree,worker_tree,log_tree,results_tree): tree.delete(*tree.get_children())
        start_button.state(["disabled"]); native_button.state(["disabled"]); legacy_button.state(["disabled"])
        pause_button.state(["!disabled"]); resume_button.state(["disabled"])
        cancel_button.state(["!disabled"]); export_button.state(["disabled"])
        controller.start()
    def compare():
        a,b=option_a.get(),option_b.get()
        if a not in choice_map or b not in choice_map:
            messagebox.showerror("Comparación","Selecciona dos opciones distintas.",parent=panel); return
        selections=[choice_map[a],choice_map[b]]
        identities=[(s["engine"],s["profile"]["id"] if s["profile"] else None) for s in selections]
        if identities[0]==identities[1]:
            messagebox.showerror("Comparación","No puedes seleccionar dos veces la misma combinación motor/template.",parent=panel); return
        start("COMPARE OPTIONS",selections)
    start_button=ttk.Button(actions,text="COMPARE",command=compare); start_button.pack(side="left")
    def run_native():
        selected=choice_map.get(option_a.get())
        if not selected or selected["engine"]!="NATIVE":
            messagebox.showerror("Procesamiento","Selecciona un formato NATIVE en la Opción A.",parent=panel)
            return
        start("NATIVE",profile=selected["profile"])
    native_button=ttk.Button(actions,text="RUN NATIVE",command=run_native)
    native_button.pack(side="left",padx=5)
    legacy_button=ttk.Button(actions,text="RUN LEGACY 8.3.2",command=lambda:start("LEGACY"))
    legacy_button.pack(side="left",padx=5)
    def pause():
        if controller:
            controller.pause()
            pause_button.state(["disabled"]); resume_button.state(["!disabled"])
    def resume():
        if controller:
            controller.resume()
            pause_button.state(["!disabled"]); resume_button.state(["disabled"])
    pause_button=ttk.Button(actions,text="Pausar",command=pause,state="disabled")
    pause_button.pack(side="left",padx=5)
    resume_button=ttk.Button(actions,text="Reanudar",command=resume,state="disabled")
    resume_button.pack(side="left",padx=5)
    def cancel():
        if controller:
            controller.cancel()
            cancel_button.state(["disabled"]); pause_button.state(["disabled"]); resume_button.state(["disabled"])
    cancel_button=ttk.Button(actions,text="Cancelar",command=cancel,state="disabled"); cancel_button.pack(side="left",padx=5)
    def export():
        if not result or not controller: return
        path=filedialog.asksaveasfilename(parent=panel,defaultextension=".xlsx",filetypes=[("Excel","*.xlsx")])
        if not path: return
        current=controller; current.stage("EXCEL RENDERING","ACTIVE","Escribiendo informe")
        export_button.state(["disabled"])
        def work(): export_comparison(result,path)
        def done(_,error):
            current.stage("EXCEL RENDERING","ERROR" if error else "COMPLETED",error or "Informe guardado")
            if panel.winfo_exists():
                export_button.state(["!disabled"])
                if error: messagebox.showerror("Excel",error,parent=panel)
        app.submit(work,done)
    export_button=ttk.Button(actions,text="Exportar Excel",command=export,state="disabled")
    export_button.pack(side="left",padx=5)
    ttk.Label(panel,textvariable=info,wraplength=1100).grid(row=2,column=0,sticky="ew",padx=8)
    notebook=ttk.Notebook(panel); notebook.grid(row=3,column=0,sticky="nsew",padx=8,pady=5)
    tabs={}
    for name in ("Resumen","Flujo","Workers","Registro","Resultados"):
        f=ttk.Frame(notebook,padding=8); notebook.add(f,text=name); tabs[name]=f
        f.columnconfigure(0,weight=1)
    overview=tabs["Resumen"]
    barvar=tk.DoubleVar(value=0)
    progress=ttk.Progressbar(overview,maximum=100,variable=barvar)
    progress.grid(row=0,column=0,sticky="ew",pady=8)
    summary=tk.StringVar(value="En espera")
    ttk.Label(overview,textvariable=summary,wraplength=1000).grid(row=1,column=0,sticky="w",pady=8)
    engine_info=tk.StringVar(value="")
    ttk.Label(overview,textvariable=engine_info,wraplength=1000).grid(row=2,column=0,sticky="w",pady=8)
    ttk.Label(overview,text="El avance mide documentos por motor. El detalle interno de páginas y OCR no está disponible para todos los motores.",
              wraplength=1000).grid(row=3,column=0,sticky="w")
    def table(parent,columns,row=0):
        t=ttk.Treeview(parent,columns=columns,show="headings")
        for c in columns:
            t.heading(c,text=c); t.column(c,width=130,minwidth=60)
        t.grid(row=row,column=0,sticky="nsew")
        parent.rowconfigure(row,weight=1)
        return t
    flow_tree=table(tabs["Flujo"],("Etapa","Estado","Inicio","Fin","Duración","Diagnóstico"))
    worker_tree=table(tabs["Workers"],("Worker ID","Motor","Estado","PDF","Página","Progreso","Tiempo","Último evento","Error"))
    logbar=ttk.Frame(tabs["Registro"]); logbar.grid(row=0,column=0,sticky="ew")
    logfilter=tk.StringVar(value="ALL")
    ttk.Combobox(logbar,textvariable=logfilter,state="readonly",values=("ALL","SYSTEM","LEGACY","NATIVE","WORKERS","WARNINGS","ERRORS"),
                 width=14).pack(side="left")
    log_tree=table(tabs["Registro"],("Hora","Motor","Worker","Tipo","Documento","Mensaje"),1)
    visible_log_ids=deque()
    results_tree=table(tabs["Resultados"],("PDF","Campo","Opción A","Opción B","Estado"))
    detail=ctk.CTkTextbox(tabs["Resultados"],height=85); detail.grid(row=1,column=0,sticky="ew")
    result_rows={}
    def show_detail(*_):
        sel=results_tree.selection()
        if not sel: return
        row=result_rows.get(sel[0],{})
        detail.delete("1.0","end"); detail.insert("1.0",json.dumps(row,ensure_ascii=False,indent=2))
    results_tree.bind("<<TreeviewSelect>>",show_detail)
    def open_pdf(*_):
        sel=results_tree.selection()
        if sel:
            path=result_rows.get(sel[0],{}).get("path")
            if path and hasattr(os,"startfile"): os.startfile(path)
    ttk.Button(tabs["Resultados"],text="Abrir PDF",command=open_pdf).grid(row=2,column=0,sticky="w")
    def save_opportunity():
        selected=results_tree.selection()
        row=result_rows.get(selected[0],{}) if selected else {}
        profile=next((o["profile"] for o in controller.options if o["engine"]=="NATIVE"),None) if controller else None
        if not profile or row.get("status") not in ("DIFFERENT","NATIVE_ONLY","LEGACY_ONLY"):
            messagebox.showinfo("Revisión","Selecciona un campo con una diferencia.",parent=panel); return
        if not messagebox.askyesno("Revisión","¿Guardar esta discrepancia para revisar el template?",parent=panel): return
        def done(_,error):
            if panel.winfo_exists():
                if error: messagebox.showerror("Revisión",error,parent=panel)
                else: messagebox.showinfo("Revisión","Oportunidad guardada. Las reglas permanecen intactas.",parent=panel)
        app.submit(lambda:record_discrepancy(app.repository,profile["id"],profile.get("version"),row),done)
    ttk.Button(tabs["Resultados"],text="Guardar oportunidad de mejora",command=save_opportunity).grid(row=3,column=0,sticky="w")
    def show_opportunities():
        profile=next((choice_map[name]["profile"] for name in (option_a.get(),option_b.get())
                      if name in choice_map and choice_map[name]["engine"]=="NATIVE"),None)
        rows=list_discrepancies(app.repository,profile["id"]) if profile else []
        detail.delete("1.0","end")
        detail.insert("1.0",json.dumps(rows,ensure_ascii=False,indent=2) if rows else "Sin oportunidades guardadas.")
    ttk.Button(tabs["Resultados"],text="Ver oportunidades",command=show_opportunities).grid(row=4,column=0,sticky="w")
    results_tree.bind("<Double-1>",open_pdf)
    def clock(stamp):
        return time.strftime("%H:%M:%S",time.localtime(stamp)) if stamp else "—"
    def matches(e):
        f=logfilter.get()
        return (f=="ALL" or f==e["engine"] or f=="WORKERS" and e.get("worker") or
                f=="WARNINGS" and e["kind"]=="WARNING" or f=="ERRORS" and e["kind"]=="ERROR")
    def logrow(e):
        if matches(e):
            row=log_tree.insert("","end",values=(clock(e["timestamp"]),e["engine"],e.get("worker") or "",
                e["kind"],e.get("document") or "",e["message"][:1500]))
            visible_log_ids.append(row)
            if len(visible_log_ids)>2000: log_tree.delete(visible_log_ids.popleft())
            log_tree.see(row)
    def refilter(*_):
        log_tree.delete(*log_tree.get_children())
        visible_log_ids.clear()
        for e in logs: logrow(e)
    logfilter.trace_add("write",refilter)
    def show_document(d,run):
        if d["id"] in rendered: return
        rendered.add(d["id"])
        options=run.get("options",controller.options)
        results=run.get("option_results",{})
        left=options[0]
        right=options[1] if len(options)>1 else None
        left_record=results.get(left["key"],{}).get(d["id"],{})
        right_record=results.get(right["key"],{}).get(d["id"],{}) if right else {}
        left_values=comparison_values(left_record)
        left_by_case={k.casefold():v for k,v in left_values.items()}
        right_values=comparison_values(right_record)
        right_by_case={k.casefold():v for k,v in right_values.items()}
        fields=controller.fields
        for field in fields:
            a=left_by_case.get(field.casefold(),"")
            b=right_by_case.get(field.casefold(),"") if right else ""
            status=(compare_field(a,b,bool(left_record.get("error")),bool(right_record.get("error")))
                    if right else ("ERROR" if left_record.get("error") else left["engine"]))
            profile=next((o["profile"] for o in options if o["engine"]=="NATIVE"),None)
            native_record=next((results.get(o["key"],{}).get(d["id"],{}) for o in options
                                if o["engine"]=="NATIVE"),{})
            evidence=native_record.get("evidence",{}).get(field)
            row=dict(path=d["path"],document_id=d["id"],field=field,left=a,right=b,
                     native=a if left["engine"]=="NATIVE" else b if right and right["engine"]=="NATIVE" else "",
                     legacy=a if left["engine"]=="LEGACY" else b if right and right["engine"]=="LEGACY" else "",
                     status=status,left_option=left["label"],right_option=right["label"] if right else "",
                     native_evidence=evidence,native_error=native_record.get("error"),
                     legacy_error=(left_record if left["engine"]=="LEGACY" else right_record if right and right["engine"]=="LEGACY" else {}).get("error"),
                     improvement_draft=dict(profile_id=profile.get("id") if profile else None,
                         profile_version=profile.get("version") if profile else None,
                         field=field,native=a,legacy=b,status=status)
                         if profile and status in ("DIFFERENT","NATIVE_ONLY","LEGACY_ONLY") else None)
            key=str(len(result_rows)); result_rows[key]=row
            results_tree.insert("","end",iid=key,values=(Path(d["path"]).name,field,a,b,status))
    def poll():
        nonlocal result
        if not panel.winfo_exists(): return
        if controller and state:
            for _ in range(100):
                try: e=controller.events.get_nowait()
                except Exception: break
                state.apply(e)
                log_event={k:v for k,v in e.items() if k!="record"}
                logs.append(log_event); logrow(log_event)
                if e["kind"] in ("DONE","ERROR") and e.get("document"):
                    did=e["document"]
                    option_key=e.get("option_key",e["engine"])
                    partial[(option_key,did)]=e.get("record",{"error":e["message"]})
                    if all((key,did) in partial for key in controller.engines):
                        ready.append(did)
                if e["kind"]=="FINISHED":
                    result=controller.result
                    if result:
                        saved_result=result
                        def save_done(_,error):
                            if error and panel.winfo_exists():
                                messagebox.showerror("Guardar ejecución",error,parent=panel)
                        app.submit(lambda r=saved_result:store_run(app.repository,r),save_done)
                        ready.extend(d["id"] for d in result["documents"] if d["id"] not in rendered)
                        export_button.state(["!disabled"])
                    start_button.state(["!disabled"]); native_button.state(["!disabled"])
                    legacy_button.state(["!disabled"]); cancel_button.state(["disabled"])
                    pause_button.state(["disabled"]); resume_button.state(["disabled"])
                if e["kind"]=="CONTROL":
                    if e.get("status")=="PAUSED":
                        pause_button.state(["disabled"]); resume_button.state(["!disabled"])
                    elif e.get("status")=="RUNNING":
                        pause_button.state(["!disabled"]); resume_button.state(["disabled"])
                    if closing:
                        app.execution_controllers.discard(controller); panel.destroy(); return
            for _ in range(min(2,len(ready))):
                did=ready.popleft()
                if did in controller.documents:
                    if result:
                        show_document(controller.documents[did],result)
                    else:
                        provisional={key:{did:partial.get((key,did),{})} for key in controller.engines}
                        show_document(controller.documents[did],dict(options=list(controller.options),
                            option_results=provisional))
                    for key in controller.engines:
                        partial.pop((key,did),None)
            elapsed=(state.finished or time.monotonic())-state.started
            pct=state.percent
            if pct is None and state.status=="INITIALIZING":
                if str(progress["mode"])!="indeterminate": progress.configure(mode="indeterminate"); progress.start(20)
            else:
                progress.stop(); progress.configure(mode="determinate"); barvar.set(pct or 0)
            summary.set(f"{state.mode} · {state.status} · {pct:.1f}% resuelto" if pct is not None else f"{state.mode} · {state.status} · avance indeterminado")
            info.set(f"PDF resueltos {state.documents_finished}/{state.document_total} · Encontrados {state.discovered} · Validados {state.validated} | "
                     f"Tareas terminadas {state.completed} | "
                     f"Activos {state.active} | Pendientes {max(0,state.total-state.completed-state.cancelled-state.active)} | "
                     f"Errores {state.errors} | Cancelados {state.cancelled} | Tiempo {duration(elapsed)} | ETA {duration(state.eta)}")
            engine_info.set(f"Páginas conocidas: {state.known_pages} · Páginas de documentos terminados por motor: {state.completed_document_pages}\n"+
                f"Pasadas OCR reales registradas: {state.ocr_passes} · Páginas OCR procesadas: {state.ocr_pages_processed}\n"+
                " | ".join(f"{e}: {v['completed']} terminados, {v['active']} activos, {v['errors']} errores, {v['cancelled']} cancelados"
                           for e,v in state.engines.items()))
            flow_tree.delete(*flow_tree.get_children())
            now=time.time()
            for name in STAGES:
                s=state.stages[name]; start=s.get("start"); end=s.get("end")
                flow_tree.insert("","end",values=(name,s["status"],clock(start),clock(end),
                    duration((end or now)-start if start else None),s.get("message","")))
            worker_tree.delete(*worker_tree.get_children())
            for wid,w in state.workers.items():
                doc=controller.documents.get(w.get("document"),{})
                worker_tree.insert("","end",values=(wid,w["engine"],w["status"],Path(doc["path"]).name if doc else "",
                    "—","—",duration((now if w["status"]=="RUNNING" else w["last"])-w["start"]),clock(w["last"]),w.get("error") or ""))
        panel.after(200,poll)
    panel.after(200,poll)
