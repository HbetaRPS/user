"""Document learning, evidence-based extraction and batch reporting."""
from __future__ import annotations
from excel_cells import sanitize_excel_cell, write_diagnostics

import hashlib
import json
import math
import os
import re
import threading
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def uid():
    return str(uuid.uuid4())


def norm(s):
    return " ".join((s or "").split())


def dump(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def migrate(repo):
    """Additive migration. Existing profile and field rows remain intact."""
    with repo.lock, repo.connection:
        db = repo.connection
        if not db.in_transaction:
            db.execute("BEGIN")
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        if db.execute("SELECT 1 FROM schema_migrations WHERE version=1").fetchone():
            return
        statements = [
            """CREATE TABLE documents(id TEXT PRIMARY KEY, path TEXT NOT NULL, name TEXT NOT NULL,
               fingerprint TEXT NOT NULL UNIQUE, metadata_json TEXT NOT NULL, pages_json TEXT NOT NULL)""",
            """CREATE TABLE training_examples(id TEXT PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
               document_id TEXT NOT NULL REFERENCES documents(id), page INTEGER NOT NULL, value TEXT NOT NULL,
               original_text TEXT NOT NULL, before_text TEXT NOT NULL, after_text TEXT NOT NULL,
               coordinates_json TEXT, method TEXT NOT NULL, confirmed INTEGER NOT NULL,
               split TEXT NOT NULL CHECK(split IN ('TRAIN','VALIDATION')), created_at TEXT NOT NULL,
               UNIQUE(field_id,document_id,page,value,split))""",
            """CREATE TABLE anchors(id TEXT PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
               text TEXT NOT NULL, direction TEXT NOT NULL, score REAL NOT NULL, evidence_json TEXT NOT NULL,
               state TEXT NOT NULL, generated_at TEXT NOT NULL, generation_version TEXT NOT NULL,
               origin TEXT NOT NULL, UNIQUE(field_id,text,direction,origin))""",
            """CREATE TABLE extraction_rules(id TEXT PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
               strategy TEXT NOT NULL, config_json TEXT NOT NULL, active INTEGER NOT NULL, version INTEGER NOT NULL,
               created_at TEXT NOT NULL, UNIQUE(id,version))""",
            """CREATE TABLE rule_versions(id INTEGER PRIMARY KEY, rule_id TEXT NOT NULL, field_id INTEGER NOT NULL
               REFERENCES fields(id) ON DELETE CASCADE, version INTEGER NOT NULL, strategy TEXT NOT NULL,
               config_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(rule_id,version))""",
            """CREATE TABLE field_options(field_id INTEGER PRIMARY KEY REFERENCES fields(id) ON DELETE CASCADE,
               cardinality TEXT NOT NULL DEFAULT 'SINGLE', required INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE independent_validations(id TEXT PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
               document_id TEXT NOT NULL REFERENCES documents(id), metrics_json TEXT NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE extraction_runs(id TEXT PRIMARY KEY, path TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE format_matches(id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
               document_id TEXT NOT NULL, profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL, evidence_json TEXT NOT NULL)""",
            """CREATE TABLE extraction_results(id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
               document_id TEXT NOT NULL, result_json TEXT NOT NULL)""",
            "CREATE INDEX examples_field_split ON training_examples(field_id,split)",
        ]
        for statement in statements:
            db.execute(statement)
        for row in db.execute("SELECT * FROM fields").fetchall():
            rid = uid()
            config = dump({"pattern": row["regex"]})
            if row["regex"]:
                db.execute("INSERT INTO extraction_rules VALUES(?,?,?,?,?,?,?)", (rid,row["id"],"REGEX",config,1,1,now()))
                db.execute("INSERT INTO rule_versions(rule_id,field_id,version,strategy,config_json,created_at) VALUES(?,?,?,?,?,?)",
                           (rid,row["id"],1,"REGEX",config,now()))
            if row["anchor"]:
                db.execute("INSERT INTO anchors VALUES(?,?,?,?,?,?,?,?,?,?)",
                           (uid(),row["id"],row["anchor"],"AFTER",0,"[]","ACTIVE",now(),"legacy","MANUAL"))
        db.execute("INSERT INTO schema_migrations VALUES(1,?)", (now(),))


def query(repo, sql, args=()):
    with repo.lock:
        return [dict(r) for r in repo.connection.execute(sql, args).fetchall()]


def write(repo, sql, args=()):
    with repo.lock, repo.connection:
        repo.connection.execute(sql, args)


@dataclass
class Page:
    number: int
    text: str
    method: str
    words: list = field(default_factory=list)
    error: str = ""


@dataclass
class Document:
    path: Path
    pages: list[Page]
    metadata: dict
    fingerprint: str

    @property
    def text(self):
        return "\n".join(p.text for p in self.pages)

    @property
    def method(self):
        return " + ".join(sorted({p.method for p in self.pages}))


class DocumentReader:
    def __init__(self, config):
        self.config = config

    def read(self, path, cancel=None, profile=None):
        import fitz
        path = Path(path).resolve()
        digest = hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
        pages = []
        ocr_attempts = 0
        ocr_psms = []
        ocr_errors = []
        ocr_pages = 0
        native_pages = 0
        profile_config = (profile or {}).get("ocr_config",{}) if isinstance(profile,dict) else {}
        if not profile_config and isinstance(profile,dict):
            for field in profile.get("fields",[]):
                for rule in field.get("rules",[]):
                    config = rule.get("config",{}) if isinstance(rule.get("config"),dict) else {}
                    if not config and rule.get("config_json"):
                        try:
                            config=json.loads(rule["config_json"])
                        except Exception:
                            config={}
                    if config.get("ocr_config"):
                        profile_config=config["ocr_config"]
                        break
                if profile_config:
                    break
        dpi = max(100, min(400, int(profile_config.get("dpi",self.config.get("ocr_dpi",250)))))
        psms = tuple(profile_config.get("psms", (int(self.config.get("ocr_psm",6)),)))
        native_threshold = max(8, int(profile_config.get("native_threshold",8)))
        complete_threshold = bool(profile_config.get("full_page_recovery",False))
        min_ocr_chars = max(1,int(profile_config.get("minimum_ocr_characters",native_threshold)))

        def preprocess_ocr_image(pix):
            from PIL import Image, ImageOps, ImageEnhance
            image=ImageOps.grayscale(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
            if profile_config.get("preprocessing")=="V8.3.2":
                image=ImageOps.autocontrast(image)
                return ImageEnhance.Contrast(image).enhance(1.25)
            return ImageEnhance.Contrast(image).enhance(1.6)

        with fitz.open(path) as pdf:
            metadata = dict(pdf.metadata or {})
            for index, page in enumerate(pdf, 1):
                if cancel and cancel.is_set():
                    raise InterruptedError("Procesamiento cancelado")
                text = page.get_text("text") or ""
                if len(norm(text)) >= native_threshold:
                    native_pages += 1
                    pages.append(Page(index, text, "NATIVE", page.get_text("words")))
                    continue
                if profile_config.get("defer_ocr_until_recovery"):
                    pages.append(Page(index,text,"NATIVE",page.get_text("words")))
                    continue
                try:
                    from ocr12 import recognize
                    pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
                    image = preprocess_ocr_image(pix)
                    native_text = text
                    selected_psm = int(psms[0]) if psms else int(self.config.get("ocr_psm",6))
                    ocr_text = ""
                    fallback_psms=psms if profile_config.get("fallback_until_minimum") else (selected_psm,)
                    for psm in fallback_psms:
                        selected_psm=int(psm)
                        options=f"--oem 3 --psm {selected_psm}"
                        ocr_text=recognize(image,self.config,options)
                        ocr_attempts+=1
                        ocr_psms.append(selected_psm)
                        ocr_pages+=1
                        if len(ocr_text.strip())>=min_ocr_chars:
                            break
                    text = "\n".join(part for part in (native_text,ocr_text) if part) if profile_config else ocr_text
                    options=f"--oem 3 --psm {selected_psm}"
                    words = []
                    coordinate_error = ""
                    try:
                        data = recognize(image, self.config, options, output_data=True)
                        scale = 72/dpi
                        for i,token in enumerate(data["text"]):
                            token = token.strip()
                            if token and float(data["conf"][i]) >= 0:
                                x,y,w,h = (int(data[k][i]) for k in ("left","top","width","height"))
                                rect = fitz.Rect(x*scale,y*scale,(x+w)*scale,(y+h)*scale)*page.derotation_matrix
                                words.append((*rect,token))
                    except Exception as exc:
                        coordinate_error = f"No se obtuvieron coordenadas OCR: {exc}"
                        ocr_errors.append(coordinate_error)
                    pages.append(Page(index, text, "OCR", words, coordinate_error))
                except Exception as exc:
                    pages.append(Page(index, text, "OCR_UNAVAILABLE", error=str(exc)))
                    ocr_errors.append(f"P\u00e1gina {index}: {exc}")
            aggregate_native = "\n".join(p.text for p in pages)
            needs_recovery = (
                len(pages) == 0
                or not re.search(r"\b(?:CIVIL\s+NUM|CASO\s+NUM|NUMERO\s+DE\s+CASO)\b",aggregate_native,re.I)
                or not re.search(r"\b(?:RESOLUCION\s+(?:Y|&)\s+ORD|MANDAMIENTO|ORDEN)\b",aggregate_native,re.I)
            )
            if complete_threshold and needs_recovery:
                with fitz.open(path) as pdf:
                    first_limit = min(3, len(pdf))
                    for psm in psms:
                        if cancel and cancel.is_set():
                            break
                        try:
                            from ocr12 import recognize
                            for index in range(first_limit):
                                if cancel and cancel.is_set():
                                    break
                                page = pdf[index]
                                pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
                                image = preprocess_ocr_image(pix)
                                piece = recognize(image, self.config, f"--oem 3 --psm {int(psm)}")
                                if piece.strip():
                                    pages[index].text = "\n".join(part for part in (pages[index].text,piece) if part)
                                    pages[index].method = "NATIVE+OCR"
                                    ocr_pages += 1
                            ocr_attempts += 1
                            ocr_psms.append(int(psm))
                        except Exception as exc:
                            ocr_errors.append(f"PSM {psm}: {exc}")
            recovery_plan=profile_config.get("recovery_plan")
            if recovery_plan:
                from ocr12 import recognize

                def profile_values():
                    doc=Document(path,pages,metadata,digest.hexdigest())
                    return {row["field"]:row["value"] or ""
                            for row in ExtractionEngine().extract(doc,profile)}

                def run_psm(page_index,psm):
                    nonlocal ocr_attempts,ocr_pages
                    if cancel and cancel.is_set():
                        return ""
                    page=pdf[page_index]
                    pix=page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False)
                    image=preprocess_ocr_image(pix)
                    options=f"--oem 3 --psm {int(psm)}"
                    try:
                        piece=recognize(image,self.config,options)
                    except Exception as exc:
                        ocr_errors.append(f"Recuperación V8.3.2 PSM {psm}, página {page_index+1}: {exc}")
                        return ""
                    ocr_attempts+=1
                    ocr_pages+=1
                    ocr_psms.append(int(psm))
                    if piece.strip():
                        pages[page_index].text="\n".join(part for part in (pages[page_index].text,piece) if part)
                        pages[page_index].method="NATIVE+OCR"
                    return piece

                def run_fallback(page_index):
                    result=""
                    for psm in psms:
                        result=run_psm(page_index,psm)
                        if len(result.strip())>=min_ocr_chars or (cancel and cancel.is_set()):
                            break
                    return result

                required=recovery_plan["required_fields"]
                entities=recovery_plan["entity_fields"]
                values=profile_values()
                if any(not values.get(name) for name in required):
                    if pages:
                        run_fallback(0)
                    values=profile_values()
                    if any(not values.get(name) for name in required):
                        for index in range(len(pages)):
                            if cancel and cancel.is_set():
                                break
                            run_fallback(index)
                        values=profile_values()
                    if any(not values.get(name) for name in required):
                        limit=min(int(recovery_plan["case_type_page_limit"]),len(pages))
                        for psm in recovery_plan["case_type_psms"]:
                            for index in range(limit):
                                run_psm(index,psm)
                                values=profile_values()
                                if all(values.get(name) for name in required) or (cancel and cancel.is_set()):
                                    break
                            if all(values.get(name) for name in required) or (cancel and cancel.is_set()):
                                break

                values=profile_values()
                if not any(values.get(name) for name in entities):
                    for index in range(len(pages)):
                        if cancel and cancel.is_set():
                            break
                        run_psm(index,recovery_plan["entity_full_scan_psm"])

                values=profile_values()
                if any(not values.get(name) for name in entities):
                    limit=min(int(recovery_plan["entity_page_limit"]),len(pages))
                    for psm in recovery_plan["entity_alternative_psms"]:
                        for index in range(limit):
                            if cancel and cancel.is_set():
                                break
                            run_psm(index,psm)
                        values=profile_values()
                        if all(values.get(name) for name in entities) or (cancel and cancel.is_set()):
                            break
        metadata.update({
            "ocr_attempts": ocr_attempts,
            "ocr_psms": ocr_psms,
            "ocr_pages_processed": ocr_pages,
            "native_pages": native_pages,
            "ocr_errors": ocr_errors,
        })
        return Document(path, pages, metadata, digest.hexdigest())


def save_document(repo, doc):
    rows = query(repo, "SELECT id FROM documents WHERE fingerprint=?", (doc.fingerprint,))
    if rows:
        return rows[0]["id"]
    did = uid()
    pages = [{"number": p.number, "text": p.text, "method": p.method, "error": p.error} for p in doc.pages]
    write(repo, "INSERT OR IGNORE INTO documents VALUES(?,?,?,?,?,?)",
          (did,str(doc.path),doc.path.name,doc.fingerprint,dump(doc.metadata),dump(pages)))
    return query(repo, "SELECT id FROM documents WHERE fingerprint=?", (doc.fingerprint,))[0]["id"]


def confirm_example(repo, field_id, doc, page_number, value, start=None, split="TRAIN"):
    if split not in ("TRAIN", "VALIDATION") or not value.strip():
        raise ValueError("Ejemplo inválido")
    page = next((p for p in doc.pages if p.number == page_number),None)
    if page is None:
        raise ValueError("Página no encontrada.")
    pos = page.text.find(value) if start is None else start
    if pos < 0 or page.text[pos:pos+len(value)] != value:
        raise ValueError("El valor no coincide con el texto original de la página.")
    did = save_document(repo, doc)
    if split == "TRAIN" and query(repo, """SELECT v.id FROM independent_validations v
        JOIN fields f ON f.profile_id=v.profile_id WHERE f.id=? AND v.document_id=?""", (field_id,did)):
        raise ValueError("Este documento está reservado para validación independiente.")
    box = locate(page,value,pos,pos+len(value))
    write(repo, """INSERT OR IGNORE INTO training_examples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (uid(),field_id,did,page_number,value,page.text[max(0,pos-500):pos+len(value)+500],
           page.text[max(0,pos-500):pos],page.text[pos+len(value):pos+len(value)+500],
           dump(box) if box else None,page.method,1,split,now()))
    if query(repo, "SELECT 1 FROM sqlite_master WHERE type='table' AND name='training_documents'"):
        from training12 import register_document
        profile_id = query(repo, "SELECT profile_id FROM fields WHERE id=?", (field_id,))[0]["profile_id"]
        register_document(repo, profile_id, did, "TRAINING" if split == "TRAIN" else "VALIDATION")


class AnchorInferenceEngine:
    VERSION = "1.1"

    def __init__(self, repo, window=160):
        self.repo, self.window = repo, max(20,min(500,int(window)))

    def generate(self, field_id):
        membership = ""
        if query(self.repo, "SELECT 1 FROM sqlite_master WHERE type='table' AND name='training_documents'"):
            membership = """ AND EXISTS(SELECT 1 FROM training_documents t JOIN fields f ON f.profile_id=t.profile_id
                WHERE f.id=e.field_id AND t.document_id=e.document_id AND t.status IN ('TRAINING','ACCEPTED'))"""
        examples = query(self.repo, """SELECT e.*,d.name FROM training_examples e JOIN documents d ON d.id=e.document_id
                         WHERE e.field_id=? AND e.confirmed=1 AND e.split='TRAIN'""" + membership, (field_id,))
        hits = {}
        for e in examples:
            before = e["before_text"][-self.window:]
            after = e["after_text"][:self.window]
            for direction, fragment in (("AFTER", before.split("\n")[-1]), ("BEFORE", after.split("\n")[0])):
                tokens = re.findall(r"[\wÀ-ÿ]+(?:[.])?|[:#º°]", fragment, re.UNICODE)
                for size in range(1, min(7,len(tokens))+1):
                    part = tokens[-size:] if direction == "AFTER" else tokens[:size]
                    phrase = " ".join(part).replace(" :", ":")
                    if not any(c.isalpha() for c in phrase) or len(phrase) < 3:
                        continue
                    key = (phrase.casefold(), direction)
                    entry = hits.setdefault(key, {"text":phrase,"examples":[]})
                    entry["examples"].append({"id":e["id"],"document_id":e["document_id"],"document":e["name"],"page":e["page"],
                                              "value":e["value"],"context":e["original_text"]})
        ranked = []
        for (_, direction), item in hits.items():
            ev = item["examples"]
            recurrence = len({e["document_id"] for e in ev}) / max(1,len({e["document_id"] for e in examples}))
            # Prefer recurring, informative labels over short fragments.
            score = round(0.75*recurrence + 0.25*min(len(item["text"])/24,1), 3)
            ranked.append((score,item["text"],direction,ev))
        ranked.sort(key=lambda x: (-x[0], -len(x[1]), x[1]))
        with self.repo.lock, self.repo.connection:
            db = self.repo.connection
            # Rejected and accepted suggestions retain their decisions across regeneration.
            db.execute("DELETE FROM anchors WHERE field_id=? AND state='SUGGESTED'", (field_id,))
            for score, phrase, direction, ev in ranked[:12]:
                db.execute("""INSERT OR IGNORE INTO anchors VALUES(?,?,?,?,?,?,?,?,?,?)""",
                           (uid(),field_id,phrase,direction,score,dump(ev),"SUGGESTED",now(),self.VERSION,"GENERATED"))
        return query(self.repo, "SELECT * FROM anchors WHERE field_id=? ORDER BY score DESC", (field_id,))

    def decide(self, anchor_id, state):
        if state not in ("ACTIVE","REJECTED","DISABLED"):
            raise ValueError(state)
        write(self.repo, "UPDATE anchors SET state=? WHERE id=?", (state,anchor_id))

    def edit(self, anchor_id, phrase, direction):
        if not norm(phrase) or direction not in ("AFTER","BEFORE"):
            raise ValueError("Ancla inválida")
        rows = query(self.repo, "SELECT * FROM anchors WHERE id=?", (anchor_id,))
        if not rows:
            raise ValueError("Ancla no encontrada")
        a = rows[0]
        evidence = []
        for item in json.loads(a["evidence_json"]):
            examples = query(self.repo,"SELECT before_text,after_text FROM training_examples WHERE id=?",(item["id"],))
            if examples:
                context = norm(examples[0]["before_text"] if direction=="AFTER" else examples[0]["after_text"]).casefold()
                matches = context.endswith(norm(phrase).casefold()) if direction=="AFTER" else context.startswith(norm(phrase).casefold())
                if matches:
                    evidence.append(item)
        write(self.repo, """INSERT OR IGNORE INTO anchors VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (uid(),a["field_id"],norm(phrase),direction,a["score"] if evidence else 0,
               dump(evidence),"SUGGESTED",now(),self.VERSION,"EDITED"))


class RuleStore:
    STRATEGIES = ("ANCHOR","REGEX","CONTEXT","POSITION","SPATIAL","MULTI_EXAMPLE","COMBINED",
                  "NEAR_EXACT_VALUE","NORMALIZED_TEXT_WHITELIST","TEMPLATE_RULE")

    def __init__(self, repo):
        self.repo = repo

    def save(self, field_id, strategy, config, rule_id=None, *, evidence_ids=(), proposal_id=None,
             expected_version=None, evidence_source="REVIEWED_PROPOSAL"):
        if strategy not in self.STRATEGIES:
            raise ValueError("Estrategia desconocida")
        from rules122 import TYPED, VARIABLE, validate
        if strategy=="TEMPLATE_RULE":
            from template_rules import validate as validate_template
            validate_template(config)
        if strategy in TYPED:
            from rules122 import entry
            config = dict(config)
            if strategy=="NORMALIZED_TEXT_WHITELIST":
                config["entries"] = [entry(e["original_value"],config.get("normalization"),e.get("canonical_value"))
                                     for e in config.get("entries",[])]
            validate(strategy,config)
        if config.get("validation_pattern"):
            re.compile(config["validation_pattern"])
        if strategy == "REGEX":
            re.compile(config["pattern"])
        elif strategy in ("ANCHOR","CONTEXT"):
            if not norm(config.get("anchor")) or config.get("direction","AFTER") not in ("AFTER","BEFORE"):
                raise ValueError("Se requiere un ancla y una dirección válida.")
        elif strategy == "POSITION":
            if int(config.get("page",1)) < 1 or not 0 <= int(config["start"]) < int(config["end"]):
                raise ValueError("Posición inválida.")
        elif strategy == "SPATIAL":
            box = config["box"]
            if len(box)!=4 or not (box[0]<box[2] and box[1]<box[3]) or int(config.get("page",1))<1:
                raise ValueError("Coordenadas inválidas.")
        elif strategy == "COMBINED":
            parts = config.get("strategies",[])
            if config.get("mode","INTERSECTION") not in ("INTERSECTION","UNION") or len(parts)<2:
                raise ValueError("Combina al menos dos estrategias con INTERSECTION o UNION.")
            for part in parts:
                if part.get("strategy") not in VARIABLE[:-1]:
                    raise ValueError("Estrategia combinada inválida.")
                if part["strategy"]=="REGEX":
                    re.compile(part["config"]["pattern"])
        with self.repo.lock, self.repo.connection:
            db = self.repo.connection
            old = db.execute("SELECT * FROM extraction_rules WHERE id=? AND field_id=?", (rule_id,field_id)).fetchone() if rule_id else None
            if expected_version is not None and (not old or old["version"] != expected_version):
                raise ValueError("La regla cambió. Genera una propuesta nueva.")
            if proposal_id:
                proposal = db.execute("SELECT state FROM rule_update_proposals WHERE id=?", (proposal_id,)).fetchone()
                if not proposal or proposal[0] != "PENDING REVIEW":
                    raise ValueError("Propuesta no disponible.")
            rid, version = (rule_id,old["version"]+1) if old else (uid(),1)
            values = (rid,field_id,strategy,dump(config),old["active"] if old else 1,version,now())
            db.execute("INSERT OR REPLACE INTO extraction_rules VALUES(?,?,?,?,?,?,?)", values)
            db.execute("INSERT INTO rule_versions(rule_id,field_id,version,strategy,config_json,created_at) VALUES(?,?,?,?,?,?)",
                       (rid,field_id,version,strategy,dump(config),now()))
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rule_definitions122'").fetchone():
                db.execute("INSERT INTO rule_definitions122 VALUES(?,?,?,?)",
                    (rid,version,strategy if strategy in TYPED else "VARIABLE",dump(config)))
            if evidence_ids:
                db.executemany("INSERT INTO rule_version_evidence VALUES(?,?,?,?)",
                    ((rid,version,e,evidence_source) for e in dict.fromkeys(evidence_ids)))
            if proposal_id:
                db.execute("UPDATE rule_update_proposals SET state='ACCEPTED' WHERE id=?", (proposal_id,))
        return rid


def seed_field(repo, field_id, anchor, pattern):
    """Import legacy field configuration once without reactivating disabled rules."""
    if pattern and not query(repo,"SELECT id FROM extraction_rules WHERE field_id=?",(field_id,)):
        rid, config = uid(),dump({"pattern":pattern})
        with repo.lock, repo.connection:
            repo.connection.execute("INSERT INTO extraction_rules VALUES(?,?,?,?,?,?,?)",
                                    (rid,field_id,"REGEX",config,1,1,now()))
            repo.connection.execute("""INSERT INTO rule_versions(rule_id,field_id,version,strategy,config_json,created_at)
                VALUES(?,?,?,?,?,?)""",(rid,field_id,1,"REGEX",config,now()))
    if anchor and not query(repo,"SELECT id FROM anchors WHERE field_id=?",(field_id,)):
        write(repo,"INSERT INTO anchors VALUES(?,?,?,?,?,?,?,?,?,?)",
              (uid(),field_id,anchor,"AFTER",0,"[]","ACTIVE",now(),"legacy","MANUAL"))


def export_knowledge(repo, profile_id):
    result = {}
    available = {r["name"] for r in query(repo,"SELECT name FROM sqlite_master WHERE type='table'")}
    for f in query(repo,"SELECT * FROM fields WHERE profile_id=?",(profile_id,)):
        fid = f["id"]
        data = {}
        for table in ("anchors","extraction_rules","rule_versions","field_options","training_examples"):
            data[table] = query(repo,f"SELECT * FROM {table} WHERE field_id=?",(fid,))
        for table in ("field_validators","learning_suggestions"):
            if table in available:
                data[table] = query(repo,f"SELECT * FROM {table} WHERE field_id=?",(fid,))
        ids = {e["document_id"] for e in data["training_examples"]}
        data["documents"] = [query(repo,"SELECT * FROM documents WHERE id=?",(did,))[0] for did in ids]
        result[f["name"]] = data
    return result


def restore_knowledge(repo, profile_id, knowledge):
    """Restore onto a newly created profile, remapping all identifiers."""
    with repo.lock, repo.connection:
        db = repo.connection
        for f in db.execute("SELECT id,name FROM fields WHERE profile_id=?",(profile_id,)).fetchall():
            data = knowledge.get(f["name"])
            if not data:
                continue
            fid = f["id"]
            for table in ("anchors","extraction_rules","rule_versions","field_options","training_examples"):
                db.execute(f"DELETE FROM {table} WHERE field_id=?",(fid,))
            for a in data["anchors"]:
                db.execute("INSERT INTO anchors VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (uid(),fid,a["text"],a["direction"],a["score"],a["evidence_json"],a["state"],
                   a["generated_at"],a["generation_version"],a["origin"]))
            rule_ids = {}
            for r in data["extraction_rules"]:
                rid = rule_ids.setdefault(r["id"],uid())
                db.execute("INSERT INTO extraction_rules VALUES(?,?,?,?,?,?,?)",
                  (rid,fid,r["strategy"],r["config_json"],r["active"],r["version"],r["created_at"]))
            for r in data["rule_versions"]:
                rid = rule_ids.setdefault(r["rule_id"],uid())
                db.execute("INSERT INTO rule_versions(rule_id,field_id,version,strategy,config_json,created_at) VALUES(?,?,?,?,?,?)",
                  (rid,fid,r["version"],r["strategy"],r["config_json"],r["created_at"]))
            for o in data["field_options"]:
                db.execute("INSERT INTO field_options VALUES(?,?,?)",(fid,o["cardinality"],o["required"]))
            doc_ids = {}
            for d in data["documents"]:
                db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?,?,?,?)",
                    (uid(),d["path"],d["name"],d["fingerprint"],d["metadata_json"],d["pages_json"]))
                doc_ids[d["id"]] = db.execute("SELECT id FROM documents WHERE fingerprint=?",(d["fingerprint"],)).fetchone()[0]
            example_ids = {}
            for e in data["training_examples"]:
                eid = uid()
                db.execute("INSERT OR IGNORE INTO training_examples VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (eid,fid,doc_ids[e["document_id"]],e["page"],e["value"],e["original_text"],e["before_text"],
                   e["after_text"],e["coordinates_json"],e["method"],e["confirmed"],e["split"],e["created_at"]))
                example_ids[e["id"]] = eid
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='training_documents'").fetchone():
                    db.execute("INSERT OR IGNORE INTO training_documents VALUES(?,?,?,?,?)",
                        (profile_id,doc_ids[e["document_id"]],"TRAINING" if e["split"]=="TRAIN" else "VALIDATION",
                         e["created_at"],e["created_at"]))
            for a in db.execute("SELECT id,evidence_json FROM anchors WHERE field_id=?",(fid,)).fetchall():
                evidence = json.loads(a["evidence_json"])
                for entry in evidence:
                    if isinstance(entry,dict):
                        entry["id"] = example_ids.get(entry.get("id"),entry.get("id"))
                        entry["document_id"] = doc_ids.get(entry.get("document_id"),entry.get("document_id"))
                db.execute("UPDATE anchors SET evidence_json=? WHERE id=?",(dump(evidence),a["id"]))
            if data.get("field_validators"):
                db.execute("INSERT OR REPLACE INTO field_validators VALUES(?,?)",(fid,data["field_validators"][0]["pattern"]))
            for s in data.get("learning_suggestions",[]):
                db.execute("INSERT OR IGNORE INTO learning_suggestions VALUES(?,?,?,?,?,?,?)",
                   (uid(),fid,s["strategy"],s["config_json"],s["evidence_json"],s["state"],s["created_at"]))


