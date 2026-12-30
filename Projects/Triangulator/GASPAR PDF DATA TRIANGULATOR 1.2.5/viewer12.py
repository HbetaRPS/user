"""Visual PDF and OCR-word selection workspace."""
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk
import fitz
from PIL import Image, ImageTk
from learning import DocumentReader, confirm_example


class PDFWorkspace(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent,fg_color="transparent")
        self.app = app
        self.doc = None
        self.page = 0
        self.zoom = 1.25
        self.selection = None
        self.selection_start = None
        self.boxes = []
        self.extraction = []
        self.highlight = None
        self.photo = None
        self.drag = None
        self.load_token = 0
        self.grid_columnconfigure(0,weight=1)
        self.grid_rowconfigure(2,weight=1)
        bar = ctk.CTkFrame(self)
        bar.grid(row=0,column=0,sticky="ew",padx=6,pady=6)
        ctk.CTkButton(bar,text="Añadir PDF",command=self.open_pdf,width=110).pack(side="left",padx=5,pady=6)
        for text,cmd in (("‹",lambda:self.turn(-1)),("›",lambda:self.turn(1)),
                         ("−",lambda:self.change_zoom(-0.25)),("+",lambda:self.change_zoom(0.25))):
            ctk.CTkButton(bar,text=text,command=cmd,width=30).pack(side="left",padx=2)
        self.page_label = ctk.CTkLabel(bar,text="Página —")
        self.page_label.pack(side="left",padx=8)
        self.search = ctk.CTkEntry(bar,placeholder_text="Buscar texto",width=140)
        self.search.pack(side="left",padx=4)
        ctk.CTkButton(bar,text="Buscar",command=self.find,width=65).pack(side="left",padx=3)
        self.status = ctk.CTkLabel(self,text="Añade un PDF para seleccionar valores directamente sobre la página.",anchor="w")
        self.status.grid(row=1,column=0,sticky="ew",padx=8)
        body = ctk.CTkFrame(self,fg_color="transparent")
        body.grid(row=2,column=0,sticky="nsew",padx=6,pady=6)
        body.grid_columnconfigure(0,weight=3)
        body.grid_columnconfigure(1,weight=1)
        body.grid_rowconfigure(0,weight=1)
        viewer = ctk.CTkFrame(body)
        viewer.grid(row=0,column=0,sticky="nsew",padx=(0,6))
        viewer.grid_columnconfigure(0,weight=1)
        viewer.grid_rowconfigure(0,weight=1)
        self.canvas = tk.Canvas(viewer,bg="#475569",highlightthickness=0)
        self.canvas.grid(row=0,column=0,sticky="nsew")
        y = ttk.Scrollbar(viewer,orient="vertical",command=self.canvas.yview)
        x = ttk.Scrollbar(viewer,orient="horizontal",command=self.canvas.xview)
        y.grid(row=0,column=1,sticky="ns")
        x.grid(row=1,column=0,sticky="ew")
        self.canvas.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        self.canvas.bind("<ButtonPress-1>",self.start_drag)
        self.canvas.bind("<B1-Motion>",self.move_drag)
        self.canvas.bind("<ButtonRelease-1>",self.end_drag)
        side = ctk.CTkScrollableFrame(body)
        side.grid(row=0,column=1,sticky="nsew")
        ctk.CTkLabel(side,text="Asignar valor",font=("Segoe UI",12,"bold")).pack(anchor="w",pady=5)
        self.field = ctk.CTkComboBox(side,values=[""],width=180)
        self.field.pack(fill="x",pady=5)
        ctk.CTkButton(side,text="Crear campo",command=self.new_field).pack(fill="x",pady=4)
        self.selected = ctk.CTkTextbox(side,height=80)
        self.selected.pack(fill="x",pady=5)
        ctk.CTkButton(side,text="Confirmar selección",command=self.confirm).pack(fill="x",pady=4)
        ctk.CTkButton(side,text="Ejecutar extracción",command=self.extract_fields).pack(fill="x",pady=(8,4))
        ctk.CTkLabel(side,text="Resultados · selecciona un campo para ver evidencia",
                     font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(6,3))
        self.result_tree=ttk.Treeview(side,columns=("value","status","page"),show="headings",height=6)
        for col,label,width in (("value","Valor",150),("status","Estado",95),("page","Página",55)):
            self.result_tree.heading(col,text=label)
            self.result_tree.column(col,width=width,minwidth=45)
        self.result_tree.pack(fill="x",pady=3)
        self.result_tree.tag_configure("EXTRACTED",foreground="#18804A")
        self.result_tree.tag_configure("NOT_FOUND",foreground="#9A6A00")
        self.result_tree.tag_configure("INVALID",foreground="#B42318")
        self.result_tree.bind("<<TreeviewSelect>>",self.show_extraction_evidence)
        self.evidence=ctk.CTkTextbox(side,height=75,wrap="word")
        self.evidence.pack(fill="x",pady=3)
        self.evidence.configure(state="disabled")
        ctk.CTkLabel(side,text="Texto OCR de la página",font=("Segoe UI",12,"bold")).pack(anchor="w",pady=8)
        self.text = ctk.CTkTextbox(side,height=230,wrap="word")
        self.text.pack(fill="both",expand=True)
        self.text.configure(state="disabled")
        self.text.bind("<ButtonRelease-1>",self.text_select)

    def refresh_fields(self):
        pid = self.app.current_profile_id
        fields = self.app.repository.get_fields(pid) if pid else []
        names = [f["name"] for f in fields] or [""]
        self.field.configure(values=names)
        if self.field.get() not in names:
            self.field.set(names[0])

    def new_field(self):
        if not self.app.require_profile():
            return
        name = simpledialog.askstring("Campo","Nombre del campo",parent=self)
        if name and name.strip():
            name = name.strip().upper()
            if any(f["name"]==name for f in self.app.repository.get_fields(self.app.current_profile_id)):
                self.field.set(name)
                return
            try:
                self.app.repository.save_field(self.app.current_profile_id,name,"","",[])
                self.app.refresh_fields()
                self.refresh_fields()
                self.field.set(name)
            except Exception as exc:
                messagebox.showerror("Campo",str(exc),parent=self)

    def open_pdf(self, path=None):
        if not path:
            path = filedialog.askopenfilename(filetypes=[("PDF","*.pdf")])
        if not path:
            return
        self.load_token += 1
        token = self.load_token
        self.status.configure(text=f"Leyendo {Path(path).name}…")
        profile=next((p for p in self.app.repository.profiles()
                      if p["id"]==self.app.current_profile_id),None)
        def loaded(result, error):
            if token != self.load_token:
                return
            if error:
                self.status.configure(text=f"No se pudo leer {path}. {error}")
                return
            self.doc = result
            self.page = 0
            self.selection = None
            self.selection_start = None
            self.extraction=[]
            self.highlight=None
            self.result_tree.delete(*self.result_tree.get_children())
            self.refresh_fields()
            from triangulator import DocumentText
            text = "\n\n".join(f"========== PÁGINA {p.number} ==========\n{p.text.strip()}" for p in result.pages)
            self.app.current_document = DocumentText(result.path,text,len(result.pages),result.method,result)
            self.app.reader_text.delete("1.0","end")
            self.app.reader_text.insert("1.0",text)
            self.app.highlight_text.delete("1.0","end")
            self.app.highlight_text.insert("1.0",text)
            self.render()
        self.app.submit(lambda:DocumentReader(self.app.config_data).read(
            path,self.app.closing,profile=profile),loaded)

    def extract_fields(self):
        if not self.doc or not self.app.require_profile():
            return
        profile=self.app.profile_model()
        document=self.doc
        self.status.configure(text=f"Extrayendo campos de {document.path.name}…")
        def done(results,error):
            if error:
                self.status.configure(text=f"No se pudo extraer {document.path.name}: {error}")
                return
            self.extraction=results
            self.result_tree.delete(*self.result_tree.get_children())
            for index,result in enumerate(results):
                value=result.get("output_value",result.get("value"))
                if isinstance(value,list):
                    value="; ".join(map(str,value))
                if value is None:
                    value=""
                candidate=next((c for c in result.get("candidates",[])
                                if c.get("valid") and c.get("selected",True)),None)
                page=candidate.get("page") if candidate else None
                status=result.get("status","NOT_FOUND")
                tag=("EXTRACTED" if status=="EXTRACTED" else
                     "INVALID" if status in ("VALIDATION_FAILED","WHITELIST_MISMATCH","AMBIGUOUS")
                     else "NOT_FOUND")
                self.result_tree.insert("","end",iid=f"field-{index}",
                    values=(str(value)[:500],status,page or "—"),tags=(tag,))
            self.status.configure(text=f"{document.path.name} · {len(results)} campos evaluados")
        from learning import ExtractionEngine
        self.app.submit(lambda:ExtractionEngine().extract(document,profile),done)

    def show_extraction_evidence(self,_=None):
        selected=self.result_tree.selection()
        if not selected or not self.extraction:
            return
        index=int(selected[0].split("-",1)[1])
        result=self.extraction[index]
        candidate=next((c for c in result.get("candidates",[])
                        if c.get("valid") and c.get("selected",True)),None)
        if candidate and candidate.get("page") and candidate.get("start") is not None:
            self.page=max(0,min(len(self.doc.pages)-1,int(candidate["page"])-1))
            self.highlight=(int(candidate["page"]),int(candidate["start"]),int(candidate["end"]))
            self.render()
        else:
            self.highlight=None
            self.render()
        evidence=(candidate or {}).get("evidence","")
        reason=result.get("reason","")
        provenance=(candidate or {}).get("provenance","")
        status=result.get("status","NOT_FOUND")
        details=[f"{result['field']} · {status}"]
        if reason:
            details.append(reason)
        if provenance:
            details.append(f"Procedencia: {provenance}")
        if evidence:
            details.append(f"Evidencia OCR: {evidence}")
        elif candidate:
            details.append("El candidato no tiene una ubicación OCR alineable; no se dibujó un highlight.")
        else:
            details.append("No hay evidencia OCR positiva para resaltar.")
        self.evidence.configure(state="normal")
        self.evidence.delete("1.0","end")
        self.evidence.insert("1.0","\n".join(details))
        self.evidence.configure(state="disabled")

    def render(self):
        if not self.doc or not self.doc.pages:
            return
        p = self.doc.pages[self.page]
        try:
            with fitz.open(self.doc.path) as pdf:
                page = pdf[self.page]
                pix = page.get_pixmap(matrix=fitz.Matrix(self.zoom,self.zoom),alpha=False)
                rotation = page.rotation_matrix
                self.photo = ImageTk.PhotoImage(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
                self.canvas.delete("all")
                self.canvas.create_image(12,12,image=self.photo,anchor="nw")
                self.boxes = []
                word_cursor=0
                for word in p.words:
                    rect = fitz.Rect(word[:4])*rotation
                    box = (12+rect.x0*self.zoom,12+rect.y0*self.zoom,12+rect.x1*self.zoom,12+rect.y1*self.zoom)
                    self.boxes.append((box,word[4]))
                    token=str(word[4])
                    word_start=p.text.find(token,word_cursor)
                    if word_start>=0:
                        word_end=word_start+len(token)
                        word_cursor=word_end
                        if self.highlight and self.highlight[0]==p.number and (
                                word_start<self.highlight[2] and word_end>self.highlight[1]):
                            self.canvas.create_rectangle(*box,outline="#18A558",width=2,
                                fill="#52D273",stipple="gray25",tags="extraction_highlight")
                self.canvas.configure(scrollregion=(0,0,pix.width+24,pix.height+24))
                self.canvas.xview_moveto(0)
                self.canvas.yview_moveto(0)
            self.page_label.configure(text=f"{self.page+1}/{len(self.doc.pages)} · {self.zoom:.0%}")
            self.status.configure(text=f"{self.doc.path.name} · {p.method}" + (f" · {p.error}" if p.error else ""))
            self.text.configure(state="normal")
            self.text.delete("1.0","end")
            self.text.insert("1.0",p.text)
            self.text.configure(state="disabled")
            self.selected.delete("1.0","end")
            self.selection = None
        except Exception as exc:
            self.status.configure(text=f"No se puede mostrar {self.doc.path}: {exc}")

    def turn(self, delta):
        if self.doc and 0 <= self.page+delta < len(self.doc.pages):
            self.page += delta
            self.render()

    def change_zoom(self, delta):
        self.zoom = max(0.5,min(3,self.zoom+delta))
        self.render()

    def start_drag(self, event):
        self.drag = (self.canvas.canvasx(event.x),self.canvas.canvasy(event.y))
        self.canvas.delete("selection")

    def move_drag(self,event):
        if self.drag:
            self.canvas.delete("selection")
            self.canvas.create_rectangle(*self.drag,self.canvas.canvasx(event.x),self.canvas.canvasy(event.y),
                                         outline="#F2C94C",width=2,tags="selection")

    def end_drag(self,event):
        if not self.doc or not self.drag:
            return
        x,y = self.canvas.canvasx(event.x),self.canvas.canvasy(event.y)
        x0,y0,x1,y1 = min(x,self.drag[0]),min(y,self.drag[1]),max(x,self.drag[0]),max(y,self.drag[1])
        words = []
        cursor = 0
        page_text = self.doc.pages[self.page].text
        selected_spans = []
        self.canvas.delete("selection")
        for box,word in self.boxes:
            pos = page_text.find(word,cursor)
            if pos >= 0:
                cursor = pos+len(word)
            if box[2]>=x0 and box[0]<=x1 and box[3]>=y0 and box[1]<=y1:
                words.append(word)
                if pos>=0:
                    selected_spans.append((pos,cursor))
                self.canvas.create_rectangle(*box,outline="#E0A800",width=2,tags="selection")
        if selected_spans:
            start,end = selected_spans[0][0],selected_spans[-1][1]
            self.set_selection(page_text[start:end],start)
        else:
            self.set_selection(" ".join(words))
        self.drag = None

    def text_select(self,_event=None):
        try:
            start = len(self.text.get("1.0","sel.first"))
            self.set_selection(self.text.get("sel.first","sel.last"),start)
        except tk.TclError:
            pass

    def set_selection(self, value, start=None):
        self.selection = value.strip() or None
        self.selection_start = start + len(value)-len(value.lstrip()) if start is not None else None
        self.selected.delete("1.0","end")
        self.selected.insert("1.0",self.selection or "")

    def find(self):
        term = self.search.get().strip()
        if not self.doc or not term:
            return
        for offset in range(1,len(self.doc.pages)+1):
            index = (self.page+offset)%len(self.doc.pages)
            if term.casefold() in self.doc.pages[index].text.casefold():
                self.page = index
                self.render()
                self.status.configure(text=f"Texto encontrado en página {index+1}: {term}")
                return
        self.status.configure(text=f"No se encontró «{term}».")

    def confirm(self):
        if not self.doc or not self.selection or not self.app.require_profile():
            return
        name = self.field.get()
        f = next((f for f in self.app.repository.get_fields(self.app.current_profile_id) if f["name"]==name),None)
        if not f:
            self.status.configure(text="Crea o selecciona un campo antes de confirmar.")
            return
        page = self.doc.pages[self.page]
        words = self.selection.split()
        pattern = r"\s+".join(re.escape(w) for w in words)
        matches = list(re.finditer(pattern,page.text,re.I)) if words else []
        match = next((m for m in matches if m.start()==self.selection_start),None) if self.selection_start is not None else (
            matches[0] if len(matches)==1 else None)
        if not match:
            self.status.configure(text="La selección no coincide con el texto de la página. Selecciona de nuevo.")
            return
        try:
            confirm_example(self.app.repository,f["id"],self.doc,page.number,match.group(),match.start())
            self.status.configure(text=f"Ejemplo confirmado para {name} · página {page.number}.")
        except Exception as exc:
            self.status.configure(text=f"No se guardó {name}: {exc}")
