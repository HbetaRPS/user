"""Sidebar-based desktop workspace, built on the existing application."""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk
import triangulator as legacy
from learning import (DocumentReader, ExtractionEngine, RuleStore, confirm_example, discover, dump, now, query, uid, write)
from core12 import (Matcher, begin_run, commit_document, decide_rule, export_run, feedback, finish_run, get_item,
                    items, learning_rules, migrate12, models, process_document, publish, readiness, resume_models,
                    run_profiles, stored_document, validate12)
from viewer12 import PDFWorkspace
from batch12 import BatchControl, batch_counts, run_batch
from ui_features12 import FeaturesMixin

PRIMARY = "#245A81"
SECONDARY = "#193F5C"
MODULES = ("DASHBOARD","FORMATOS","PDF READER","BATCH PROCESSING","VALIDATION & COMPARISON","LEGACY")
DEFAULTS = dict(zip(MODULES,("dashboard","formats","visual","process","compare","legacy")))
ALIASES = {"FORMATOS":"classic_formats","LECTOR PDF":"classic_reader","DATA HIGHLIGHTER":"classic_highlight",
           "RULE ENGINE":"classic_rules","TRIANGULACIÓN":"classic_tri","READ FOLDER":"batch",
           "FORMAT MANAGER":"formats","DOCUMENT WORKSPACE":"visual","LEARNING CENTER":"learning",
           "VALIDATION LAB":"validation","TRIANGULATION":"tri","EXPORT CENTER":"exports"}
VIEW_MODULE = {"dashboard":MODULES[0],"results":MODULES[0],"exports":MODULES[0],
               "settings":MODULES[0],"process":MODULES[3],"batch":MODULES[3],
               "compare":MODULES[4],"tri":MODULES[4],"classic_tri":MODULES[4],
               "validation":MODULES[4],"formats":MODULES[1],"classic_formats":MODULES[1],
               "learning":MODULES[1],"classic_rules":MODULES[1],
               "visual":MODULES[2],"classic_reader":MODULES[2],"classic_highlight":MODULES[2],
               "legacy":MODULES[5]}


def button(parent, text, command, **kw):
    return ctk.CTkButton(parent,text=text,command=command,fg_color=PRIMARY,font=("Segoe UI",13,"bold"),**kw)


class Router:
    def __init__(self, app, body):
        self.app, self.body, self.frames, self.current = app,body,{},None

    def tab(self, name):
        key = ALIASES.get(name,name)
        if key not in self.frames:
            self.frames[key] = ctk.CTkFrame(self.body,fg_color="transparent")
        return self.frames[key]

    def set(self, name):
        key = DEFAULTS.get(name,ALIASES.get(name,name))
        if key not in self.frames:
            return
        if self.current:
            self.frames[self.current].place_forget()
        self.current = key
        self.frames[key].place(x=0,y=0,relwidth=1,relheight=1)
        self.app.navigated(VIEW_MODULE[key],key)