def load_formats(repo):
    formats = []
    for profile in query(repo, "SELECT * FROM profiles ORDER BY id"):
        fields = query(repo, "SELECT * FROM fields WHERE profile_id=? ORDER BY id", (profile["id"],))
        for f in fields:
            opts = query(repo, "SELECT * FROM field_options WHERE field_id=?", (f["id"],))
            f["cardinality"] = opts[0]["cardinality"] if opts else "SINGLE"
            f["required"] = bool(opts[0]["required"]) if opts else False
            f["rules"] = query(repo, "SELECT * FROM extraction_rules WHERE field_id=? AND active=1 ORDER BY id", (f["id"],))
            f["anchors"] = query(repo, "SELECT * FROM anchors WHERE field_id=? AND state='ACTIVE' ORDER BY id", (f["id"],))
            f["examples"] = query(repo, """SELECT e.*,d.fingerprint,d.pages_json FROM training_examples e
                 JOIN documents d ON d.id=e.document_id WHERE e.field_id=? AND e.confirmed=1 AND e.split='TRAIN'
                 ORDER BY e.document_id,e.page,e.value""", (f["id"],))
        profile["fields"] = fields
        vals = query(repo, "SELECT metrics_json FROM independent_validations WHERE profile_id=?", (profile["id"],))
        profile["version"] = format_signature(profile)
        profile["validation"] = [m for v in vals if (m := json.loads(v["metrics_json"])).get("format_version")==profile["version"]]
        formats.append(profile)
    return formats


