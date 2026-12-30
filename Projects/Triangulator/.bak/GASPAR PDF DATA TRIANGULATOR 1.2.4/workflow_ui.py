"""CustomTkinter integration for the existing application."""
import json
import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk
from learning import (AnchorInferenceEngine, DocumentReader, ExcelReportExporter, ExtractionEngine,
    FormatMatchingEngine, RuleStore, confirm_example, discover, load_formats, migrate,
    process_file, query, save_run, uid, validate_independently, write)


class WorkflowMixin:
    def _init_workflow(self):
        migrate(self.repository)
        self.learning_reader = DocumentReader(self.config_data)
        self.batch_events = queue.Queue()
        self.batch_cancel = threading.Event()
        self.batch_thread = None
        self.batch_results = []
        self.batch_error_count = 0
        self.batch_folder = None
        self.batch_output = None
        self.highlight_document = None

    def _build_anchor_controls(self, parent):
        for label, cmd in (("GENERATE ANCHORS AUTOMATICALLY",self.anchor_window),
                           ("REGLAS Y CAMPOS",self.rule_window),
                           ("VALIDACIÓN INDEPENDIENTE",self.independent_validation)):
            ctk.CTkButton(parent,text=label,command=cmd,width=180).pack(side="left",padx=3,pady=5)

    def _triangulate_document(self, document, profile=None):
        if profile is None:
            profile = next(p for p in load_formats(self.repository) if p["id"]==self.current_profile_id)
        results = ExtractionEngine().extract(document.detail,profile)
        row = {"DOCUMENTO":document.path.name}
        row.update({r["field"]:json.dumps(r["value"],ensure_ascii=False) if isinstance(r["value"],list)
                    else (r["value"] or "") for r in results})
        row["DIAGNÓSTICOS"] = json.dumps([{k:r[k] for k in ("field","status","reason","candidate_count")}
                                         for r in results],ensure_ascii=False)
        return row

    def _record_highlight(self, field_id, selected, offset, displayed):
        if not self.current_document or displayed != self.current_document.text:
            raise ValueError("Carga el texto del PDF sin editarlo para guardar su evidencia.")
        path = self.current_document.path
        doc = self.current_document.detail
        if doc is None:
            raise ValueError("Vuelve a abrir el PDF para capturar su evidencia.")
        import re
        markers = list(re.finditer(r"^========== PÁGINA (\d+) ==========\n", displayed[:offset],re.M))
        if not markers:
            raise ValueError("No se pudo identificar la página de la selección.")
        page_number = int(markers[-1].group(1))
        page = next(p for p in doc.pages if p.number==page_number)
        relative = offset-markers[-1].end()
        leading = len(page.text)-len(page.text.lstrip())
        pos = relative+leading
        if page.text[pos:pos+len(selected)] != selected:
            raise ValueError("El texto cambió al extraerlo. Vuelve a abrir el PDF y selecciona el valor.")
        confirm_example(self.repository,field_id,doc,page_number,selected,pos)

    def _field_choices(self):
        if not self.require_profile():
            return []
        return self.repository.get_fields(self.current_profile_id)

    def anchor_window(self):
        fields = self._field_choices()
        if not fields:
            return
        win = ctk.CTkToplevel(self)
        win.title("Anclas y evidencia")
        win.geometry("940x620")
        win.grid_columnconfigure(1,weight=1)
        win.grid_rowconfigure(1,weight=1)
        field_map = {f["name"]:f["id"] for f in fields}
        selected = tk.StringVar(value=fields[0]["name"])
        ctk.CTkOptionMenu(win,values=list(field_map),variable=selected).grid(row=0,column=0,padx=8,pady=8)
        tree = ttk.Treeview(win,columns=("text","direction","score","count","state"),show="headings",height=10)
        for col,label,width in (("text","Ancla",290),("direction","Dirección",90),("score","Consistencia",100),
                                ("count","Ejemplos",80),("state","Estado",100)):
            tree.heading(col,text=label)
            tree.column(col,width=width,stretch=col=="text")
        tree.grid(row=1,column=0,columnspan=2,sticky="nsew",padx=8,pady=5)
        evidence = ctk.CTkTextbox(win,height=170,wrap="word")
        evidence.grid(row=2,column=0,columnspan=2,sticky="ew",padx=8,pady=5)
        controls = ctk.CTkFrame(win)
        controls.grid(row=3,column=0,columnspan=2,sticky="ew",padx=8,pady=8)
        engine = AnchorInferenceEngine(self.repository,self.config_data.get("anchor_context_window",160))
        rows = {}
        def refresh(*_):
            nonlocal rows
            tree.delete(*tree.get_children())
            rows = {a["id"]:a for a in query(self.repository,
                "SELECT * FROM anchors WHERE field_id=? ORDER BY state,score DESC",(field_map[selected.get()],))}
            for aid,a in rows.items():
                tree.insert("","end",iid=aid,values=(a["text"],a["direction"],a["score"],
                    len(json.loads(a["evidence_json"])),a["state"]))
            evidence.delete("1.0","end")
        def show(_=None):
            evidence.delete("1.0","end")
            if tree.selection():
                a = rows[tree.selection()[0]]
                evidence.insert("1.0",json.dumps(json.loads(a["evidence_json"]),ensure_ascii=False,indent=2))
        def generate():
            engine.generate(field_map[selected.get()])
            refresh()
        def decide(state):
            if tree.selection():
                engine.decide(tree.selection()[0],state)
                refresh()
        def edit():
            if not tree.selection():
                return
            a = rows[tree.selection()[0]]
            phrase = simpledialog.askstring("Editar ancla","Texto del ancla",initialvalue=a["text"],parent=win)
            if phrase is None:
                return
            direction = simpledialog.askstring("Dirección","AFTER o BEFORE",initialvalue=a["direction"],parent=win)
            if direction:
                try:
                    engine.edit(a["id"],phrase,direction.upper())
                    refresh()
                except ValueError as exc:
                    messagebox.showerror("Ancla",str(exc),parent=win)
        for label,cmd in (("Generar / regenerar",generate),("Aceptar",lambda:decide("ACTIVE")),
                          ("Rechazar",lambda:decide("REJECTED")),("Editar",edit),
                          ("Deshabilitar",lambda:decide("DISABLED"))):
            ctk.CTkButton(controls,text=label,command=cmd,width=130).pack(side="left",padx=4,pady=5)
        selected.trace_add("write",refresh)
        tree.bind("<<TreeviewSelect>>",show)
        refresh()
        generate()

    def rule_window(self):
        fields = self._field_choices()
        if not fields:
            return
        win = ctk.CTkToplevel(self)
        win.title("Reglas y configuración de campos")
        win.geometry("760x590")
        names = {f["name"]:f["id"] for f in fields}
        selected = tk.StringVar(value=fields[0]["name"])
        ctk.CTkOptionMenu(win,values=list(names),variable=selected).pack(padx=8,pady=8)
        opts = ctk.CTkFrame(win)
        opts.pack(fill="x",padx=8)
        cardinality = tk.StringVar(value="SINGLE")
        required = tk.BooleanVar()
        ctk.CTkOptionMenu(opts,values=["SINGLE","MULTIPLE"],variable=cardinality).pack(side="left",padx=5,pady=5)
        ctk.CTkCheckBox(opts,text="Obligatorio",variable=required).pack(side="left",padx=5)
        listing = tk.Listbox(win,height=8)
        listing.pack(fill="both",expand=True,padx=8,pady=6)
        strategy = tk.StringVar(value="REGEX")
        ctk.CTkOptionMenu(win,values=list(RuleStore.STRATEGIES),variable=strategy).pack(pady=4)
        ctk.CTkLabel(win,text='Configuración JSON (REGEX {"pattern":"..."}, CONTEXT {"anchor":"...","direction":"AFTER"},\nPOSITION {"page":1,"start":0,"end":5}, SPATIAL {"page":1,"box":[0,0,100,100]}, MULTI_EXAMPLE {})').pack()
        config = ctk.CTkTextbox(win,height=90)
        config.pack(fill="x",padx=8,pady=4)
        config.insert("1.0",'{"pattern": ""}')
        ids = []
        def refresh(*_):
            fid = names[selected.get()]
            opt = query(self.repository,"SELECT * FROM field_options WHERE field_id=?",(fid,))
            cardinality.set(opt[0]["cardinality"] if opt else "SINGLE")
            required.set(bool(opt and opt[0]["required"]))
            rules = query(self.repository,"SELECT * FROM extraction_rules WHERE field_id=? ORDER BY created_at",(fid,))
            ids[:] = [r["id"] for r in rules]
            listing.delete(0,"end")
            for r in rules:
                listing.insert("end",f'{r["strategy"]} v{r["version"]} | {"Activo" if r["active"] else "Inactivo"} | {r["config_json"]}')
        def save_options():
            write(self.repository,"INSERT OR REPLACE INTO field_options VALUES(?,?,?)",
                  (names[selected.get()],cardinality.get(),int(required.get())))
        def save_rule(edit=False):
            rid = ids[listing.curselection()[0]] if edit and listing.curselection() else None
            if edit and not rid:
                return
            try:
                RuleStore(self.repository).save(names[selected.get()],strategy.get(),json.loads(config.get("1.0","end")),rid)
                refresh()
            except Exception as exc:
                messagebox.showerror("Regla",str(exc),parent=win)
        def edit_selected(_=None):
            if listing.curselection():
                r = query(self.repository,"SELECT * FROM extraction_rules WHERE id=?",(ids[listing.curselection()[0]],))[0]
                strategy.set(r["strategy"])
                config.delete("1.0","end")
                config.insert("1.0",r["config_json"])
        def toggle():
            if listing.curselection():
                write(self.repository,"UPDATE extraction_rules SET active=1-active WHERE id=?",(ids[listing.curselection()[0]],))
                refresh()
        buttons = ctk.CTkFrame(win)
        buttons.pack(fill="x",padx=8,pady=8)
        for label,cmd in (("Guardar campo",save_options),("Nueva regla",lambda:save_rule(False)),
                          ("Nueva versión",lambda:save_rule(True)),("Activar / desactivar",toggle)):
            ctk.CTkButton(buttons,text=label,command=cmd,width=135).pack(side="left",padx=3,pady=5)
        listing.bind("<<ListboxSelect>>",edit_selected)
        selected.trace_add("write",refresh)
        refresh()

    def independent_validation(self):
        if not self.require_profile():
            return
        filename = filedialog.askopenfilename(filetypes=[("PDF","*.pdf")])
        if not filename:
            return
        try:
            doc = self.learning_reader.read(filename)
            profile = next(p for p in load_formats(self.repository) if p["id"]==self.current_profile_id)
            expected = {}
            for f in profile["fields"]:
                value = simpledialog.askstring("Referencia independiente",f"Valor confirmado de {f['name']} (vacío omite):",parent=self)
                if value is None:
                    return
                if value.strip():
                    expected[f["name"]] = json.loads(value) if f["cardinality"]=="MULTIPLE" else value
            metrics = validate_independently(self.repository,profile,doc,expected)
            messagebox.showinfo("Validación independiente",json.dumps(metrics,ensure_ascii=False,indent=2),parent=self)
        except Exception as exc:
            messagebox.showerror("Validación",str(exc),parent=self)

    def _build_folder_tab(self):
        tab = self.tabs.tab("READ FOLDER")
        tab.grid_columnconfigure(0,weight=1)
        tab.grid_rowconfigure(3,weight=1)
        source = ctk.CTkFrame(tab)
        source.grid(row=0,column=0,sticky="ew",padx=8,pady=8)
        source.grid_columnconfigure(1,weight=1)
        ctk.CTkButton(source,text="Seleccionar carpeta",command=self.select_batch_folder).grid(row=0,column=0,padx=6,pady=6)
        self.folder_label = ctk.CTkLabel(source,text="Sin carpeta",anchor="w")
        self.folder_label.grid(row=0,column=1,sticky="ew",padx=6)
        self.recursive = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(source,text="Incluir subcarpetas",variable=self.recursive,
                        command=self.scan_batch).grid(row=0,column=2,padx=8)
        self.discovery_label = ctk.CTkLabel(source,text="0 PDF",anchor="w")
        self.discovery_label.grid(row=1,column=0,columnspan=3,sticky="w",padx=8,pady=4)
        bar = ctk.CTkFrame(tab)
        bar.grid(row=1,column=0,sticky="ew",padx=8,pady=4)
        for label,cmd in (("READ FOLDER",self.start_batch),("Pausar / continuar",self.pause_batch),
                          ("Cancelar",self.cancel_batch),("Exportar Excel",self.export_batch),
                          ("Abrir salida",self.open_batch_output),("Ver informe",self.view_batch_report),
                          ("Confirmar ejemplo",self.correct_batch)):
            ctk.CTkButton(bar,text=label,command=cmd,width=120).pack(side="left",padx=3,pady=6)
        progress = ctk.CTkFrame(tab)
        progress.grid(row=2,column=0,sticky="ew",padx=8,pady=4)
        progress.grid_columnconfigure(0,weight=1)
        self.batch_progress = ctk.CTkProgressBar(progress)
        self.batch_progress.grid(row=0,column=0,sticky="ew",padx=8,pady=5)
        self.batch_progress.set(0)
        self.batch_status = ctk.CTkLabel(progress,text="LISTO",anchor="w")
        self.batch_status.grid(row=1,column=0,sticky="ew",padx=8,pady=4)
        frame = ctk.CTkFrame(tab)
        frame.grid(row=3,column=0,sticky="nsew",padx=8,pady=8)
        frame.grid_columnconfigure(0,weight=1)
        frame.grid_rowconfigure(0,weight=1)
        cols = ("name","best","score","second","status")
        self.batch_tree = ttk.Treeview(frame,columns=cols,show="headings")
        for col,title,width in zip(cols,("Documento","Mejor formato","Compatibilidad","Segundo","Estado"),(350,180,110,180,100)):
            self.batch_tree.heading(col,text=title)
            self.batch_tree.column(col,width=width)
        self.batch_tree.grid(row=0,column=0,sticky="nsew")
        scrollbar = ttk.Scrollbar(frame,orient="vertical",command=self.batch_tree.yview)
        scrollbar.grid(row=0,column=1,sticky="ns")
        self.batch_tree.configure(yscrollcommand=scrollbar.set)
        self.batch_tree.bind("<Double-1>",lambda e:self.view_batch_report())
        self.batch_paths = []
        self.batch_pause = threading.Event()
        self.batch_pause.set()

    def select_batch_folder(self):
        if self.batch_thread and self.batch_thread.is_alive():
            return
        folder = filedialog.askdirectory()
        if folder:
            self.batch_folder = Path(folder)
            self.folder_label.configure(text=folder)
            self.scan_batch()

    def scan_batch(self):
        if not self.batch_folder or (self.batch_thread and self.batch_thread.is_alive()):
            return
        # Discovery also runs off the UI thread.
        root, recursive = self.batch_folder,self.recursive.get()
        self.batch_paths = []
        self.discovery_label.configure(text="Buscando PDF…")
        def scan():
            try:
                paths,errors = discover(root,recursive)
                self.batch_events.put(("discovered",(root,paths,errors)))
            except Exception as exc:
                self.batch_events.put(("scan_error",str(exc)))
        threading.Thread(target=scan,daemon=True).start()
        self.after(100,self.poll_batch)

    def start_batch(self):
        if self.batch_thread and self.batch_thread.is_alive():
            return
        if not self.batch_folder or not self.batch_paths:
            messagebox.showinfo("READ FOLDER","Selecciona una carpeta con archivos PDF.")
            return
        try:
            formats = load_formats(self.repository)
            matcher = FormatMatchingEngine(self.config_data.get("matching",{}))
        except Exception as exc:
            messagebox.showerror("Formatos",str(exc))
            return
        paths,root = list(self.batch_paths),self.batch_folder
        self.batch_results = []
        self.batch_error_count = 0
        self.batch_tree.delete(*self.batch_tree.get_children())
        self.batch_cancel.clear()
        self.batch_pause.set()
        self.batch_output = None
        def run():
            results = []
            try:
                for path in paths:
                    while not self.batch_pause.wait(0.2):
                        if self.batch_cancel.is_set():
                            break
                    if self.batch_cancel.is_set():
                        break
                    self.batch_events.put(("current",str(path)))
                    try:
                        result = process_file(path,root,formats,matcher,self.learning_reader,self.batch_cancel)
                    except InterruptedError:
                        break
                    results.append(result)
                    self.batch_events.put(("result",result))
                state = "CANCELLED" if self.batch_cancel.is_set() else "COMPLETE"
                save_run(self.repository,uid(),root,results,state)
                self.batch_events.put(("done",state))
            except Exception as exc:
                self.batch_events.put(("error",str(exc)))
        self.batch_thread = threading.Thread(target=run,daemon=True)
        self.batch_thread.start()
        self.after(100,self.poll_batch)

    def poll_batch(self):
        for _ in range(100):
            try:
                kind,data = self.batch_events.get_nowait()
            except queue.Empty:
                break
            if kind=="discovered":
                root,paths,errors = data
                if root == self.batch_folder:
                    self.batch_paths = paths
                    self.discovery_label.configure(text=f"{len(paths)} PDF | {len(errors)} errores de acceso")
                    if errors:
                        self.set_status("; ".join(errors)[:300])
            elif kind=="scan_error":
                self.discovery_label.configure(text=data)
            elif kind=="current":
                self.batch_status.configure(text=f"Leyendo {data}")
            elif kind=="result":
                self.batch_results.append(data)
                cl = data["classification"]
                b,s = cl["best"] or {},cl["second"] or {}
                self.batch_tree.insert("","end",iid=data["id"],values=(data["name"],b.get("name",""),
                    b.get("score",""),s.get("name",""),cl["status"]))
                n = len(self.batch_results)
                self.batch_error_count += int(data["processing"]=="ERROR")
                self.batch_progress.set(n/max(1,len(self.batch_paths)))
                self.batch_status.configure(text=f"{n}/{len(self.batch_paths)} procesados | {self.batch_error_count} errores | {data['name']}")
            elif kind=="done":
                self.batch_status.configure(text=f"{data} | {len(self.batch_results)} documentos")
            elif kind=="error":
                self.batch_status.configure(text=f"Error: {data}")
            elif kind=="export_done":
                self.batch_output = Path(data).parent
                self.batch_status.configure(text=f"Informe guardado: {data}")
        if (self.batch_thread and self.batch_thread.is_alive()) or not self.batch_events.empty():
            self.after(150,self.poll_batch)
        elif self.batch_folder and not self.batch_paths and self.discovery_label.cget("text")=="Buscando PDF…":
            self.after(150,self.poll_batch)

    def pause_batch(self):
        if self.batch_thread and self.batch_thread.is_alive():
            if self.batch_pause.is_set():
                self.batch_pause.clear()
                self.batch_status.configure(text="Pausa al terminar el documento actual")
            else:
                self.batch_pause.set()

    def cancel_batch(self):
        self.batch_cancel.set()
        self.batch_pause.set()

    def export_batch(self):
        if self.batch_thread and self.batch_thread.is_alive():
            messagebox.showinfo("Excel","Espera a que termine el procesamiento.")
            return
        if not self.batch_results:
            return
        filename = filedialog.asksaveasfilename(defaultextension=".xlsx",initialfile="READ_FOLDER_RESULTS.xlsx",
                                               filetypes=[("Excel","*.xlsx")])
        if not filename:
            return
        results = list(self.batch_results)
        def export():
            try:
                ExcelReportExporter().export(filename,results)
                self.batch_events.put(("export_done",filename))
            except Exception as exc:
                self.batch_events.put(("error",f"Excel: {exc}"))
        self.batch_status.configure(text="Exportando Excel…")
        self.batch_thread = threading.Thread(target=export,daemon=True)
        self.batch_thread.start()
        self.after(100,self.poll_batch)

    def open_batch_output(self):
        if self.batch_output:
            os.startfile(str(self.batch_output))
        else:
            messagebox.showinfo("Salida","Exporta primero el informe Excel.")

    def _selected_batch(self):
        selected = self.batch_tree.selection()
        return next((r for r in self.batch_results if selected and r["id"]==selected[0]),None)

    def view_batch_report(self):
        item = self._selected_batch()
        if not item:
            return
        win = ctk.CTkToplevel(self)
        win.title("Informe de procesamiento")
        win.geometry("850x650")
        box = ctk.CTkTextbox(win,wrap="word")
        box.pack(fill="both",expand=True,padx=8,pady=8)
        box.insert("1.0",json.dumps(item,ensure_ascii=False,indent=2))
        box.configure(state="disabled")

    def correct_batch(self):
        item = self._selected_batch()
        if not item:
            return
        profiles = load_formats(self.repository)
        if not profiles:
            return
        names = {p["name"]:p for p in profiles}
        name = simpledialog.askstring("Formato confirmado","Nombre del formato:\n"+ "\n".join(names),parent=self)
        if name not in names:
            return
        fields = {f["name"]:f["id"] for f in names[name]["fields"]}
        field_name = simpledialog.askstring("Campo confirmado","Nombre del campo:\n"+"\n".join(fields),parent=self)
        if field_name not in fields:
            return
        page = simpledialog.askinteger("Página","Número de página",minvalue=1,parent=self)
        value = simpledialog.askstring("Valor confirmado","Texto exacto del documento",parent=self) if page else None
        if value is None:
            return
        try:
            doc = self.learning_reader.read(item["path"])
            confirm_example(self.repository,fields[field_name],doc,page,value,split="TRAIN")
            messagebox.showinfo("Ejemplo","Ejemplo confirmado guardado. Regenera las sugerencias y valida con otro documento.")
        except Exception as exc:
            messagebox.showerror("Ejemplo",str(exc))
