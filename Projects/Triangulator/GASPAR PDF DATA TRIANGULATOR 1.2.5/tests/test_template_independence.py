import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz
from triangulator import Repository
from core12 import migrate12, models
from learning import Document, Page, ExtractionEngine, RuleStore, dump
from template_catalog import install
from engine_compare import run_engines, record_discrepancy
from template_rules import validate


class TemplateIsolationTests(unittest.TestCase):
    def test_defendant_initials_and_fragmented_case_recovery(self):
        doc=Document(Path("sample.pdf"),[
            Page(1,"CIVIL NUM.: HECI2015\nROBERTO F. HUMPHREYS DONES\nParte Demandada\nHECI201500090","NATIVE")
        ],{},"id")
        defendant_field=dict(name="DEMANDADO",id="demandado",anchors=[],examples=[],cardinality="SINGLE",
            validation_pattern="",rules=[dict(id="d1",version=1,strategy="TEMPLATE_RULE",config_json=json.dumps({
                "normalization":"FOLD_UPPER",
                "steps":[dict(kind="near_label",label=r"\b(?:PARTE\s+DEMANDAD[AO]|DEMANDAD[AO])\b",
                    fallback=r"^VS\.?$|^V\.?$",before=5,after=3,fallback_after=4,
                    cut=r"\b(?:SOBRE|PARTE\s+DEMANDAD[AO]|DEMANDAD[AO]|PARTE\s+DEMANDANTE)\b",
                    excluded=["TRIBUNAL","CIVIL NUM","COBRO DE DINERO","RESOLUCION Y ORDEN","ORDEN","MANDAMIENTO"],
                    pattern=r"(?=.{1,100}$)(?!.*\d)[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ '\.\-]*(?:[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ '\.\-]*)?",
                    min_words=2,max_words=8)],"default":""
            }))])
        case_field=dict(name="CASO CIVIL",id="case",anchors=[],examples=[],cardinality="SINGLE",
            validation_pattern="",rules=[dict(id="c1",version=1,strategy="TEMPLATE_RULE",config_json=json.dumps({
                "normalization":"FOLD_UPPER","steps":[dict(kind="fragmented_case",
                    prefix_patterns=[r"(?:CIVIL\s+NUM|CASO\s+NUM|NUMERO\s+DE\s+CASO)\s*[:#.-]?\s*([A-Z]{1,8}\s*\d{4}\s*[-–]?\s*\d{1,2})"],
                    prefix_group=1,
                    complete_patterns=[
                        r"(?:CIVIL\s+NUM|CASO\s+NUM|NUMERO\s+DE\s+CASO)\s*[:#.-]?\s*([A-Z]{1,8}\s*\d{4}\s*[-–]?\s*\d{3,8})",
                        r"\b([A-Z]{2,8}\s*\d{4}\s*[-–]?\s*\d{3,8})\b"
                    ],
                    group=1)],"default":""
            }))])
        result=ExtractionEngine().extract(doc,dict(fields=[case_field,defendant_field]))
        values={r["field"]:r["value"] for r in result}
        self.assertEqual(values["DEMANDADO"],"ROBERTO F. HUMPHREYS DONES")
        self.assertEqual(values["CASO CIVIL"],"HECI201500090")

    def test_retired_rule_migration_preserves_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"; repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=repo.create_profile("ORDEN Y MANDAMIENTO","Native V8.3.2-BANCA-FRASE conversion 1.2.3")
                repo.save_field(pid,"CASO CIVIL","","",[])
                fid=repo.get_fields(pid)[0]["id"]
                rid=RuleStore(repo).save(fid,"TEMPLATE_RULE",dict(steps=[dict(kind="regex",patterns=["X"])]))
                with repo.lock,repo.connection:
                    repo.connection.execute("UPDATE extraction_rules SET strategy=?,config_json=? WHERE id=?",
                        ("ORDEN_NATIVE",dump(dict(field_name="CASO CIVIL")),rid))
                    repo.connection.execute("UPDATE rule_versions SET strategy=? WHERE rule_id=?",("ORDEN_NATIVE",rid))
                install(repo)
                versions=repo.connection.execute("SELECT strategy FROM rule_versions WHERE rule_id=? ORDER BY version",(rid,)).fetchall()
                self.assertEqual([r[0] for r in versions],["ORDEN_NATIVE","TEMPLATE_RULE"])
                self.assertTrue(list((Path(tmp)/"backups").glob("before_template125_*.sqlite3")))
            finally: repo.close()

    def test_new_format_runs_without_legacy_or_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); db=root/"db.sqlite3"; repo=Repository(db)
            try:
                migrate12(repo,db)
                ids=[]
                for name,pattern in (("A",r"ID:\s*(\d+)"),("B",r"ID:\s*\d+")):
                    pid=repo.create_profile(name); repo.save_field(pid,"NUMBER","","",[])
                    fid=repo.get_fields(pid)[0]["id"]
                    RuleStore(repo).save(fid,"TEMPLATE_RULE",dict(normalization="FOLD_UPPER",
                        steps=[dict(kind="regex",patterns=[pattern],group=1 if name=="A" else 0)],default=""))
                    ids.append(pid)
                profiles={p["id"]:p for p in models(repo)}
                pdf=root/"sample.pdf"
                with fitz.open() as doc:
                    doc.new_page().insert_text((72,72),"ID: 123 This document contains native text.")
                    doc.save(pdf)
                with patch("engine_compare.SOURCE",root/"missing.py"), \
                     patch("template_catalog.install",side_effect=AssertionError("catalog used at runtime")):
                    a=run_engines([pdf],{},"NATIVE",profiles[ids[0]])
                    b=run_engines([pdf],{},"NATIVE",profiles[ids[1]])
                self.assertEqual(next(iter(a["native"].values()))["result"]["NUMBER"],"123")
                self.assertEqual(next(iter(b["native"].values()))["result"]["NUMBER"],"ID: 123")
                field=profiles[ids[0]]["fields"][0]; rule=field["rules"][0]
                RuleStore(repo).save(field["id"],"TEMPLATE_RULE",dict(steps=[dict(kind="regex",
                    patterns=[r"ID:\s*(\d+)"],group=1)],default=""),rule["id"],expected_version=rule["version"])
                after={p["id"]:p for p in models(repo)}
                self.assertEqual(after[ids[1]]["version"],profiles[ids[1]]["version"])
                self.assertNotEqual(after[ids[0]]["version"],profiles[ids[0]]["version"])
            finally: repo.close()

    def test_dependencies_and_discrepancy_are_explicit(self):
        doc=Document(Path("sample.pdf"),[Page(1,"CODE: 42","NATIVE")],{},"id")
        def field(name,config):
            return dict(name=name,id=name,anchors=[],examples=[],cardinality="SINGLE",validation_pattern="",
                rules=[dict(id=name,version=1,strategy="TEMPLATE_RULE",config_json=json.dumps(config))])
        a=field("A",dict(steps=[dict(kind="field",field="B")]))
        b=field("B",dict(steps=[dict(kind="regex",patterns=[r"CODE:\s*(\d+)"],group=1)]))
        result=ExtractionEngine().extract(doc,dict(fields=[a,b]))
        self.assertEqual([r["value"] for r in result],["42","42"])
        b["rules"][0]["config_json"]=json.dumps(dict(steps=[dict(kind="field",field="A")]))
        with self.assertRaisesRegex(ValueError,"circular"): ExtractionEngine().extract(doc,dict(fields=[a,b]))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"db.sqlite3"; repo=Repository(p)
            try:
                migrate12(repo,p)
                rid=record_discrepancy(repo,1,"v1",dict(status="DIFFERENT",field="A",native="1",legacy="2"))
                self.assertTrue(rid)
                self.assertEqual(repo.connection.execute("SELECT status FROM template_improvements").fetchone()[0],"PENDING REVIEW")
            finally: repo.close()