def format_signature(profile):
    config = [{"name":f["name"],"cardinality":f["cardinality"],"required":f["required"],
               "output":f.get("output",{}),
               "rules":[(r["id"],r["version"],r["strategy"],r["config_json"]) for r in f["rules"]],
               "anchors":[(a["id"],a["text"],a["direction"]) for a in f["anchors"]],
               "training":[(e["fingerprint"],e["page"],e["value"]) for e in f["examples"]]} for f in profile["fields"]]
    config.append({"output_contract":profile.get("output_contract")})
    return hashlib.sha256(dump(config).encode()).hexdigest()[:12]


def locate(page, value, start, end):
    """Return a native bounding box when text can be aligned to word tokens."""
    if not page.words:
        return None
    words = page.words
    cursor = 0
    boxes = []
    for w in words:
        token = str(w[4])
        pos = page.text.find(token, cursor)
        if pos < 0:
            continue
        cursor = pos + len(token)
        if pos < end and cursor > start:
            boxes.append(w[:4])
    if not boxes:
        return None
    return [min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]


def _normalize_field_output(value,mode):
    if value is None or mode in (None,"PRESERVE"):
        return value
    if isinstance(value,list):
        return [_normalize_field_output(item,mode) for item in value]
    text=str(value)
    return {"UPPER":text.upper(),"LOWER":text.lower(),"TITLE":text.title(),
            "COMPACT":re.sub(r"\s+","",text).replace("–","-")}[mode]


