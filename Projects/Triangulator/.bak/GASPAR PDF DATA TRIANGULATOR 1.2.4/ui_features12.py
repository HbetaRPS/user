"""Desktop controls for OCR, training provenance and extraction testing."""
import csv
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk

from learning import DocumentReader, confirm_example, dump, query
from training12 import (STATUSES, associated_rules, decide_proposal, documents, map_fields, propose_updates,
                        save_reprocess, set_status)
from field_test12 import COLUMNS, export_csv, run_field_tests
from ocr12 import PRIMARY, detect, recognize


def grid_table(parent, columns):
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    frame.grid_columnconfigure(0, weight=1)
    frame.grid_rowconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended")
    for col in columns:
        tree.heading(col, text=col)
        tree.column(col, width=150, minwidth=90, stretch=False)
    tree.grid(row=0,column=0,sticky="nsew")
    y = ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
    x = ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
    y.grid(row=0,column=1,sticky="ns")
    x.grid(row=1,column=0,sticky="ew")
    tree.configure(yscrollcommand=y.set,xscrollcommand=x.set)
    tree.tag_configure("bad",foreground="#C4473D")
    tree.tag_configure("ambiguous",foreground="#B07817")
    return frame, tree


class FeaturesMixin:
    def save_ocr_config(self, path):
        import os
        config = dict(self.config_data, tesseract_path=path)
        temp = self.config_path().with_suffix(".tmp")
        temp.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
        os.replace(temp,self.config_path())
        self.config_data.update(config)

    def config_path(self):
        import triangulator as legacy
        return legacy.CONFIG_PATH

    def ocr_settings(self):
        win = ctk.CTkToplevel(self)
        win.title("OCR · Configuración de Tesseract")
        win.geometry("720x390")
        win.grid_columnconfigure(0,weight=1)
        ctk.CTkLabel(win,text="TESSERACT EXECUTABLE PATH").grid(row=0,column=0,sticky="w",padx=12,pady=6)
        entry = ctk.CTkEntry(win)
        entry.insert(0,self.config_data.get("tesseract_path") or PRIMARY)
        entry.grid(row=1,column=0,sticky="ew",padx=12)
        def browse():
            path = filedialog.askopenfilename(filetypes=[("Tesseract","tesseract.exe"),("Todos","*.*")],parent=win)
            if path:
                entry.delete(0,"end")
                entry.insert(0,path)
        ctk.CTkButton(win,text="Buscar",command=browse,width=90).grid(row=1,column=1,padx=8)
        detail = ctk.CTkTextbox(win,height=180)
        detail.grid(row=2,column=0,columnspan=2,sticky="nsew",padx=12,pady=10)
        win.grid_rowconfigure(2,weight=1)
        bar = ctk.CTkFrame(win,fg_color="transparent")
        bar.grid(row=3,column=0,columnspan=2,sticky="w",padx=12,pady=8)
        def inspect():
            cfg = dict(self.config_data,tesseract_path=entry.get().strip())
            detail.delete("1.0","end")
            detail.insert("1.0","Detectando…")
            def done(info,error):
                if not win.winfo_exists():
                    return
                detail.delete("1.0","end")
                detail.insert("1.0",error or (f"Ruta detectada · {info['path'] or '—'}\n"
                    f"DETECTED VERSION · {info['version'] or '—'}\n"
                    f"AVAILABLE LANGUAGES · {', '.join(info['languages']) or '—'}\n"
                    f"Idioma seleccionado · {info['selected'] or '—'}\n"
                    f"OCR STATUS · {info['status']}\n{info['detail']}"))
            self.submit(lambda:detect(cfg,refresh=True),done)
        def save():
            try:
                self.save_ocr_config(entry.get().strip() or PRIMARY)
                inspect()
                self.set_status("Configuración OCR guardada.")
            except OSError as exc:
                messagebox.showerror("OCR",str(exc),parent=win)
        for label,cmd in (("Detectar",inspect),("Guardar",save),
                          ("TEST OCR",lambda:self.test_ocr(dict(self.config_data,tesseract_path=entry.get().strip() or PRIMARY)))):
            ctk.CTkButton(bar,text=label,command=cmd,width=110).pack(side="left",padx=4)
        inspect()

    def training_manager(self):
        profile = self.profile_model()
        if not profile:
            return
        pid = profile["id"]
        win = ctk.CTkToplevel(self)
        win.title("TRAINING DOCUMENTS · "+profile["name"])
        win.geometry("1050x570")
        win.grid_columnconfigure(0,weight=1)
        win.grid_rowconfigure(1,weight=1)
        bar = ctk.CTkFrame(win,fg_color="transparent")
        bar.grid(row=0,column=0,sticky="ew",padx=8,pady=5)
        frame,tree = grid_table(win,("PDF","FORMAT","DOCUMENT ID","ADDED","STATUS","FIELDS","RULES","VALIDATION","LAST PROCESSING"))
        frame.grid(row=1,column=0,sticky="nsew",padx=8)
        detail = ctk.CTkTextbox(win,height=100)
        detail.grid(row=2,column=0,sticky="ew",padx=8,pady=5)
        records = {}
        def refresh():
            tree.delete(*tree.get_children())
            records.clear()
            for r in documents(self.repository,pid):
                did = r["document_id"]
                records[did] = r
                tree.insert("","end",iid=did,values=(r["name"],profile["name"],did,r["added_at"],r["status"],
                    ", ".join(f["name"] for f in r["fields"]),
                    ", ".join(f"{v['strategy']} {v['rule_id']} v{v['version']}" for v in r["rules"]),
                    "VALIDATED" if r["validations"] else "—",r["last_processed"]))
        def selected():
            return records.get(tree.selection()[0]) if tree.selection() else None
        def evidence(_=None):
            r = selected()
            if r:
                detail.delete("1.0","end")
                detail.insert("1.0",dump(r))
        tree.bind("<<TreeviewSelect>>",evidence)
        def add():
            path = filedialog.askopenfilename(filetypes=[("PDF","*.pdf")],parent=win)
            if not path:
                return
            def loaded(doc,error):
                if error:
                    messagebox.showerror("PDF",error,parent=win)
                    return
                if not win.winfo_exists():
                    return
                field_names = {f["name"]:f["id"] for f in profile["fields"]}
                name = simpledialog.askstring("Añadir evidencia","Campo:\n"+"\n".join(field_names),parent=win)
                if name not in field_names:
                    return
                page = simpledialog.askinteger("Evidencia","Página",minvalue=1,maxvalue=len(doc.pages),parent=win)
                value = simpledialog.askstring("Evidencia","Valor exacto visible en la página",parent=win) if page else None
                if value:
                    try:
                        confirm_example(self.repository,field_names[name],doc,page,value)
                        refresh()
                    except Exception as exc:
                        messagebox.showerror("Evidencia",str(exc),parent=win)
            self.submit(lambda:DocumentReader(self.config_data).read(path),loaded)
        def status():
            r = selected()
            if r:
                s = simpledialog.askstring("Estado","Estado:\n"+"\n".join(STATUSES),parent=win)
                if s:
                    try:
                        set_status(self.repository,pid,r["document_id"],s)
                        refresh()
                    except ValueError as exc:
                        messagebox.showerror("Estado",str(exc),parent=win)
        def remove():
            r = selected()
            if r and messagebox.askyesno("Entrenamiento","¿Excluir este PDF del entrenamiento?",parent=win):
                set_status(self.repository,pid,r["document_id"],"REJECTED")
                refresh()
        def reprocess():
            r = selected()
            if not r:
                return
            def done(doc,error):
                if error or doc.fingerprint != query(self.repository,"SELECT fingerprint FROM documents WHERE id=?",
                                                      (r["document_id"],))[0]["fingerprint"]:
                    messagebox.showerror("Reprocesar",error or "El PDF cambió. Añádelo como documento nuevo.",parent=win)
                    return
                try:
                    from core12 import models
                    current = next(p for p in models(self.repository,True) if p["id"] == pid)
                    result = save_reprocess(self.repository,current,r["document_id"],doc)
                    refresh()
                    self.show_text("Reprocesamiento · "+r["name"],dump(result))
                except Exception as exc:
                    messagebox.showerror("Reprocesar",str(exc),parent=win)
            self.submit(lambda:DocumentReader(self.config_data).read(r["path"]),done)
        def view():
            r = selected()
            if r:
                self.tabs.set("DOCUMENT WORKSPACE")
                self.viewer.open_pdf(r["path"])
        def rules():
            r = selected()
            if r:
                rows = associated_rules(self.repository,pid,r["document_id"])
                self.show_text("Reglas asociadas",dump(rows) if rows else
                               "No hay vínculos de versión registrados para este PDF.")
        for label,cmd in (("ADD TRAINING PDF",add),("REMOVE FROM TRAINING",remove),("REPROCESS DOCUMENT",reprocess),
                          ("UPDATE TRAINING",lambda:self.review_proposals(profile)),("REVIEW EVIDENCE",evidence),
                          ("VIEW PDF",view),("VIEW ASSOCIATED RULES",rules),("Cambiar estado",status)):
            ctk.CTkButton(bar,text=label,command=cmd,width=110,font=("Segoe UI",9)).pack(side="left",padx=2)
        refresh()

    def review_proposals(self, profile):
        from core12 import models
        profile = next((p for p in models(self.repository,True) if p["id"] == profile["id"]),None)
        if not profile:
            return
        try:
            proposals = propose_updates(self.repository,profile)
        except Exception as exc:
            messagebox.showerror("Propuestas",str(exc),parent=self)
            return
        win = ctk.CTkToplevel(self)
        win.title("Rule update proposals · "+profile["name"])
        win.geometry("850x530")
        win.grid_columnconfigure(0,weight=1)
        win.grid_rowconfigure(0,weight=1)
        frame,tree = grid_table(win,("FIELD","STRATEGY","BASE VERSION","STATE"))
        frame.grid(row=0,column=0,sticky="nsew",padx=8,pady=8)
        detail = ctk.CTkTextbox(win,height=180)
        detail.grid(row=1,column=0,sticky="ew",padx=8)
        lookup = {p["id"]:p for p in proposals}
        for p in proposals:
            tree.insert("","end",iid=p["id"],values=(p["field_name"],p["strategy"],p["base_version"],p["state"]))
        def show(_=None):
            if tree.selection():
                p = lookup[tree.selection()[0]]
                detail.delete("1.0","end")
                detail.insert("1.0",dump({"CURRENT":json.loads(p["previous_json"]),
                    "PROPOSED":json.loads(p["config_json"]),"EVIDENCE":json.loads(p["evidence_json"])}))
        tree.bind("<<TreeviewSelect>>",show)
        def decide(accept):
            if tree.selection():
                pid = tree.selection()[0]
                try:
                    decide_proposal(self.repository,pid,accept)
                    lookup[pid]["state"] = "ACCEPTED" if accept else "REJECTED"
                    tree.item(pid,values=(lookup[pid]["field_name"],lookup[pid]["strategy"],
                              lookup[pid]["base_version"],lookup[pid]["state"]))
                    self.refresh_learning()
                except Exception as exc:
                    messagebox.showerror("Propuesta",str(exc),parent=win)
        bar = ctk.CTkFrame(win,fg_color="transparent")
        bar.grid(row=2,column=0,sticky="w",padx=8,pady=8)
        def validate():
            self.select_profile(profile["id"])
            self.start_validation()
        for label,cmd in (("Aceptar en borrador",lambda:decide(True)),("Rechazar",lambda:decide(False)),
                          ("Validar borrador",validate)):
            ctk.CTkButton(bar,text=label,command=cmd,width=150).pack(side="left",padx=4)

    def field_preview(self, all_fields=False):
        p = self.profile_model()
        if not p or not p["fields"]:
            return
        ids = None
        if not all_fields:
            name = simpledialog.askstring("Probar campo","Campo:\n"+"\n".join(f["name"] for f in p["fields"]),parent=self)
            f = next((f for f in p["fields"] if f["name"] == name),None)
            if not f:
                return
            ids = [f["id"]]
        paths = filedialog.askopenfilenames(filetypes=[("PDF","*.pdf")],parent=self)
        if not paths:
            return
        def done(result,error):
            if error:
                messagebox.showerror("Prueba",error,parent=self)
                return
            _,rows,summary = result
            win = ctk.CTkToplevel(self)
            win.title("Field test · borrador "+p["name"]+" · "+p["version"])
            win.geometry("1050x530")
            win.grid_columnconfigure(0,weight=1)
            win.grid_rowconfigure(1,weight=1)
            text = (f"PDF · {summary['pdfs']}   Campos · {summary['fields']}   "
                    f"Correctas · {summary['successful']}   Ausentes · {summary['missing']}   "
                    f"Ambiguas · {summary['ambiguous']}   Fallidas · {summary['failed']}\n"
                    f"Éxito {summary['success_percent']:.1f}% = EXTRACTED / "
                    f"({summary['pdfs']} × {summary['fields']})")
            ctk.CTkLabel(win,text=text,anchor="w").grid(row=0,column=0,sticky="ew",padx=8,pady=8)
            frame,tree = grid_table(win,COLUMNS)
            frame.grid(row=1,column=0,sticky="nsew",padx=8)
            for r in rows:
                tag = "ambiguous" if r["STATUS"] == "AMBIGUOUS" else "bad" if r["STATUS"] != "EXTRACTED" else ""
                tree.insert("","end",values=[r.get(c) for c in COLUMNS],tags=(tag,))
            def copy():
                selected = [tree.item(i,"values") for i in tree.selection()]
                if selected:
                    win.clipboard_clear()
                    win.clipboard_append("\n".join("\t".join(map(str,r)) for r in selected))
            def save():
                path = filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],parent=win)
                if path:
                    try:
                        export_csv(path,rows)
                        self.set_status("CSV guardado · "+str(Path(path).resolve()))
                    except OSError as exc:
                        messagebox.showerror("CSV",str(exc),parent=win)
            bar = ctk.CTkFrame(win,fg_color="transparent")
            bar.grid(row=2,column=0,sticky="w",padx=8,pady=8)
            ctk.CTkButton(bar,text="Copiar selección",command=copy).pack(side="left",padx=4)
            ctk.CTkButton(bar,text="Export CSV",command=save).pack(side="left",padx=4)
        self.submit(lambda:run_field_tests(self.repository,p,paths,self.config_data,ids),done)

    def map_field_dialog(self):
        p = self.profile_model()
        if not p:
            return
        from core12 import models
        choices = {f"{f['id']} · {m['name']} / {f['name']}":f["id"]
                   for m in models(self.repository,True) for f in m["fields"]}
        sources = [k for k,v in choices.items() if any(f["id"]==v for f in p["fields"])]
        src = simpledialog.askstring("Identidad de campo","Campo origen:\n"+"\n".join(sources),parent=self)
        if src not in choices:
            return
        dst = simpledialog.askstring("Identidad de campo","Campo equivalente:\n"+"\n".join(choices),parent=self)
        if dst in choices:
            try:
                map_fields(self.repository,choices[src],choices[dst])
                self.set_status("Identidad de campo guardada.")
            except ValueError as exc:
                messagebox.showerror("Identidad",str(exc),parent=self)
