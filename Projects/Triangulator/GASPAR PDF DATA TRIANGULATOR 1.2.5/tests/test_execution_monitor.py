import tempfile
import threading
import time
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz
from execution_monitor import ExecutionController, ExecutionState
from engine_compare import export_comparison, load_v832_contract
from engine_compare import LEGACY_FIELDS as FIELDS
from openpyxl import load_workbook


def make_pdf(path, text):
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72,72),text)
        pdf.save(path)


def drain(controller):
    state=ExecutionState(controller.mode); events=[]
    controller.thread.join(15)
    if controller.thread.is_alive(): raise AssertionError("Controller timed out")
    while not controller.events.empty():
        e=controller.events.get_nowait(); state.apply(e); events.append(e)
    return state,events


class MonitorTests(unittest.TestCase):
    def test_compare_two_native_templates_are_distinct_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sample.pdf"; make_pdf(path,"Sample")
            first={"id":11,"name":"Template A","fields":[{"name":"FIELD A"}]}
            second={"id":12,"name":"Template B","fields":[{"name":"FIELD B"}]}
            selections=[
                dict(key="NATIVE_11",engine="NATIVE",profile=first,label="NATIVE · Template A"),
                dict(key="NATIVE_12",engine="NATIVE",profile=second,label="NATIVE · Template B"),
            ]
            seen=[]
            def execute(adapter,item):
                seen.append((adapter.engine,adapter.profile["id"]))
                field=adapter.profile["fields"][0]["name"]
                return {"result":{field:"same"}},{}
            c=ExecutionController([path],{},"COMPARE OPTIONS",1,selections=selections)
            with patch("execution_monitor.EngineAdapter.execute",execute):
                c.start(); state,events=drain(c)
            self.assertEqual({engine for engine,_ in seen},{"NATIVE"})
            self.assertEqual({profile for _,profile in seen},{11,12})
            self.assertEqual(len(c.result["comparison"]),2)
            self.assertEqual({row["status"] for row in c.result["comparison"]},
                             {"OPTION_A_ONLY","OPTION_B_ONLY"})
            out=Path(tmp)/"compare.xlsx"
            export_comparison(c.result,out)
            wb=load_workbook(out,read_only=True)
            try:
                self.assertIn("NATIVE · Template A",wb.sheetnames)
                self.assertIn("NATIVE · Template B",wb.sheetnames)
                self.assertEqual(wb["NATIVE · Template A"].max_column,2)
                self.assertEqual(wb["NATIVE · Template B"].max_column,2)
            finally:
                wb.close()

    def test_legacy_only_runs_original_and_exports_original_file_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); path=root/"sample.pdf"; make_pdf(path,"Sample")
            seen=[]
            contract=load_v832_contract()
            def execute(adapter,item):
                seen.append(adapter.engine)
                result={header:"" for header in contract["MASTER_HEADERS"]}
                result.update({"Filename":"sample.pdf","Estado":"ACEPTADO","Intentos OCR":1})
                return {"result":result},{}
            c=ExecutionController([path],{},"LEGACY",1)
            with patch("execution_monitor.EngineAdapter.execute",execute):
                c.start(); drain(c)
            self.assertEqual(seen,["LEGACY"])
            self.assertEqual(list(c.result["option_results"]),["LEGACY"])
            selected=root/"chosen.xlsx"
            export_comparison(c.result,selected)
            master=list(root.glob("OCR_PDF_MAESTRO - *.xlsx"))
            accepted=list(root.glob("OCR_PDF_ACEPTADOS_*.xlsx"))
            failures=list(root.glob("OCR_PDF_FALLOS_*.xlsx"))
            self.assertEqual((len(master),len(accepted),len(failures)),(1,1,1))
            self.assertFalse(selected.exists())
            wb=load_workbook(master[0],read_only=True)
            try:
                self.assertEqual(wb.sheetnames,["Resultados"])
                self.assertEqual([c.value for c in wb["Resultados"][1]],contract["MASTER_HEADERS"])
            finally:
                wb.close()

    def test_duplicate_comparison_option_is_rejected(self):
        profile={"id":1,"name":"One","fields":[{"name":"A"}]}
        selections=[
            dict(key="A",engine="NATIVE",profile=profile,label="A"),
            dict(key="B",engine="NATIVE",profile=profile,label="B"),
        ]
        with self.assertRaisesRegex(ValueError,"combinaciones motor/template distintas"):
            ExecutionController([],{},"COMPARE OPTIONS",1,selections=selections)

    def test_parallel_compare_errors_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); paths=[]
            for i in range(4):
                p=root/f"{i}.pdf"; make_pdf(p,f"Document {i}"); paths.append(p)
            corrupt=root/"broken.pdf"; corrupt.write_bytes(b"not a pdf")
            missing=root/"missing.pdf"
            def execute(adapter,item):
                time.sleep(.02)
                if adapter.engine=="LEGACY" and item["path"].endswith("2.pdf"):
                    raise RuntimeError("worker failure")
                return {"result":{f:"ok" for f in FIELDS}},{}
            profile={"id":1,"name":"Template","fields":[{"name":f} for f in FIELDS]}
            c=ExecutionController(paths+[corrupt,missing,paths[0]],{},"COMPARE BOTH",2,profile=profile)
            with patch("execution_monitor.EngineAdapter.execute",execute):
                c.start(); state,events=drain(c)
            self.assertIsNone(c.error)
            self.assertEqual(state.total,12)
            self.assertEqual(state.completed,12)
            self.assertEqual(state.errors,5)
            self.assertEqual(state.percent,100)
            self.assertEqual(len(c.result["comparison"]),6*18)
            self.assertTrue(any(r["status"]=="LEGACY_ERROR" for r in c.result["comparison"]))
            self.assertTrue(any(e["kind"]=="WORKER" and e["status"]=="WAITING" for e in events))
            out=root/"comparison.xlsx"; export_comparison(c.result,out)
            wb=load_workbook(out,read_only=True)
            try:
                self.assertIn("LEGACY 8.3.2",wb.sheetnames)
                self.assertIn("NATIVE · Template",wb.sheetnames)
                self.assertEqual(len(wb.sheetnames),5)
            finally: wb.close()
            with self.assertRaises(OSError): export_comparison(c.result,root/"missing"/"out.xlsx")

    def test_cancel_stops_dispatch_and_finishes_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[]
            for i in range(8):
                p=Path(tmp)/f"{i}.pdf"; make_pdf(p,f"Document {i}"); paths.append(p)
            entered=threading.Event(); release=threading.Event()
            def execute(adapter,item):
                entered.set(); release.wait(5)
                return {"result":{}},{}
            c=ExecutionController(paths,{},"LEGACY",1)
            with patch("execution_monitor.EngineAdapter.execute",execute):
                c.start(); self.assertTrue(entered.wait(5)); c.cancel(); release.set()
                state,events=drain(c)
            self.assertEqual(state.status,"CANCELLED")
            self.assertEqual(state.completed,1)
            self.assertEqual(state.cancelled,7)
            self.assertEqual(state.percent,100)
            self.assertEqual(sum(e["kind"]=="START" for e in events),1)

    def test_unknown_progress_and_stage_timing(self):
        s=ExecutionState("NATIVE")
        self.assertIsNone(s.percent)
        self.assertIsNone(s.eta)
        s.apply(dict(kind="STAGE",engine="SYSTEM",timestamp=10,stage="PDF PROCESSING",
                     status="ACTIVE",message=""))
        s.apply(dict(kind="STAGE",engine="SYSTEM",timestamp=12,stage="PDF PROCESSING",
                     status="COMPLETED",message=""))
        self.assertEqual(s.stages["PDF PROCESSING"]["end"]-s.stages["PDF PROCESSING"]["start"],2)

    def test_ocr_and_legacy_process_failures_are_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sample.pdf"; make_pdf(path,"Sample")
            failure=subprocess.CalledProcessError(9,["legacy"],stderr=b"worker terminated")
            with patch("learning.DocumentReader.read",side_effect=RuntimeError("OCR unavailable")), \
                 patch("engine_compare.subprocess.run",side_effect=failure):
                profile={"id":1,"name":"Template","fields":[dict(name="CUSTOM",rules=[],anchors=[],
                           examples=[],cardinality="SINGLE")]}
                c=ExecutionController([path],{},"COMPARE BOTH",1,profile=profile)
                c.start(); state,_=drain(c)
            self.assertIsNone(c.error)
            self.assertEqual(state.errors,2)
            self.assertIn("OCR unavailable",next(iter(c.result["native"].values()))["error"])
            self.assertIn("worker terminated",next(iter(c.result["legacy"].values()))["error"])
