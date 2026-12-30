"""Integrated execution monitor. All Tk updates occur on the main thread."""
import json
import os
import time
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk

from engine_compare import compare_field, export_comparison, store_run
from execution_monitor import ExecutionController, ExecutionState, STAGES
from orden_format import FORMAT, FIELDS


def duration(seconds):
    if seconds is None: return "—"
    seconds=max(0,int(seconds))
    return f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}"


def open_comparison(app):
    panel=ctk.CTkFrame(app,corner_radius=8)
    panel.place(relx=.02,rely=.02,relwidth=.96,relheight=.96)
    panel.lift()
    panel.grid_columnconfigure(0,weight=1)
    panel.grid_rowconfigure(3,weight=1)
    bar=ttk.Frame(panel,padding=8); bar.grid(row=0,column=0,sticky="ew")
    ttk.Label(bar,text=FORMAT,font=("Segoe UI",15,"bold")).pack(side="left",padx=5)
    mode=tk.StringVar(value="COMPARE BOTH")
    ttk.Combobox(bar,textvariable=mode,values=("NATIVE","LEGACY","COMPARE BOTH"),
                 state="readonly",width=16).pack(side="left",padx=5)
    workers=tk.IntVar(value=2)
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
    def start():
        nonlocal controller,state,result,closing
        if not paths: return
        if controller: app.execution_controllers.discard(controller)
        try: controller=ExecutionController(paths,app.config_data,mode.get(),workers.get())
        except (ValueError,tk.TclError) as exc:
            messagebox.showerror("Ejecución",str(exc),parent=panel); return
        app.execution_controllers.add(controller)
        state=ExecutionState(mode.get()); result=None; closing=False
        logs.clear(); partial.clear(); ready.clear(); rendered.clear(); result_rows.clear()
        for tree in (flow_tree,worker_tree,log_tree,results_tree): tree.delete(*tree.get_children())
        start_button.state(["disabled"]); cancel_button.state(["!disabled"]); export_button.state(["disabled"])
        controller.start()
    start_button=ttk.Button(actions,text="Ejecutar",command=start); start_button.pack(side="left")
    def cancel():
        if controller: controller.cancel(); cancel_button.state(["disabled"])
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
    results_tree=table(tabs["Resultados"],("PDF","Campo","NATIVE","LEGACY","Estado"))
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
    def show_document(d,n,l,run_mode):
        if d["id"] in rendered: return
        rendered.add(d["id"])
        for field in FIELDS:
            a=n.get("result",{}).get(field,""); b=l.get("result",{}).get(field,"")
            status=compare_field(a,b,bool(n.get("error")),bool(l.get("error"))) if run_mode=="COMPARE BOTH" else run_mode
            row=dict(path=d["path"],document_id=d["id"],field=field,native=a,legacy=b,status=status,
                     native_evidence=n.get("evidence",{}).get(field),native_error=n.get("error"),legacy_error=l.get("error"))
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
                    partial[(e["engine"],did)]=e.get("record",{"error":e["message"]})
                    if all((engine,did) in partial for engine in controller.engines):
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
                    start_button.state(["!disabled"]); cancel_button.state(["disabled"])
                    if closing:
                        app.execution_controllers.discard(controller); panel.destroy(); return
            for _ in range(min(2,len(ready))):
                did=ready.popleft()
                if did in controller.documents:
                    n=partial.get(("NATIVE",did),{}); l=partial.get(("LEGACY",did),{})
                    if result:
                        n=result["native"].get(did,{}); l=result["legacy"].get(did,{})
                    show_document(controller.documents[did],n,l,controller.mode)
                    partial.pop(("NATIVE",did),None); partial.pop(("LEGACY",did),None)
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
