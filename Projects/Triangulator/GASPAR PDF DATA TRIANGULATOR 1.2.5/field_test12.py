"""Read-only extraction tests using the same engine as READ FOLDER."""
import csv
import json
import os
import tempfile
from pathlib import Path

from learning import DocumentReader, ExtractionEngine, dump, now, uid

COLUMNS = ("PDF_FILENAME","DOCUMENT_ID","FORMAT","FIELD_ID","FIELD_NAME","EXTRACTED_VALUE",
           "STATUS","SOURCE_PAGE","MATCHED_TEXT","CONFIDENCE","RULE_USED","RULE_TYPE",
           "ORIGINAL_VALUE","NORMALIZED_VALUE","EXPECTED_VALUE","WHITELIST_MATCH","MATCH_CONFIDENCE","MATCH_REASON",
           "CLOSEST_WHITELIST")


def run_field_tests(repo, profile, paths, config, field_ids=None):
    fields = [f for f in profile["fields"] if field_ids is None or f["id"] in field_ids]
    if not fields:
        raise ValueError("Selecciona al menos un campo.")
    rows = []
    summary = dict(pdfs=len(paths), fields=len(fields), successful=0, missing=0, ambiguous=0, failed=0)
    for path in paths:
        path = Path(path).resolve()
        try:
            doc = DocumentReader(config).read(path)
            did = doc.fingerprint
            error = None
        except Exception as exc:
            import hashlib
            did = hashlib.sha256(str(path).encode()).hexdigest()
            doc, error = None, str(exc)
        for field in fields:
            base = dict(PDF_FILENAME=path.name,DOCUMENT_ID=did,FORMAT=profile["name"],
                        FIELD_ID=field["id"],FIELD_NAME=field["name"])
            try:
                if error:
                    raise ValueError(error)
                engine=ExtractionEngine()
                result=(engine.extract_profile_field(doc,profile,field)
                        if any(r["strategy"]=="TEMPLATE_RULE" for r in field["rules"])
                        else engine.extract_field(doc,field))
                status = result["status"]
                category = ("successful" if status == "EXTRACTED" else "missing" if status == "NOT_FOUND"
                            else "ambiguous" if status == "AMBIGUOUS" else "failed")
                summary[category] += 1
                candidates = result["candidates"]
                if not candidates:
                    rules = [f"{r['id']} v{r['version']}" for r in field["rules"]]
                    rules += [f"{a['id']} v1" for a in field["anchors"]]
                    rule_types={r["strategy"] if r["strategy"] in ("NEAR_EXACT_VALUE","NORMALIZED_TEXT_WHITELIST")
                                else "VARIABLE" for r in field["rules"]}
                    if field["anchors"]:
                        rule_types.add("VARIABLE")
                    expected = sorted({json.loads(r["config_json"])["expected_text"] for r in field["rules"]
                                       if r["strategy"]=="NEAR_EXACT_VALUE" and
                                       json.loads(r["config_json"]).get("expected_text")})
                    rows.append(base | dict(EXTRACTED_VALUE=None,STATUS=status,SOURCE_PAGE=None,
                        MATCHED_TEXT=None,CONFIDENCE=None,RULE_USED="; ".join(rules),
                        RULE_TYPE="; ".join(sorted(rule_types)) or None,ORIGINAL_VALUE=None,NORMALIZED_VALUE=None,
                        EXPECTED_VALUE=" | ".join(expected) or None,WHITELIST_MATCH=None,MATCH_CONFIDENCE=None,MATCH_REASON=result["reason"],
                        CLOSEST_WHITELIST=None))
                for c in candidates:
                    authorized = c.get("whitelist_match") or {}
                    rows.append(base | dict(EXTRACTED_VALUE=c["value"] if c["valid"] and c.get("selected",True) else None,
                        STATUS=status if c["valid"] else c.get("diagnostic_status",status),SOURCE_PAGE=c["page"],
                        MATCHED_TEXT=c["evidence"],CONFIDENCE=c["score"],
                        RULE_USED=f"{c['rule_id']} v{c['rule_version']} ({c['strategy']})",
                        RULE_TYPE=c.get("rule_type","VARIABLE"),ORIGINAL_VALUE=c.get("original_value"),
                        NORMALIZED_VALUE=c.get("normalized_value"),EXPECTED_VALUE=c.get("expected_value"),
                        WHITELIST_MATCH=authorized.get("original_value") if c["valid"] else None,
                        CLOSEST_WHITELIST=authorized.get("original_value"),MATCH_CONFIDENCE=c.get("match_confidence"),
                        MATCH_REASON=c.get("match_reason") or c.get("diagnostic_status")))
            except Exception as exc:
                summary["failed"] += 1
                rows.append(base | dict(EXTRACTED_VALUE=None,STATUS="EXTRACTION_FAILED",SOURCE_PAGE=None,
                    MATCHED_TEXT=str(exc),CONFIDENCE=None,RULE_USED=None,RULE_TYPE=None,ORIGINAL_VALUE=None,
                    NORMALIZED_VALUE=None,EXPECTED_VALUE=None,WHITELIST_MATCH=None,MATCH_CONFIDENCE=None,
                    MATCH_REASON=str(exc),CLOSEST_WHITELIST=None))
    denominator = len(paths) * len(fields)
    summary["denominator"] = denominator
    summary["success_percent"] = 100 * summary["successful"] / denominator if denominator else 0
    rid = uid()
    with repo.lock, repo.connection:
        repo.connection.execute("INSERT INTO field_test_runs VALUES(?,?,?,?,?)",
            (rid,profile["id"],profile["version"],now(),dump([f["id"] for f in fields])))
        repo.connection.executemany("INSERT INTO field_test_results VALUES(?,?,?)",
            ((rid,i,dump(row)) for i,row in enumerate(rows)))
    return rid, rows, summary


def export_csv(path, rows):
    path = Path(path)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".csv")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
