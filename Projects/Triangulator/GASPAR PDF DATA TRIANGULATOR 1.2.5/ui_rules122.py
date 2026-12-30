"""Single-window rule editor and evidence review for version 1.2.2."""
import copy
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import customtkinter as ctk

from learning import DocumentReader, ExtractionEngine, RuleStore, dump, query
from rules122 import (TYPES, TYPED, VARIABLE, discover_candidates, entry, export_entries,
                      import_entries, record_review, validate, whitelist_match)
from ui_features12 import grid_table

LABELS = dict(zip(TYPES,("NEAR-EXACT VALUE","VARIABLE","NORMALIZED TEXT WHITELIST")))
REVERSE = {v:k for k,v in LABELS.items()}


class RuleEditor:
    def __init__(self, app):
        self.app=app
        self.profile=app.profile_model()
        if not self.profile or not self.profile["fields"]:
            return
        self.fields={f["name"]:f for f in self.profile["fields"]}
        self.win=w=ctk.CTkToplevel(app)
        w.title("Rule editor · 1.2.2")
        w.geometry("960x760")
        w.grid_columnconfigure(0,weight=1)
        w.grid_rowconfigure(2,weight=1)
        top=ttk.Frame(w,padding=8)
        top.grid(row=0,column=0,sticky="ew")
        self.field=tk.StringVar(value=next(iter(self.fields)))
        self.kind=tk.StringVar(value=LABELS["VARIABLE"])
        self.rule_name=tk.StringVar(value="Nueva regla")
        for col,(label,var,values) in enumerate((("Campo",self.field,list(self.fields)),
                ("RULE TYPE",self.kind,list(REVERSE)),("RULE NAME",self.rule_name,None))):
            ttk.Label(top,text=label).grid(row=0,column=col,sticky="w",padx=5)
            widget=(ttk.Combobox(top,textvariable=var,values=values,state="readonly",width=26)
                    if values else ttk.Entry(top,textvariable=var,width=25))
            widget.grid(row=1,column=col,sticky="ew",padx=5)
            if col==0:
                widget.bind("<<ComboboxSelected>>",lambda _:self.load_rules())
            if col==1:
                widget.bind("<<ComboboxSelected>>",lambda _:self.render({}))
        self.rules=ttk.Combobox(w,state="readonly")
        self.rules.grid(row=1,column=0,sticky="ew",padx=12,pady=4)
        self.rules.bind("<<ComboboxSelected>>",lambda _:self.load_selected())
        self.form=ctk.CTkScrollableFrame(w)
        self.form.grid(row=2,column=0,sticky="nsew")
        self.form.columnconfigure(1,weight=1)
        self.preview=ctk.CTkTextbox(w,height=135,wrap="word")
        self.preview.grid(row=3,column=0,sticky="ew",padx=12,pady=4)
        bar=ttk.Frame(w,padding=8)
        bar.grid(row=4,column=0,sticky="ew")
        for label,cmd in (("Probar PDF",self.test),("Comparar versión",self.compare),
                          ("Guardar borrador",self.save),("Cerrar",w.destroy)):
            ttk.Button(bar,text=label,command=cmd).pack(side="left",padx=4)
        self.load_rules()

    def load_rules(self):
        self.original_config={}
        self.original_strategy=None
        field=self.fields[self.field.get()]
        self.records=query(self.app.repository,"SELECT * FROM extraction_rules WHERE field_id=? ORDER BY created_at,id",(field["id"],))
        self.rules["values"]=["Nueva regla"]+[f"{r['strategy']} v{r['version']} · {r['id'][:8]}" for r in self.records]
        self.rules.current(0)
        self.kind.set(LABELS["VARIABLE"])
        self.rule_name.set("Nueva regla")
        self.render({})

    def load_selected(self):
        i=self.rules.current()-1
        if i<0:
            self.original_config={}
            self.original_strategy=None
            self.kind.set(LABELS["VARIABLE"])
            self.rule_name.set("Nueva regla")
            self.render({})
            return
        r=self.records[i]
        cfg=json.loads(r["config_json"])
        self.original_config=cfg
        self.original_strategy=r["strategy"]
        self.kind.set(LABELS.get(r["strategy"],LABELS["VARIABLE"]))
        self.rule_name.set(cfg.get("rule_name",r["strategy"]))
        self.render(cfg,r["strategy"])

    def add_control(self,label,key,default="",choices=None):
        row=self.row
        self.row+=1
        var=tk.StringVar(value=str(default))
        self.vars[key]=var
        ttk.Label(self.form,text=label).grid(row=row,column=0,sticky="w",padx=4,pady=3)
        widget=(ttk.Combobox(self.form,textvariable=var,values=choices,state="readonly") if choices else
                ttk.Entry(self.form,textvariable=var))
        widget.grid(row=row,column=1,sticky="ew",padx=4,pady=3)
        return widget

    def render(self,cfg,strategy=None):
        for child in self.form.winfo_children():
            child.destroy()
        self.vars={}
        self.row=0
        self.entries=copy.deepcopy(cfg.get("entries",[]))
        kind=REVERSE[self.kind.get()]
        if kind=="NEAR_EXACT_VALUE":
            self.add_control("EXPECTED TEXT","expected_text",cfg.get("expected_text",""))
            self.add_control("Normalización","normalization_level",cfg.get("normalization_level","STANDARD"),("STANDARD","EXTENDED"))
            self.add_control("OCR tolerance","ocr_tolerance",str(cfg.get("ocr_tolerance",False)).upper(),("FALSE","TRUE"))
            self.add_control("Search scope","scope",cfg.get("scope","DOCUMENT"),("DOCUMENT","FIRST_PAGE","PAGE"))
            self.add_control("Página","page",cfg.get("page",1))
            self.add_control("Minimum confidence","minimum_confidence",cfg.get("minimum_confidence",.95))
        elif kind=="VARIABLE":
            base=strategy if strategy in (*VARIABLE,"TEMPLATE_RULE") else cfg.get("strategy","ANCHOR")
            choices=(*VARIABLE,"TEMPLATE_RULE")
            widget=self.add_control("Extraction strategy","strategy",base,choices)
            widget.bind("<<ComboboxSelected>>",lambda _:self.render({"strategy":self.vars["strategy"].get()}))
            self.add_strategy(base,cfg)
            self.add_control("Context anchor (opcional)","context_anchor",cfg.get("context_anchor",""))
            self.add_control("Cardinalidad","cardinality",self.fields[self.field.get()].get("cardinality","SINGLE"),("SINGLE","MULTIPLE"))
        else:
            base=cfg.get("strategy","PHRASE_SPANS")
            widget=self.add_control("Extraction strategy","strategy",base,("PHRASE_SPANS",*VARIABLE))
            widget.bind("<<ComboboxSelected>>",lambda _:self.render({"strategy":self.vars["strategy"].get(),
                "entries":self.entries,"normalization":{"punctuation":self.vars["punctuation"].get()},
                "match_mode":self.vars["match_mode"].get(),"fuzzy_threshold":self.vars["fuzzy_threshold"].get(),
                "normalization_level":self.vars["normalization_level"].get(),
                "ocr_tolerance":self.vars["ocr_tolerance"].get()=="TRUE",
                "use_canonical":self.vars["use_canonical"].get()=="TRUE",
                "multiple_match_policy":self.vars["multiple_match_policy"].get()}))
            self.add_strategy(base,cfg.get("strategy_config",{}))
            self.add_control("Context anchor (opcional)","context_anchor",cfg.get("context_anchor",""))
            self.add_control("Puntuación","punctuation",cfg.get("normalization",{}).get("punctuation","SPACE"),("SPACE","KEEP","REMOVE"))
            self.add_control("Normalization level","normalization_level",cfg.get("normalization_level","STANDARD"),("STANDARD","EXTENDED"))
            self.add_control("OCR tolerance (fuzzy)","ocr_tolerance",str(cfg.get("ocr_tolerance",False)).upper(),("FALSE","TRUE"))
            self.add_control("Match mode","match_mode",cfg.get("match_mode","EXACT_NORMALIZED"),("EXACT_NORMALIZED","CONTROLLED_FUZZY"))
            self.add_control("Fuzzy threshold","fuzzy_threshold",cfg.get("fuzzy_threshold",.95))
            self.add_control("Multiple match policy","multiple_match_policy",cfg.get("multiple_match_policy","AMBIGUOUS"),("AMBIGUOUS","FIRST","ALL"))
            self.add_control("Canonical mapping","use_canonical",str(cfg.get("use_canonical",False)).upper(),("FALSE","TRUE"))
            self.whitelist_ui()
        ttk.Label(self.form,text="Prueba el borrador antes de guardar. Las versiones publicadas se conservan.",
                  wraplength=800).grid(row=self.row,column=0,columnspan=2,sticky="w",pady=6)
        self.error=tk.StringVar()
        ttk.Label(self.form,textvariable=self.error,foreground="#B83232",wraplength=800).grid(
            row=self.row+1,column=0,columnspan=2,sticky="w")

    def add_strategy(self,base,cfg):
        if base=="TEMPLATE_RULE":
            ttk.Label(self.form,text="Regla de plantilla · configuración JSON editable").grid(
                row=self.row,column=0,columnspan=2,sticky="w")
            self.row+=1
            self.template_editor=ctk.CTkTextbox(self.form,height=220,wrap="none")
            self.template_editor.grid(row=self.row,column=0,columnspan=2,sticky="ew")
            self.template_editor.insert("1.0",json.dumps(cfg if "steps" in cfg else
                {"normalization":"FOLD_UPPER","depends_on":[],"steps":[{"kind":"regex","patterns":[""]}],"default":""},
                ensure_ascii=False,indent=2))
            self.row+=1
        elif base=="PHRASE_SPANS":
            self.add_control("Palabras por frase OCR vertical","phrase_words",cfg.get("phrase_words",4))
        elif base in ("ANCHOR","CONTEXT"):
            self.add_control("Anchor","anchor",cfg.get("anchor",self.field.get()+":"))
            self.add_control("Direction","direction",cfg.get("direction","AFTER"),("AFTER","BEFORE"))
            self.add_control("Palabras del valor (0 = línea)","span_words",cfg.get("span_words",0))
            self.add_control("Incluir ancla","include_anchor",str(cfg.get("include_anchor",False)).upper(),("FALSE","TRUE"))
        elif base=="POSITION":
            for key,default in (("page",1),("start",0),("end",10)):
                self.add_control(key,key,cfg.get(key,default))
        elif base=="SPATIAL":
            self.add_control("Página","page",cfg.get("page",1))
            self.add_control("Box [x0,y0,x1,y1]","box",dump(cfg.get("box",[0,0,100,100])))
        elif base in ("REGEX","COMBINED"):
            self.add_control("Avanzado · JSON","advanced",dump(cfg if cfg else
                ({"pattern":""} if base=="REGEX" else {"mode":"INTERSECTION","strategies":[]})))
        elif base=="MULTI_EXAMPLE":
            self.add_control("Anchor opcional","anchor",cfg.get("anchor",""))

    def whitelist_ui(self):
        frame=ttk.Frame(self.form)
        frame.grid(row=self.row,column=0,columnspan=2,sticky="nsew",pady=4)
        self.row+=1
        self.list=ttk.Treeview(frame,columns=("original","normalized","canonical"),show="headings",height=4)
        for c in ("original","normalized","canonical"):
            self.list.heading(c,text=c.upper())
            self.list.column(c,width=220)
        self.list.pack(fill="x")
        self.refresh_entries()
        bar=ttk.Frame(frame)
        bar.pack(fill="x")
        for label,cmd in (("Añadir",lambda:self.edit_entry(False)),("Editar",lambda:self.edit_entry(True)),
                          ("Quitar",self.remove_entry),("Import CSV",self.import_csv),("Export CSV",self.export_csv),
                          ("CANDIDATE REVIEW",self.candidates)):
            ttk.Button(bar,text=label,command=cmd).pack(side="left",padx=2)

    def refresh_entries(self):
        self.list.delete(*self.list.get_children())
        for i,e in enumerate(self.entries):
            self.list.insert("","end",iid=str(i),values=(e["original_value"],e["normalized_value"],e.get("canonical_value","")))

    def edit_entry(self,edit):
        idx=int(self.list.selection()[0]) if edit and self.list.selection() else None
        if edit and idx is None:
            return
        old=self.entries[idx] if idx is not None else {}
        value=simpledialog.askstring("Whitelist","Valor original",initialvalue=old.get("original_value",""),parent=self.win)
        if value:
            canonical=simpledialog.askstring("Whitelist","Valor canónico opcional",initialvalue=old.get("canonical_value",""),parent=self.win)
            e=entry(value,{"punctuation":self.vars["punctuation"].get()},canonical or None)
            if idx is None:
                self.entries.append(e)
            else:
                self.entries[idx]=e
            self.refresh_entries()

    def remove_entry(self):
        if self.list.selection():
            del self.entries[int(self.list.selection()[0])]
            self.refresh_entries()

    def import_csv(self):
        path=filedialog.askopenfilename(filetypes=[("CSV","*.csv")],parent=self.win)
        if path:
            try:
                self.entries.extend(import_entries(path,{"punctuation":self.vars["punctuation"].get()}))
                self.refresh_entries()
            except Exception as exc:
                messagebox.showerror("CSV",str(exc),parent=self.win)

    def export_csv(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],parent=self.win)
        if path:
            try:
                export_entries(path,self.entries)
            except OSError as exc:
                messagebox.showerror("CSV",str(exc),parent=self.win)

    def config(self,check=True):
        v={k:x.get() for k,x in self.vars.items()}
        kind=REVERSE[self.kind.get()]
        cfg={"rule_name":self.rule_name.get()}
        if kind=="NEAR_EXACT_VALUE":
            cfg.update(expected_text=v["expected_text"],normalization_level=v["normalization_level"],
                       ocr_tolerance=v["ocr_tolerance"]=="TRUE",scope=v["scope"],page=int(v["page"]),
                       minimum_confidence=float(v["minimum_confidence"]))
            strategy=kind
        else:
            base=v["strategy"]
            if base=="TEMPLATE_RULE":
                from template_rules import validate
                spec=json.loads(self.template_editor.get("1.0","end").strip())
                if check: validate(spec)
                return base,{**spec,**cfg}
            sub={}
            if base in ("ANCHOR","CONTEXT"):
                sub={"anchor":v["anchor"],"direction":v["direction"],"span_words":int(v["span_words"]),
                     "include_anchor":v["include_anchor"]=="TRUE"}
            elif base=="POSITION":
                sub={k:int(v[k]) for k in ("page","start","end")}
            elif base=="SPATIAL":
                sub={"page":int(v["page"]),"box":json.loads(v["box"])}
            elif base in ("REGEX","COMBINED"):
                sub=json.loads(v["advanced"])
            elif base=="MULTI_EXAMPLE" and v.get("anchor"):
                sub={"anchor":v["anchor"]}
            elif base=="PHRASE_SPANS":
                sub={"phrase_words":int(v["phrase_words"])}
            if kind=="VARIABLE":
                strategy=base
                cfg.update(sub)
            else:
                strategy=kind
                cfg.update(strategy=base,strategy_config=sub,entries=self.entries,
                    normalization={"punctuation":v["punctuation"]},match_mode=v["match_mode"],
                    normalization_level=v["normalization_level"],ocr_tolerance=v["ocr_tolerance"]=="TRUE",
                    fuzzy_threshold=float(v["fuzzy_threshold"]),multiple_match_policy=v["multiple_match_policy"],
                    use_canonical=v["use_canonical"]=="TRUE")
            if v.get("context_anchor"):
                cfg["context_anchor"]=v["context_anchor"]
        if strategy==getattr(self,"original_strategy",None):
            cfg={**self.original_config,**cfg}
        if check and strategy in TYPED:
            validate(strategy,cfg)
        return strategy,cfg

    def test(self,config_override=None,paths=None):
        try:
            strategy,cfg=config_override or self.config()
        except (ValueError,KeyError,TypeError) as exc:
            self.error.set(str(exc))
            return
        paths=paths or filedialog.askopenfilenames(filetypes=[("PDF","*.pdf")],parent=self.win)
        if not paths:
            return
        field=copy.deepcopy(self.fields[self.field.get()])
        field.update(rules=[{"id":"DRAFT","version":0,"strategy":strategy,"config_json":dump(cfg)}],anchors=[])
        def work():
            profile=copy.deepcopy(self.profile)
            profile["fields"]=[field if f["id"]==field["id"] else f for f in profile["fields"]]
            return [(str(p),ExtractionEngine().extract_profile_field(
                DocumentReader(self.app.config_data).read(p),profile,field)) for p in paths]
        def done(result,error):
            if error:
                messagebox.showerror("Prueba",error,parent=self.win)
            else:
                self.preview.delete("1.0","end")
                self.preview.insert("1.0",json.dumps(result,ensure_ascii=False,indent=2))
        self.app.submit(work,done)

    def compare(self):
        try:
            strategy,cfg=self.config(False)
            i=self.rules.current()-1
            old=self.records[i] if i>=0 else None
            self.preview.delete("1.0","end")
            self.preview.insert("1.0",json.dumps({"CURRENT":json.loads(old["config_json"]) if old else None,
                "PROPOSED":{"strategy":strategy,"config":cfg}},ensure_ascii=False,indent=2))
        except Exception as exc:
            messagebox.showerror("Comparar",str(exc),parent=self.win)

    def save(self):
        try:
            strategy,cfg=self.config()
            i=self.rules.current()-1
            old=self.records[i] if i>=0 else None
            RuleStore(self.app.repository).save(self.fields[self.field.get()]["id"],strategy,cfg,
                old["id"] if old else None,expected_version=old["version"] if old else None)
            if REVERSE[self.kind.get()]=="VARIABLE":
                fid=self.fields[self.field.get()]["id"]
                required=self.fields[self.field.get()].get("required",False)
                from learning import write
                write(self.app.repository,"INSERT OR REPLACE INTO field_options VALUES(?,?,?)",
                      (fid,self.vars["cardinality"].get(),int(required)))
            messagebox.showinfo("Regla","Borrador guardado. Valida y publica el formato cuando esté listo.",parent=self.win)
            self.load_rules()
        except Exception as exc:
            self.error.set(str(exc))

    def candidates(self):
        CandidateReview(self)