class ExtractionEngine:
    def extract_field(self, doc, f, context=None):
        from rules122 import TYPED, normalize, typed_matches
        candidates, errors = [], []
        strategies = [(r["strategy"],json.loads(r["config_json"]),r["id"],r["version"]) for r in f["rules"]]
        strategies += [("ANCHOR",{"anchor":a["text"],"direction":a["direction"]},a["id"],1) for a in f["anchors"]]
        output_config=f.get("output") or next((config.get("output",{}) for _,config,_,_ in strategies
                            if isinstance(config.get("output"),dict)),{})
        if output_config.get("enabled") is False:
            output_value=output_config.get("not_detected",output_config.get("default",""))
            return {"field":f["name"],"value":None,"output_value":output_value,
                    "status":"DISABLED","candidates":[],"candidate_count":0,
                    "occurrence_count":0,"reason":"Disabled by template JSON","errors":[]}
        policies = {rid:cfg.get("multiple_match_policy","AMBIGUOUS") for _,cfg,rid,_ in strategies}
        for strategy, config, rid, version in strategies:
            if strategy=="TEMPLATE_RULE":
                from template_rules import evaluate, dependencies
                try:
                    missing=dependencies(config)-set(context or {})
                    if missing:
                        raise ValueError("Dependencias sin resolver: "+", ".join(sorted(missing)))
                    value,span,reason=evaluate(config,doc.text,context or {})
                    if value is not None and str(value)!="":
                        if reason!="default" and output_config.get("positive_value") is not None:
                            value=output_config["positive_value"]
                        value=_normalize_field_output(value,output_config.get("normalization","PRESERVE"))
                        page_no=None; start=end=0; evidence=""
                        if span:
                            offset=0
                            for page in doc.pages:
                                if offset<=span[0]<offset+len(page.text):
                                    page_no=page.number; start=span[0]-offset
                                    end=min(len(page.text),span[1]-offset)
                                    evidence=page.text[max(0,start-70):end+70]
                                    coordinates=locate(page,page.text[start:end],start,end)
                                    break
                                offset+=len(page.text)+1
                        else:
                            coordinates=None
                        if span and page_no is None:
                            coordinates=None
                        valid=all(re.fullmatch(p,str(value),re.I) for p in
                                  (config.get("validation_pattern"),f.get("validation_pattern")) if p)
                        priority=float(config.get("priority",0))
                        migration=config.get("migration",{})
                        candidates.append(dict(value=value,original_value=value,normalized_value=normalize(value),
                            field=f["name"],document=str(doc.path),strategy=strategy,
                            rule_type=config.get("extraction_type","VARIABLE"),
                            rule_id=rid,rule_version=version,page=page_no,start=start,end=end,coordinates=coordinates,
                            evidence=evidence,score=1.0,rank_score=priority+1.0,priority=priority,valid=valid,
                            validation_result="PASS" if valid else "FAIL",
                            diagnostic_status="EXTRACTED" if valid else "VALIDATION_FAILED",template_step=reason,
                            migration_status=migration.get("migration_status","PENDING"),
                            validation_status=migration.get("validation_status","PENDING"),
                            provenance=migration.get("provenance","")))
                except (ValueError,KeyError,TypeError,re.error) as exc:
                    errors.append(f"{rid}: {exc}")
                continue
            if strategy=="ORDEN_NATIVE":
                errors.append("Regla retirada. Migra el formato a una regla de plantilla.")
                continue
            for page in doc.pages:
                try:
                    matches = (typed_matches(page,f,strategy,config,self) if strategy in TYPED else
                               ((v,a,b,{}) for v,a,b in self._matches(page,f,strategy,config)))
                    for value,start,end,detail in matches:
                        original = page.text[start:end]
                        value = original if detail else norm(value)
                        value=_normalize_field_output(value,output_config.get("normalization","PRESERVE"))
                        if not value:
                            continue
                        patterns = [p for p in (config.get("validation_pattern"),f.get("validation_pattern")) if p]
                        valid = detail.get("accepted",True) and all(re.fullmatch(p,value,re.I) for p in patterns)
                        anchor = (config.get("context_anchor") or config.get("anchor") or
                                  config.get("strategy_config",{}).get("anchor") or "")
                        distance = min((abs(start-m.start()) for m in re.finditer(re.escape(anchor),page.text,re.I)),
                                       default=len(page.text)) if anchor else len(page.text)
                        boundary = int(start==0 or not page.text[start-1].isalnum()) + int(end==len(page.text) or not page.text[end].isalnum())
                        score = detail.get("match_confidence",1.0 if valid else 0.0)
                        rank = score + .05/(1+distance) + .01*boundary
                        if detail.get("accepted") and config.get("use_canonical"):
                            value = (detail.get("whitelist_match") or {}).get("canonical_value") or value
                        if output_config.get("positive_value") is not None:
                            value=output_config["positive_value"]
                        candidates.append({"value":value,"original_value":original,"normalized_value":normalize(original),
                            "field":f["name"],"document":str(doc.path),"strategy":strategy,"rule_id":rid,
                            "rule_version":version,"rule_type":strategy if strategy in TYPED else "VARIABLE",
                            "page":page.number,"start":start,"end":end,"coordinates":locate(page,original,start,end),
                            "evidence":page.text[max(0,start-70):end+70],"score":score,"rank_score":rank,
                            "valid":valid,"validation_result":"PASS" if valid else "FAIL",
                            "diagnostic_status":"EXTRACTED" if valid else
                                detail.get("match_reason","VALIDATION_FAILED"),**detail})
                except (ValueError, KeyError, re.error, IndexError, TypeError) as exc:
                    errors.append(f"{rid}: {exc}")
        # An active whitelist also guards legacy candidates in this field.
        from rules122 import whitelist_match
        guards = [(r["id"],json.loads(r["config_json"])) for r in f["rules"]
                  if r["strategy"]=="NORMALIZED_TEXT_WHITELIST"]
        if guards:
            for c in candidates:
                if c["strategy"]=="NORMALIZED_TEXT_WHITELIST":
                    continue
                matches = [(rid,cfg,whitelist_match(c["original_value"],cfg)) for rid,cfg in guards]
                rid,cfg,m = max(matches,key=lambda x:x[2]["confidence"] if x[2]["accepted"] else -1)
                c.update(whitelist_match=m["entry"],match_confidence=m["confidence"],
                         match_reason=m["reason"],match_ambiguous=m.get("ambiguous",False),whitelist_rule_id=rid)
                if not m["accepted"]:
                    c.update(valid=False,validation_result="FAIL",diagnostic_status=m["reason"])
                elif cfg.get("use_canonical") and m["entry"].get("canonical_value"):
                    c["value"] = m["entry"]["canonical_value"]
        candidates.sort(key=lambda c:(-c["rank_score"],c["page"] or 0,c["start"]))
        first = {}
        for c in sorted(candidates,key=lambda c:(c["page"] or 0,c["start"])):
            if c["valid"]:
                first.setdefault(c["rule_id"],(c["page"],c["start"]))
        distinct = {}
        for c in candidates:
            if c["valid"] and policies[c["rule_id"]]=="FIRST":
                if (c["page"],c["start"]) != first[c["rule_id"]]:
                    c["selected"] = False
            if c["valid"] and c.get("selected",True):
                distinct.setdefault(normalize(c["value"]),c["value"])
        values = list(distinct.values())
        all_policy = any(p=="ALL" for p in policies.values())
        if any(c.get("match_ambiguous") for c in candidates):
            status,reason = "AMBIGUOUS","Multiple whitelist entries match"
        elif len(values)>1 and f["cardinality"]=="SINGLE" and not all_policy:
            status,reason = "AMBIGUOUS","Multiple competing values"
        elif values:
            status,reason = "EXTRACTED",""
        elif any(c.get("match_reason")=="WHITELIST_MISMATCH" for c in candidates):
            status,reason = "WHITELIST_MISMATCH","No complete candidate equals an authorized entry"
        elif candidates:
            status,reason = "VALIDATION_FAILED","Candidates failed validation"
        elif any(p.method=="OCR_UNAVAILABLE" for p in doc.pages):
            status,reason = "OCR_UNAVAILABLE","OCR failed on one or more pages"
        elif errors:
            status,reason = "VALIDATION_FAILED","; ".join(errors)
        else:
            status,reason = "NOT_FOUND","No matching evidence"
        count = len(values)
        value = None if status=="AMBIGUOUS" else (values if (f["cardinality"]=="MULTIPLE" or all_policy) and values
                                                   else values[0] if len(values)==1 else None)
        output_value=value
        if value is None or value=="" or value==[]:
            output_value=output_config.get("not_detected",output_config.get("default",""))
        return {"field":f["name"],"value":value,"output_value":output_value,
                "status":status,"candidates":candidates,
                "candidate_count":count,"occurrence_count":len(candidates),"reason":reason,"errors":errors}

    def _matches(self, page, f, strategy, config):
        text = page.text
        if strategy == "REGEX":
            for m in re.finditer(config["pattern"],text,re.I|re.M):
                group = 1 if m.lastindex else 0
                yield m.group(group), *m.span(group)
        elif strategy in ("ANCHOR","CONTEXT"):
            if config.get("span_words") and config.get("direction","AFTER")=="AFTER":
                count = max(1,min(64,int(config["span_words"])))
                include = bool(config.get("include_anchor"))
                remaining = max(1,count-len(config["anchor"].split()) if include else count)
                anchor_pattern = re.escape(config["anchor"]).replace(r"\ ",r"\s+")
                word = r"[^\W_]+"
                pattern = r"(?<!\w)"+anchor_pattern+r"[\s:：-]+("+word+(r"\s+"+word)*(remaining-1)+r")(?!\w)"
                for m in re.finditer(pattern,text,re.I):
                    yield (m.group(),*m.span()) if include else (m.group(1),*m.span(1))
                return
            anchor = re.escape(config["anchor"]).replace(r"\ ",r"\s+")
            if config.get("direction","AFTER") == "AFTER":
                pattern = anchor + r"[ \t]*[:：]?[ \t]*([^\r\n]+)"
            else:
                pattern = r"([^\r\n]+?)[ \t]*" + anchor
            for m in re.finditer(pattern,text,re.I):
                yield m.group(1), *m.span(1)
        elif strategy == "POSITION":
            if page.number == int(config.get("page",1)):
                start, end = int(config["start"]), int(config["end"])
                if 0 <= start < end <= len(text):
                    yield text[start:end],start,end
        elif strategy == "SPATIAL":
            box = config["box"]
            if page.number == int(config.get("page",1)):
                selected = [w for w in page.words if w[0]>=box[0] and w[1]>=box[1] and w[2]<=box[2] and w[3]<=box[3]]
                value = " ".join(w[4] for w in selected)
                if value:
                    match = re.search(r"\s+".join(re.escape(w[4]) for w in selected),text)
                    if match:
                        yield match.group(),*match.span()
        elif strategy == "MULTI_EXAMPLE":
            values = sorted({e["value"] for e in f["examples"]})
            if not values:
                return
            # Keep alphabetic examples literal. Only shared numeric slots generalize.
            def skeleton(v):
                return re.sub(r"\d+","#",norm(v).casefold())
            shared = len(values)>1 and len({skeleton(v) for v in values})==1 and bool(re.search(r"\d",values[0]))
            def pattern_for(v):
                return "".join(r"\d+" if shared and p.isdigit() else r"\s+" if p.isspace() else re.escape(p)
                               for p in re.split(r"(\d+|\s+)",v))
            pattern = "(?:"+"|".join(dict.fromkeys(pattern_for(v) for v in values))+")"
            prefix = re.escape(config["anchor"])+r"[ \t:]*" if config.get("anchor") else ""
            for m in re.finditer(prefix+r"(?<!\w)("+pattern+r")(?!\w)",text,re.I):
                yield m.group(1),*m.span(1)
        elif strategy == "COMBINED":
            groups = [list(self._matches(page,f,p["strategy"],p["config"])) for p in config["strategies"]]
            if config.get("mode","INTERSECTION")=="UNION":
                seen = set()
                for group in groups:
                    for value,start,end in group:
                        key = (norm(value).casefold(),start,end)
                        if key not in seen:
                            seen.add(key)
                            yield value,start,end
            elif groups:
                for value,start,end in groups[0]:
                    if all(any(norm(v).casefold()==norm(value).casefold() and a<end and b>start
                               for v,a,b in group) for group in groups[1:]):
                        yield value,start,end
        else:
            raise ValueError("Estrategia desconocida")

    def extract(self, doc, profile):
        from template_rules import dependencies
        fields=profile["fields"]; by_name={f["name"]:f for f in fields}
        results={}; context={}; visiting=set()
        def resolve(name):
            if name in results: return
            if name in visiting: raise ValueError("Dependencia circular: "+name)
            if name not in by_name: raise ValueError("Campo dependiente inexistente: "+name)
            visiting.add(name)
            f=by_name[name]
            for r in f["rules"]:
                if r["strategy"]=="TEMPLATE_RULE":
                    for dep in sorted(dependencies(json.loads(r["config_json"]))): resolve(dep)
            result=self.extract_field(doc,f,context)
            results[name]=result; context[name]=result["value"] or ""
            visiting.remove(name)
        for f in fields: resolve(f["name"])
        return [results[f["name"]] for f in fields]

    def extract_profile_field(self, doc, profile, field):
        return next(r for r in self.extract(doc,profile) if r["field"]==field["name"])


