"""Compare TEST.csv and the old MULTI_EXAMPLE algorithm with a reviewed whitelist."""
import argparse
import csv
import json
import re
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from triangulator import Repository
from core12 import migrate12, models, stored_document
from learning import ExtractionEngine
from rules122 import entry, normalize


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--database",required=True,help="Existing SQLite database, opened read-only")
    parser.add_argument("--csv",default=str(Path(__file__).parent/"fixtures/TEST.csv"))
    args=parser.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as stream:
        rows=[r for r in csv.DictReader(stream) if r["FIELD_NAME"]=="TRIBUNAL"]
    if not rows:
        raise ValueError("No hay filas TRIBUNAL en el CSV.")
    with tempfile.TemporaryDirectory() as temp:
        copy=Path(temp)/"diagnostic.sqlite3"
        source=Path(args.database).resolve()
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(copy)) as dst:
            src.backup(dst)
        repo=Repository(copy)
        try:
            migrate12(repo,copy)
            profile=next(p for p in models(repo) if p["name"]==rows[0]["FORMAT"])
            field=next(f for f in profile["fields"] if f["name"]=="TRIBUNAL")
            did=repo.connection.execute("SELECT id FROM documents WHERE fingerprint=?",(rows[0]["DOCUMENT_ID"],)).fetchone()[0]
            doc=stored_document(repo,did)
            # Exact legacy behavior for the observed alphabetic single-word examples.
            examples=[e["value"] for e in field["examples"]]
            if not examples or not all(v.isalpha() for v in examples):
                raise ValueError("El diagnóstico legado requiere ejemplos alfabéticos de una palabra.")
            old=[m.group() for page in doc.pages for m in re.finditer(r"(?<!\w)[^\W\d_]+(?!\w)",page.text,re.I)]
            # Explicit test entries from the directive, never written to production.
            entries=[entry(v) for v in ("TRIBUNAL GENERAL DE JUSTICIA","TRIBUNAL DE PRIMERA INSTANCIA",
                                        "TRIBUNAL DE APELACIONES")]
            cfg={"strategy":"PHRASE_SPANS","entries":entries,"match_mode":"EXACT_NORMALIZED"}
            test=dict(field,rules=[{"id":"diagnostic","version":1,"strategy":"NORMALIZED_TEXT_WHITELIST",
                                    "config_json":json.dumps(cfg)}],anchors=[])
            engine=ExtractionEngine()
            variable=engine.extract_field(doc,field)
            result=engine.extract_field(doc,test)
            print(json.dumps({"csv_rows":len(rows),"csv_ambiguous":sum(r["STATUS"]=="AMBIGUOUS" for r in rows),
                "legacy_candidates":len(old),"legacy_distinct":len({v.casefold() for v in old}),
                "corrected_variable_candidates":len(variable["candidates"]),
                "whitelist_status":result["status"],"whitelist_candidates":[
                    {"value":c["original_value"],"page":c["page"],"start":c["start"],"end":c["end"]}
                    for c in result["candidates"] if c["valid"]]},ensure_ascii=False,indent=2))
        finally:
            repo.close()


if __name__=="__main__":
    main()
