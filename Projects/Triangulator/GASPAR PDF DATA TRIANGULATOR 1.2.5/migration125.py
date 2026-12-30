"""Persist format output contracts and field-level output settings."""
import json

from learning import now


def migrate_format_designer(repo):
    with repo.lock, repo.connection:
        db=repo.connection
        if db.execute("SELECT 1 FROM schema_migrations WHERE version=5").fetchone():
            return
        if not db.in_transaction:
            db.execute("BEGIN")
        db.execute("""CREATE TABLE IF NOT EXISTS format_output_settings(
            profile_id INTEGER PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
            contract_json TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS field_output_settings(
            field_id INTEGER PRIMARY KEY REFERENCES fields(id) ON DELETE CASCADE,
            output_json TEXT NOT NULL)""")
        for profile in db.execute("SELECT id FROM profiles").fetchall():
            contract=None
            fields=db.execute("""SELECT f.id,f.name,r.config_json FROM fields f
                LEFT JOIN extraction_rules r ON r.field_id=f.id AND r.active=1
                WHERE f.profile_id=? ORDER BY f.id,r.id""",(profile["id"],)).fetchall()
            field_ids={row["name"]:row["id"] for row in fields}
            for row in fields:
                if not row["config_json"]:
                    continue
                config=json.loads(row["config_json"])
                if contract is None and isinstance(config.get("template_output"),dict):
                    contract=config["template_output"]
                output=config.get("output")
                if isinstance(output,dict):
                    db.execute("INSERT OR IGNORE INTO field_output_settings VALUES(?,?)",
                               (row["id"],json.dumps(output,ensure_ascii=False)))
            if contract:
                metadata=contract.setdefault("column_metadata",{})
                for name in contract.get("columns",[]):
                    item=metadata.get(name,{})
                    if item.get("source","extraction")!="extraction":
                        continue
                    field_name=item.get("field",name)
                    if field_name in field_ids:
                        item["field"]=field_name
                        item["field_id"]=field_ids[field_name]
                        metadata[name]=item
                db.execute("INSERT OR IGNORE INTO format_output_settings VALUES(?,?)",
                           (profile["id"],json.dumps(contract,ensure_ascii=False)))
        db.execute("INSERT INTO schema_migrations VALUES(5,?)",(now(),))