DEFAULT_WEIGHTS = {"structure":15,"field":25,"anchor":15,"context":15,"pattern":20,"validation":10,"spatial":10}


class FormatMatchingEngine:
    def __init__(self, config=None):
        config = config or {}
        self.weights = config.get("weights",DEFAULT_WEIGHTS)
        self.threshold = float(config.get("threshold",0.65))
        self.margin = float(config.get("margin",0.10))
        if not (0 <= self.threshold <= 1 and 0 <= self.margin <= 1):
            raise ValueError("El umbral y la diferencia deben estar entre 0 y 1.")
        if not all(math.isfinite(float(v)) and float(v)>=0 for v in self.weights.values()):
            raise ValueError("Los pesos deben ser números finitos no negativos.")
        self.weights = {k:float(v) for k,v in self.weights.items()}
        if not any(self.weights.get(k,0)>0 for k in DEFAULT_WEIGHTS):
            raise ValueError("Configura al menos un peso válido.")
        self.extractor = ExtractionEngine()

    def compare(self, doc, profile):
        fields = profile["fields"]
        extracted = self.extractor.extract(doc, profile)
        matched = [r["field"] for r in extracted if r["status"] == "EXTRACTED"]
        missing = [f["name"] for f,r in zip(fields,extracted) if r["status"] != "EXTRACTED"]
        scores = dict.fromkeys(DEFAULT_WEIGHTS, None)
        evidence = {}
        if fields:
            scores["field"] = len(matched)/len(fields)
        for dimension, strategy in (("anchor","ANCHOR"),("context","CONTEXT"),("pattern","REGEX"),("spatial","SPATIAL")):
            configured = []
            for f in fields:
                if strategy == "ANCHOR":
                    available = bool(f["anchors"])
                    anchor_ids = {a["id"] for a in f["anchors"]}
                    success = any(c["rule_id"] in anchor_ids and c["valid"] for r in extracted
                                  if r["field"]==f["name"] for c in r["candidates"]) if available else False
                else:
                    rule_ids = {r["id"] for r in f["rules"] if r["strategy"]==strategy}
                    available = bool(rule_ids)
                    success = any(c["rule_id"] in rule_ids and c["valid"] for r in extracted
                                  if r["field"]==f["name"] for c in r["candidates"])
                if available:
                    configured.append(success)
            if configured:
                scores[dimension] = sum(configured)/len(configured)
        # Page count and line density from confirmed training documents only.
        docs = {}
        for f in fields:
            for e in f["examples"]:
                docs[e["fingerprint"]] = json.loads(e["pages_json"])
        if docs:
            def shape(pages):
                return len(pages), sum(len(p["text"].splitlines()) for p in pages)/max(1,len(pages))
            n, density = shape([{"text":p.text} for p in doc.pages])
            similarities = []
            for pages in docs.values():
                pn,pd = shape(pages)
                similarities.append((min(n,pn)/max(n,pn,1) + min(density,pd)/max(density,pd,1))/2)
            scores["structure"] = sum(similarities)/len(similarities)
        if profile["validation"]:
            vals = [v["format_success"] for v in profile["validation"] if v.get("format_success") is not None]
            if vals:
                scores["validation"] = sum(vals)/len(vals)
        available = [(self.weights.get(k,0),v) for k,v in scores.items() if v is not None and self.weights.get(k,0)>0]
        score = sum(w*v for w,v in available)/max(1,sum(w for w,v in available))
        # One field alone cannot establish a format, even with perfect matches.
        if len(matched) < 2:
            score = min(score,0.49)
        if len(docs) < 2:
            score = min(score,0.64)
        spans = {(c["page"],c["start"],c["end"]) for r in extracted if r["status"]=="EXTRACTED"
                 for c in r["candidates"] if c["valid"]}
        sufficient = len(matched)>=2 and len(spans)>=2 and len(docs)>=2
        return {"id":profile["id"],"name":profile["name"],"version":profile["version"],"scores":scores,"score":round(score,4),
                "matched":matched,"missing":missing,"extraction":extracted,"sufficient":sufficient,
                "training_document_count":len(docs),
                "required_missing":[f["name"] for f in fields if f["required"] and f["name"] in missing],
                "evidence":{r["field"]:r["candidates"] for r in extracted if r["candidates"]}}

    def classify(self, doc, formats):
        candidates = sorted((self.compare(doc,f) for f in formats), key=lambda c:(-c["score"],c["id"]))
        best = candidates[0] if candidates else None
        second = candidates[1] if len(candidates)>1 else None
        gap = (best["score"] - second["score"]) if second else (best["score"] if best else 0)
        if any(p.method=="OCR_UNAVAILABLE" for p in doc.pages):
            status, reason = "REVIEW","OCR_FAILURE"
        elif best and not best["sufficient"] and best["matched"]:
            status, reason = "REVIEW","LOW_COMPATIBILITY"
        elif not best or best["score"] < self.threshold:
            status, reason = ("REVIEW","LOW_COMPATIBILITY") if best and best["matched"] else ("UNKNOWN","UNKNOWN_FORMAT")
        elif second and gap < self.margin:
            status, reason = "REVIEW","AMBIGUOUS_FORMAT"
        elif best["required_missing"]:
            status, reason = "REVIEW","MISSING_REQUIRED_FIELDS"
        elif any(r["status"]=="AMBIGUOUS" for r in best["extraction"]):
            status, reason = "REVIEW","MULTIPLE_FIELD_CANDIDATES"
        else:
            status, reason = "MATCH",""
        return {"best":best,"second":second,"gap":round(gap,4),"status":status,"reason":reason,"candidates":candidates}


