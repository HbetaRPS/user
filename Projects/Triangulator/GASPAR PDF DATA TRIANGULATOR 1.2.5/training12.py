"""Explicit training membership, evidence provenance and reviewed rule proposals."""
import hashlib
import json

from learning import ExtractionEngine, Page, RuleStore, dump, norm, now, query, uid, write

STATUSES = ("TRAINING", "VALIDATION", "ACCEPTED", "REJECTED", "PENDING REVIEW", "OUTDATED")
ACTIVE = ("TRAINING", "ACCEPTED")


def migrate_training(repo):
    with repo.lock, repo.connection:
        db = repo.connection
        if db.execute("SELECT 1 FROM schema_migrations WHERE version=3").fetchone():
            return
        if not db.in_transaction:
            db.execute("BEGIN")
        statements = [
            """CREATE TABLE IF NOT EXISTS training_documents(
                profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE, document_id TEXT NOT NULL REFERENCES documents(id),
                status TEXT NOT NULL, added_at TEXT NOT NULL, last_processed TEXT,
                PRIMARY KEY(profile_id,document_id))""",
            """CREATE TABLE IF NOT EXISTS rule_version_evidence(
                rule_id TEXT NOT NULL, version INTEGER NOT NULL, example_id TEXT NOT NULL REFERENCES training_examples(id) ON DELETE CASCADE,
                provenance TEXT NOT NULL, PRIMARY KEY(rule_id,version,example_id),
                FOREIGN KEY(rule_id,version) REFERENCES rule_versions(rule_id,version) ON DELETE CASCADE)""",
            """CREATE TABLE IF NOT EXISTS rule_update_proposals(
                id TEXT PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE, rule_id TEXT,
                base_version INTEGER, strategy TEXT NOT NULL, config_json TEXT NOT NULL,
                previous_json TEXT NOT NULL, evidence_json TEXT NOT NULL, state TEXT NOT NULL,
                created_at TEXT NOT NULL, signature TEXT NOT NULL UNIQUE)""",
            """CREATE TABLE IF NOT EXISTS field_test_runs(
                id TEXT PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE, format_version TEXT NOT NULL,
                created_at TEXT NOT NULL, field_ids_json TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS field_test_results(
                run_id TEXT NOT NULL REFERENCES field_test_runs(id) ON DELETE CASCADE, ordinal INTEGER NOT NULL,
                result_json TEXT NOT NULL, PRIMARY KEY(run_id,ordinal))"""
            ,"""CREATE TABLE IF NOT EXISTS field_identity_map(
                field_id INTEGER PRIMARY KEY REFERENCES fields(id) ON DELETE CASCADE, identity_key TEXT NOT NULL,
                display_name TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS training_reprocess_runs(
                id TEXT PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                document_id TEXT NOT NULL REFERENCES documents(id), format_version TEXT NOT NULL,
                processed_at TEXT NOT NULL, result_json TEXT NOT NULL)"""
        ]
        for sql in statements:
            db.execute(sql)
        db.execute("""INSERT OR IGNORE INTO training_documents
            SELECT f.profile_id,e.document_id,CASE WHEN e.split='TRAIN' THEN 'TRAINING' ELSE 'VALIDATION' END,
                   MIN(e.created_at),MAX(e.created_at) FROM training_examples e JOIN fields f ON f.id=e.field_id
            GROUP BY f.profile_id,e.document_id,e.split ORDER BY e.split DESC""")
        db.execute("""INSERT OR IGNORE INTO training_documents
            SELECT profile_id,document_id,'VALIDATION',MIN(created_at),MAX(created_at)
            FROM independent_validations GROUP BY profile_id,document_id""")
        # Only recover links where an accepted suggestion identifies the same
        # field, strategy and configuration. Mark these as legacy matches.
        for suggestion in db.execute("SELECT * FROM learning_suggestions WHERE state='ACTIVE'").fetchall():
            versions = db.execute("""SELECT rule_id,version FROM rule_versions
                WHERE field_id=? AND strategy=? AND config_json=?""",
                (suggestion["field_id"],suggestion["strategy"],suggestion["config_json"])).fetchall()
            if len(versions) != 1:
                continue
            evidence = json.loads(suggestion["evidence_json"]).get("examples",[])
            for e in evidence:
                eid = e.get("example_id") or e.get("id")
                if eid and db.execute("SELECT 1 FROM training_examples WHERE id=? AND field_id=?",
                                      (eid,suggestion["field_id"])).fetchone():
                    db.execute("INSERT OR IGNORE INTO rule_version_evidence VALUES(?,?,?,?)",
                        (versions[0]["rule_id"],versions[0]["version"],eid,"LEGACY_MATCHED_SUGGESTION"))
        db.execute("INSERT INTO schema_migrations VALUES(3,?)", (now(),))