class CandidateReview:
    def __init__(self,editor):
        self.editor=e=editor
        self.docs=[]
        self.paths=()
        self.groups=[]
        self.win=w=ctk.CTkToplevel(e.win)
        w.title("Candidate review")
        w.geometry("1000x570")
        w.grid_columnconfigure(0,weight=1)
        w.grid_rowconfigure(1,weight=1)
        bar=ttk.Frame(w,padding=8)
        bar.grid(row=0,column=0,sticky="ew")
        self.anchor=tk.StringVar(value=e.field.get())
        self.words=tk.StringVar(value="4")
        ttk.Label(bar,text="Ancla inicial").pack(side="left")
        ttk.Entry(bar,textvariable=self.anchor,width=22).pack(side="left",padx=3)
        ttk.Label(bar,text="Palabras totales").pack(side="left")
        ttk.Entry(bar,textvariable=self.words,width=4).pack(side="left",padx=3)
        ttk.Button(bar,text="Descubrir en PDF",command=self.discover).pack(side="left",padx=4)
        frame,self.tree=grid_table(w,("CANDIDATE","NORMALIZED","OCCURRENCES","SOURCE PDF","PAGE","STATUS"))
        frame.grid(row=1,column=0,sticky="nsew",padx=8)
        self.detail=ctk.CTkTextbox(w,height=100)
        self.detail.grid(row=2,column=0,sticky="ew",padx=8,pady=5)
        self.tree.bind("<<TreeviewSelect>>",self.show)
        actions=ttk.Frame(w,padding=8)
        actions.grid(row=3,column=0,sticky="w")
        for label,cmd in (("Añadir",lambda:self.decide("ADDED")),("Editar y añadir",lambda:self.decide("EDITED")),
                          ("Rechazar",lambda:self.decide("REJECTED")),("Probar candidato",self.test)):
            ttk.Button(actions,text=label,command=cmd).pack(side="left",padx=4)

    def discover(self):
        e=self.editor
        paths=filedialog.askopenfilenames(filetypes=[("PDF","*.pdf")],parent=self.win)
        if not paths:
            return
        try:
            count=int(self.words.get())
            if not self.anchor.get().strip() or not 1<=count<=64:
                raise ValueError("Indica ancla y cantidad de palabras entre 1 y 64.")
        except ValueError as exc:
            messagebox.showerror("Candidatos",str(exc),parent=self.win)
            return
        cfg={"anchor":self.anchor.get(),"span_words":count,"include_anchor":True}
        field=e.fields[e.field.get()]
        normal={"punctuation":e.vars["punctuation"].get()}
        def work():
            return discover_candidates([DocumentReader(e.app.config_data).read(p) for p in paths],field,"ANCHOR",cfg,normal)
        def done(groups,error):
            if error:
                messagebox.showerror("Candidatos",error,parent=self.win)
                return
            self.groups=groups
            self.paths=paths
            self.tree.delete(*self.tree.get_children())
            try:
                threshold=float(e.vars["fuzzy_threshold"].get())
            except ValueError:
                threshold=1.0
            cfg={"entries":e.entries,"normalization":{"punctuation":e.vars["punctuation"].get()},
                 "match_mode":e.vars["match_mode"].get(),"fuzzy_threshold":threshold,
                 "normalization_level":e.vars["normalization_level"].get(),
                 "ocr_tolerance":e.vars["ocr_tolerance"].get()=="TRUE"}
            for i,g in enumerate(groups):
                ev=g["evidence"][0]
                match=whitelist_match(g["original_value"],cfg)
                self.tree.insert("","end",iid=str(i),values=(g["original_value"],g["normalized_value"],
                    g["occurrences"],ev["pdf"],ev["page"],match["reason"]))
        e.app.submit(work,done)

    def selected(self):
        return self.groups[int(self.tree.selection()[0])] if self.tree.selection() else None

    def show(self,_=None):
        g=self.selected()
        if g:
            self.detail.delete("1.0","end")
            self.detail.insert("1.0",dump(g["evidence"]))

    def decide(self,decision):
        g=self.selected()
        if not g:
            return
        e=self.editor
        value=g["original_value"]
        if decision=="EDITED":
            value=simpledialog.askstring("Editar candidato","Texto",initialvalue=value,parent=self.win)
            if not value:
                return
        if decision!="REJECTED":
            e.entries.append(entry(value,{"punctuation":e.vars["punctuation"].get()}))
            e.refresh_entries()
        record_review(e.app.repository,e.fields[e.field.get()]["id"],g,decision)
        self.tree.set(self.tree.selection()[0],"STATUS",decision)

    def test(self):
        g=self.selected()
        if g:
            self.editor.test(("NEAR_EXACT_VALUE",{"expected_text":g["original_value"],
                "normalization_level":"STANDARD","minimum_confidence":1}),self.paths)