def discover(folder, recursive=True):
    found, errors, seen = [], [], set()
    def onerror(exc):
        errors.append(str(exc))
    if recursive:
        iterator = ((Path(root)/name) for root,dirs,files in os.walk(folder,onerror=onerror,followlinks=False)
                    for name in files)
    else:
        try:
            iterator = list(Path(folder).iterdir())
        except OSError as exc:
            return [],[str(exc)]
    for path in iterator:
        if path.suffix.lower() != ".pdf":
            continue
        try:
            if path.is_dir():
                continue
            key = os.path.normcase(str(path.resolve()))
            if key not in seen:
                seen.add(key)
                found.append(Path(key))
        except OSError as exc:
            errors.append(str(exc))
    return sorted(found,key=str), errors


def validate_independently(repo, profile, doc, expected):
    """Compare against explicitly confirmed values on a held-out document."""
    if any(e["fingerprint"] == doc.fingerprint for f in profile["fields"] for e in f["examples"]):
        raise ValueError("El documento pertenece al entrenamiento. Usa un documento independiente.")
    if not expected:
        raise ValueError("Se necesitan valores de referencia confirmados.")
    extracted = ExtractionEngine().extract(doc,profile)
    metrics = {}
    for r in extracted:
        if r["field"] not in expected:
            continue
        target = expected[r["field"]]
        target = target if isinstance(target,list) else [target]
        actual = r["value"] if isinstance(r["value"],list) else ([r["value"]] if r["value"] else [])
        same = {norm(v).casefold() for v in target} == {norm(v).casefold() for v in actual}
        metrics[r["field"]] = {"success":same and r["status"]=="EXTRACTED",
          "false_positive":bool(actual) and not same,"missing":not actual,
          "ambiguous":r["status"]=="AMBIGUOUS","expected":target,"actual":actual}
    if not metrics:
        raise ValueError("Los campos de referencia no pertenecen al formato.")
    did = save_document(repo,doc)
    complete = len(metrics)==len(profile["fields"])
    payload = {"fields":metrics,"field_success":sum(m["success"] for m in metrics.values())/len(metrics),
               "format_success":float(all(m["success"] for m in metrics.values())) if complete else None,
               "format_version":profile["version"],"coverage":len(metrics)/max(1,len(profile["fields"]))}
    write(repo,"INSERT INTO independent_validations VALUES(?,?,?,?,?)",
          (uid(),profile["id"],did,dump(payload),now()))
    return payload


