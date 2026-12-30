"""Additive rule definitions and candidate-review history."""
import json
from learning import now
from rules122 import TYPED


def migrate_rules(repo):
    with repo.lock, repo.connection:
        db=repo.connection
        if db.execute("SELECT 1 FROM schema_migrations WHERE version=4").fetchone():
            return
        if not db.in_transaction:
            db.execute("BEGIN")
        db.execute("""CREATE TABLE IF NOT EXISTS rule_definitions122(
            rule_id TEXT NOT NULL, version INTEGER NOT NULL, rule_type TEXT NOT NULL,
            definition_json TEXT NOT NULL, PRIMARY KEY(rule_id,version),
            FOREIGN KEY(rule_id,version) REFERENCES rule_versions(rule_id,version) ON DELETE CASCADE)""")
        db.execute("""CREATE TABLE IF NOT EXISTS candidate_reviews122(
            id INTEGER PRIMARY KEY, field_id INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
            original_value TEXT NOT NULL, normalized_value TEXT NOT NULL, decision TEXT NOT NULL,
            evidence_json TEXT NOT NULL, created_at TEXT NOT NULL)""")
        for r in db.execute("SELECT rule_id,version,strategy,config_json FROM rule_versions").fetchall():
            kind=r["strategy"] if r["strategy"] in TYPED else "VARIABLE"
            db.execute("INSERT OR IGNORE INTO rule_definitions122 VALUES(?,?,?,?)",
                       (r["rule_id"],r["version"],kind,r["config_json"]))
        db.execute("INSERT INTO schema_migrations VALUES(4,?)",(now(),))
