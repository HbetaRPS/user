"""Version 1.2 services. Batch data is committed one document at a time."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import os
import tempfile
import uuid
from contextlib import closing
import unicodedata
from collections import Counter
from pathlib import Path

from learning import (Document, Page, ExtractionEngine, RuleStore, dump, format_signature,
                      migrate, now, query, uid, write)


def integrity(repo):
    with repo.lock:
        result = repo.connection.execute("PRAGMA integrity_check").fetchone()[0]
        foreign = repo.connection.execute("PRAGMA foreign_key_check").fetchall()
    if result != "ok" or foreign:
        raise RuntimeError(f"SQLite requiere revisión. Integridad: {result}; referencias: {len(foreign)}")


def migrate12(repo, db_path):
    """Back up before any migration; keep the original schema and records."""
    with repo.lock:
        exists = repo.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
        version = repo.connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] if exists else 0
    if version is not None and version >= 5:
        integrity(repo)
        return None
    if version is not None and version >= 4:
        backup=None
        if Path(db_path).exists() and Path(db_path).stat().st_size:
            folder=Path(db_path).parent/"backups"
            folder.mkdir(parents=True,exist_ok=True)
            backup=folder/("profiles_before_format_designer_"+uid()+".sqlite3")
            with repo.lock,closing(sqlite3.connect(backup)) as dest:
                repo.connection.backup(dest)
                if dest.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise RuntimeError("La copia de seguridad anterior al diseñador no superó la verificación.")
        from migration125 import migrate_format_designer
        migrate_format_designer(repo)
        integrity(repo)
        return backup
    backup = None
    if Path(db_path).exists() and Path(db_path).stat().st_size:
        folder = Path(db_path).parent / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        backup = folder / ("profiles_before_rules122_" + uid() + ".sqlite3")
        with repo.lock, closing(sqlite3.connect(backup)) as dest:
            repo.connection.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("La copia de seguridad no superó la verificación.")
    if version is not None and version >= 3:
        from migration122 import migrate_rules
        migrate_rules(repo)
        from migration125 import migrate_format_designer
        migrate_format_designer(repo)
        integrity(repo)
        return backup
    if version is not None and version >= 2:
        from training12 import migrate_training
        migrate_training(repo)
        from migration122 import migrate_rules
        migrate_rules(repo)
        from migration125 import migrate_format_designer
        migrate_format_designer(repo)
        integrity(repo)
        return backup
    migrate(repo)
    with repo.lock, repo.connection:
        db = repo.connection
        if not db.in_transaction:
            db.execute("BEGIN")
        for sql in (
            """CREATE TABLE IF NOT EXISTS format_settings(profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
                folder TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0, published_version TEXT)""",
            """CREATE TABLE IF NOT EXISTS field_validators(field_id INTEGER PRIMARY KEY REFERENCES fields(id) ON DELETE CASCADE,
                pattern TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS format_snapshots(id TEXT PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                version TEXT NOT NULL, definition_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(profile_id,version))""",
            """CREATE TABLE IF NOT EXISTS document_layout(document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                page INTEGER NOT NULL, words_json TEXT NOT NULL, error TEXT NOT NULL, PRIMARY KEY(document_id,page))""",
            """CREATE TABLE IF NOT EXISTS run_details(run_id TEXT PRIMARY KEY REFERENCES extraction_runs(id) ON DELETE CASCADE,
                config_json TEXT NOT NULL, total INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS batch_index(run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
                document_id TEXT NOT NULL, path TEXT NOT NULL, fingerprint TEXT, ordinal INTEGER NOT NULL,
                PRIMARY KEY(run_id,path), UNIQUE(run_id,document_id))""",
            """CREATE TABLE IF NOT EXISTS run_files(run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
                path TEXT NOT NULL, ordinal INTEGER NOT NULL, PRIMARY KEY(run_id,path))""",
            """CREATE TABLE IF NOT EXISTS review_feedback(id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
                document_id TEXT NOT NULL, decision TEXT NOT NULL, profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
                note TEXT NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS learning_suggestions(id TEXT PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
                strategy TEXT NOT NULL, config_json TEXT NOT NULL, evidence_json TEXT NOT NULL, state TEXT NOT NULL,
                created_at TEXT NOT NULL, UNIQUE(field_id,strategy,config_json))""",
            """CREATE TABLE IF NOT EXISTS triangulation_runs(id TEXT PRIMARY KEY, profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS triangulation_items(run_id TEXT NOT NULL REFERENCES triangulation_runs(id) ON DELETE CASCADE,
                ordinal INTEGER NOT NULL, result_json TEXT NOT NULL, PRIMARY KEY(run_id,ordinal))""",
            """CREATE INDEX IF NOT EXISTS result_run_document ON extraction_results(run_id,document_id)""",
            """CREATE INDEX IF NOT EXISTS match_run_document ON format_matches(run_id,document_id)""",
            """CREATE INDEX IF NOT EXISTS feedback_run_document ON review_feedback(run_id,document_id,created_at)""",
            """CREATE INDEX IF NOT EXISTS validation_profile ON independent_validations(profile_id,created_at)""",
            """CREATE INDEX IF NOT EXISTS batch_fingerprint ON batch_index(run_id,fingerprint)""",
        ):
            db.execute(sql)
        db.execute("INSERT INTO schema_migrations VALUES(2,?)",(now(),))
    from training12 import migrate_training
    migrate_training(repo)
    from migration122 import migrate_rules
    migrate_rules(repo)
    from migration125 import migrate_format_designer
    migrate_format_designer(repo)
    integrity(repo)
    return backup


def models(repo, include_archived=False):
    """Load definitions once. Training document text is shared within a model."""
    result = []
    for p in query(repo,"""SELECT p.*,s.folder,s.archived,s.published_version FROM profiles p
                           LEFT JOIN format_settings s ON s.profile_id=p.id ORDER BY p.id"""):
        if p["archived"] and not include_archived:
            continue
        contract=query(repo,"SELECT contract_json FROM format_output_settings WHERE profile_id=?",(p["id"],))
        p["output_contract"]=json.loads(contract[0]["contract_json"]) if contract else None
        p["fields"] = query(repo,"SELECT * FROM fields WHERE profile_id=? ORDER BY id",(p["id"],))
        p["training_docs"] = {}
        for f in p["fields"]:
            field_output=query(repo,"SELECT output_json FROM field_output_settings WHERE field_id=?",(f["id"],))
            f["output"]=json.loads(field_output[0]["output_json"]) if field_output else {}
            opts = query(repo,"SELECT * FROM field_options WHERE field_id=?",(f["id"],))
            f["cardinality"] = opts[0]["cardinality"] if opts else "SINGLE"
            f["required"] = bool(opts and opts[0]["required"])
            validators = query(repo,"SELECT pattern FROM field_validators WHERE field_id=?",(f["id"],))
            f["validation_pattern"] = validators[0]["pattern"] if validators else ""
            f["rules"] = query(repo,"SELECT * FROM extraction_rules WHERE field_id=? AND active=1 ORDER BY id",(f["id"],))
            f["anchors"] = query(repo,"SELECT * FROM anchors WHERE field_id=? AND state='ACTIVE' ORDER BY id",(f["id"],))
            f["examples"] = query(repo,"""SELECT e.id,e.field_id,e.document_id,e.page,e.value,e.coordinates_json,d.fingerprint
                 FROM training_examples e JOIN documents d ON d.id=e.document_id
                 JOIN training_documents t ON t.document_id=e.document_id AND t.profile_id=?
                 WHERE t.status IN ('TRAINING','ACCEPTED') AND e.field_id=? AND e.confirmed=1 AND e.split='TRAIN'
                 ORDER BY d.fingerprint,e.page,e.value""",(p["id"],f["id"]))
            for e in f["examples"]:
                if e["fingerprint"] not in p["training_docs"]:
                    row = query(repo,"SELECT pages_json FROM documents WHERE id=?",(e["document_id"],))[0]
                    p["training_docs"][e["fingerprint"]] = summarize_pages(json.loads(row["pages_json"]),p["fields"])
        p["version"] = hashlib.sha256(dump({"base":format_signature(p),
            "validators":[(f["id"],f["validation_pattern"]) for f in p["fields"]]}).encode()).hexdigest()[:12]
        p["validation"] = [m for r in query(repo,"SELECT metrics_json FROM independent_validations WHERE profile_id=?",(p["id"],))
                            if (m := json.loads(r["metrics_json"])).get("format_version")==p["version"]]
        result.append(p)
    return result


def snapshot(repo, profile):
    # No document bodies are copied into a format version.
    definition = {k:v for k,v in profile.items() if k not in ("training_docs","validation")}
    write(repo,"INSERT OR IGNORE INTO format_snapshots VALUES(?,?,?,?,?)",
          (uid(),profile["id"],profile["version"],dump(definition),now()))


def tokens(text):
    text = unicodedata.normalize("NFKD",text or "").casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    stop = {"para","del","las","los","una","con","por","the","and","for","from","page","pagina","de","el","la","en","of"}
    return {t for t in re.findall(r"[a-z]{3,}",text) if t not in stop}


def summarize_pages(pages, fields):
    text = "\n".join(p["text"] for p in pages)
    positions = [(text.casefold().find(f["name"].casefold()),f["name"]) for f in fields]
    return {"tokens":sorted(tokens(text)),"order":[name for pos,name in sorted(positions) if pos>=0]}


class Matcher:
    """Probe evidence for each format, then extract only after a decision."""
    DEFAULTS = {"semantic":20,"field":20,"anchor":15,"context":15,"pattern":15,
                "spatial":5,"structure":5,"validation":5}

    def __init__(self, profiles, config=None):
        config = config or {}
        self.weights = {k:float(v) for k,v in (self.DEFAULTS | config.get("weights",{})).items()}
        self.threshold = float(config.get("threshold",0.65))
        self.margin = float(config.get("margin",0.10))
        if not 0<=self.threshold<=1 or not 0<=self.margin<=1 or not all(0<=v<float("inf") for v in self.weights.values()):
            raise ValueError("Umbrales o pesos de clasificación inválidos.")
        self.profiles = profiles
        self.extractor = ExtractionEngine()
        self.vocabulary = {}
        for p in profiles:
            counts = Counter()
            for summary in p["training_docs"].values():
                counts.update(summary["tokens"])
            self.vocabulary[p["id"]] = {t for t,n in counts.items() if n>=2}
        self.frequency = Counter(t for vocab in self.vocabulary.values() for t in vocab)

    def compare(self, doc, p):
        text = doc.text
        document_tokens = tokens(text)
        vocab = self.vocabulary[p["id"]]
        importance = lambda t: 1/(1+self.frequency[t])
        semantic = (sum(importance(t) for t in vocab & document_tokens) /
                    sum(importance(t) for t in vocab)) if vocab else None
        probes = self.extractor.extract(doc,p)
        labels = []
        components = {"anchor":[],"context":[],"pattern":[],"spatial":[]}
        evidence = {}
        for f,r in zip(p["fields"],probes):
            label = bool(re.search(r"(?<!\w)"+re.escape(f["name"])+r"(?!\w)",text,re.I))
            labels.append(label)
            valid = [c for c in r["candidates"] if c.get("valid",True)]
            if label or valid:
                evidence[f["name"]] = {"label":label,"candidates":valid}
            anchor_ids = {a["id"] for a in f["anchors"]}
            if anchor_ids:
                components["anchor"].append(any(c["rule_id"] in anchor_ids for c in valid))
            for key,strategy in (("context","CONTEXT"),("pattern","REGEX"),("spatial","SPATIAL")):
                ids = {r["id"] for r in f["rules"] if r["strategy"]==strategy}
                if ids:
                    components[key].append(any(c["rule_id"] in ids for c in valid))
        scores = {"semantic":semantic,"field":sum(labels)/len(labels) if labels else None}
        scores.update({k:sum(v)/len(v) if v else None for k,v in components.items()})
        shapes = []
        for summary in p["training_docs"].values():
            # Layout order of known labels carries more information than page count.
            shapes.append(summary["order"])
        current = sorted((text.casefold().find(f["name"].casefold()),f["name"]) for f in p["fields"]
                         if f["name"].casefold() in text.casefold())
        order = [name for _,name in current]
        similarities = []
        for shape in shapes:
            pairs = [(a,b) for i,a in enumerate(shape) for b in shape[i+1:]]
            if pairs:
                similarities.append(sum(a in order and b in order and order.index(a)<order.index(b) for a,b in pairs)/len(pairs))
        scores["structure"] = sum(similarities)/len(similarities) if similarities else None
        vals = [v["format_success"] for v in p["validation"] if v.get("format_success") is not None]
        scores["validation"] = sum(vals)/len(vals) if vals else None
        available = [(self.weights.get(k,0),v) for k,v in scores.items() if v is not None and self.weights.get(k,0)>0]
        score = sum(w*v for w,v in available)/sum(w for w,v in available) if available else 0
        supported = [r["field"] for r in probes if any(c.get("valid",True) for c in r["candidates"])]
        spans = {(c["page"],c["start"],c["end"]) for r in probes for c in r["candidates"] if c.get("valid",True)}
        sufficient = len(p["training_docs"])>=2 and len(supported)>=2 and len(spans)>=2
        if not sufficient:
            score = min(score,0.64)
        return {"id":p["id"],"name":p["name"],"version":p["version"],"score":round(score,4),"scores":scores,
                "matched":supported,"missing":[f["name"] for f in p["fields"] if f["name"] not in supported],
                "evidence":evidence,"training_count":len(p["training_docs"]),
                "sufficient":sufficient}

    def classify(self, doc):
        candidates = sorted((self.compare(doc,p) for p in self.profiles),key=lambda c:(-c["score"],c["id"]))
        best = candidates[0] if candidates else None
        second = candidates[1] if len(candidates)>1 else None
        gap = round(best["score"]-second["score"],4) if second else (best["score"] if best else 0)
        if any(p.method=="OCR_UNAVAILABLE" for p in doc.pages):
            status,reason = "REVIEW","OCR_FAILURE"
        elif not best or not best["matched"]:
            status,reason = "UNKNOWN","UNKNOWN_FORMAT"
        elif not best["sufficient"] or best["score"]<self.threshold:
            status,reason = "REVIEW","LOW_COMPATIBILITY"
        elif second and gap<self.margin:
            status,reason = "REVIEW","AMBIGUOUS_FORMAT"
        else:
            status,reason = "MATCH",""
        return {"best":best,"second":second,"gap":gap,"status":status,"reason":reason,"candidates":candidates}


def begin_run(repo, root, paths, profiles, config):
    rid = uid()
    for p in profiles:
        snapshot(repo,p)
    # Freeze definitions for review and reproducibility, even after later edits.
    frozen = [{k:v for k,v in p.items() if k!="training_docs"} for p in profiles]
    with repo.lock, repo.connection:
        db = repo.connection
        db.execute("INSERT INTO extraction_runs VALUES(?,?,?,?)",(rid,str(root),"RUNNING",now()))
        db.execute("INSERT INTO run_details VALUES(?,?,?,?)",
                   (rid,dump({"profiles":frozen,**config}),len(paths),now()))
        db.executemany("INSERT INTO run_files VALUES(?,?,?)",
            ((rid,str(p),i) for i,p in enumerate(paths)))
    return rid


def finish_run(repo, rid, status):
    with repo.lock, repo.connection:
        repo.connection.execute("UPDATE extraction_runs SET status=? WHERE id=?",(status,rid))
        repo.connection.execute("UPDATE run_details SET updated_at=? WHERE run_id=?",(now(),rid))


def process_document(path, root, reader, matcher, cancel):
    item = {"id":uid(),"path":str(path),"name":path.name,"relative":os.path.relpath(path,root),
            "timestamp":now(),"pages":0,"method":"","processing":"OK","fingerprint":None,"page_errors":[]}
    try:
        doc = reader.read(path,cancel)
        cl = matcher.classify(doc)
        extraction = []
        published = False
        if cl["status"]=="MATCH":
            profile = next(p for p in matcher.profiles if p["id"]==cl["best"]["id"])
            extraction = ExtractionEngine().extract(doc,profile)
            published = profile.get("published_version")==profile["version"]
        item.update(pages=len(doc.pages),method=doc.method,fingerprint=doc.fingerprint,classification=cl,
                    extraction=extraction,format_published=published,page_errors=[p.error for p in doc.pages if p.error],
                    extraction_status=("REVIEW" if any(r["status"]!="EXTRACTED" for r in extraction)
                                       else "EXTRACTED") if cl["status"]=="MATCH" else "NOT_RUN")
        item["review_required"] = (cl["status"]!="MATCH" or item["extraction_status"]=="REVIEW"
                                   or bool(item["page_errors"]) or not published)
        return item,doc
    except InterruptedError:
        raise
    except Exception as exc:
        item.update(processing="ERROR",classification={"best":None,"second":None,"gap":0,"status":"ERROR",
                    "reason":"DOCUMENT_PROCESSING_ERROR","candidates":[]},extraction=[],
                    extraction_status="PROCESSING_ERROR",review_required=True,page_errors=[str(exc)])
        return item,None


def batch_document_id(rid, path):
    """Stable ID for both pending manifest entries and their eventual results."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, rid + "/" + str(path)))


def commit_document(repo, rid, item, doc):
    """One short transaction per completed document, including its evidence."""
    with repo.lock, repo.connection:
        db = repo.connection
        if db.execute("SELECT 1 FROM batch_index WHERE run_id=? AND path=?",(rid,item["path"])).fetchone():
            return False
        item["id"] = batch_document_id(rid,item["path"])
        if doc:
            prior = db.execute("SELECT document_id FROM batch_index WHERE run_id=? AND fingerprint=? LIMIT 1",
                               (rid,doc.fingerprint)).fetchone()
            if prior:
                item["duplicate_of"] = prior[0]
                item["review_required"] = True
            row = db.execute("SELECT id FROM documents WHERE fingerprint=?",(doc.fingerprint,)).fetchone()
            did = row[0] if row else uid()
            if not row:
                pages = [{"number":p.number,"text":p.text,"method":p.method,"error":p.error} for p in doc.pages]
                db.execute("INSERT INTO documents VALUES(?,?,?,?,?,?)",
                    (did,str(doc.path),doc.path.name,doc.fingerprint,dump(doc.metadata),dump(pages)))
            for p in doc.pages:
                db.execute("INSERT OR IGNORE INTO document_layout VALUES(?,?,?,?)",(did,p.number,dump(p.words),p.error))
            item["document_ref"] = did
        ordinal = db.execute("SELECT COUNT(*) FROM batch_index WHERE run_id=?",(rid,)).fetchone()[0]+1
        db.execute("INSERT INTO batch_index VALUES(?,?,?,?,?)",(rid,item["id"],item["path"],item["fingerprint"],ordinal))
        for c in item["classification"]["candidates"]:
            exists = db.execute("SELECT 1 FROM profiles WHERE id=?",(c["id"],)).fetchone()
            db.execute("INSERT INTO format_matches VALUES(?,?,?,?,?)",
                       (uid(),rid,item["id"],c["id"] if exists else None,dump(c)))
        db.execute("INSERT INTO extraction_results VALUES(?,?,?,?)",(uid(),rid,item["id"],dump(item)))
        db.execute("UPDATE run_details SET updated_at=? WHERE run_id=?",(now(),rid))
    return True


def items(repo, rid, page_size=100):
    offset = 0
    while True:
        rows = query(repo,"""SELECT r.result_json FROM batch_index b JOIN extraction_results r
           ON r.run_id=b.run_id AND r.document_id=b.document_id WHERE b.run_id=? ORDER BY b.ordinal LIMIT ? OFFSET ?""",
                     (rid,page_size,offset))
        if not rows:
            return
        for row in rows:
            yield json.loads(row["result_json"])
        offset += len(rows)


def get_item(repo, rid, did):
    rows = query(repo,"SELECT result_json FROM extraction_results WHERE run_id=? AND document_id=?",(rid,did))
    if not rows:
        raise ValueError("Documento del lote no encontrado.")
    return json.loads(rows[0]["result_json"])


def stored_document(repo, ref, path=None):
    row = query(repo,"SELECT * FROM documents WHERE id=?",(ref,))
    if not row:
        raise ValueError("Documento no almacenado.")
    d = row[0]
    layouts = {r["page"]:r for r in query(repo,"SELECT * FROM document_layout WHERE document_id=?",(ref,))}
    pages = [Page(p["number"],p["text"],p["method"],json.loads(layouts[p["number"]]["words_json"])
                  if p["number"] in layouts else [],p.get("error","")) for p in json.loads(d["pages_json"])]
    return Document(Path(path or d["path"]),pages,json.loads(d["metadata_json"]),d["fingerprint"])


def run_profiles(repo, rid):
    row = query(repo,"SELECT config_json FROM run_details WHERE run_id=?",(rid,))
    if not row:
        raise ValueError("Lote no encontrado.")
    return json.loads(row[0]["config_json"])["profiles"]


def resume_models(repo, rid):
    profiles = run_profiles(repo,rid)
    return restore_training_summaries(repo, profiles)


def restore_training_summaries(repo, profiles):
    for p in profiles:
        p["training_docs"] = {}
        for f in p["fields"]:
            for e in f["examples"]:
                if e["fingerprint"] not in p["training_docs"]:
                    rows = query(repo,"SELECT pages_json FROM documents WHERE id=?",(e["document_id"],))
                    if rows:
                        p["training_docs"][e["fingerprint"]] = summarize_pages(json.loads(rows[0]["pages_json"]),p["fields"])
    return profiles


def production_models(repo):
    """Published formats use their immutable snapshot until a new version is published."""
    result = []
    for draft in models(repo):
        published = draft.get("published_version")
        if not published:
            result.append(draft)
            continue
        rows = query(repo, "SELECT definition_json FROM format_snapshots WHERE profile_id=? AND version=?",
                     (draft["id"], published))
        if not rows:
            raise ValueError(f"No existe la versión publicada de {draft['name']}: {published}")
        frozen = json.loads(rows[0]["definition_json"])
        frozen["published_version"] = published
        frozen["validation"] = [json.loads(r["metrics_json"]) for r in query(repo,
            "SELECT metrics_json FROM independent_validations WHERE profile_id=?", (draft["id"],))
            if json.loads(r["metrics_json"]).get("format_version") == published]
        result.extend(restore_training_summaries(repo, [frozen]))
    return result


def feedback(repo, rid, did, decision, profile_id=None, note=""):
    if decision not in ("CONFIRM","REJECT","UNKNOWN"):
        raise ValueError("Decisión inválida.")
    get_item(repo,rid,did)
    exists = query(repo,"SELECT id FROM profiles WHERE id=?",(profile_id,)) if profile_id else []
    write(repo,"INSERT INTO review_feedback VALUES(?,?,?,?,?,?,?)",(uid(),rid,did,decision,profile_id if exists else None,note,now()))


def learning_rules(repo, profile):
    """Suggest rules from confirmed examples; suggestions never become active implicitly."""
    needs = []
    for f in profile["fields"]:
        AnchorInferenceEngine = __import__("learning").AnchorInferenceEngine
        anchors = AnchorInferenceEngine(repo).generate(f["id"])
        examples = f["examples"]
        if len({e["document_id"] for e in examples}) < 2:
            needs.append(f["name"])
            continue
        evidence = {"examples":[{"id":e["id"],"document":e["document_id"],"page":e["page"],"value":e["value"]}
                                for e in examples]}
        proposals = [("MULTI_EXAMPLE",{},evidence | {"reason":"Valores confirmados en varios documentos."})]
        def shape(value):
            parts = re.findall(r"\d+|[^\W\d_]+|[^\w]+|_",value,re.UNICODE)
            return "".join(r"\d+" if t.isdigit() else r"[^\W\d_]+" if t.isalpha() else re.escape(t) for t in parts)
        patterns = {shape(e["value"]) for e in examples}
        if len(patterns)==1:
            pattern = next(iter(patterns))
            for a in anchors:
                if a["state"]=="SUGGESTED" and a["direction"]=="AFTER":
                    ev = json.loads(a["evidence_json"])
                    if len({e["document_id"] for e in ev})>=2:
                        prefix = re.escape(a["text"]).replace(r"\ ",r"\s+")
                        proposals.append(("REGEX",{"pattern":prefix+r"[ \t:]*("+pattern+r")(?!\w)"},
                                          evidence | {"reason":"Etiqueta repetida y estructura común de valores."}))
                        break
        boxes = [json.loads(e["coordinates_json"]) for e in examples if e.get("coordinates_json")]
        if len(boxes)==len(examples) and len({e["page"] for e in examples})==1:
            if all(max(b[i] for b in boxes)-min(b[i] for b in boxes)<=3 for i in range(4)):
                box = [min(b[0] for b in boxes)-2,min(b[1] for b in boxes)-2,
                       max(b[2] for b in boxes)+2,max(b[3] for b in boxes)+2]
                proposals.append(("SPATIAL",{"page":examples[0]["page"],"box":box},
                                  evidence | {"reason":"Coordenadas consistentes entre ejemplos."}))
        for a in anchors:
            ev = json.loads(a["evidence_json"])
            docs = len({e.get("document_id") for e in ev if e.get("document_id")})
            if a["state"]=="SUGGESTED" and docs>=2:
                proposals.append(("ANCHOR",{"anchor":a["text"],"direction":a["direction"]},
                    {"documents":docs,"examples":ev,"score":a["score"],"direction":a["direction"],
                     "recurrence":docs/max(1,len({e["document_id"] for e in examples})),
                     "reason":"Frase recurrente junto al valor confirmado."}))
        with repo.lock, repo.connection:
            for strategy, config, evidence in proposals:
                db = repo.connection
                db.execute("INSERT OR IGNORE INTO learning_suggestions VALUES(?,?,?,?,?,?,?)",
                           (uid(),f["id"],strategy,dump(config),dump(evidence),"SUGGESTED",now()))
    count = query(repo,"""SELECT COUNT(*) n FROM learning_suggestions s JOIN fields f ON f.id=s.field_id
                          WHERE f.profile_id=? AND s.state='SUGGESTED'""",(profile["id"],))[0]["n"]
    return {"suggestions":count,"needs_examples":needs}


def decide_rule(repo, suggestion_id, accept):
    rows = query(repo,"SELECT * FROM learning_suggestions WHERE id=?",(suggestion_id,))
    if not rows or rows[0]["state"]!="SUGGESTED":
        raise ValueError("Sugerencia no disponible.")
    r = rows[0]
    if accept:
        config = json.loads(r["config_json"])
        if r["strategy"]=="ANCHOR":
            from learning import AnchorInferenceEngine
            anchors = query(repo,"SELECT id FROM anchors WHERE field_id=? AND text=? AND direction=?",
                            (r["field_id"],config["anchor"],config["direction"]))
            if not anchors:
                raise ValueError("El ancla sugerida ya no existe. Regenera las sugerencias.")
            AnchorInferenceEngine(repo).decide(anchors[0]["id"],"ACTIVE")
        else:
            examples = json.loads(r["evidence_json"]).get("examples",[])
            ids = [e.get("example_id") or e.get("id") for e in examples if isinstance(e,dict)]
            ids = [eid for eid in ids if eid and query(repo,
                "SELECT 1 FROM training_examples WHERE id=? AND field_id=?",(eid,r["field_id"]))]
            RuleStore(repo).save(r["field_id"],r["strategy"],config,evidence_ids=ids,
                                 evidence_source="ACCEPTED_SUGGESTION")
    write(repo,"UPDATE learning_suggestions SET state=? WHERE id=?",("ACTIVE" if accept else "REJECTED",suggestion_id))


def validate12(repo, profile, doc, expected):
    current = next((p for p in models(repo,True) if p["id"]==profile["id"]),None)
    if not current or current["version"]!=profile["version"]:
        raise ValueError("El formato cambió. Vuelve a iniciar la validación.")
    historical_training = query(repo, """SELECT 1 FROM training_examples e JOIN fields f ON f.id=e.field_id
        JOIN documents d ON d.id=e.document_id WHERE f.profile_id=? AND e.split='TRAIN'
        AND d.fingerprint=? LIMIT 1""", (profile["id"],doc.fingerprint))
    if doc.fingerprint in profile["training_docs"] or historical_training:
        raise ValueError("Este documento se usó para entrenamiento. Selecciona otro PDF.")
    if not expected:
        raise ValueError("Confirma al menos un valor de referencia.")
    results = ExtractionEngine().extract(doc,profile)
    fields = {}
    for r in results:
        if r["field"] not in expected:
            continue
        target = expected[r["field"]]
        target = target if isinstance(target,list) else [target]
        truth = {str(v).strip().casefold() for v in target if str(v).strip()}
        predicted = {c["value"].strip().casefold() for c in r["candidates"] if c.get("valid",True) and c.get("selected",True)}
        tp,fp,fn = len(truth & predicted),len(predicted-truth),len(truth-predicted)
        fields[r["field"]] = {"tp":tp,"fp":fp,"fn":fn,"ambiguous":r["status"]=="AMBIGUOUS",
          "success":truth==predicted and r["status"] not in ("AMBIGUOUS","VALIDATION_FAILED","OCR_UNAVAILABLE","WHITELIST_MISMATCH"),
          "expected":sorted(truth),"actual":sorted(predicted),"status":r["status"],
          "incorrect":bool(fp),"rejected_candidates":[{"value":c.get("original_value",c["value"]),
              "reason":c.get("match_reason",c.get("diagnostic_status")),
              "closest":c.get("whitelist_match"),"confidence":c.get("match_confidence")}
              for c in r["candidates"] if not c.get("valid",True)]}
    if not fields:
        raise ValueError("Las referencias no corresponden a campos del formato.")
    tp,fp,fn = (sum(f[k] for f in fields.values()) for k in ("tp","fp","fn"))
    metrics = {"fields":fields,"tp":tp,"fp":fp,"fn":fn,"precision":tp/max(1,tp+fp),"recall":tp/max(1,tp+fn),
      "diagnostic_counts":dict(Counter(f["status"] for f in fields.values())),
      "successful_matches":sum(f["success"] for f in fields.values()),
      "failed_matches":sum(not f["success"] for f in fields.values()),
      "whitelist_mismatches":sum(f["status"]=="WHITELIST_MISMATCH" for f in fields.values()),
      "ambiguous_matches":sum(f["status"]=="AMBIGUOUS" for f in fields.values()),
      "missing_values":sum(f["status"]=="NOT_FOUND" for f in fields.values()),
      "incorrect_extractions":sum(f["incorrect"] for f in fields.values()),
      "authorized_matches":sum(r["status"]=="EXTRACTED" and any(c.get("whitelist_match") and c["valid"]
                                 for c in r["candidates"]) for r in results if r["field"] in fields),
      "unauthorized_candidates":sum(c.get("match_reason")=="WHITELIST_MISMATCH" for r in results
                                    if r["field"] in fields for c in r["candidates"]),
      "coverage":len(fields)/max(1,len(profile["fields"])),
      "ambiguity_rate":sum(f["ambiguous"] for f in fields.values())/len(fields),
      "accuracy":sum(f["success"] for f in fields.values())/len(fields),
      "format_version":profile["version"],"format_success":float(all(f["success"] for f in fields.values()))
      if len(fields)==len(profile["fields"]) else None}
    from learning import save_document
    did = save_document(repo,doc)
    from training12 import register_document
    register_document(repo,profile["id"],did,"VALIDATION")
    write(repo,"INSERT INTO independent_validations VALUES(?,?,?,?,?)",
          (uid(),profile["id"],did,dump(metrics),now()))
    snapshot(repo,profile)
    return metrics


def readiness(repo, profile, config=None):
    cfg = config or {}
    rows = query(repo,"SELECT document_id,metrics_json FROM independent_validations WHERE profile_id=?",(profile["id"],))
    by_doc = {}
    for row in rows:
        m = json.loads(row["metrics_json"])
        if m.get("format_version")==profile["version"] and "tp" in m:
            by_doc[row["document_id"]] = m
    values = list(by_doc.values())
    tp,fp,fn = (sum(m[k] for m in values) for k in ("tp","fp","fn"))
    precision,recall = tp/max(1,tp+fp),tp/max(1,tp+fn)
    coverage = sum(m["coverage"] for m in values)/max(1,len(values))
    ambiguity = sum(m["ambiguity_rate"] for m in values)/max(1,len(values))
    field_counts = {}
    for m in values:
        for name,f in m["fields"].items():
            total = field_counts.setdefault(name,{"tp":0,"fp":0,"fn":0,"success":0,"ambiguous":0,"documents":0})
            for k in ("tp","fp","fn"):
                total[k] += f[k]
            total["success"] += int(f["success"])
            total["ambiguous"] += int(f["ambiguous"])
            total["documents"] += 1
    for f in field_counts.values():
        f["precision"] = f["tp"]/max(1,f["tp"]+f["fp"])
        f["recall"] = f["tp"]/max(1,f["tp"]+f["fn"])
        f["accuracy"] = f["success"]/max(1,f["documents"])
        f["ambiguity_rate"] = f["ambiguous"]/max(1,f["documents"])
    ready = (len(values)>=max(1,int(cfg.get("min_documents",2))) and precision>=float(cfg.get("min_precision",0.9))
             and recall>=float(cfg.get("min_recall",0.9)) and coverage>=float(cfg.get("min_coverage",1))
             and ambiguity<=float(cfg.get("max_ambiguity",0.1))
             and all(f["precision"]>=float(cfg.get("min_field_precision",0.9))
                     and f["recall"]>=float(cfg.get("min_field_recall",0.9))
                     for f in field_counts.values()))
    return {"ready":ready,"documents":len(values),"precision":precision,"recall":recall,
            "coverage":coverage,"ambiguity_rate":ambiguity,"tp":tp,"fp":fp,"fn":fn,"fields":field_counts}


def publish(repo, profile, config=None):
    current = next((p for p in models(repo,True) if p["id"]==profile["id"]),None)
    if not current or current.get("archived") or current["version"]!=profile["version"]:
        raise ValueError("El formato cambió o está archivado. Actualiza la validación antes de publicar.")
    state = readiness(repo,profile,config)
    if not state["ready"]:
        raise ValueError("El formato requiere más validación independiente antes de publicarse.")
    snapshot(repo,profile)
    write(repo,"""INSERT INTO format_settings(profile_id,published_version) VALUES(?,?)
        ON CONFLICT(profile_id) DO UPDATE SET published_version=excluded.published_version""",
        (profile["id"],profile["version"]))
    return state


def export_run(repo, rid, destination, progress=None):
    from excel12 import export_run as render
    return render(repo, rid, destination, progress)


def triangulate_document(doc, profile, baseline_order, seen):
    extracted = ExtractionEngine().extract(doc,profile)
    positions = []
    for f in profile["fields"]:
        pos = doc.text.casefold().find(f["name"].casefold())
        if pos>=0:
            positions.append((pos,f["name"]))
    order = [n for _,n in sorted(positions)]
    values = {}
    conflicts = []
    for r in extracted:
        if r["status"]=="EXTRACTED":
            key = dump(r["value"]).casefold()
            if key in values:
                conflicts.append(f"Valor compartido por {values[key]} y {r['field']}; revisar relación.")
            values[key] = r["field"]
    duplicate = seen.get(doc.fingerprint)
    shapes = {}
    for r in extracted:
        if r["status"]=="EXTRACTED":
            values = r["value"] if isinstance(r["value"],list) else [r["value"]]
            shapes[r["field"]] = sorted({re.sub(r"[^\W\d_]+","A",re.sub(r"\d+","0",v)) for v in values})
    return {"document":doc.path.name,"path":str(doc.path),"fingerprint":doc.fingerprint,
            "consistency":{"value_shapes":shapes},
            "extraction":extracted,"structure":{"label_order":order,"baseline_order":baseline_order,
              "variation":bool(baseline_order and order!=baseline_order)},
            "reliability":{"missing":[r["field"] for r in extracted if r["status"]=="NOT_FOUND"],
              "ambiguous":[r["field"] for r in extracted if r["status"]=="AMBIGUOUS"],
              "errors":[r["field"] for r in extracted if r["status"] in ("VALIDATION_FAILED","OCR_UNAVAILABLE")],
              "duplicate_of":duplicate,"conflicts":conflicts,
              "supported_fields":sum(r["status"]=="EXTRACTED" and bool(r["candidates"]) for r in extracted)}}


def triangulate_run(repo, profile, paths, reader, cancel):
    rid = uid()
    write(repo,"INSERT INTO triangulation_runs VALUES(?,?,?,?)",(rid,profile["id"],"RUNNING",now()))
    baseline, seen, counts, shape_baseline = [],{},{},{}
    status = "COMPLETE"
    try:
        for i,path in enumerate(paths,1):
            if cancel.is_set():
                status = "CANCELLED"
                break
            try:
                doc = reader.read(path,cancel)
                result = triangulate_document(doc,profile,baseline,seen)
                if not baseline:
                    baseline = result["structure"]["label_order"]
                seen.setdefault(doc.fingerprint,str(path))
                for r in result["extraction"]:
                    c = counts.setdefault(r["field"],Counter())
                    c[r["status"]] += 1
                variations = []
                for name,shape in result["consistency"]["value_shapes"].items():
                    if name in shape_baseline and shape_baseline[name]!=shape:
                        variations.append(name)
                        counts[name]["SHAPE_VARIATION"] += 1
                    shape_baseline.setdefault(name,shape)
                result["consistency"]["shape_variations"] = variations
            except InterruptedError:
                status = "CANCELLED"
                break
            except Exception as exc:
                result = {"document":Path(path).name,"path":str(path),"error":str(exc)}
            write(repo,"INSERT INTO triangulation_items VALUES(?,?,?)",(rid,i,dump(result)))
    except Exception:
        status = "FAILED"
        raise
    finally:
        write(repo,"UPDATE triangulation_runs SET status=? WHERE id=?",(status,rid))
    return {"run_id":rid,"status":status,"field_consistency":dict(counts)}