def process_file(path, root, formats, matcher, reader, cancel=None):
    rid = uid()
    base = {"id":rid,"path":str(path),"name":path.name,"relative":os.path.relpath(path,root),
            "timestamp":now(),"pages":0,"method":"","processing":"OK"}
    try:
        doc = reader.read(path,cancel)
        result = matcher.classify(doc,formats)
        return base | {"pages":len(doc.pages),"method":doc.method,"classification":result,
                       "page_errors":[p.error for p in doc.pages if p.error]}
    except InterruptedError:
        raise
    except Exception as exc:
        return base | {"processing":"ERROR","classification":{"best":None,"second":None,"gap":0,
            "status":"ERROR","reason":"DOCUMENT_PROCESSING_ERROR","candidates":[]},"page_errors":[str(exc)]}


def save_run(repo, run_id, root, results, status):
    with repo.lock, repo.connection:
        db = repo.connection
        db.execute("INSERT INTO extraction_runs VALUES(?,?,?,?)",(run_id,str(root),status,now()))
        for r in results:
            for c in r["classification"]["candidates"]:
                exists = db.execute("SELECT 1 FROM profiles WHERE id=?",(c["id"],)).fetchone()
                db.execute("INSERT INTO format_matches VALUES(?,?,?,?,?)",
                           (uid(),run_id,r["id"],c["id"] if exists else None,dump(c)))
            db.execute("INSERT INTO extraction_results VALUES(?,?,?,?)",(uid(),run_id,r["id"],dump(r)))


