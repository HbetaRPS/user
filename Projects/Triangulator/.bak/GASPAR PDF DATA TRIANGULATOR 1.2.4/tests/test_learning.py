import json
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path

import fitz
from openpyxl import load_workbook
from triangulator import Repository, RuleEngine, PDFEngine
from learning import (migrate, query, load_formats, Document, Page, confirm_example,
    AnchorInferenceEngine, RuleStore, ExtractionEngine, FormatMatchingEngine, DocumentReader,
    discover, process_file, save_run, uid, ExcelReportExporter, validate_independently)


def synthetic(name, text):
    import hashlib
    return Document(Path(name),[Page(1,text,"NATIVE")],{},hashlib.sha256(text.encode()).hexdigest())


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Repository(self.root/"profiles.db")
        migrate(self.repo)
        self.pid = self.repo.create_profile("Civil")
        self.repo.save_field(self.pid,"CASO","","",[])
        self.repo.save_field(self.pid,"SALA","","",[])
        self.fields = self.repo.get_fields(self.pid)
        self.ids = {f["name"]:f["id"] for f in self.fields}

    def tearDown(self):
        self.repo.close()
        self.tmp.cleanup()

    def train(self):
        for n in (31200133,31200145,31200201):
            doc = synthetic(f"{n}.pdf",f"CASO CIVIL NÚM. {n}\nSALA: 4\n")
            confirm_example(self.repo,self.ids["CASO"],doc,1,str(n))
            confirm_example(self.repo,self.ids["SALA"],doc,1,"4")
        engine = AnchorInferenceEngine(self.repo)
        for fid in self.ids.values():
            anchors = engine.generate(fid)
            after = next(a for a in anchors if a["text"]=="CASO CIVIL NÚM." and a["direction"]=="AFTER") if fid==self.ids["CASO"] else next(a for a in anchors if a["text"]=="SALA:" and a["direction"]=="AFTER")
            engine.decide(after["id"],"ACTIVE")

    def test_anchors_and_history(self):
        self.train()
        engine = AnchorInferenceEngine(self.repo)
        before = query(self.repo,"SELECT * FROM anchors WHERE state='ACTIVE'")
        engine.generate(self.ids["CASO"])
        self.assertEqual(len(before),len(query(self.repo,"SELECT * FROM anchors WHERE state='ACTIVE'")))
        self.assertEqual(len(json.loads(next(a for a in before if a["field_id"]==self.ids["CASO"])["evidence_json"])),3)
        rid = RuleStore(self.repo).save(self.ids["CASO"],"REGEX",{"pattern":r"CASO CIVIL NÚM\. (\d+)"})
        RuleStore(self.repo).save(self.ids["CASO"],"REGEX",{"pattern":r"NÚM\. (\d+)"},rid)
        self.assertEqual(len(query(self.repo,"SELECT * FROM rule_versions WHERE rule_id=?",(rid,))),2)

    def test_classification_validation_and_leakage(self):
        self.train()
        profiles = load_formats(self.repo)
        doc = synthetic("new.pdf","CASO CIVIL NÚM. 99999\nSALA: 4\n")
        result = FormatMatchingEngine().classify(doc,profiles)
        self.assertEqual(result["status"],"MATCH")
        self.assertEqual(result["best"]["extraction"][0]["value"],"99999")
        other = self.repo.duplicate_profile(self.pid,"Civil duplicate")
        self.assertEqual(FormatMatchingEngine().classify(doc,load_formats(self.repo))["status"],"REVIEW")
        metrics = validate_independently(self.repo,profiles[0],doc,{"CASO":"99999","SALA":"4"})
        self.assertEqual(metrics["format_success"],1)
        with self.assertRaises(ValueError):
            validate_independently(self.repo,profiles[0],synthetic("train.pdf","CASO CIVIL NÚM. 31200133\nSALA: 4\n"),{"CASO":"31200133"})
        with self.assertRaises(ValueError):
            confirm_example(self.repo,self.ids["CASO"],doc,1,"99999")

    def test_multiple_and_missing(self):
        RuleStore(self.repo).save(self.ids["CASO"],"REGEX",{"pattern":r"ID: (\d+)"})
        profile = load_formats(self.repo)[0]
        doc = synthetic("x.pdf","ID: 1\nID: 2")
        result = ExtractionEngine().extract(doc,profile)
        self.assertEqual(result[0]["status"],"AMBIGUOUS")
        self.assertEqual(result[1]["status"],"NOT_FOUND")
        self.assertIsNone(result[0]["value"])

    def test_strategies_and_validation(self):
        store = RuleStore(self.repo)
        rid = store.save(self.ids["CASO"],"REGEX",{"pattern":r"ID: (\w+)","validation_pattern":r"\d+"})
        profile = load_formats(self.repo)[0]
        result = ExtractionEngine().extract(synthetic("x.pdf","ID: ABC"),profile)
        self.assertEqual(result[0]["status"],"VALIDATION_FAILED")
        store.save(self.ids["CASO"],"POSITION",{"page":1,"start":4,"end":7},rid)
        profile = load_formats(self.repo)[0]
        self.assertEqual(ExtractionEngine().extract(synthetic("x.pdf","ID: 123"),profile)[0]["value"],"123")
        with self.assertRaises(ValueError):
            store.save(self.ids["SALA"],"SPATIAL",{"box":[1,1,0,0]})
        self.assertNotEqual(FormatMatchingEngine().classify(synthetic("x.pdf","unrelated"),[profile])["status"],"MATCH")

    def test_ocr_fallback_and_coordinates(self):
        path = self.root/"scan.pdf"
        with fitz.open() as pdf:
            pdf.new_page()
            pdf.save(path)
        data = {"text":["CASE"],"conf":["95.0"],"left":[10],"top":[20],"width":[40],"height":[15]}
        with patch("pytesseract.image_to_string",return_value="CASE"), patch("pytesseract.image_to_data",return_value=data):
            doc = DocumentReader({}).read(path)
        self.assertEqual(doc.pages[0].method,"OCR")
        self.assertEqual(len(doc.pages[0].words),1)
        with patch("pytesseract.image_to_string",side_effect=RuntimeError("missing engine")):
            doc = DocumentReader({}).read(path)
        self.assertEqual(doc.pages[0].method,"OCR_UNAVAILABLE")
        self.assertIn("missing engine",doc.pages[0].error)

    def test_pdf_discovery_errors_and_report(self):
        nested = self.root/"nested"
        nested.mkdir()
        for path in (self.root/"same.pdf",nested/"same.pdf"):
            with fitz.open() as pdf:
                pdf.new_page().insert_text((72,72),"CASO CIVIL NUM. 12345\nSALA: 4")
                pdf.save(path)
        (nested/"bad.PDF").write_bytes(b"invalid pdf")
        (nested/"ignore.txt").write_text("ignored")
        paths, errors = discover(self.root)
        self.assertEqual(len(paths),3)
        self.assertFalse(errors)
        self.assertEqual(len(discover(self.root,False)[0]),1)
        reader = DocumentReader({})
        results = [process_file(p,self.root,load_formats(self.repo),FormatMatchingEngine(),reader) for p in paths]
        self.assertEqual(sum(r["processing"]=="ERROR" for r in results),1)
        self.assertEqual(reader.read(paths[-1]).pages[0].method,"NATIVE")
        save_run(self.repo,uid(),self.root,results,"COMPLETE")
        out = self.root/"report.xlsx"
        ExcelReportExporter().export(out,results)
        wb = load_workbook(out,read_only=False)
        self.assertEqual(len(wb.sheetnames),4)
        self.assertEqual(wb.worksheets[0].max_row,4)
        self.assertEqual(wb.worksheets[1].max_row,3)
        self.assertEqual(wb.worksheets[0].freeze_panes,"A2")
        wb.close()

    def test_profile_roundtrip_and_legacy(self):
        self.train()
        path = self.root/"profile.json"
        self.repo.export_profile(self.pid,path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["profile"]["name"] = "Imported"
        path.write_text(json.dumps(payload),encoding="utf-8")
        imported = self.repo.import_profile(path)
        f = next(p for p in load_formats(self.repo) if p["id"]==imported)
        self.assertEqual(len(f["fields"][0]["examples"]),3)
        self.assertTrue(f["fields"][0]["anchors"])
        migrate(self.repo)
        self.assertEqual(len(self.repo.profiles()),2)

    def test_large_workbook(self):
        base = process_file(self.root/"missing.pdf",self.root,load_formats(self.repo),
                            FormatMatchingEngine(),DocumentReader({}))
        results = [base | {"id":str(i),"name":f"=unsafe{i}.pdf"} for i in range(1200)]
        out = self.root/"large.xlsx"
        ExcelReportExporter().export(out,results)
        wb = load_workbook(out,read_only=True)
        rows = wb.worksheets[0].values
        next(rows)
        self.assertEqual(next(rows)[1],"=unsafe0.pdf")
        self.assertEqual(sum(1 for _ in rows),1199)
        wb.close()

    def test_cancel_and_original_reader(self):
        path = self.root/"native.pdf"
        with fitz.open() as pdf:
            pdf.new_page().insert_text((72,72),"CASE 1234")
            pdf.save(path)
        event = threading.Event()
        event.set()
        with self.assertRaises(InterruptedError):
            DocumentReader({}).read(path,event)
        doc = PDFEngine({}).read(path)
        self.assertIn("CASE 1234",doc.text)
        self.assertEqual(doc.pages,1)
        self.assertEqual(RuleEngine.extract("CASE: 1234",r"CASE: (\d+)"),"1234")


class MigrationTests(unittest.TestCase):
    def test_legacy_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"legacy.db"
            conn = sqlite3.connect(db)
            conn.executescript("""
                CREATE TABLE profiles(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT UNIQUE NOT NULL,
                  description TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
                CREATE TABLE fields(id INTEGER PRIMARY KEY AUTOINCREMENT,profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                  name TEXT NOT NULL,anchor TEXT NOT NULL DEFAULT '',regex TEXT NOT NULL DEFAULT '',
                  examples_json TEXT NOT NULL DEFAULT '[]',updated_at TEXT NOT NULL,UNIQUE(profile_id,name));
                INSERT INTO profiles VALUES(1,'Legacy','','old','old');
                INSERT INTO fields VALUES(1,1,'CASE','CASE:','CASE: (\\d+)','["123"]','old');
            """)
            conn.close()
            repo = Repository(db)
            migrate(repo)
            migrate(repo)
            self.assertEqual(repo.get_fields(1)[0]["examples_json"],'["123"]')
            self.assertEqual(len(load_formats(repo)[0]["fields"][0]["rules"]),1)
            self.assertEqual(len(query(repo,"SELECT * FROM training_examples")),0)
            repo.close()


if __name__ == "__main__":
    unittest.main()