def register_document(repo, profile_id, document_id, status):
    if status not in STATUSES:
        raise ValueError("Estado de entrenamiento inválido.")
    with repo.lock, repo.connection:
        repo.connection.execute("""INSERT INTO training_documents VALUES(?,?,?,?,?)
            ON CONFLICT(profile_id,document_id) DO UPDATE SET last_processed=excluded.last_processed""",
            (profile_id, document_id, status, now(), now()))


def set_status(repo, profile_id, document_id, status):
    if status not in STATUSES:
        raise ValueError("Estado inválido.")
    if status in ACTIVE and query(repo, """SELECT id FROM independent_validations
        WHERE profile_id=? AND document_id=?""", (profile_id, document_id)):
        raise ValueError("El documento está reservado para validación independiente.")
    write(repo, "UPDATE training_documents SET status=? WHERE profile_id=? AND document_id=?",
          (status, profile_id, document_id))


def documents(repo, profile_id):
    rows = query(repo, """SELECT t.*,d.name,d.path FROM training_documents t JOIN documents d ON d.id=t.document_id
        WHERE t.profile_id=? ORDER BY t.added_at DESC,d.name""", (profile_id,))
    for r in rows:
        r["fields"] = query(repo, """SELECT f.id,f.name,e.id AS example_id,e.page,e.value FROM training_examples e
            JOIN fields f ON f.id=e.field_id WHERE f.profile_id=? AND e.document_id=?""",
            (profile_id, r["document_id"]))
        r["rules"] = query(repo, """SELECT DISTINCT v.rule_id,v.version,v.strategy FROM rule_version_evidence x
            JOIN rule_versions v ON v.rule_id=x.rule_id AND v.version=x.version
            JOIN training_examples e ON e.id=x.example_id WHERE e.document_id=? AND e.field_id IN
            (SELECT id FROM fields WHERE profile_id=?)""", (r["document_id"], profile_id))
        r["validations"] = query(repo, """SELECT metrics_json FROM independent_validations
            WHERE profile_id=? AND document_id=? ORDER BY created_at DESC""", (profile_id,r["document_id"]))
    return rows


def save_reprocess(repo, profile, document_id, doc):
    from learning import ExtractionEngine
    result = ExtractionEngine().extract(doc, profile)
    with repo.lock, repo.connection:
        repo.connection.execute("INSERT INTO training_reprocess_runs VALUES(?,?,?,?,?,?)",
            (uid(),profile["id"],document_id,profile["version"],now(),dump(result)))
        repo.connection.execute("""UPDATE training_documents SET last_processed=?
            WHERE profile_id=? AND document_id=?""", (now(),profile["id"],document_id))
    return result