class ExcelReportExporter:
    def export(self, path, results):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.formatting.rule import CellIsRule
        from openpyxl.utils import get_column_letter
        if len(results)>1048575 or sum(len(r["classification"]["candidates"]) for r in results)>1048575:
            raise ValueError("El informe supera el límite de filas de Excel. Divide la carpeta en lotes.")
        truncations = []
        wb = Workbook(write_only=True)
        from openpyxl.cell import WriteOnlyCell
        headers = [
          ["DOCUMENT_ID","DOCUMENT_NAME","DOCUMENT_PATH","RELATIVE_PATH","PAGE_COUNT","EXTRACTION_METHOD",
           "BEST_FORMAT","BEST_SCORE","SECOND_BEST_FORMAT","SECOND_BEST_SCORE","SCORE_DIFFERENCE",
           "CLASSIFICATION_STATUS","MISSING_FIELDS","PROCESSING_STATUS","PROCESSING_TIMESTAMP"],
          ["DOCUMENT_ID","DOCUMENT_NAME","FORMAT_ID","FORMAT_NAME","STRUCTURE_SCORE","FIELD_SCORE",
           "ANCHOR_SCORE","CONTEXT_SCORE","PATTERN_SCORE","VALIDATION_SCORE","FINAL_SCORE","MATCHED_FIELDS",
           "MISSING_FIELDS","MATCH_EVIDENCE","CANDIDATE_RANK","SPATIAL_SCORE"],
          ["DOCUMENT_ID","DOCUMENT_NAME","FORMAT_NAME","FORMAT_VERSION","CLASSIFICATION_STATUS"],
          ["DOCUMENT_ID","DOCUMENT_NAME","DOCUMENT_PATH","CLASSIFICATION_STATUS","BEST_FORMAT","BEST_SCORE",
           "SECOND_BEST_FORMAT","SECOND_BEST_SCORE","REVIEW_REASON","MISSING_FIELDS","EXTRACTION_ERRORS","SUGGESTED_ACTION"]]
        field_names = list(dict.fromkeys(r["field"] for item in results
            for c in item["classification"]["candidates"] for r in c["extraction"]))
        if len(field_names)+6>16384:
            raise ValueError("El informe supera el límite de columnas de Excel.")
        headers[2] += field_names + ["EXTRACTION_DIAGNOSTICS"]
        sheets = [wb.create_sheet(name) for name in ("DOCUMENT CLASSIFICATION","FORMAT COMPARISON","EXTRACTION RESULTS","REVIEW REQUIRED")]
        for ws,head in zip(sheets,headers):
            ws.freeze_panes = "A2"
            for i,h in enumerate(head,1):
                ws.column_dimensions[get_column_letter(i)].width = min(48,max(16,len(h)+3))
            cells = []
            for h in head:
                cell = WriteOnlyCell(ws,value=sanitize_excel_cell(h,truncations,worksheet=ws.title,field=h))
                cell.font = Font(name="Calibri",bold=True,color="FFFFFF")
                cell.fill = PatternFill("solid",fgColor="245A81")
                cells.append(cell)
            ws.append(cells)
        counts = [1,1,1,1]
        def append(index, values):
            ws = sheets[index]
            row = []
            for col,value in enumerate(values):
                value = sanitize_excel_cell(value,truncations,document=values[0] if values else None,
                                            worksheet=ws.title,field=headers[index][col])
                if isinstance(value,str):
                    cell = WriteOnlyCell(ws,value=value)
                    cell.data_type = "s"
                    row.append(cell)
                else:
                    row.append(value)
            ws.append(row)
            counts[index] += 1
        for item in results:
            cl = item["classification"]
            b,s = cl["best"] or {},cl["second"] or {}
            missing = ", ".join(b.get("missing",[]))
            append(0,[item["id"],item["name"],item["path"],item["relative"],item["pages"],item["method"],
                b.get("name"),b.get("score"),s.get("name"),s.get("score"),cl["gap"],cl["status"],
                missing,item["processing"],item["timestamp"]])
            for rank,c in enumerate(cl["candidates"],1):
                sc = c["scores"]
                append(1,[item["id"],item["name"],c["id"],c["name"],
                    *(sc[k] for k in ("structure","field","anchor","context","pattern","validation")),
                    c["score"],", ".join(c["matched"]),", ".join(c["missing"]),dump(c["evidence"]),rank,sc["spatial"]])
            extracted = {r["field"]:r["value"] for r in b.get("extraction",[])}
            append(2,[item["id"],item["name"],b.get("name"),b.get("version"),cl["status"],
                *(dump(extracted[n]) if isinstance(extracted.get(n),list) else extracted.get(n) for n in field_names),
                dump(b.get("extraction",[]))])
            if cl["status"] != "MATCH":
                append(3,[item["id"],item["name"],item["path"],cl["status"],b.get("name"),b.get("score"),
                    s.get("name"),s.get("score"),cl["reason"],missing,"; ".join(item["page_errors"]),
                    "Revisar el documento y confirmar el formato y los valores."])
        for ws,head,count in zip(sheets,headers,counts):
            ws.auto_filter.ref = f"A1:{get_column_letter(len(head))}{count}"
        for ws,col,count in ((sheets[0],"L",counts[0]),(sheets[3],"D",counts[3])):
            if count>1:
                for status,color in (("MATCH","D9EAD3"),("REVIEW","FFF2CC"),("UNKNOWN","FCE5CD"),("ERROR","F4CCCC")):
                    ws.conditional_formatting.add(f"{col}2:{col}{count}",
                        CellIsRule(operator="equal",formula=[f'"{status}"'],fill=PatternFill("solid",fgColor=color)))
        wb.save(path)
        write_diagnostics(path,truncations)
