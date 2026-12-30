import json
import sqlite3
import tempfile
import threading
import unittest
import shutil
from pathlib import Path

import fitz
from openpyxl import load_workbook
from triangulator import Repository
from learning import DocumentReader, confirm_example, RuleStore, query
from core12 import (migrate12, models, Matcher, begin_run, process_document, commit_document,
                    finish_run, items, export_run, validate12, readiness, publish, feedback,
                    resume_models, learning_rules, decide_rule, triangulate_run)


def make_pdf(path, text):
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72,72),text)
        pdf.save(path)


class V12Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root/"profiles.db"
        self.repo = Repository(self.db)
        self.backup = migrate12(self.repo,self.db)
        self.pid = self.repo.create_profile("Civil")
        self.repo.save_field(self.pid,"CASE","","",[])
        self.repo.save_field(self.pid,"ROOM","","",[])
        self.ids = {f["name"]:f["id"] for f in self.repo.get_fields(self.pid)}
        self.reader = DocumentReader({})

    def tearDown(self):
        self.repo.close()
        self.temp.cleanup()

    def train(self):
        for i in range(2):
            p = self.root/f"train{i}.pdf"
            make_pdf(p,f"CASE: {100+i}\nROOM: {20+i}")
            doc = self.reader.read(p)
            confirm_example(self.repo,self.ids["CASE"],doc,1,str(100+i))
            confirm_example(self.repo,self.ids["ROOM"],doc,1,str(20+i))
        for field,label in (("CASE","CASE"),("ROOM","ROOM")):
            RuleStore(self.repo).save(self.ids[field],"REGEX",{"pattern":label+r": (\d+)"})

    def test_migration_and_preservation(self):
        self.assertTrue(self.backup.exists())
        self.assertIsNone(migrate12(self.repo,self.db))
        self.assertEqual(len(self.repo.get_fields(self.pid)),2)
        self.assertEqual(self.repo.connection.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        self.assertFalse(self.repo.connection.execute("PRAGMA foreign_key_check").fetchall())

    def test_learning_and_validation(self):
        self.train()
        p = models(self.repo)[0]
        learning_rules(self.repo,p)
        suggestions = query(self.repo,"SELECT * FROM learning_suggestions WHERE state='SUGGESTED'")
        self.assertTrue(any(s["strategy"]=="REGEX" for s in suggestions))
        anchor = next(s for s in suggestions if s["strategy"]=="ANCHOR")
        decide_rule(self.repo,anchor["id"],True)
        self.assertTrue(query(self.repo,"SELECT * FROM anchors WHERE state='ACTIVE'"))
        p = models(self.repo)[0]
        with self.assertRaises(ValueError):
            validate12(self.repo,p,self.reader.read(self.root/"train0.pdf"),{"CASE":"100"})
        for i in range(2):
            path = self.root/f"valid{i}.pdf"
            make_pdf(path,f"CASE: {300+i}\nROOM: {40+i}")
            doc = self.reader.read(path)
            metrics = validate12(self.repo,p,doc,{"CASE":str(300+i),"ROOM":str(40+i)})
            self.assertEqual(metrics["precision"],1)
        self.assertTrue(readiness(self.repo,p)["ready"])
        publish(self.repo,p)
        RuleStore(self.repo).save(self.ids["CASE"],"REGEX",{"pattern":r"OTHER: (\d+)"})
        changed = models(self.repo)[0]
        self.assertNotEqual(p["version"],changed["version"])
        self.assertFalse(readiness(self.repo,changed)["ready"])

    def test_batch_incremental_recovery_and_export(self):
        self.train()
        paths = []
        for i in range(3):
            path = self.root/f"doc{i}.pdf"
            make_pdf(path,f"CASE: {500+i}\nROOM: {60+i}")
            paths.append(path)
        bad = self.root/"bad.pdf"
        bad.write_bytes(b"broken")
        paths.append(bad)
        profiles = models(self.repo)
        rid = begin_run(self.repo,self.root,paths,profiles,{"matching":{}})
        matcher = Matcher(profiles)
        item,doc = process_document(paths[0],self.root,self.reader,matcher,threading.Event())
        self.assertEqual(item["classification"]["status"],"MATCH")
        commit_document(self.repo,rid,item,doc)
        self.assertEqual(len(list(items(self.repo,rid))),1)
        self.assertFalse(commit_document(self.repo,rid,item,doc))
        finish_run(self.repo,rid,"CANCELLED")
        self.assertEqual(len(resume_models(self.repo,rid)[0]["training_docs"]),2)
        for path in paths[1:]:
            result,doc = process_document(path,self.root,self.reader,matcher,threading.Event())
            commit_document(self.repo,rid,result,doc)
        finish_run(self.repo,rid,"COMPLETE")
        results = list(items(self.repo,rid))
        self.assertEqual(len(results),4)
        self.assertEqual(results[-1]["classification"]["status"],"ERROR")
        out = self.root/"out.xlsx"
        counts = export_run(self.repo,rid,out)
        self.assertEqual(counts[0],5)
        wb = load_workbook(out,read_only=True)
        self.assertEqual(wb.sheetnames[:5],["DOCUMENT CLASSIFICATION","FORMAT COMPARISON","EXTRACTION RESULTS","REVIEW REQUIRED","MASTER"])
        wb.close()

    def test_review_and_ambiguity(self):
        self.train()
        self.repo.duplicate_profile(self.pid,"Similar")
        p = self.root/"input.pdf"
        make_pdf(p,"CASE: 888\nROOM: 99")
        profiles = models(self.repo)
        rid = begin_run(self.repo,self.root,[p],profiles,{})
        item,doc = process_document(p,self.root,self.reader,Matcher(profiles),threading.Event())
        self.assertEqual(item["classification"]["status"],"REVIEW")
        self.assertEqual(item["extraction"],[])
        commit_document(self.repo,rid,item,doc)
        feedback(self.repo,rid,item["id"],"UNKNOWN")
        self.assertEqual(len(query(self.repo,"SELECT * FROM review_feedback")),1)
        empty = Matcher([]).classify(doc)
        self.assertEqual(empty["status"],"UNKNOWN")

    def test_cancel_and_triangulation(self):
        self.train()
        event = threading.Event()
        event.set()
        with self.assertRaises(InterruptedError):
            process_document(self.root/"train0.pdf",self.root,self.reader,Matcher(models(self.repo)),event)
        event.clear()
        run = triangulate_run(self.repo,models(self.repo)[0],[self.root/"train0.pdf",self.root/"train1.pdf"],self.reader,event)
        self.assertEqual(run["status"],"COMPLETE")
        self.assertEqual(len(query(self.repo,"SELECT * FROM triangulation_items")),2)

    def test_strategies_cardinality_and_validation(self):
        self.train()
        path = self.root/"strategies.pdf"
        make_pdf(path,"CASE: 345\nROOM: 78\nROOM: 79")
        doc = self.reader.read(path)
        from learning import ExtractionEngine, write
        room = self.ids["ROOM"]
        write(self.repo,"INSERT INTO field_options VALUES(?,?,?)",(room,"MULTIPLE",0))
        write(self.repo,"INSERT INTO field_validators VALUES(?,?)",(self.ids["CASE"],r"\d{3}"))
        RuleStore(self.repo).save(self.ids["CASE"],"POSITION",{"page":1,"start":6,"end":9})
        RuleStore(self.repo).save(self.ids["CASE"],"CONTEXT",{"anchor":"CASE:","direction":"AFTER"})
        word = next(w for w in doc.pages[0].words if w[4]=="345")
        RuleStore(self.repo).save(self.ids["CASE"],"SPATIAL",{"page":1,"box":list(word[:4])})
        RuleStore(self.repo).save(self.ids["CASE"],"COMBINED",{"mode":"INTERSECTION","strategies":[
            {"strategy":"REGEX","config":{"pattern":r"CASE: (\d+)"}},
            {"strategy":"POSITION","config":{"page":1,"start":6,"end":9}}]})
        RuleStore(self.repo).save(room,"MULTI_EXAMPLE",{"anchor":"ROOM:"})
        profile = models(self.repo)[0]
        extracted = ExtractionEngine().extract(doc,profile)
        self.assertEqual(extracted[0]["status"],"EXTRACTED")
        self.assertTrue(any(c["strategy"]=="COMBINED" for c in extracted[0]["candidates"]))
        self.assertEqual(set(extracted[1]["value"]),{"78","79"})
        with self.assertRaises(Exception):
            RuleStore(self.repo).save(room,"REGEX",{"pattern":"["})

    def test_reviewed_export_and_long_evidence(self):
        self.train()
        path = self.root/"review.pdf"
        make_pdf(path,"CASE: 987\nROOM: 12")
        profiles = models(self.repo)
        rid = begin_run(self.repo,self.root,[path],profiles,{})
        item,doc = process_document(path,self.root,self.reader,Matcher(profiles),threading.Event())
        item["classification"]["candidates"][0]["evidence"]["long"] = "x"*40000
        commit_document(self.repo,rid,item,doc)
        feedback(self.repo,rid,item["id"],"CONFIRM",self.pid,json.dumps({
            "profile_id":self.pid,"extraction":item["extraction"],"version":profiles[0]["version"]}))
        out = self.root/"review.xlsx"
        export_run(self.repo,rid,out)
        self.assertEqual(len(item["classification"]["candidates"][0]["evidence"]["long"]),40000)
        stored=self.repo.connection.execute("SELECT result_json FROM extraction_results WHERE run_id=?",(rid,)).fetchone()[0]
        self.assertIn("x"*40000,stored)
        wb = load_workbook(out,read_only=True)
        row = list(wb["FORMAT COMPARISON"].values)[1]
        self.assertEqual(len(row[11]),500)
        self.assertTrue(row[11].endswith("..."))
        self.assertTrue(Path(str(out)+".truncation.json").exists())
        header = [c.value for c in wb["FORMAT COMPARISON"][1]]
        self.assertEqual(row[header.index("BATCH_ID")],rid)
        extraction = list(wb["EXTRACTION RESULTS"].values)
        self.assertEqual(extraction[1][extraction[0].index("REVIEW_DECISION")],"CONFIRM")
        wb.close()

    def test_large_incremental_batch(self):
        self.train()
        original = self.root/"original.pdf"
        make_pdf(original,"CASE: 777\nROOM: 45")
        paths = [self.root/f"batch_{i:04}.pdf" for i in range(1200)]
        for path in paths:
            shutil.copyfile(original,path)
        profiles = models(self.repo)
        rid = begin_run(self.repo,self.root,paths,profiles,{})
        matcher = Matcher(profiles)
        cancel = threading.Event()
        for path in paths:
            item,doc = process_document(path,self.root,self.reader,matcher,cancel)
            commit_document(self.repo,rid,item,doc)
        finish_run(self.repo,rid,"COMPLETE")
        self.assertEqual(sum(1 for _ in items(self.repo,rid)),1200)
        self.assertEqual(query(self.repo,"SELECT COUNT(*) n FROM batch_index WHERE run_id=?",(rid,))[0]["n"],1200)


if __name__=="__main__":
    unittest.main()