class App12(FeaturesMixin, legacy.App):
    def compare_engines(self, initial_mode=None):
        from compare_ui import open_comparison
        open_comparison(self, initial_mode=initial_mode)

    def rule_window(self):
        from ui_rules122 import RuleEditor
        RuleEditor(self)

    def __init__(self):
        super().__init__()
        from template_catalog import install
        install(self.repository)
        self.refresh_picker()
        profiles = self.repository.profiles()
        if profiles:
            self.select_profile(profiles[0]["id"])
        else:
            self.refresh_picker()

    def _init_workflow(self):
        self.migration_backup = migrate12(self.repository,legacy.DB_PATH)
        super()._init_workflow()
        self.events = queue.Queue(maxsize=128)
        self.jobs = []
        self.callbacks = {}
        self.closing = threading.Event()

    def _build_ui(self):
        self.title(f"{legacy.APP_NAME} | {legacy.APP_VERSION}")
        self.geometry(f"{min(1450,self.winfo_screenwidth()-40)}x{min(900,self.winfo_screenheight()-80)}")
        self.minsize(980,620)
        self.tree_style = ttk.Style(self)
        self.tree_style.theme_use("clam")
        self.style_tables()
        self.grid_columnconfigure(1,weight=1)
        self.grid_rowconfigure(0,weight=1)
        side = ctk.CTkFrame(self,fg_color=SECONDARY,corner_radius=0,width=205)
        side.grid(row=0,column=0,sticky="ns")
        side.grid_propagate(False)
        ctk.CTkLabel(side,text="GASPAR",font=("Segoe UI",20,"bold"),text_color="white").pack(anchor="w",padx=18,pady=(22,0))
        ctk.CTkLabel(side,text=f"PDF DATA TRIANGULATOR\n{legacy.APP_VERSION}",font=("Segoe UI",10),text_color="#D9E8F2",
                     justify="left").pack(anchor="w",padx=18,pady=(0,20))
        self.nav_buttons = {}
        for name in MODULES:
            b = ctk.CTkButton(side,text=name,anchor="w",font=("Segoe UI",9),height=38,
                              fg_color="transparent",hover_color=PRIMARY,text_color="white",
                              command=lambda n=name:self.tabs.set(n))
            b.pack(fill="x",padx=8,pady=2)
            self.nav_buttons[name] = b
        ctk.CTkLabel(side,text="Áreas de trabajo",text_color="white",font=("Segoe UI",10)).pack(
            side="bottom",anchor="w",padx=12,pady=(0,4))
        ctk.CTkLabel(side,text="Procesa, revisa y compara documentos.",text_color="#D9E8F2",
                     font=("Segoe UI",9),wraplength=175,justify="left").pack(
            side="bottom",anchor="w",padx=12,pady=(0,12))
        main = ctk.CTkFrame(self,fg_color="transparent")
        main.grid(row=0,column=1,sticky="nsew",padx=12,pady=10)
        main.grid_columnconfigure(0,weight=1)
        main.grid_rowconfigure(1,weight=1)
        header = ctk.CTkFrame(main,fg_color="transparent")
        header.grid(row=0,column=0,sticky="ew",pady=(0,8))
        header.grid_columnconfigure(0,weight=1)
        self.heading = ctk.CTkLabel(header,text="DASHBOARD",font=("Segoe UI",16,"bold"),anchor="w")
        self.heading.grid(row=0,column=0,sticky="ew")
        ctk.CTkLabel(header,text="Formato activo",font=("Segoe UI",10)).grid(row=0,column=1,padx=5)
        self.profile_picker = ctk.CTkComboBox(header,values=["Sin formato"],width=200,
                                            command=self.pick_profile,state="readonly")
        self.profile_picker.grid(row=0,column=2,padx=5)
        self.header_profile = ctk.CTkLabel(header,text="Sin selección",font=("Segoe UI",10))
        self.header_profile.grid(row=0,column=3,padx=5)
        self.header_profile.grid_remove()
        body = ctk.CTkFrame(main,fg_color="transparent")
        body.grid(row=1,column=0,sticky="nsew")
        self.tabs = Router(self,body)
        for key in VIEW_MODULE:
            self.tabs.tab(key)
        # Keep the established screens available under advanced controls.
        self._build_profiles_tab()
        self._build_reader_tab()
        self._build_highlighter_tab()
        self._build_rules_tab()
        self._build_triangulation_tab()
        self.build_dashboard()
        self.build_process()
        self.build_compare()
        self.build_legacy()
        self.build_formats()
        visual = self.tabs.tab("visual")
        self.viewer = PDFWorkspace(visual,self)
        self.viewer.pack(fill="both",expand=True)
        self.build_learning()
        self.build_validation()
        self.batch = BatchWorkspace(self.tabs.tab("batch"),self)
        self.batch.pack(fill="both",expand=True)
        self.build_triangulation()
        self.build_exports()
        self.build_results()
        self.build_settings()
        self.status = ctk.CTkLabel(main,text="Listo",anchor="w",font=("Segoe UI",10))
        self.status.grid(row=2,column=0,sticky="ew",pady=(5,0))
        self.tabs.set("DASHBOARD")
        self.after(100,self.poll_events)

    def style_tables(self):
        dark = ctk.get_appearance_mode()=="Dark"
        bg,fg = ("#242424","#E7E7E7") if dark else ("#F3F6F8","#193F5C")
        self.tree_style.configure("Treeview",background=bg,fieldbackground=bg,foreground=fg,
                                  font=("Segoe UI",11),rowheight=27,borderwidth=0)
        self.tree_style.configure("Treeview.Heading",background=SECONDARY,foreground="white",
                                  font=("Segoe UI",11,"bold"),padding=5)
        self.tree_style.map("Treeview",background=[("selected",PRIMARY)],foreground=[("selected","white")])
        self.tree_style.map("Treeview.Heading",background=[("active",PRIMARY)])

    def set_appearance(self,mode):
        try:
            self.config_data["appearance"] = mode
            path = legacy.CONFIG_PATH
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.config_data,ensure_ascii=False,indent=2),encoding="utf-8")
            os.replace(temp,path)
            ctk.set_appearance_mode(mode)
            self.style_tables()
        except OSError as exc:
            messagebox.showerror("Apariencia",str(exc),parent=self)

    def navigated(self, module, key):
        self.heading.configure(text=module)
        for name,b in self.nav_buttons.items():
            b.configure(fg_color=PRIMARY if name==module else "transparent")
        if key=="dashboard" and hasattr(self,"dashboard_text"):
            self.refresh_dashboard()
        if key=="process":
            self.refresh_process_page()
        if key=="formats" and hasattr(self,"format_tree"):
            self.refresh_format_manager()
        if key=="visual" and hasattr(self,"viewer"):
            self.viewer.refresh_fields()
        if key=="learning" and hasattr(self,"learning_tree"):
            self.refresh_learning()
        if key=="validation" and hasattr(self,"validation_text"):
            self.refresh_validation()
        if key=="exports" and hasattr(self,"export_tree"):
            self.refresh_exports()
        if key=="results":
            self.refresh_results_page()
        if key=="settings":
            self.refresh_settings_page()

    def submit(self, work, callback):
        token = uid()
        self.callbacks[token] = callback
        def run():
            try:
                result,error = work(),None
            except Exception as exc:
                result,error = None,str(exc)
            self.post(("callback",token,result,error))
        thread = threading.Thread(target=run,daemon=True)
        self.jobs = [j for j in self.jobs if j.is_alive()]
        self.jobs.append(thread)
        thread.start()

    def post(self, event):
        while not self.closing.is_set():
            try:
                self.events.put(event,timeout=0.2)
                return
            except queue.Full:
                continue

    def poll_events(self):
        if self.closing.is_set():
            return
        for _ in range(100):
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0]=="callback":
                _,token,result,error = event
                callback = self.callbacks.pop(token,None)
                if callback:
                    callback(result,error)
            elif event[0]=="batch" and hasattr(self,"batch"):
                self.batch.event(*event[1:])
        self.after(100,self.poll_events)

    def on_close(self):
        self.closing.set()
        monitors=getattr(self,"execution_controllers",set())
        for controller in list(monitors):
            if controller.thread and controller.thread.is_alive():
                if not controller.stop_event.is_set(): controller.cancel()
        if any(c.thread and c.thread.is_alive() for c in monitors):
            self.set_status("Cerrando después de terminar los documentos activos…")
            self.after(250,self.on_close)
            return
        if hasattr(self,"batch"):
            self.batch.control.cancel()
        if any(j.is_alive() for j in self.jobs):
            self.set_status("Cerrando después de terminar la operación actual…")
            self.after(250,self.on_close)
            return
        self.repository.close()
        for callback in self.tk.splitlist(self.tk.call("after","info")):
            self.tk.call("after","cancel",callback)
        self.destroy()

    def refresh_picker(self):
        profiles = self.repository.profiles()
        names = [p["name"] for p in profiles] or ["Sin formato"]
        self.profile_picker.configure(values=names)
        current = self.repository.get_profile(self.current_profile_id) if self.current_profile_id else None
        self.profile_picker.set(current["name"] if current else names[0])

    def pick_profile(self, name):
        p = next((p for p in self.repository.profiles() if p["name"]==name),None)
        if p:
            self.select_profile(p["id"])

    def select_profile(self, pid):
        self.refresh_profiles(select_id=pid)
        self.on_profile_select()
        self.refresh_picker()
        self.refresh_process_page()
        if hasattr(self,"viewer"):
            self.viewer.refresh_fields()
        if hasattr(self,"learning_tree"):
            self.refresh_learning()

    def profile_model(self):
        if not self.require_profile():
            return None
        return next((p for p in models(self.repository,True) if p["id"]==self.current_profile_id),None)

    def _triangulate_document(self,document,profile=None):
        p = profile or self.profile_model()
        results = ExtractionEngine().extract(document.detail,p)
        row = {"DOCUMENTO":document.path.name}
        row.update({r["field"]:dump(r["value"]) if isinstance(r["value"],list) else (r["value"] or "")
                    for r in results})
        row["DIAGNÓSTICOS"] = dump([{k:r[k] for k in ("field","status","reason","candidate_count")} for r in results])
        return row

    def build_dashboard(self):
        page = self.tabs.tab("dashboard")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(3,weight=1)
        ctk.CTkLabel(page,text="Estado del sistema",font=("Segoe UI",12,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=8,pady=(12,5))
        cards = ctk.CTkFrame(page,fg_color="transparent")
        cards.grid(row=1,column=0,sticky="ew",padx=5,pady=5)
        self.dashboard_metrics = {}
        for i,(key,label) in enumerate((("formats","Formatos activos"),("ready","Listos para publicar"),
                                       ("documents","Documentos procesados"),("review","Pendientes de revisión"))):
            cards.grid_columnconfigure(i,weight=1,uniform="metrics")
            card = ctk.CTkFrame(cards,fg_color=("#E7F0F6","#263C4B"),corner_radius=8)
            card.grid(row=0,column=i,sticky="nsew",padx=4)
            ctk.CTkLabel(card,text=label,font=("Segoe UI",11)).pack(anchor="w",padx=12,pady=(10,0))
            value = ctk.CTkLabel(card,text="0",font=("Segoe UI",22,"bold"))
            value.pack(anchor="w",padx=12,pady=(0,10))
            self.dashboard_metrics[key] = value
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=2,column=0,sticky="ew",padx=8,pady=8)
        for name,key in (("Formatos","FORMATOS"),("Leer un PDF","PDF READER"),
                         ("Procesar carpeta","BATCH PROCESSING"),
                         ("Validar y comparar","VALIDATION & COMPARISON")):
            button(bar,name,lambda k=key:self.tabs.set(k),width=175).pack(side="left",padx=4)
        tools = ctk.CTkFrame(page,fg_color="transparent")
        tools.grid(row=4,column=0,sticky="ew",padx=8,pady=(0,5))
        button(tools,"Historial y exportaciones",lambda:self.tabs.set("results"),width=220).pack(side="left",padx=4)
        button(tools,"Configuración OCR",lambda:self.tabs.set("settings"),width=180).pack(side="left",padx=4)
        self.dashboard_text = ctk.CTkTextbox(page,font=("Segoe UI",11),wrap="word")
        self.dashboard_text.grid(row=3,column=0,sticky="nsew",padx=8,pady=(6,8))

    def build_process(self):
        page = self.tabs.tab("process")
        page.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(page,text="Procesar documentos",
                     font=("Segoe UI",18,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=12,pady=(20,5))
        ctk.CTkLabel(page,text="Elige el formato en la barra superior. Después selecciona PDFs o una carpeta "
                     "y ejecuta NATIVE o LEGACY desde el monitor.",
                     font=("Segoe UI",12),anchor="w",justify="left",wraplength=900).grid(
            row=1,column=0,sticky="ew",padx=12,pady=5)
        self.process_profile_label = ctk.CTkLabel(page,text="",font=("Segoe UI",11),anchor="w")
        self.process_profile_label.grid(row=2,column=0,sticky="ew",padx=12,pady=8)
        actions = ctk.CTkFrame(page,fg_color="transparent")
        actions.grid(row=3,column=0,sticky="w",padx=8,pady=12)
        button(actions,"Procesar PDF(s) o carpeta",self.compare_engines,width=250,height=44).pack(
            side="left",padx=4)
        button(actions,"Procesamiento por carpeta",lambda:self.tabs.set("batch"),width=230,height=44).pack(
            side="left",padx=4)
        ctk.CTkLabel(page,text="El monitor permite ejecutar solo NATIVE, solo LEGACY o una comparación. "
                     "El procesamiento por carpeta conserva su flujo de lote, pausa, recuperación y revisión.",
                     font=("Segoe UI",11),anchor="w",justify="left",wraplength=900).grid(
            row=4,column=0,sticky="ew",padx=12,pady=6)
        self.refresh_process_page()

    def refresh_process_page(self):
        if not hasattr(self,"process_profile_label"):
            return
        profile = self.repository.get_profile(self.current_profile_id) if self.current_profile_id else None
        self.process_profile_label.configure(
            text=f"Formato activo: {profile['name']}" if profile else "Formato activo: ninguno; selecciona uno en la barra superior.")

    def build_compare(self):
        page = self.tabs.tab("compare")
        page.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(page,text="Comparar motores y formatos",
                     font=("Segoe UI",18,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=12,pady=(20,5))
        ctk.CTkLabel(page,text="Configura dos opciones independientes y ejecútalas sobre los mismos documentos. "
                     "Cada motor conserva su propio contrato de resultados.",
                     font=("Segoe UI",12),anchor="w",justify="left",wraplength=900).grid(
            row=1,column=0,sticky="ew",padx=12,pady=5)
        actions = ctk.CTkFrame(page,fg_color="transparent")
        actions.grid(row=2,column=0,sticky="w",padx=8,pady=12)
        button(actions,"Configurar y ejecutar comparación",self.compare_engines,width=290,height=44).pack(
            side="left",padx=4)
        button(actions,"Triangulación de extracción",lambda:self.tabs.set("tri"),width=260,height=44).pack(
            side="left",padx=4)
        ctk.CTkLabel(page,text="En la comparación puedes elegir dos formatos NATIVE, LEGACY frente a NATIVE, "
                     "o cualquier otra combinación distinta disponible.",
                     font=("Segoe UI",11),anchor="w",justify="left",wraplength=900).grid(
            row=3,column=0,sticky="ew",padx=12,pady=6)

    def build_legacy(self):
        page=self.tabs.tab("legacy")
        page.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(page,text="Ejecución LEGACY 8.3.2",
                     font=("Segoe UI",18,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=12,pady=(20,5))
        ctk.CTkLabel(page,text="Ejecuta el script original de forma independiente. No requiere seleccionar un "
                     "formato NATIVE y conserva la exportación histórica de LEGACY.",
                     font=("Segoe UI",12),anchor="w",justify="left",wraplength=900).grid(
            row=1,column=0,sticky="ew",padx=12,pady=5)
        button(page,"Seleccionar documentos y ejecutar LEGACY 8.3.2",
               lambda:self.compare_engines(initial_mode="LEGACY"),width=390,height=44).grid(
            row=2,column=0,sticky="w",padx=12,pady=14)

    def build_results(self):
        page = self.tabs.tab("results")
        page.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(page,text="Ejecuciones y resultados",
                     font=("Segoe UI",18,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=12,pady=(20,5))
        ctk.CTkLabel(page,text="Consulta lotes anteriores, revisa documentos o exporta los resultados guardados.",
                     font=("Segoe UI",12),anchor="w",wraplength=900).grid(
            row=1,column=0,sticky="ew",padx=12,pady=5)
        actions = ctk.CTkFrame(page,fg_color="transparent")
        actions.grid(row=2,column=0,sticky="w",padx=8,pady=12)
        button(actions,"Historial y exportaciones",lambda:self.tabs.set("exports"),width=240,height=42).pack(
            side="left",padx=4)
        button(actions,"Revisar lotes",lambda:self.tabs.set("batch"),width=170,height=42).pack(
            side="left",padx=4)
        button(actions,"Informes de triangulación",lambda:self.tabs.set("tri"),width=240,height=42).pack(
            side="left",padx=4)
        self.results_hint = ctk.CTkLabel(page,text="",font=("Segoe UI",11),anchor="w")
        self.results_hint.grid(row=3,column=0,sticky="ew",padx=12,pady=8)
        self.refresh_results_page()

    def refresh_results_page(self):
        if not hasattr(self,"results_hint"):
            return
        rows = query(self.repository,"SELECT COUNT(*) AS n FROM extraction_runs")
        self.results_hint.configure(text=f"Ejecuciones de carpeta registradas: {rows[0]['n']}")

    def build_settings(self):
        page = self.tabs.tab("settings")
        page.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(page,text="Configuración",
                     font=("Segoe UI",18,"bold"),anchor="w").grid(
            row=0,column=0,sticky="ew",padx=12,pady=(20,5))
        ctk.CTkLabel(page,text="Preferencias generales del lector y de ejecución.",
                     font=("Segoe UI",12),anchor="w").grid(row=1,column=0,sticky="ew",padx=12,pady=5)
        form = ctk.CTkFrame(page,fg_color="transparent")
        form.grid(row=2,column=0,sticky="w",padx=8,pady=10)
        ctk.CTkLabel(form,text="Apariencia").grid(row=0,column=0,sticky="w",padx=4,pady=6)
        appearance = ctk.CTkOptionMenu(form,values=["System","Light","Dark"],command=self.set_appearance)
        appearance.set(self.config_data.get("appearance","System"))
        appearance.grid(row=0,column=1,sticky="w",padx=8,pady=6)
        ctk.CTkLabel(form,text="Workers por motor (1–8)").grid(row=1,column=0,sticky="w",padx=4,pady=6)
        self.default_workers = tk.StringVar(value=str(self.config_data.get("execution_workers",2)))
        ctk.CTkEntry(form,textvariable=self.default_workers,width=80).grid(
            row=1,column=1,sticky="w",padx=8,pady=6)
        button(form,"Guardar workers",self.save_worker_setting,width=150).grid(
            row=1,column=2,padx=6,pady=6)
        actions = ctk.CTkFrame(page,fg_color="transparent")
        actions.grid(row=3,column=0,sticky="w",padx=8,pady=8)
        button(actions,"Configurar OCR / Tesseract",self.ocr_settings,width=250).pack(side="left",padx=4)
        self.settings_ocr_label = ctk.CTkLabel(page,text="",anchor="w",wraplength=900)
        self.settings_ocr_label.grid(row=4,column=0,sticky="ew",padx=12,pady=8)
        self.refresh_settings_page()

    def save_worker_setting(self):
        try:
            count = int(self.default_workers.get())
            if not 1 <= count <= 8:
                raise ValueError("El número de workers debe estar entre 1 y 8.")
            config = dict(self.config_data,execution_workers=count)
            path = legacy.CONFIG_PATH
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
            os.replace(temp,path)
            self.config_data.update(config)
            self.set_status("Preferencia de workers guardada.")
        except (ValueError,OSError) as exc:
            messagebox.showerror("Configuración",str(exc),parent=self)

    def refresh_settings_page(self):
        if hasattr(self,"settings_ocr_label"):
            self.settings_ocr_label.configure(text=f"Tesseract: {self.ocr_location()}")

    def refresh_dashboard(self):
        profiles = models(self.repository,True)
        active = [p for p in profiles if not p.get("archived")]
        ready = sum(readiness(self.repository,p,self.config_data.get("readiness"))["ready"] for p in active)
        n = query(self.repository,"SELECT COUNT(*) n FROM batch_index")[0]["n"]
        review = query(self.repository,"""SELECT COUNT(*) n FROM extraction_results r JOIN batch_index b
            ON b.run_id=r.run_id AND b.document_id=r.document_id
            WHERE json_extract(r.result_json,'$.review_required')=1 AND NOT EXISTS
            (SELECT 1 FROM review_feedback f WHERE f.run_id=r.run_id AND f.document_id=r.document_id)""")[0]["n"]
        for key,value in (("formats",len(active)),("ready",ready),("documents",n),("review",review)):
            self.dashboard_metrics[key].configure(text=str(value))
        runs = query(self.repository,"SELECT * FROM extraction_runs ORDER BY created_at DESC LIMIT 5")
        vals = query(self.repository,"SELECT created_at,metrics_json FROM independent_validations ORDER BY created_at DESC LIMIT 3")
        text = [f"Formatos sin ejemplos confirmados · {sum(not p['training_docs'] for p in active)}",
                "Abre RESULTADOS para consultar ejecuciones y exportaciones.",
                "", "ACTIVIDAD RECIENTE"]
        text += [f"{r['created_at']} · {r['status']} · {r['path']}" for r in runs] or ["Todavía no hay lotes."]
        text += ["","VALIDACIONES RECIENTES"]
        text += [f"{v['created_at']} · {json.loads(v['metrics_json']).get('accuracy', 'sin métricas nuevas')}" for v in vals] or ["Añade un PDF independiente en VALIDATION LAB."]
        text += ["", "OCR · "+self.ocr_location()]
        self.dashboard_text.configure(state="normal")
        self.dashboard_text.delete("1.0","end")
        self.dashboard_text.insert("1.0","\n".join(text))
        self.dashboard_text.configure(state="disabled")

    def ocr_location(self):
        cmd = self.config_data.get("tesseract_path") or shutil.which("tesseract")
        return str(cmd) if cmd and Path(cmd).is_file() else "Tesseract no localizado"

    def build_formats(self):
        page = self.tabs.tab("formats")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",pady=6)
        for label,cmd in (("Crear formato",self.create_format),("Renombrar",self.rename_format),
                          ("Duplicar",self.duplicate_format),("Mover a carpeta",self.folder_format),
                          ("Archivar / restaurar",self.archive_format),("Identidad de campos",self.map_field_dialog),
                          ("Eliminar",self.delete_format)):
            button(bar,label,cmd,width=105).pack(side="left",padx=3)
        self.format_tree = ttk.Treeview(page,columns=("state","fields","version"),show="tree headings")
        self.format_tree.heading("#0",text="Formato / carpeta")
        for col,label in (("state","Estado"),("fields","Campos"),("version","Versión")):
            self.format_tree.heading(col,text=label)
            self.format_tree.column(col,width=110)
        self.format_tree.grid(row=1,column=0,sticky="nsew",pady=6)
        self.format_tree.bind("<<TreeviewSelect>>",self.format_selected)
        self.format_info = ctk.CTkTextbox(page,height=130,wrap="word")
        self.format_info.grid(row=2,column=0,sticky="ew",pady=6)
        self.format_info.insert("1.0","Crea un formato para comenzar y añade sus campos.")
        actions = ctk.CTkFrame(page,fg_color="transparent")
        actions.grid(row=3,column=0,sticky="ew")
        for label,cmd in (("General",lambda:self.tabs.set("formats")),
                          ("Documentos y campos",lambda:self.tabs.set("visual")),
                          ("Aprendizaje",lambda:self.tabs.set("learning")),
                          ("Validación",lambda:self.tabs.set("validation")),
                          ("Diseñador de campos",self.open_field_designer),
                          ("Diseñador de reglas",self.open_rule_designer),
                          ("Contrato Excel",self.open_output_designer),
                          ("Campos",self.manage_fields),
                          ("Reglas / White List",self.rule_window),
                          ("Inspeccionar reglas",self.inspect_template_rules),
                          ("Contrato de salida",self.show_output_contract),
                          ("Historial",self.format_history),
                          ("Herramientas clásicas",lambda:self.tabs.set("classic_formats"))):
            button(actions,label,cmd,width=135).pack(side="left",padx=3,pady=5)
        json_actions = ctk.CTkFrame(page,fg_color="transparent")
        json_actions.grid(row=4,column=0,sticky="ew")
        for label,cmd in (("Importar JSON",self.import_format_json),
                          ("Exportar JSON",self.export_format_json),
                          ("Validar JSON",self.validate_format_json)):
            button(json_actions,label,cmd,width=145).pack(side="left",padx=3,pady=4)

    def validate_format_json(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("Template JSON","*.json")])
        if not path:
            return
        try:
            from template_schema import load_template
            payload=load_template(path)
            contract=payload.get("output_contract",{})
            message=(f"JSON válido · esquema {payload['schema_version']}\n"
                     f"Formato: {payload['name']} · versión {payload['version']}\n"
                     f"Campos: {len(payload['fields'])} · columnas de salida: "
                     f"{len(contract.get('columns',[]))}")
            messagebox.showinfo("Validación JSON",message,parent=self)
        except Exception as exc:
            messagebox.showerror("Validación JSON",str(exc),parent=self)

    def import_format_json(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("Template JSON","*.json")])
        if not path:
            return
        try:
            from template_catalog import import_template
            profile_id=import_template(self.repository,path)
            self.after_format_change(profile_id)
            self.set_status(f"Formato JSON importado · {Path(path).name}")
        except Exception as exc:
            messagebox.showerror("Importar formato",str(exc),parent=self)

    def export_format_json(self):
        profile=self.profile_model()
        if not profile:
            return
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",
            initialfile=re.sub(r"[^A-Za-z0-9_-]+","_",profile["name"]).strip("_")+".json",
            filetypes=[("Template JSON","*.json")])
        if not path:
            return
        try:
            from template_catalog import export_template
            export_template(self.repository,profile["id"],path)
            self.set_status(f"Formato JSON exportado · {path}")
        except Exception as exc:
            messagebox.showerror("Exportar formato",str(exc),parent=self)

    def output_contract(self,profile):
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
        return None

    def field_output_config(self,profile):
        output={}
        for field in profile.get("fields",[]):
            if field.get("output"):
                output[field["name"]]=field["output"]
                continue
            for rule in field.get("rules",[]):
                config=rule.get("config",{})
                if not config and rule.get("config_json"):
                    config=json.loads(rule["config_json"])
                if isinstance(config.get("output"),dict):
                    output[field["name"]]=config["output"]
                    break
        return output

    def open_field_designer(self):
        if self.require_profile():
            from format_designer import FieldDesigner
            FieldDesigner(self)

    def open_rule_designer(self):
        if self.require_profile():
            from format_designer import TemplateRuleDesigner
            TemplateRuleDesigner(self)

    def open_output_designer(self):
        if self.require_profile():
            from format_designer import OutputContractDesigner
            OutputContractDesigner(self)

    def show_output_contract(self):
        profile=self.profile_model()
        if not profile:
            return
        contract=self.output_contract(profile)
        if not contract:
            self.show_text("Contrato de salida",f"{profile['name']}\nEste formato no declara un contrato de salida de plantilla.")
            return
        columns=contract.get("columns",[])
        text=[f"Formato: {profile['name']}",f"Hoja: {contract.get('worksheet','—')}",
              f"Formato de archivo: {contract.get('format','—')}",
              f"Límite de caracteres por celda: {contract.get('max_cell_characters','No declarado')}",
              f"Columnas ({len(columns)}) · orden declarado por el template:"]
        text.extend(f"{index}. {name}" for index,name in enumerate(columns,1))
        text.append("")
        column_metadata=contract.get("column_metadata",{})
        field_output=self.field_output_config(profile)
        for index,name in enumerate(columns,1):
            spec=column_metadata.get(name,{})
            if name in field_output:
                spec={**spec,**field_output[name]}
            default=spec.get("not_detected",spec.get("default",""))
            text.append(f"{index}. {name} · tipo {spec.get('type','string')} · "
                        f"origen {spec.get('source','template')} · "
                        f"vacío {'sí' if spec.get('allow_empty',True) else 'no'} · "
                        f"predeterminado {default!r}")
        self.show_text("Contrato de salida", "\n".join(text))

    def inspect_template_rules(self):
        profile=self.profile_model()
        if not profile:
            return
        win=ctk.CTkToplevel(self)
        win.title(f"Reglas efectivas · {profile['name']}")
        win.geometry("1050x650")
        split=ttk.Panedwindow(win,orient="horizontal")
        split.pack(fill="both",expand=True,padx=10,pady=10)
        left=ttk.Frame(split); right=ttk.Frame(split)
        split.add(left,weight=1); split.add(right,weight=4)
        listing=tk.Listbox(left,exportselection=False)
        listing.pack(fill="both",expand=True)
        detail=ctk.CTkTextbox(right,wrap="none")
        detail.pack(fill="both",expand=True)
        fields=profile["fields"]
        for field in fields:
            listing.insert("end",field["name"])

        def show(_=None):
            selected=listing.curselection()
            if not selected:
                return
            field=fields[selected[0]]
            effective_rules=[]
            for rule in field.get("rules",[]):
                config=rule.get("config",{})
                if not config and rule.get("config_json"):
                    config=json.loads(rule["config_json"])
                effective_rules.append((rule,config))
            field_id=next((config.get("field_id") for _,config in effective_rules
                           if config.get("field_id")),field.get("id","—"))
            blocks=[f"Field ID: {field_id}",
                    f"Output name: {field['name']}",f"Rules: {len(field.get('rules',[]))}"]
            for index,(rule,config) in enumerate(effective_rules,1):
                migration=config.get("migration",{})
                blocks.extend(["",f"Rule {index}: {rule['strategy']} · version {rule.get('version','—')}",
                    f"Type: {config.get('extraction_type',rule['strategy'])}",
                    f"Priority: {config.get('priority','—')}",
                    f"Migration: {migration.get('migration_status','PENDING')}",
                    f"Validation: {migration.get('validation_status','PENDING')}",
                    f"Source file: {migration.get('source_file',config.get('source_script','Not specified'))}",
                    f"Provenance: {migration.get('provenance','Not specified')}",
                    "Effective rule configuration:",
                    json.dumps(config,ensure_ascii=False,indent=2)])
            detail.delete("1.0","end")
            detail.insert("1.0","\n".join(blocks))

        listing.bind("<<ListboxSelect>>",show)
        if fields:
            listing.selection_set(0)
            show()

    def refresh_format_manager(self):
        self.format_tree.delete(*self.format_tree.get_children())
        groups = {}
        for p in models(self.repository,True):
            folder = p.get("folder") or "Sin carpeta"
            if folder not in groups:
                groups[folder] = self.format_tree.insert("","end",text=folder,open=True)
            state = "Archivado" if p.get("archived") else ("Publicado" if p.get("published_version")==p["version"] else "Borrador")
            self.format_tree.insert(groups[folder],"end",iid=f"p:{p['id']}",text=p["name"],
                                    values=(state,len(p["fields"]),p["version"]))
        if self.current_profile_id and self.format_tree.exists(f"p:{self.current_profile_id}"):
            self.format_tree.selection_set(f"p:{self.current_profile_id}")

    def format_selected(self,_=None):
        selected = self.format_tree.selection()
        if not selected or not selected[0].startswith("p:"):
            return
        pid = int(selected[0][2:])
        if self.current_profile_id != pid:
            self.select_profile(pid)
        p = self.profile_model()
        if p:
            info = readiness(self.repository,p,self.config_data.get("readiness"))
            contract = self.output_contract(p)
            contract_summary = ""
            if contract:
                columns = contract.get("columns",[])
                contract_summary = (f"\nContrato Excel: {contract.get('worksheet','—')} · "
                                    f"{len(columns)} columnas · máximo "
                                    f"{contract.get('max_cell_characters','no declarado')} caracteres/celda\n"
                                    f"Columnas: {', '.join(columns)}")
            self.format_info.delete("1.0","end")
            self.format_info.insert("1.0",f"{p['name']} · versión {p['version']}\n"+
                f"Campos: {', '.join(f['name'] for f in p['fields']) or 'Añade campos en Document Workspace'}\n"+
                f"Documentos de entrenamiento: {len(p['training_docs'])}\nValidación independiente: {dump(info)}"+
                contract_summary)

    def after_format_change(self,pid=None):
        if pid is None:
            remaining = self.repository.profiles()
            pid = remaining[0]["id"] if remaining else None
        self.refresh_profiles(select_id=pid)
        if pid:
            self.select_profile(pid)
        else:
            self.current_profile_id = None
            self.current_profile_name = ""
        self.refresh_picker()
        self.refresh_format_manager()

    def create_format(self):
        name = simpledialog.askstring("Crear formato","Nombre del formato",parent=self)
        if name:
            try:
                pid = self.repository.create_profile(name)
                self.after_format_change(pid)
            except Exception as exc:
                messagebox.showerror("Formato",str(exc),parent=self)

    def rename_format(self):
        if not self.require_profile():
            return
        p = self.repository.get_profile(self.current_profile_id)
        name = simpledialog.askstring("Renombrar","Nombre",initialvalue=p["name"],parent=self)
        if name:
            try:
                self.repository.rename_profile(p["id"],name,p["description"])
                self.after_format_change(p["id"])
            except Exception as exc:
                messagebox.showerror("Formato",str(exc),parent=self)

    def duplicate_format(self):
        if not self.require_profile():
            return
        name = simpledialog.askstring("Duplicar","Nombre del nuevo formato",parent=self)
        if name:
            try:
                self.after_format_change(self.repository.duplicate_profile(self.current_profile_id,name))
            except Exception as exc:
                messagebox.showerror("Formato",str(exc),parent=self)

    def folder_format(self):
        if not self.require_profile():
            return
        name = simpledialog.askstring("Carpeta","Nombre de carpeta (vacío para quitar)",parent=self)
        if name is not None:
            write(self.repository,"""INSERT INTO format_settings(profile_id,folder) VALUES(?,?)
                ON CONFLICT(profile_id) DO UPDATE SET folder=excluded.folder""",(self.current_profile_id,name.strip()))
            self.refresh_format_manager()

    def archive_format(self):
        if not self.require_profile():
            return
        p = self.profile_model()
        write(self.repository,"""INSERT INTO format_settings(profile_id,archived) VALUES(?,?)
              ON CONFLICT(profile_id) DO UPDATE SET archived=excluded.archived""",(p["id"],int(not p.get("archived"))))
        self.refresh_format_manager()

    def delete_format(self):
        if not self.require_profile():
            return
        p = self.repository.get_profile(self.current_profile_id)
        if messagebox.askyesno("Eliminar formato",f"Eliminar «{p['name']}» y sus campos, ejemplos y validaciones. ¿Continuar?",parent=self):
            self.repository.delete_profile(self.current_profile_id)
            self.after_format_change()

    def format_history(self):
        if not self.require_profile():
            return
        from core12 import snapshot
        snapshot(self.repository,self.profile_model())
        rows = query(self.repository,"SELECT version,created_at FROM format_snapshots WHERE profile_id=? ORDER BY created_at DESC",
                     (self.current_profile_id,))
        self.show_text("Historial del formato",dump(rows))

    def manage_fields(self):
        if not self.require_profile():
            return
        win = ctk.CTkToplevel(self)
        win.title("Campos del formato")
        win.geometry("560x450")
        ttk.Label(win,text="Configuración visual: campos, extracción y contrato Excel. "
                  "Las reglas declarativas avanzadas se editan desde Reglas.",
                  wraplength=520).pack(fill="x",padx=10,pady=(8,0))
        listing = tk.Listbox(win)
        listing.pack(fill="both",expand=True,padx=10,pady=10)
        rows = []
        def refresh():
            rows[:] = self.repository.get_fields(self.current_profile_id)
            listing.delete(0,"end")
            for f in rows:
                listing.insert("end",f["name"])
            self.refresh_fields()
            self.viewer.refresh_fields()
            self.refresh_format_manager()
        def add():
            name = simpledialog.askstring("Campo","Nombre del campo",parent=win)
            if name and name.strip():
                name = name.strip().upper()
                if any(f["name"]==name for f in rows):
                    messagebox.showerror("Campo","El campo ya existe.",parent=win)
                    return
                try:
                    self.repository.save_field(self.current_profile_id,name,"","",[])
                    refresh()
                except Exception as exc:
                    messagebox.showerror("Campo",str(exc),parent=win)
        def rename():
            if not listing.curselection():
                return
            f = rows[listing.curselection()[0]]
            name = simpledialog.askstring("Renombrar","Nombre",initialvalue=f["name"],parent=win)
            if name and name.strip():
                try:
                    from format_config import rename_field
                    rename_field(self.repository,self.current_profile_id,f["id"],name)
                    refresh()
                except Exception as exc:
                    messagebox.showerror("Campo",str(exc),parent=win)
        def remove():
            if listing.curselection():
                f = rows[listing.curselection()[0]]
                try:
                    from format_config import field_delete_dependencies
                    dependencies=field_delete_dependencies(self.repository,self.current_profile_id,f["id"])
                    if dependencies["protected"]:
                        messagebox.showerror("Eliminar campo",
                            "El formato histórico no permite eliminar campos.",parent=win)
                        return
                    lines=[f"Campo: {dependencies['field']}",
                           "Columnas del contrato que se eliminarán: "+
                           (", ".join(dependencies["columns"]) or "ninguna"),
                           "Reglas dependientes: "+
                           (", ".join(f"{item['field']} · {item['rule']}"
                                      for item in dependencies["rules"]) or "ninguna")]
                    if dependencies["rules"]:
                        messagebox.showerror("Dependencias del campo",
                            "\n".join(lines)+
                            "\n\nEl campo no se eliminó. Actualiza o elimina primero las reglas dependientes.",
                            parent=win)
                        return
                    if messagebox.askyesno("Eliminar campo",
                        "\n".join(lines)+"\n\nTambién se eliminarán las reglas y ejemplos propios. ¿Continuar?",
                        parent=win):
                        self.repository.delete_field(f["id"])
                        refresh()
                except Exception as exc:
                    messagebox.showerror("Eliminar campo",str(exc),parent=win)
        def validate():
            if not listing.curselection():
                return
            f = rows[listing.curselection()[0]]
            old = query(self.repository,"SELECT pattern FROM field_validators WHERE field_id=?",(f["id"],))
            pattern = simpledialog.askstring("Validación del campo","Patrón regex completo (vacío para quitar)",
                initialvalue=old[0]["pattern"] if old else "",parent=win)
            if pattern is None:
                return
            try:
                import re
                re.compile(pattern)
                if pattern:
                    write(self.repository,"INSERT OR REPLACE INTO field_validators VALUES(?,?)",(f["id"],pattern))
                else:
                    write(self.repository,"DELETE FROM field_validators WHERE field_id=?",(f["id"],))
            except Exception as exc:
                messagebox.showerror("Validación",str(exc),parent=win)
        bar = ctk.CTkFrame(win)
        bar.pack(fill="x",padx=10,pady=10)
        for label,cmd in (("Crear",add),("Renombrar",rename),("Eliminar",remove),("Validación",validate)):
            button(bar,label,cmd,width=110).pack(side="left",padx=4,pady=5)
        refresh()

    def assign_selection(self):
        # The classic text view also records evidence without creating active rules.
        if not self.require_profile() or not self.current_document:
            return
        try:
            raw = self.highlight_text.get("sel.first","sel.last")
            offset = len(self.highlight_text.get("1.0","sel.first")) + len(raw)-len(raw.lstrip())
            value = raw.strip()
            name = self.column_entry.get().strip().upper()
            if not value or not name:
                raise ValueError("Selecciona un valor y escribe el nombre del campo.")
            displayed = self.highlight_text.get("1.0","end-1c")
            if displayed != self.current_document.text:
                raise ValueError("El texto fue modificado. Vuelve a cargar el PDF.")
            field = next((f for f in self.repository.get_fields(self.current_profile_id) if f["name"]==name),None)
            if not field:
                self.repository.save_field(self.current_profile_id,name,"","",[])
                field = next(f for f in self.repository.get_fields(self.current_profile_id) if f["name"]==name)
            self._record_highlight(field["id"],value,offset,displayed)
            self.refresh_fields()
            self.column_entry.delete(0,"end")
            self.set_status(f"Ejemplo confirmado para {name}.")
        except (ValueError,tk.TclError) as exc:
            messagebox.showwarning("Selección",str(exc),parent=self)

    def show_text(self,title,text):
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry("850x600")
        box = ctk.CTkTextbox(win,wrap="word")
        box.pack(fill="both",expand=True,padx=10,pady=10)
        box.insert("1.0",text)
        box.configure(state="disabled")

    def build_learning(self):
        page = self.tabs.tab("learning")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",pady=6)
        for label,cmd in (("Generar reglas de aprendizaje",self.generate_learning),("Aceptar",lambda:self.rule_decision(True)),
                          ("Rechazar",lambda:self.rule_decision(False)),("Probar campo",self.test_field),
                          ("Ver ejemplos",self.show_examples)):
            button(bar,label,cmd,width=225 if label.startswith("Generar") else 125).pack(side="left",padx=3)
        self.learning_tree = ttk.Treeview(page,columns=("field","strategy","state","config"),show="headings")
        for col,label,w in (("field","Campo",150),("strategy","Estrategia",115),("state","Estado",95),("config","Descripción",380)):
            self.learning_tree.heading(col,text=label)
            self.learning_tree.column(col,width=w)
        self.learning_tree.grid(row=1,column=0,sticky="nsew",pady=6)
        self.learning_tree.bind("<<TreeviewSelect>>",self.learning_evidence)
        self.learning_detail = ctk.CTkTextbox(page,height=160,wrap="word")
        self.learning_detail.grid(row=2,column=0,sticky="ew",pady=5)
        advanced = ctk.CTkFrame(page,fg_color="transparent")
        advanced.grid(row=3,column=0,sticky="ew")
        for label,cmd in (("Anclas avanzadas",self.anchor_window),("Editar reglas y campos",self.rule_window),
                          ("TRAINING DOCUMENTS",self.training_manager),("UPDATE TRAINING",lambda:self.review_proposals(self.profile_model())
                           if self.profile_model() else None),("TEST ALL FIELDS",lambda:self.field_preview(True)),
                          ("Vista clásica",lambda:self.tabs.set("RULE ENGINE"))):
            button(advanced,label,cmd,width=155).pack(side="left",padx=3,pady=5)

    def refresh_learning(self):
        self.learning_tree.delete(*self.learning_tree.get_children())
        if not self.current_profile_id:
            self.learning_detail.delete("1.0","end")
            self.learning_detail.insert("1.0","Selecciona un formato y añade ejemplos desde Document Workspace.")
            return
        rows = query(self.repository,"""SELECT s.*,f.name FROM learning_suggestions s JOIN fields f ON f.id=s.field_id
                    WHERE f.profile_id=? ORDER BY f.name,s.state,s.strategy""",(self.current_profile_id,))
        for r in rows:
            cfg = json.loads(r["config_json"])
            description = cfg.get("anchor") or {"REGEX":"Patrón de texto","SPATIAL":"Zona de página",
                "MULTI_EXAMPLE":"Forma de ejemplos confirmados"}.get(r["strategy"],r["strategy"])
            self.learning_tree.insert("","end",iid=r["id"],values=(r["name"],r["strategy"],r["state"],description))
        self.learning_detail.delete("1.0","end")
        self.learning_detail.insert("1.0","Genera sugerencias a partir de ejemplos confirmados." if not rows else "Selecciona una sugerencia para ver su evidencia.")

    def generate_learning(self):
        p = self.profile_model()
        if not p:
            return
        try:
            from training12 import propose_updates
            proposals = propose_updates(self.repository,p)
            summary = {"suggestions":len(proposals),"needs_examples":[]}
            self.refresh_learning()
            self.learning_detail.delete("1.0","end")
            self.learning_detail.insert("1.0",f"Sugerencias disponibles: {summary['suggestions']}.\n"+
                "Abre UPDATE TRAINING para comparar tipos y evidencia antes de aceptar un borrador.")
            self.set_status("Aprendizaje actualizado.")
        except Exception as exc:
            messagebox.showerror("Aprendizaje",str(exc),parent=self)

    def learning_evidence(self,_=None):
        if self.learning_tree.selection():
            r = query(self.repository,"SELECT * FROM learning_suggestions WHERE id=?",(self.learning_tree.selection()[0],))[0]
            ev = json.loads(r["evidence_json"])
            cfg = json.loads(r["config_json"])
            text = [ev.get("reason","Sugerencia basada en ejemplos confirmados."),
                    f"Estrategia · {r['strategy']} · {r['state']}"]
            if cfg.get("anchor"):
                text.append(f"Ancla · {cfg['anchor']} · {cfg.get('direction','AFTER')}")
            if "recurrence" in ev:
                text.append(f"Recurrencia · {ev['recurrence']:.0%} · {ev['documents']} documentos")
            for e in ev.get("examples",[])[:10]:
                text.append(f"Página {e.get('page','—')} · {e.get('value','')}"+
                            (f" · {e['context']}" if e.get("context") else ""))
            self.learning_detail.delete("1.0","end")
            self.learning_detail.insert("1.0","\n".join(text))

    def rule_decision(self,accept):
        if not self.learning_tree.selection():
            return
        try:
            decide_rule(self.repository,self.learning_tree.selection()[0],accept)
            self.refresh_learning()
        except Exception as exc:
            messagebox.showerror("Regla",str(exc),parent=self)

    def show_examples(self):
        if not self.require_profile():
            return
        rows = query(self.repository,"""SELECT f.name AS field,d.name AS document,e.page,e.value,e.method,
                     e.before_text,e.after_text FROM training_examples e JOIN fields f ON f.id=e.field_id
                     JOIN documents d ON d.id=e.document_id WHERE f.profile_id=? ORDER BY f.name,d.name""",
                     (self.current_profile_id,))
        self.show_text("Ejemplos confirmados",dump(rows) if rows else "Añade y confirma valores en Document Workspace.")

    def test_field(self):
        self.field_preview(False)

    def build_validation(self):
        page = self.tabs.tab("validation")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",pady=6)
        for label,cmd in (("Probar formato",self.start_validation),("Publicar formato",self.publish_format),
                          ("Probar campo",self.test_field),("TEST ALL FIELDS",lambda:self.field_preview(True)),
                          ("OCR CONFIGURATION",self.ocr_settings),("Actualizar métricas",self.refresh_validation)):
            button(bar,label,cmd,width=145).pack(side="left",padx=3)
        self.validation_text = ctk.CTkTextbox(page,wrap="word",font=("Segoe UI",11))
        self.validation_text.grid(row=1,column=0,sticky="nsew",pady=6)

    def refresh_validation(self):
        text = "Selecciona un formato y prueba un PDF independiente."
        if self.current_profile_id:
            p = self.profile_model()
            if p:
                state = readiness(self.repository,p,self.config_data.get("readiness"))
                rows = query(self.repository,"""SELECT created_at,metrics_json FROM independent_validations
                           WHERE profile_id=? ORDER BY created_at DESC LIMIT 10""",(p["id"],))
                text = f"{p['name']} · versión {p['version']}\nEstado: {'LISTO PARA PUBLICAR' if state['ready'] else 'REQUIERE VALIDACIÓN'}\n"
                text += (f"Documentos independientes: {state['documents']}\nPrecisión: {state['precision']:.1%} · "
                         f"Recuperación: {state['recall']:.1%}\nCobertura: {state['coverage']:.1%} · "
                         f"Ambigüedad: {state['ambiguity_rate']:.1%}\n"
                         f"Verdaderos positivos: {state['tp']} · Falsos positivos: {state['fp']} · "
                         f"Falsos negativos: {state['fn']}\n\nPOR CAMPO\n")
                for name,f in state["fields"].items():
                    text += f"{name} · precisión {f['precision']:.1%} · recuperación {f['recall']:.1%} · exactitud {f['accuracy']:.1%}\n"
                text += "\nHISTORIAL\n"
                for r in rows:
                    m = json.loads(r["metrics_json"])
                    text += f"{r['created_at']} · versión {m.get('format_version','—')} · exactitud {m.get('accuracy',0):.1%}\n"
                    if "diagnostic_counts" in m:
                        text += (f"Correctas {m.get('successful_matches',0)} · fallidas {m.get('failed_matches',0)} · "
                                 f"Whitelist mismatch {m.get('whitelist_mismatches',0)} · ambiguas {m.get('ambiguous_matches',0)} · "
                                 f"ausentes {m.get('missing_values',0)} · incorrectas {m.get('incorrect_extractions',0)}\n")
                        for name,detail in m.get("fields",{}).items():
                            if detail.get("rejected_candidates"):
                                text += f"{name} · candidatos rechazados {dump(detail['rejected_candidates'])}\n"
                if not rows:
                    text += "Sin validaciones."
        self.validation_text.delete("1.0","end")
        self.validation_text.insert("1.0",text)

    def start_validation(self):
        p = self.profile_model()
        if not p or not p["fields"]:
            return
        path = filedialog.askopenfilename(filetypes=[("PDF","*.pdf")])
        if not path:
            return
        def loaded(doc,error):
            if error:
                messagebox.showerror("Validación",error,parent=self)
                return
            if doc.fingerprint in p["training_docs"]:
                messagebox.showerror("Validación","El PDF pertenece al entrenamiento. Elige otro.",parent=self)
                return
            win = ctk.CTkToplevel(self)
            win.title("Referencias independientes")
            win.geometry("610x550")
            ctk.CTkLabel(win,text=f"Confirma los valores de {doc.path.name}").pack(pady=8)
            scroll = ctk.CTkScrollableFrame(win)
            scroll.pack(fill="both",expand=True,padx=8,pady=6)
            entries = {}
            for f in p["fields"]:
                ctk.CTkLabel(scroll,text=f["name"] + (" · un valor por línea" if f["cardinality"]=="MULTIPLE" else "")).pack(anchor="w")
                e = ctk.CTkTextbox(scroll,height=52)
                e.pack(fill="x",pady=3)
                absent = tk.BooleanVar(value=False)
                ctk.CTkCheckBox(scroll,text="Sin valor esperado",variable=absent).pack(anchor="w")
                entries[f["name"]] = (e,absent)
            def save():
                expected = {}
                for f in p["fields"]:
                    e,absent = entries[f["name"]]
                    value = e.get("1.0","end").strip()
                    if absent.get():
                        expected[f["name"]] = []
                    elif value:
                        expected[f["name"]] = value.splitlines() if f["cardinality"]=="MULTIPLE" else value
                try:
                    metrics = validate12(self.repository,p,doc,expected)
                    win.destroy()
                    self.refresh_validation()
                    self.show_text("Resultado de validación",json.dumps(metrics,ensure_ascii=False,indent=2))
                except Exception as exc:
                    messagebox.showerror("Validación",str(exc),parent=win)
            button(win,"Guardar validación",save).pack(pady=8)
        self.submit(lambda:DocumentReader(self.config_data).read(path),loaded)

    def publish_format(self):
        p = self.profile_model()
        if not p:
            return
        try:
            publish(self.repository,p,self.config_data.get("readiness"))
            self.refresh_validation()
            self.set_status(f"Formato publicado · {p['version']}")
        except Exception as exc:
            messagebox.showwarning("Publicación",str(exc),parent=self)

    def independent_validation(self):
        self.tabs.set("VALIDATION LAB")
        self.start_validation()

    def test_ocr(self, config=None):
        config = dict(config or self.config_data)
        def test():
            from PIL import Image, ImageDraw, ImageFont
            from ocr12 import recognize
            font = ImageFont.load_default(size=32)
            image = Image.new("RGB",(420,90),"white")
            ImageDraw.Draw(image).text((12,15),"GASPAR 12345",font=font,fill="black")
            text = recognize(image,config,"--psm 6")
            if "12345" not in text:
                raise RuntimeError("Tesseract respondió, pero no reconoció el texto de prueba.")
            return text.strip()
        def done(result,error):
            if error:
                messagebox.showerror("OCR no verificado",f"{error}\nRevisa Tesseract, sus idiomas y las rutas en config.json.",parent=self)
            else:
                messagebox.showinfo("OCR verificado",result,parent=self)
        self.submit(test,done)

    def build_triangulation(self):
        page = self.tabs.tab("tri")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",pady=6)
        button(bar,"Comparar PDFs",self.run_tri).pack(side="left",padx=4)
        button(bar,"Ver informe",self.show_tri).pack(side="left",padx=4)
        button(bar,"Vista clásica / exportar",lambda:self.tabs.set("TRIANGULACIÓN"),width=170).pack(side="left",padx=4)
        self.tri_text = ctk.CTkTextbox(page,wrap="word")
        self.tri_text.grid(row=1,column=0,sticky="nsew")
        self.tri_text.insert("1.0","Selecciona un formato y compara varios PDF para revisar extracción, estructura y fiabilidad.")
        self.tri_run_id = None

    def run_tri(self):
        p = self.profile_model()
        if not p:
            return
        paths = filedialog.askopenfilenames(filetypes=[("PDF","*.pdf")])
        if not paths:
            return
        from core12 import triangulate_run
        def done(result,error):
            if error:
                messagebox.showerror("Triangulación",error,parent=self)
                return
            self.tri_run_id = result["run_id"]
            self.tri_text.delete("1.0","end")
            self.tri_text.insert("1.0",dump(result)+"\nAbre Ver informe para revisar las tres dimensiones.")
        self.submit(lambda:triangulate_run(self.repository,p,paths,DocumentReader(self.config_data),self.closing),done)

    def show_tri(self):
        if self.tri_run_id:
            rows = query(self.repository,"SELECT result_json FROM triangulation_items WHERE run_id=? ORDER BY ordinal",
                         (self.tri_run_id,))
            self.show_text("Evidencia de triangulación", "\n\n".join(json.dumps(json.loads(r["result_json"]),
                ensure_ascii=False,indent=2) for r in rows))

    def build_exports(self):
        page = self.tabs.tab("exports")
        page.grid_columnconfigure(0,weight=1)
        page.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(page,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",pady=6)
        button(bar,"Exportar Excel",self.export_selected).pack(side="left",padx=4)
        button(bar,"Actualizar",self.refresh_exports).pack(side="left",padx=4)
        self.export_tree = ttk.Treeview(page,columns=("date","path","status"),show="headings")
        for col,label in (("date","Fecha"),("path","Carpeta"),("status","Estado")):
            self.export_tree.heading(col,text=label)
        self.export_tree.grid(row=1,column=0,sticky="nsew")
        self.export_hint = ctk.CTkLabel(page,text="Selecciona un lote para exportarlo.",anchor="w")
        self.export_hint.grid(row=2,column=0,sticky="ew",pady=5)

    def refresh_exports(self):
        self.export_tree.delete(*self.export_tree.get_children())
        rows = query(self.repository,"""SELECT r.* FROM extraction_runs r JOIN run_details d ON d.run_id=r.id
                       ORDER BY r.created_at DESC""")
        for r in rows:
            self.export_tree.insert("","end",iid=r["id"],values=(r["created_at"],r["path"],r["status"]))
        self.export_hint.configure(text="Selecciona un lote para exportarlo." if rows else "Procesa una carpeta en READ FOLDER para crear un lote.")

    def export_selected(self):
        if not self.export_tree.selection():
            return
        rid = self.export_tree.selection()[0]
        path = filedialog.asksaveasfilename(defaultextension=".xlsx",initialfile=datetime.now().strftime("READ_FOLDER_RESULTS_%Y%m%d_%H%M%S.xlsx"),
                                            initialdir=str(legacy.DATA_DIR),
                                            filetypes=[("Excel","*.xlsx")])
        if path:
            def done(result,error):
                if error:
                    messagebox.showerror("Excel",error,parent=self)
                else:
                    self.set_status(f"Excel verificado · {path}")
            self.submit(lambda:export_run(self.repository,rid,path),done)


class BatchWorkspace(ctk.CTkFrame):
    def __init__(self,parent,app):
        super().__init__(parent,fg_color="transparent")
        self.app = app
        self.root = None
        self.destination = None
        self.paths = []
        self.rid = None
        self.page = 0
        self.total = 0
        self.completed = 0
        self.failed = 0
        self.pending = 0
        self.control = BatchControl()
        self.state = "IDLE"
        self.exporting = False
        self.running = False
        self.scanning = False
        self.grid_columnconfigure(0,weight=1)
        self.grid_rowconfigure(3,weight=1)
        source = ctk.CTkFrame(self)
        source.grid(row=0,column=0,sticky="ew",pady=5)
        source.grid_columnconfigure(1,weight=1)
        button(source,"NATIVE / LEGACY",app.compare_engines,width=125).grid(row=2,column=0,padx=5,pady=5)
        button(source,"Carpeta origen",self.choose_source,width=125).grid(row=0,column=0,padx=5,pady=5)
        self.source_label = ctk.CTkLabel(source,text="Selecciona una carpeta",anchor="w")
        self.source_label.grid(row=0,column=1,sticky="ew",padx=5)
        self.recursive = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(source,text="Subcarpetas",variable=self.recursive,command=self.scan).grid(row=0,column=2,padx=5)
        button(source,"Carpeta salida",self.choose_output,width=125).grid(row=1,column=0,padx=5,pady=5)
        self.output_label = ctk.CTkLabel(source,text="Salida automática en cache/runs",anchor="w")
        self.output_label.grid(row=1,column=1,sticky="ew",padx=5)
        actions = ctk.CTkFrame(self,fg_color="transparent")
        actions.grid(row=1,column=0,sticky="ew",pady=4)
        self.controls = {}
        for label,cmd in (("START",self.start),("PAUSE",self.pause),("RESUME",self.resume),
                          ("CANCEL",self.stop),("RENDER EXCEL",self.export),
                          ("Recuperar lote",self.recover),("Revisar",self.review)):
            b = button(actions,label,cmd,width=100)
            b.pack(side="left",padx=3)
            self.controls[label] = b
        prog = ctk.CTkFrame(self,fg_color="transparent")
        prog.grid(row=2,column=0,sticky="ew",pady=4)
        prog.grid_columnconfigure(0,weight=1)
        self.progress = ctk.CTkProgressBar(prog)
        self.progress.grid(row=0,column=0,sticky="ew",pady=3)
        self.progress.set(0)
        self.status = ctk.CTkLabel(prog,text="Selecciona origen y destino. Luego inicia el análisis.",anchor="w")
        self.status.grid(row=1,column=0,sticky="ew")
        self.export_progress = ctk.CTkProgressBar(prog)
        self.export_progress.grid(row=2,column=0,sticky="ew",pady=3)
        self.export_progress.set(0)
        self.export_status = ctk.CTkLabel(prog,text="Excel: disponible al guardar el primer resultado.",anchor="w")
        self.export_status.grid(row=3,column=0,sticky="ew")
        self.update_controls()
        self.tree = ttk.Treeview(self,columns=("doc","format","score","second","gap","status","extract","review"),show="headings")
        for col,label,width in (("doc","Documento",220),("format","Formato",120),("score","Compatibilidad",95),
            ("second","Segundo",110),("gap","Diferencia",75),("status","Clasificación",95),
            ("extract","Extracción",95),("review","Revisar",65)):
            self.tree.heading(col,text=label)
            self.tree.column(col,width=width,minwidth=50)
        self.tree.grid(row=3,column=0,sticky="nsew")
        self.tree.bind("<Double-1>",lambda e:self.review())
        foot = ctk.CTkFrame(self,fg_color="transparent")
        foot.grid(row=4,column=0,sticky="ew",pady=5)
        button(foot,"Anterior",lambda:self.change_page(-1),width=85).pack(side="left",padx=3)
        button(foot,"Siguiente",lambda:self.change_page(1),width=85).pack(side="left",padx=3)
        self.page_label = ctk.CTkLabel(foot,text="Página 1")
        self.page_label.pack(side="left",padx=8)

    def choose_source(self):
        if self.running or self.scanning:
            return
        path = filedialog.askdirectory()
        if path:
            self.root = Path(path).resolve()
            self.source_label.configure(text=str(self.root))
            self.scan()

    def choose_output(self):
        if self.running:
            return
        path = filedialog.askdirectory()
        if path:
            self.destination = Path(path)
            self.output_label.configure(text=path)

    def scan(self):
        if not self.root or self.running or self.scanning:
            return
        root,recursive = self.root,self.recursive.get()
        self.scanning = True
        self.update_controls()
        self.status.configure(text="Buscando PDF…")
        def done(result,error):
            self.scanning = False
            self.update_controls()
            if error:
                self.status.configure(text=f"No se pudo explorar {root}: {error}")
                return
            self.paths,errors = result
            self.status.configure(text=f"{len(self.paths)} PDF encontrados · {len(errors)} errores de acceso"+
                                  (f" · {errors[0]}" if errors else ""))
        self.app.submit(lambda:discover(root,recursive),done)

    def update_controls(self):
        enabled = {
            "START": not self.running and not self.scanning,
            "PAUSE": self.running and self.state == "RUNNING",
            "RESUME": self.state == "PAUSED" or (not self.running and self.state in ("CANCELLED","ERROR")),
            "CANCEL": self.running and self.state in ("RUNNING","PAUSED"),
            "RENDER EXCEL": bool(self.rid and self.completed + self.failed and not self.exporting),
            "Recuperar lote": not self.running,
            "Revisar": bool(self.rid),
        }
        for label, active in enabled.items():
            self.controls[label].configure(state="normal" if active else "disabled")

    def display_state(self):
        self.progress.set((self.completed+self.failed)/max(1,self.total))
        self.status.configure(text=f"{self.state} · {self.completed} completados · "
                                   f"{self.pending} pendientes · {self.failed} fallidos")
        self.update_controls()

    def start(self,resume_id=None):
        if self.running or self.scanning:
            return
        if not resume_id and (not self.root or not self.paths):
            self.status.configure(text="Selecciona una carpeta con archivos PDF.")
            return
        root, paths, dest = self.root, list(self.paths), self.destination
        self.running = True
        self.control = BatchControl()
        self.state = "RUNNING"
        self.page = 0
        self.rid = resume_id
        self.total = len(paths)
        self.completed = self.failed = 0
        self.pending = self.total
        if resume_id:
            self.completed,self.failed,self.pending = batch_counts(self.app.repository,resume_id)
        config = dict(self.app.config_data.get("matching",{}))
        if resume_id:
            saved = query(self.app.repository,"SELECT config_json FROM run_details WHERE run_id=?",(resume_id,))
            config = json.loads(saved[0]["config_json"]).get("matching",{})
        settings = {"matching":config,"recursive":self.recursive.get(),"destination":str(dest) if dest else None}
        self.display_state()
        control = self.control
        def notify(kind,*data):
            self.app.post(("batch",kind,*data))
        def work():
            return run_batch(self.app.repository,root,paths,settings,self.app.config_data,control,notify,resume_id)
        def finished(result,error):
            self.running = False
            if error:
                self.state = "ERROR"
                self.display_state()
                messagebox.showerror("Procesamiento",error,parent=self)
            else:
                self.state = result["status"]
                self.display_state()
                if self.state == "COMPLETED" and self.completed+self.failed and not self.exporting:
                    folder = dest or legacy.DATA_DIR/"runs"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+result["run_id"][:8])
                    try:
                        folder.mkdir(parents=True,exist_ok=True)
                        output = folder/("READ_FOLDER_RESULTS_"+datetime.now().strftime("%Y%m%d_%H%M%S_%f")+".xlsx")
                        self.export_to(output)
                    except OSError as exc:
                        self.export_status.configure(text=f"Excel: {exc}")
                        messagebox.showerror("Excel",str(exc),parent=self)
            self.refresh_page()
        self.app.submit(work,finished)

    def event(self,kind,*data):
        if kind == "started":
            self.rid,self.total = data
            self.refresh_page()
        elif kind == "state":
            self.rid,self.state = data
            self.display_state()
        elif kind == "current":
            self.status.configure(text=f"{self.state} · Leyendo {data[0]} · "
                f"{self.completed} completados · {self.pending} pendientes · {self.failed} fallidos")
        elif kind == "counts":
            self.rid,self.completed,self.failed,self.pending = data
            self.total = self.completed+self.failed+self.pending
            self.display_state()
        elif kind == "export_progress":
            self.export_progress.set(data[0]/100)
        elif kind == "progress":
            self.rid,failed,path = data
            self.failed += int(failed)
            self.completed += int(not failed)
            self.pending = max(0,self.pending-1)
            self.display_state()
            if (self.completed+self.failed)%25 == 0 or not self.pending:
                self.refresh_page()

    def pause(self):
        if self.running and self.state == "RUNNING":
            self.control.pause()
            self.status.configure(text="Pausa solicitada · terminando el documento actual…")

    def stop(self):
        if self.running:
            self.control.cancel()
            self.status.configure(text="Cancelación solicitada · terminando el documento actual…")

    def refresh_page(self):
        self.tree.delete(*self.tree.get_children())
        if not self.rid:
            return
        rows = query(self.app.repository,"""SELECT r.result_json FROM batch_index b JOIN extraction_results r
             ON r.run_id=b.run_id AND r.document_id=b.document_id WHERE b.run_id=?
             ORDER BY b.ordinal LIMIT 100 OFFSET ?""",(self.rid,self.page*100))
        for row in rows:
            item = json.loads(row["result_json"])
            c = item["classification"]
            b,s = c["best"] or {},c["second"] or {}
            review = query(self.app.repository,"""SELECT decision FROM review_feedback WHERE run_id=? AND document_id=?
                           ORDER BY created_at DESC,rowid DESC LIMIT 1""",(self.rid,item["id"]))
            review_text = review[0]["decision"] if review else ("Sí" if item["review_required"] else "No")
            self.tree.insert("","end",iid=item["id"],values=(item["name"],b.get("name",""),b.get("score",""),
                s.get("name",""),c["gap"],c["status"],item["extraction_status"],review_text))
        self.page_label.configure(text=f"Página {self.page+1} · {len(rows)} filas")

    def change_page(self,delta):
        if not self.rid:
            return
        count = query(self.app.repository,"SELECT COUNT(*) n FROM batch_index WHERE run_id=?",(self.rid,))[0]["n"]
        self.page = max(0,min(max(0,(count-1)//100),self.page+delta))
        self.refresh_page()

    def recover(self):
        if self.running:
            return
        rows = query(self.app.repository,"""SELECT id,path,status,created_at FROM extraction_runs
            WHERE id IN (SELECT run_id FROM run_details)
            ORDER BY created_at DESC LIMIT 30""")
        if not rows:
            self.status.configure(text="No hay lotes guardados.")
            return
        rid = simpledialog.askstring("Recuperar lote","ID del lote:\n"+"\n".join(
            f"{r['id']} · {r['status']} · {r['path']}" for r in rows),parent=self)
        row = next((r for r in rows if r["id"]==rid),None)
        if not row:
            return
        if row["status"] in ("RUNNING","PAUSED"):
            if not messagebox.askyesno("Recuperación",
                "¿Confirmas que ninguna otra instancia está procesando este lote?",parent=self):
                return
            finish_run(self.app.repository,rid,"CANCELLED")
            row["status"] = "CANCELLED"
        details = query(self.app.repository,"SELECT config_json FROM run_details WHERE run_id=?",(rid,))
        config = json.loads(details[0]["config_json"])
        self.root = Path(row["path"])
        self.source_label.configure(text=str(self.root))
        self.recursive.set(config.get("recursive",True))
        self.destination = Path(config["destination"]) if config.get("destination") else None
        self.output_label.configure(text=str(self.destination) if self.destination else "Salida automática en cache/runs")
        self.paths = [Path(r["path"]) for r in query(self.app.repository,
                      "SELECT path FROM run_files WHERE run_id=? ORDER BY ordinal",(rid,))]
        self.rid = rid
        self.state = {"COMPLETE":"COMPLETED","FAILED":"ERROR"}.get(row["status"],row["status"])
        self.completed,self.failed,self.pending = batch_counts(self.app.repository,rid)
        self.total = self.completed+self.failed+self.pending
        self.page = 0
        self.display_state()
        self.refresh_page()

    def resume(self):
        if self.running and self.state == "PAUSED":
            self.control.resume()
        elif not self.running and self.rid and self.state in ("CANCELLED","ERROR"):
            if not self.paths:
                self.status.configure(text="Este lote no tiene un manifiesto recuperable.")
                return
            self.start(self.rid)

    def export(self):
        if not self.rid or not self.completed+self.failed:
            self.export_status.configure(text="Excel: no hay resultados guardados para exportar.")
            return
        if self.exporting:
            return
        path = filedialog.asksaveasfilename(defaultextension=".xlsx",
            initialfile=datetime.now().strftime("READ_FOLDER_RESULTS_%Y%m%d_%H%M%S.xlsx"),
            initialdir=str(legacy.DATA_DIR),filetypes=[("Excel","*.xlsx")])
        if path:
            self.export_to(path)

    def export_to(self,path):
        if self.exporting or not self.rid:
            return
        rid = self.rid
        self.exporting = True
        self.export_progress.set(0)
        self.export_status.configure(text="Excel: preparando informe…")
        self.update_controls()
        last = [-1]
        def progress(n,total):
            percent = int(100*n/max(1,total))
            if percent != last[0]:
                last[0] = percent
                self.app.post(("batch","export_progress",percent))
        def done(result,error):
            self.exporting = False
            if error:
                self.export_status.configure(text=f"Excel: {error}")
                messagebox.showerror("Excel",error,parent=self)
            else:
                self.export_progress.set(1)
                self.export_status.configure(text=f"Excel guardado y verificado · {Path(path).resolve()}")
            self.update_controls()
        self.app.submit(lambda:export_run(self.app.repository,rid,path,progress),done)

    def review(self):
        selection = self.tree.selection()
        if not self.rid or not selection:
            return
        rid,did = self.rid,selection[0]
        item = get_item(self.app.repository,rid,did)
        cl = item["classification"]
        win = ctk.CTkToplevel(self.app)
        win.title("Revisión · "+item["name"])
        win.geometry("900x680")
        win.grid_columnconfigure(0,weight=1)
        win.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(win)
        bar.grid(row=0,column=0,sticky="ew",padx=8,pady=8)
        candidates = cl["candidates"]
        names = {f"{c['name']} · {c['score']}":c["id"] for c in candidates}
        choice = ctk.CTkComboBox(bar,values=list(names) or ["Sin candidatos"],width=230,state="readonly")
        choice.pack(side="left",padx=5,pady=5)
        box = ctk.CTkTextbox(win,wrap="word")
        box.grid(row=1,column=0,sticky="nsew",padx=8,pady=5)
        def preview():
            pid = names.get(choice.get())
            profile = next((p for p in run_profiles(self.app.repository,rid) if p["id"]==pid),None)
            lines = [f"Clasificación · {cl['status']} · {cl['reason'] or 'Evidencia suficiente'}","",
                     "FORMATOS CANDIDATOS"]
            for candidate in candidates:
                lines.append(f"{candidate['name']} · compatibilidad {candidate['score']:.2f} · "+
                             f"campos encontrados: {', '.join(candidate['matched']) or 'ninguno'}")
            if item["page_errors"]:
                lines += ["","ERRORES",*item["page_errors"]]
            if profile and item.get("document_ref"):
                doc = stored_document(self.app.repository,item["document_ref"],item["path"])
                lines += ["",f"VISTA PREVIA · {profile['name']}"]
                for field in ExtractionEngine().extract(doc,profile):
                    lines.append(f"{field['field']} · {field['status']} · {field['value'] or field['reason']}")
                    for c in field["candidates"][:5]:
                        lines.append(f"  Página {c['page']} · {c['evidence']}")
            box.delete("1.0","end")
            box.insert("1.0","\n".join(lines))
        choice.configure(command=lambda _:preview())
        def raw_evidence():
            self.app.show_text("Evidencia completa",json.dumps(item,ensure_ascii=False,indent=2))
        def decide(decision):
            pid = names.get(choice.get()) if decision=="CONFIRM" else None
            if decision=="CONFIRM" and pid is None:
                return
            note = simpledialog.askstring("Revisión","Nota opcional",parent=win) or ""
            try:
                if pid:
                    p = next(p for p in run_profiles(self.app.repository,rid) if p["id"]==pid)
                    doc = stored_document(self.app.repository,item["document_ref"],item["path"])
                    note = dump({"note":note,"profile_id":pid,"version":p["version"],
                                 "extraction":ExtractionEngine().extract(doc,p)})
                feedback(self.app.repository,rid,did,decision,pid,note)
                self.app.set_status("Decisión de revisión guardada.")
                self.refresh_page()
                win.destroy()
            except Exception as exc:
                messagebox.showerror("Revisión",str(exc),parent=win)
        def open_pdf():
            if not Path(item["path"]).is_file():
                messagebox.showwarning("PDF","El archivo original ya no está disponible.",parent=win)
                return
            self.app.tabs.set("DOCUMENT WORKSPACE")
            self.app.viewer.open_pdf(item["path"])
            win.destroy()
        def confirm_field():
            pid = names.get(choice.get())
            if not pid or not item.get("document_ref"):
                return
            profile = next((p for p in models(self.app.repository,True) if p["id"]==pid),None)
            if not profile:
                messagebox.showerror("Ejemplo","El formato ya no existe.",parent=win)
                return
            fields = {f["name"]:f["id"] for f in profile["fields"]}
            name = simpledialog.askstring("Campo","Campo confirmado:\n"+"\n".join(fields),parent=win)
            page = simpledialog.askinteger("Página","Número de página",minvalue=1,parent=win) if name in fields else None
            value = simpledialog.askstring("Valor","Valor exacto confirmado",parent=win) if page else None
            if value:
                try:
                    doc = stored_document(self.app.repository,item["document_ref"],item["path"])
                    confirm_example(self.app.repository,fields[name],doc,page,value)
                    messagebox.showinfo("Ejemplo","Ejemplo confirmado guardado.",parent=win)
                except Exception as exc:
                    messagebox.showerror("Ejemplo",str(exc),parent=win)
        for label,cmd in (("Comparar",preview),("Abrir PDF",open_pdf),("Confirmar",lambda:decide("CONFIRM")),
                          ("Rechazar",lambda:decide("REJECT")),("UNKNOWN",lambda:decide("UNKNOWN")),
                          ("Confirmar campo",confirm_field),("Detalles",raw_evidence)):
            button(bar,label,cmd,width=90).pack(side="left",padx=2)
        preview()


def run():
    app = App12()
    app.mainloop()