def associated_rules(repo, profile_id, document_id):
    rows = query(repo, """SELECT f.name AS field,v.rule_id,v.version,v.strategy,v.config_json,x.provenance
        FROM rule_version_evidence x JOIN rule_versions v ON v.rule_id=x.rule_id AND v.version=x.version
        JOIN training_examples e ON e.id=x.example_id JOIN fields f ON f.id=e.field_id
        WHERE f.profile_id=? AND e.document_id=? ORDER BY f.name,v.rule_id,v.version""", (profile_id,document_id))
    # Legacy anchor evidence was stored directly in the anchor.
    for a in query(repo, """SELECT a.*,f.name AS field FROM anchors a JOIN fields f ON f.id=a.field_id
        WHERE f.profile_id=?""",(profile_id,)):
        if any(isinstance(e,dict) and e.get("document_id")==document_id for e in json.loads(a["evidence_json"])):
            rows.append({"field":a["field"],"rule_id":a["id"],"version":1,"strategy":"ANCHOR",
                         "config_json":dump({"anchor":a["text"],"direction":a["direction"]}),
                         "provenance":"LEGACY_ANCHOR_EVIDENCE","state":a["state"]})
    return rows


def propose_updates(repo, profile):
    from core12 import learning_rules
    from rules122 import entry, normalize
    learning_rules(repo, profile)
    for field in profile["fields"]:
        examples = field["examples"]
        if len({e["document_id"] for e in examples}) < 2:
            continue
        counts = {}
        for e in examples:
            counts.setdefault(normalize(e["value"]),[]).append(e)
        proposed = None
        if len(counts)==1:
            proposed = ("NEAR_EXACT_VALUE",{"expected_text":examples[0]["value"],
                "normalization_level":"STANDARD","ocr_tolerance":False,"scope":"DOCUMENT","minimum_confidence":1})
        elif 1<len(counts)<=5 and all(len({e["document_id"] for e in group})>=2 for group in counts.values()):
            proposed = ("NORMALIZED_TEXT_WHITELIST",{"strategy":"PHRASE_SPANS",
                "entries":[entry(group[0]["value"]) for group in counts.values()],
                "match_mode":"EXACT_NORMALIZED","multiple_match_policy":"AMBIGUOUS"})
        if proposed:
            strategy,cfg = proposed
            current = next((r for r in field["rules"] if r["strategy"]==strategy),None)
            ev = [{"example_id":e["id"],"document_id":e["document_id"],"page":e["page"],"value":e["value"]}
                  for e in examples]
            prior = {"strategy":current["strategy"],"config":json.loads(current["config_json"])} if current else {}
            sig=hashlib.sha256(dump([field["id"],current["id"] if current else None,
                current["version"] if current else None,strategy,cfg,ev]).encode()).hexdigest()
            write(repo,"INSERT OR IGNORE INTO rule_update_proposals VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (uid(),field["id"],current["id"] if current else None,current["version"] if current else None,
                 strategy,dump(cfg),dump(prior),dump(ev),"PENDING REVIEW",now(),sig))
        suggestions = query(repo, "SELECT * FROM learning_suggestions WHERE field_id=? AND state IN ('SUGGESTED','ACTIVE')",
                            (field["id"],))
        for s in suggestions:
            current = [r for r in field["rules"] if r["strategy"] == s["strategy"]]
            base = next((r for r in current if r["config_json"] == s["config_json"]), None)
            if base is None and len(current) == 1:
                base = current[0]
            config = json.loads(s["config_json"])
            ev = supporting_examples(repo,field,s["strategy"],config)
            if len({e["document_id"] for e in ev}) < 2:
                continue
            prior = {"strategy":base["strategy"], "config":json.loads(base["config_json"])} if base else {}
            signature = hashlib.sha256(dump([field["id"],base["id"] if base else None,
                base["version"] if base else None,s["strategy"],s["config_json"],ev]).encode()).hexdigest()
            write(repo, """INSERT OR IGNORE INTO rule_update_proposals VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (uid(),field["id"],base["id"] if base else None,base["version"] if base else None,
                 s["strategy"],s["config_json"],dump(prior),dump(ev),"PENDING REVIEW",now(),signature))
    return query(repo, """SELECT p.*,f.name AS field_name FROM rule_update_proposals p JOIN fields f ON f.id=p.field_id
        WHERE f.profile_id=? ORDER BY p.created_at DESC""", (profile["id"],))


def supporting_examples(repo, field, strategy, config):
    """Link only examples whose value the proposed strategy actually supports."""
    result = []
    engine = ExtractionEngine()
    for e in field["examples"]:
        supported = False
        if strategy == "SPATIAL":
            box = json.loads(e["coordinates_json"]) if e.get("coordinates_json") else None
            target = config.get("box")
            supported = bool(box and target and e["page"] == int(config.get("page",1))
                             and box[0]>=target[0] and box[1]>=target[1]
                             and box[2]<=target[2] and box[3]<=target[3])
        else:
            rows = query(repo,"SELECT pages_json FROM documents WHERE id=?",(e["document_id"],))
            for p in json.loads(rows[0]["pages_json"]) if rows else []:
                if p["number"] != e["page"]:
                    continue
                try:
                    page = Page(p["number"],p["text"],p["method"])
                    supported = any(norm(value).casefold() == norm(e["value"]).casefold()
                                    for value,_,_ in engine._matches(page,field,strategy,config))
                except (ValueError,KeyError,IndexError,TypeError):
                    supported = False
        if supported:
            result.append({"example_id":e["id"],"document_id":e["document_id"],"page":e["page"],"value":e["value"]})
    return result


def decide_proposal(repo, proposal_id, accept):
    rows = query(repo, "SELECT * FROM rule_update_proposals WHERE id=?", (proposal_id,))
    if not rows or rows[0]["state"] != "PENDING REVIEW":
        raise ValueError("Propuesta no disponible.")
    p = rows[0]
    if accept:
        evidence = json.loads(p["evidence_json"])
        for e in evidence:
            active = query(repo, """SELECT 1 FROM training_examples e JOIN fields f ON f.id=e.field_id
                JOIN training_documents t ON t.profile_id=f.profile_id AND t.document_id=e.document_id
                WHERE e.id=? AND e.field_id=? AND e.confirmed=1 AND e.split='TRAIN'
                AND t.status IN ('TRAINING','ACCEPTED')""", (e["example_id"],p["field_id"]))
            if not active:
                raise ValueError("La evidencia cambió. Genera una propuesta nueva.")
        return RuleStore(repo).save(p["field_id"],p["strategy"],json.loads(p["config_json"]),p["rule_id"],
            evidence_ids=[e["example_id"] for e in evidence],
            proposal_id=proposal_id,expected_version=p["base_version"])
    else:
        write(repo, "UPDATE rule_update_proposals SET state='REJECTED' WHERE id=?", (proposal_id,))


def map_fields(repo, source_id, target_id):
    """Explicitly consolidate two field identities, keeping fields within a format distinct."""
    fields = query(repo, "SELECT id,profile_id,name FROM fields WHERE id IN (?,?)", (source_id,target_id))
    by_id = {f["id"]:f for f in fields}
    if source_id == target_id or len(by_id) != 2:
        raise ValueError("Selecciona dos campos distintos.")
    mappings = {r["field_id"]:r for r in query(repo, "SELECT * FROM field_identity_map")}
    target = mappings.get(target_id, {"identity_key":f"field:{target_id}", "display_name":by_id[target_id]["name"]})
    members = [f["id"] for f in query(repo, "SELECT id FROM fields")
               if mappings.get(f["id"], {}).get("identity_key", f"field:{f['id']}") == target["identity_key"]]
    profiles = {r["profile_id"] for r in query(repo, "SELECT profile_id,id FROM fields") if r["id"] in members}
    if by_id[source_id]["profile_id"] in profiles:
        raise ValueError("Dos campos del mismo formato no pueden compartir columna.")
    write(repo, """INSERT INTO field_identity_map VALUES(?,?,?) ON CONFLICT(field_id)
        DO UPDATE SET identity_key=excluded.identity_key,display_name=excluded.display_name""",
        (source_id,target["identity_key"],target["display_name"]))
