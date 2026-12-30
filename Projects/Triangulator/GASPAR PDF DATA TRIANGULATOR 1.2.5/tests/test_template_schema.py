import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core12 import migrate12, models
from engine_compare import load_v832_contract, run_engines
from learning import Document, DocumentReader, ExtractionEngine, Page
from template_catalog import export_template, import_template, install, SEED
from template_schema import load_template, validate_template_document
from triangulator import Repository


class TemplateSchemaTests(unittest.TestCase):
    def test_seed_declares_historical_master_columns_and_field_defaults(self):
        template=load_template(SEED)
        contract=load_v832_contract()
        self.assertEqual(template["output_contract"]["columns"],contract["MASTER_HEADERS"])
        self.assertEqual(template["output_contract"]["max_cell_characters"],500)
        field_outputs={field["name"]:field["output"] for field in template["fields"]}
        for name in contract["MANDATORY_ORDER_COLUMNS"]:
            self.assertEqual(field_outputs[name]["not_detected"],"NO DETECTADO")
            self.assertFalse(field_outputs[name]["allow_empty"])
        self.assertEqual(field_outputs["Disponible"]["default"],"NO")

    def test_import_export_roundtrip_preserves_declarative_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=root/"profiles.sqlite3"
            repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                exported=root/"format.json"
                export_template(repo,pid,exported)
                payload=load_template(exported)
                self.assertEqual(payload["output_contract"]["columns"],
                                 load_v832_contract()["MASTER_HEADERS"])
                imported=import_template(repo,exported)
                profile=next(p for p in models(repo) if p["id"]==imported)
                self.assertEqual(len(profile["fields"]),18)
                self.assertTrue(all(any(rule["strategy"]=="TEMPLATE_RULE" for rule in field["rules"])
                                    for field in profile["fields"]))
            finally:
                repo.close()

    def test_not_detected_is_json_driven_and_does_not_fake_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=root/"profiles.sqlite3"
            repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                path=root/"sample.pdf"
                path.write_bytes(b"pdf")
                document=Document(path,[Page(1,"ORDEN","NATIVE")],{}, "fingerprint")
                result={item["field"]:item for item in ExtractionEngine().extract(document,profile)}
                self.assertEqual(result["PATRONO"]["value"],None)
                self.assertEqual(result["PATRONO"]["output_value"],"NO DETECTADO")
                self.assertEqual(result["PATRONO"]["candidates"],[])
                with patch("learning.DocumentReader.read",return_value=document), \
                     patch("engine_compare.subprocess.run",side_effect=AssertionError("LEGACY invoked")):
                    run=run_engines([path],{},"NATIVE",profile)
                native_record=next(iter(run["native"].values()))
                self.assertEqual(native_record["result"]["PATRONO"],"NO DETECTADO")
                disabled=copy.deepcopy(profile)
                field=next(f for f in disabled["fields"] if f["name"]=="PATRONO")
                field["output"]["enabled"]=False
                off=ExtractionEngine().extract(document,disabled)
                disabled_result=next(item for item in off if item["field"]=="PATRONO")
                self.assertEqual(disabled_result["status"],"DISABLED")
                self.assertEqual(disabled_result["output_value"],"NO DETECTADO")
            finally:
                repo.close()

    def test_positive_value_and_default_are_effective_template_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"profiles.sqlite3"
            repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                available=next(f for f in profile["fields"] if f["name"]=="Disponible")
                config=json.loads(available["rules"][0]["config_json"])
                config["validation_pattern"]="^(?:AVAILABLE|NO MATCH)$"
                available["validation_pattern"]="^(?:AVAILABLE|NO MATCH)$"
                available["output"].update({"default":"NO MATCH","not_detected":"NO MATCH",
                                            "positive_value":"AVAILABLE"})
                available["rules"][0]["config_json"]=json.dumps(config)
                path=Path(tmp)/"sample.pdf"
                path.write_bytes(b"pdf")
                engine=ExtractionEngine()
                matched=Document(path,[Page(1,"TRIBUNAL DE PRIMERA INSTANCIA\nCASO CIVIL: EACI201502087\nORDEN","NATIVE")],{},"match")
                unmatched=Document(path,[Page(1,"ORDEN","NATIVE")],{},"empty")
                self.assertEqual(next(r for r in engine.extract(matched,profile)
                                      if r["field"]=="Disponible")["value"],"AVAILABLE")
                self.assertEqual(next(r for r in engine.extract(unmatched,profile)
                                      if r["field"]=="Disponible")["output_value"],"NO MATCH")
            finally:
                repo.close()

    def test_duplicate_headers_rejected(self):
        template=load_template(SEED)
        duplicate=copy.deepcopy(template)
        duplicate["output_contract"]["columns"][-1]=duplicate["output_contract"]["columns"][0]
        with self.assertRaisesRegex(ValueError,"únicos"):
            validate_template_document(duplicate)


if __name__=="__main__":
    unittest.main()
