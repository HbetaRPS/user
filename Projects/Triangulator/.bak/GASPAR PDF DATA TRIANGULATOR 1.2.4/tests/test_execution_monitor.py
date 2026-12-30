import tempfile
import threading
import time
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz
from execution_monitor import ExecutionController, ExecutionState
from engine_compare import export_comparison
from orden_format import FIELDS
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
            c=ExecutionController(paths+[corrupt,missing,paths[0]],{},"COMPARE BOTH",2)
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
            try: self.assertEqual(len(wb.sheetnames),5)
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
            with patch("orden_format.native_text",side_effect=RuntimeError("OCR unavailable")), \
                 patch("engine_compare.subprocess.run",side_effect=failure):
                c=ExecutionController([path],{},"COMPARE BOTH",1)
                c.start(); state,_=drain(c)
            self.assertIsNone(c.error)
            self.assertEqual(state.errors,2)
            self.assertIn("OCR unavailable",next(iter(c.result["native"].values()))["error"])
            self.assertIn("worker terminated",next(iter(c.result["legacy"].values()))["error"])
