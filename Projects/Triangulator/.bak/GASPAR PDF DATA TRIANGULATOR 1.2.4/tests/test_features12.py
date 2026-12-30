import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from openpyxl import load_workbook

from batch12 import BatchControl, run_batch
from core12 import (Matcher, begin_run, commit_document, models, process_document, production_models,
                    publish, validate12, export_run)
from field_test12 import COLUMNS, export_csv, run_field_tests
from learning import DocumentReader, RuleStore, confirm_example, query
from ocr12 import PRIMARY, SECONDARY, detect
from training12 import (decide_proposal, documents, map_fields, migrate_training,
                        propose_updates, set_status)
from triangulator import Repository


def pdf(path, text):
    with fitz.open() as doc:
        doc.new_page().insert_text((72,72),text)
        doc.save(path)


class NewFeaturesTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.db=self.root/"profiles.sqlite3"
        self.repo=Repository(self.db)
        from core12 import migrate12
        migrate12(self.repo,self.db)
        self.reader=DocumentReader({})

    def tearDown(self):
        self.repo.close()
        self.temp.cleanup()

    def train_profile(self,name,fields=("CASE",)):
        pid=self.repo.create_profile(name)
        for field in fields:
            self.repo.save_field(pid,field,"","",[])
        ids={f["name"]:f["id"] for f in self.repo.get_fields(pid)}
        for i in range(2):
            p=self.root/f"{pid}_{i}.pdf"
            pdf(p," ".join(f"{field}: CASE{i}" for field in fields))
            doc=self.reader.read(p)
            for field in fields:
                confirm_example(self.repo,ids[field],doc,1,f"CASE{i}")
        profile=next(p for p in models(self.repo) if p["id"]==pid)
        return pid,profile,ids

    def test_ocr_primary_fallback_languages_and_bounded_failure(self):
        primary=Path(self.root/"primary.exe")
        secondary=Path(self.root/"secondary.exe")
        primary.touch(); secondary.touch()
        def completed(text):
            return subprocess.CompletedProcess([],0,text,"")
        def available(args,**kwargs):
            return completed("tesseract v5 test\n" if args[1]=="--version" else
                             "List of available languages (2):\neng\nspa\n")
        with patch("ocr12.subprocess.run",side_effect=available):
            result=detect({"tesseract_path":str(primary)},refresh=True)
            self.assertEqual(result["selected"],"spa+eng")
            self.assertEqual(result["status"],"OK")
        def fallback(args,**kwargs):
            if args[0]==str(primary):
                raise subprocess.CalledProcessError(1,args[0],stderr="broken")
            if args[1:]==["--version"]:
                return completed("tesseract v5 test\n")
            return completed("List of available languages (1):\neng\n")
        with patch("ocr12.PRIMARY",str(primary)),patch("ocr12.SECONDARY",str(secondary)),patch("ocr12.subprocess.run",side_effect=fallback) as run:
            result=detect({"tesseract_path":str(primary),"ocr_languages":"spa+eng"},refresh=True)
            self.assertEqual(result["path"],str(secondary))
            self.assertEqual(result["selected"],"eng")
            self.assertEqual(result["status"],"DEGRADED")
            self.assertLessEqual(run.call_count,4)
        with patch("ocr12.PRIMARY",str(self.root/"missing1.exe")),patch("ocr12.SECONDARY",str(self.root/"missing2.exe")):
            self.assertEqual(detect({},"refresh"=="" )["status"],"UNAVAILABLE")
        if Path(PRIMARY).is_file():
            actual=detect({"tesseract_path":PRIMARY,"ocr_languages":"spa+eng"},refresh=True)
            self.assertTrue(actual["selected"])

    def test_training_status_trace_proposals_and_immutable_publication(self):
        pid,p,ids=self.train_profile("Published",("CASE",))
        RuleStore(self.repo).save(ids["CASE"],"REGEX",{"pattern":r"CASE[0-9]+"})
        p=next(x for x in models(self.repo) if x["id"]==pid)
        for i in range(2):
            path=self.root/f"validation_{i}.pdf"
            pdf(path,f"CASE{20+i}")
            metrics=validate12(self.repo,p,self.reader.read(path),{"CASE":f"CASE{20+i}"})
            self.assertEqual(metrics["accuracy"],1)
        publish(self.repo,p,{"min_documents":2,"min_precision":.9,"min_recall":.9})
        frozen=production_models(self.repo)[0]
        frozen_version=frozen["version"]
        path=self.root/"new_evidence.pdf"
        pdf(path,"CASE: NEWCASE")
        confirm_example(self.repo,ids["CASE"],self.reader.read(path),1,"NEWCASE")
        p=next(x for x in models(self.repo) if x["id"]==pid)
        proposals=propose_updates(self.repo,p)
        proposal=next(x for x in proposals if x["state"]=="PENDING REVIEW")
        rule_id=decide_proposal(self.repo,proposal["id"],True)
        current=self.repo.connection.execute("SELECT version FROM extraction_rules WHERE id=?",(rule_id,)).fetchone()[0]
        self.assertGreater(current,proposal["base_version"] or 0)
        self.assertEqual(production_models(self.repo)[0]["version"],frozen_version)
        links=query(self.repo,"SELECT * FROM rule_version_evidence WHERE rule_id=? AND version=?",
                    (rule_id,current))
        self.assertTrue(links)
        prior_rule=frozen["fields"][0]["rules"][0]
        before_version=query(self.repo,"SELECT version FROM extraction_rules WHERE id=?",(prior_rule["id"],))[0]["version"]
        RuleStore(self.repo).save(ids["CASE"],"REGEX",{"pattern":"NEWCASE"},prior_rule["id"])
        versions=query(self.repo,"SELECT version FROM rule_versions WHERE rule_id=? ORDER BY version",(prior_rule["id"],))
        self.assertEqual([v["version"] for v in versions],list(range(1,before_version+2)))
        self.assertEqual(production_models(self.repo)[0]["fields"][0]["rules"][0]["config_json"],prior_rule["config_json"])
        record=next(r for r in documents(self.repo,pid) if r["document_id"]==query(self.repo,
                     "SELECT id FROM documents WHERE path=?",(str(path.resolve()),))[0]["id"])
        self.assertIn(record["status"],("TRAINING","ACCEPTED"))
        set_status(self.repo,pid,record["document_id"],"OUTDATED")
        self.assertNotIn(record["document_id"],[e["document_id"] for f in models(self.repo)[0]["fields"] for e in f["examples"]])
        pending=next((x for x in proposals if x["id"] != proposal["id"] and x["state"]=="PENDING REVIEW" and
                      record["document_id"] in {e["document_id"] for e in json.loads(x["evidence_json"])}),None)
        if pending:
            with self.assertRaisesRegex(ValueError,"evidencia cambió"):
                decide_proposal(self.repo,pending["id"],True)

    def test_identity_master_format_sheets_and_partial_workbook(self):
        pa,a,ia=self.train_profile("Illegal/Format",("CASE ID","Invoice Amount","BANK"))
        pb,b,ib=self.train_profile("Illegal:Format",("CASE_ID","Paid Amount","CUSTOMER"))
        for fields in (ia,ib):
            for field,fid in fields.items():
                pattern = r"CASE[0-9]+" if "CASE" in field else r"500" if "Amount" in field else r"North"
                RuleStore(self.repo).save(fid,"REGEX",{"pattern":pattern})
        map_fields(self.repo,ia["CASE ID"],ib["CASE_ID"])
        profiles=models(self.repo)
        rid=begin_run(self.repo,self.root,[self.root/"masterA.pdf",self.root/"masterB.pdf"],profiles,{})
        for path,p in ((self.root/"masterA.pdf",next(x for x in profiles if x["id"]==pa)),
                       (self.root/"masterB.pdf",next(x for x in profiles if x["id"]==pb))):
            pdf(path,"CASE ID: CASE1 Invoice Amount: 500 BANK: North")
            matcher=Matcher(profiles)
            item,doc=process_document(path,self.root,self.reader,matcher,threading.Event())
            candidate=matcher.compare(doc,p)
            item["classification"]={"best":candidate,"second":None,"gap":candidate["score"],
                "status":"MATCH","reason":"","candidates":[candidate]}
            from learning import ExtractionEngine
            item["extraction"]=ExtractionEngine().extract(doc,p)
            commit_document(self.repo,rid,item,doc)
        self.assertEqual(len(documents(self.repo,pa)),2)
        self.assertEqual(len(documents(self.repo,pb)),2)
        self.repo.connection.execute("UPDATE extraction_runs SET status='CANCELLED' WHERE id=?",(rid,))
        out=self.root/"master.xlsx"
        export_run(self.repo,rid,out)
        wb=load_workbook(out,read_only=True,data_only=True)
        try:
            self.assertEqual(wb.sheetnames[:5],["DOCUMENT CLASSIFICATION","FORMAT COMPARISON",
                "EXTRACTION RESULTS","REVIEW REQUIRED","MASTER"])
            self.assertEqual(len(wb.sheetnames),7)
            master=list(wb["MASTER"].values)
            header=master[0]
            self.assertIn("CASE ID",header)
            self.assertIn("Invoice Amount",header)
            self.assertIn("Paid Amount",header)
            self.assertEqual(len(master),3)
            self.assertEqual(master[1][header.index("CASE ID")],"CASE1")
            self.assertEqual(master[2][header.index("CASE ID")],"CASE1")
            self.assertTrue(all("Format" in name for name in wb.sheetnames[5:]))
            for sheet in wb.worksheets[5:]:
                self.assertEqual(len(list(sheet.values)),2)
        finally:
            wb.close()
        self.repo.connection.execute("UPDATE extraction_runs SET status='PAUSED' WHERE id=?",(rid,))
        paused=self.root/"paused_master.xlsx"
        export_run(self.repo,rid,paused)
        with paused.open("rb") as stream:
            wb=load_workbook(stream,read_only=True,data_only=True)
            try:
                self.assertEqual(len(wb.sheetnames),7)
                self.assertEqual(len(list(wb["MASTER"].values)),3)
            finally:
                wb.close()

    def test_field_test_all_csv_read_only_and_results(self):
        pid,p,ids=self.train_profile("Test",("CASE","MISSING"))
        RuleStore(self.repo).save(ids["CASE"],"REGEX",{"pattern":r"CASE[0-9]+"})
        p=next(x for x in models(self.repo) if x["id"]==pid)
        path=self.root/"field.pdf"
        pdf(path,"CASE12")
        before=query(self.repo,"SELECT id,version FROM extraction_rules ORDER BY id")
        run,rows,summary=run_field_tests(self.repo,p,[path],{},None)
        self.assertEqual(summary["denominator"],2)
        self.assertEqual(summary["successful"],1)
        self.assertEqual(summary["missing"],1)
        self.assertEqual(summary["success_percent"],50)
        self.assertEqual(set(rows[0]),set(COLUMNS))
        self.assertEqual(rows[0]["EXTRACTED_VALUE"],"CASE12")
        out=self.root/"field.csv"
        export_csv(out,rows)
        import csv
        with out.open(encoding="utf-8-sig",newline="") as stream:
            saved=list(csv.DictReader(stream))
        self.assertEqual(len(saved),2)
        self.assertEqual(saved[0]["EXTRACTED_VALUE"],"CASE12")
        after=query(self.repo,"SELECT id,version FROM extraction_rules ORDER BY id")
        self.assertEqual(before,after)
        persisted=query(self.repo,"SELECT COUNT(*) n FROM field_test_results WHERE run_id=?",(run,))[0]["n"]
        self.assertEqual(persisted,len(rows))

    def test_ambiguous_and_failed_field_tests(self):
        pid,p,ids=self.train_profile("Ambiguous",("CASE",))
        RuleStore(self.repo).save(ids["CASE"],"REGEX",{"pattern":r"CASE[0-9]+"})
        p=next(x for x in models(self.repo) if x["id"]==pid)
        path=self.root/"ambiguous.pdf"
        pdf(path,"CASE12 CASE34")
        _,rows,summary=run_field_tests(self.repo,p,[path,self.root/"missing.pdf"],{},[ids["CASE"]])
        self.assertEqual(summary["ambiguous"],1)
        self.assertEqual(summary["failed"],1)
        self.assertEqual(summary["successful"],0)
        self.assertEqual(summary["success_percent"],0)
        self.assertEqual({r["EXTRACTED_VALUE"] for r in rows if r["STATUS"]=="AMBIGUOUS"},{"CASE12","CASE34"})

    def test_worksheet_names_are_safe_and_deterministic(self):
        from report_layout12 import Layout, sheet_names
        profiles=[{"id":2,"name":"x"*50},{"id":1,"name":"Bad/[Name]"},{"id":3,"name":"bad_[name]"}]
        a=sheet_names(profiles,("MASTER",))
        b=sheet_names(profiles,("MASTER",))
        self.assertEqual(a,b)
        self.assertTrue(all(len(n)<=31 and not any(c in n for c in "[]:*?/\\") for n in a.values()))
        self.assertEqual(len({n.casefold() for n in a.values()}),len(a))
        profiles=[{"id":1,"name":"A","fields":[{"id":10,"name":"AMOUNT"}]},
                  {"id":2,"name":"B","fields":[{"id":20,"name":" amount "}]}]
        self.assertEqual(len(Layout(profiles,{},()).columns),2)
        mapping={20:{"identity_key":"field:10","display_name":"AMOUNT"}}
        self.assertEqual(len(Layout(profiles,mapping,()).columns),1)


if __name__=="__main__":
    unittest.main()
