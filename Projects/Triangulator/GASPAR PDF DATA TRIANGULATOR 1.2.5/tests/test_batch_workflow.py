"""A–E: batch boundaries, snapshot exports, failures and restart."""
import hashlib
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from openpyxl import load_workbook
from openpyxl.workbook.workbook import Workbook

from triangulator import Repository
from core12 import migrate12, process_document, export_run
from batch12 import BatchControl, run_batch, batch_counts
from excel12 import SHEETS
from learning import query


def workbook_rows(path, sheet):
    with path.open("rb") as stream:
        wb = load_workbook(stream, read_only=True, data_only=True)
        try:
            assert wb.sheetnames[:5] == [*SHEETS,"MASTER"]
            rows = list(wb[sheet].values)
            return [dict(zip(rows[0], row)) for row in rows[1:]]
        finally:
            wb.close()


class BatchWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "profiles.db"
        self.repo = Repository(self.db)
        migrate12(self.repo, self.db)
        self.paths = []
        for i in range(6):
            path = self.root / f"{i}.pdf"
            with fitz.open() as pdf:
                pdf.new_page().insert_text((72, 72), f"CASE {i}")
                pdf.save(path)
            self.paths.append(path)
        self.control = BatchControl()
        self.events = []
        self.paused = threading.Event()
        self.started = threading.Event()
        self.errors = []
        self.rid = None
        self.thread = None

    def tearDown(self):
        self.control.cancel()
        if self.thread:
            self.thread.join(10)
            self.assertFalse(self.thread.is_alive())
        self.repo.close()
        self.temp.cleanup()

    def launch(self, hook=lambda *args: None, processor=process_document):
        def notify(kind, *data):
            self.events.append((kind, *data))
            if kind == "started":
                self.rid = data[0]
                self.started.set()
            if kind == "state" and data[1] == "PAUSED":
                self.paused.set()
            hook(kind, *data)
        def run():
            try:
                run_batch(self.repo, self.root, self.paths, {}, {}, self.control, notify, processor=processor)
            except Exception as exc:
                self.errors.append(exc)
        self.thread = threading.Thread(target=run)
        self.thread.start()
        self.assertTrue(self.started.wait(10))

    def finish(self):
        self.thread.join(10)
        self.assertFalse(self.thread.is_alive())
        self.assertFalse(self.errors, self.errors)

    def status(self):
        return query(self.repo, "SELECT status FROM extraction_runs WHERE id=?", (self.rid,))[0]["status"]

    def test_A_cancel_during_document_then_render(self):
        entered, release = threading.Event(), threading.Event()
        def slow(path, *args):
            if path == self.paths[2]:
                entered.set()
                if not release.wait(10):
                    raise TimeoutError("barrier")
            return process_document(path, *args)
        self.launch(processor=slow)
        try:
            self.assertTrue(entered.wait(10))
            self.control.cancel()
        finally:
            release.set()
        self.finish()
        self.assertEqual(self.status(), "CANCELLED")
        self.assertEqual(batch_counts(self.repo, self.rid), (3, 0, 3))
        out = self.root / "cancelled.xlsx"
        export_run(self.repo, self.rid, out)
        rows = workbook_rows(out, SHEETS[0])
        self.assertEqual(len(rows), 6)
        self.assertEqual(len({r["DOCUMENT_ID"] for r in rows}), 6)
        self.assertEqual([r["PROCESSING_STATUS"] for r in rows], ["COMPLETED"]*3 + ["CANCELLED"]*3)
        self.assertTrue(all(r["BATCH_STATUS"] == "CANCELLED" and r["REPORT_SCOPE"] == "PARTIAL" for r in rows))
        extracted = workbook_rows(out, SHEETS[2])
        self.assertTrue(all(r["FORMAT"] is None for r in extracted[3:]))
        self.assertEqual(len(workbook_rows(out, SHEETS[3])), 6)

    def test_B_pause_export_resume_complete(self):
        count = [0]
        def hook(kind, *data):
            if kind == "progress":
                count[0] += 1
                if count[0] == 2:
                    self.control.pause()
        self.launch(hook)
        self.assertTrue(self.paused.wait(10))
        self.assertEqual(self.status(), "PAUSED")
        self.assertEqual(batch_counts(self.repo, self.rid), (2, 0, 4))
        partial = self.root / "partial.xlsx"
        export_run(self.repo, self.rid, partial)
        rows = workbook_rows(partial, SHEETS[0])
        self.assertEqual([r["PROCESSING_STATUS"] for r in rows], ["COMPLETED"]*2 + ["PENDING"]*4)
        self.assertEqual(batch_counts(self.repo, self.rid), (2, 0, 4))
        self.control.resume()
        self.finish()
        self.assertEqual(self.status(), "COMPLETED")
        final = self.root / "final.xlsx"
        export_run(self.repo, self.rid, final)
        self.assertTrue(all(r["REPORT_SCOPE"] == "COMPLETE" for r in workbook_rows(final, SHEETS[0])))
        self.assertEqual(batch_counts(self.repo, self.rid), (6, 0, 0))

    def test_C_multiple_exports_while_running_snapshot(self):
        count = [0]
        second_pause = threading.Event()
        def hook(kind, *data):
            if kind == "progress":
                count[0] += 1
                if count[0] in (2, 4):
                    if count[0] == 4:
                        self.paused.clear()
                    self.control.pause()
            if kind == "state" and data[1] == "PAUSED" and count[0] == 4:
                second_pause.set()
        self.launch(hook)
        self.assertTrue(self.paused.wait(10))
        first = self.root / "first.xlsx"
        export_run(self.repo, self.rid, first)
        digest = hashlib.sha256(first.read_bytes()).digest()
        self.control.resume()
        self.assertTrue(second_pause.wait(10))
        self.control.cancel()
        self.finish()
        second = self.root / "second.xlsx"
        export_run(self.repo, self.rid, second)
        self.assertEqual(hashlib.sha256(first.read_bytes()).digest(), digest)
        a, b = workbook_rows(first, SHEETS[0]), workbook_rows(second, SHEETS[0])
        self.assertEqual(sum(r["PROCESSING_STATUS"] == "COMPLETED" for r in a), 2)
        self.assertEqual(sum(r["PROCESSING_STATUS"] == "COMPLETED" for r in b), 4)
        self.assertEqual(len({r["DOCUMENT_ID"] for r in b}), 6)
        self.assertEqual([r["DOCUMENT_ID"] for r in a], [r["DOCUMENT_ID"] for r in b])

    def test_D_export_errors_leave_data_and_previous_report_intact(self):
        self.control.pause()
        def hook(kind, *data):
            if kind == "progress":
                self.control.pause()
        # Pause after the first document.
        self.control.resume()
        self.launch(hook)
        self.assertTrue(self.paused.wait(10))
        out = self.root / "report.xlsx"
        export_run(self.repo, self.rid, out)
        original = out.read_bytes()
        with self.assertRaises(OSError):
            export_run(self.repo, self.rid, self.root/"missing"/"report.xlsx")
        with patch("excel12.tempfile.mkstemp", side_effect=PermissionError("permission denied")):
            with self.assertRaisesRegex(PermissionError, "permission denied"):
                export_run(self.repo, self.rid, out)
        with patch("excel12.os.replace", side_effect=PermissionError("workbook locked")):
            with self.assertRaisesRegex(PermissionError, "workbook locked"):
                export_run(self.repo, self.rid, out)
        save = Workbook.save
        def corrupt(wb, path):
            save(wb, path)
            Path(path).write_bytes(b"interrupted")
        with patch.object(Workbook, "save", corrupt):
            with self.assertRaises(Exception):
                export_run(self.repo, self.rid, out)
        self.assertEqual(out.read_bytes(), original)
        self.assertEqual(self.status(), "PAUSED")
        self.assertEqual(batch_counts(self.repo, self.rid), (1, 0, 5))
        export_run(self.repo, self.rid, self.root/"retry.xlsx")
        self.control.cancel()
        self.finish()

    def test_E_restart_and_recover(self):
        def hook(kind, *data):
            if kind == "progress":
                if len([e for e in self.events if e[0] == "progress"]) == 3:
                    self.control.cancel()
        self.launch(hook)
        self.finish()
        self.repo.close()
        self.repo = Repository(self.db)
        migrate12(self.repo, self.db)
        self.assertEqual(self.status(), "CANCELLED")
        out = self.root/"recovered.xlsx"
        export_run(self.repo, self.rid, out)
        self.assertEqual(len(workbook_rows(out, SHEETS[0])), 6)
        old_ids = {r["DOCUMENT_ID"] for r in workbook_rows(out, SHEETS[0])[:3]}
        from batch12 import run_batch
        run_batch(self.repo, self.root, self.paths, {}, {}, BatchControl(), lambda *a: None, self.rid)
        self.assertEqual(batch_counts(self.repo, self.rid), (6, 0, 0))
        export_run(self.repo, self.rid, self.root/"resumed.xlsx")
        rows = workbook_rows(self.root/"resumed.xlsx", SHEETS[0])
        self.assertTrue(old_ids <= {r["DOCUMENT_ID"] for r in rows})
        self.assertEqual(len({r["DOCUMENT_ID"] for r in rows}), 6)

    def test_no_results_and_recoverable_worker_error(self):
        def fail(path, *args):
            if path == self.paths[1]:
                raise RuntimeError("worker failure")
            return process_document(path, *args)
        self.launch(processor=fail)
        self.thread.join(10)
        self.assertEqual(self.status(), "ERROR")
        self.assertEqual(str(self.errors[0]), "worker failure")
        out = self.root/"error.xlsx"
        export_run(self.repo, self.rid, out)
        self.assertTrue(all(r["BATCH_STATUS"] == "ERROR" for r in workbook_rows(out, SHEETS[0])))
        self.assertTrue(all(r["BATCH_ERROR"] == "worker failure" for r in workbook_rows(out, SHEETS[0])))
        from core12 import begin_run
        empty = begin_run(self.repo, self.root, self.paths, [], {})
        with self.assertRaisesRegex(ValueError, "No hay resultados"):
            export_run(self.repo, empty, self.root/"empty.xlsx")

    def test_snapshot_does_not_block_processing(self):
        def hook(kind, *data):
            if kind == "progress" and len([e for e in self.events if e[0] == "progress"]) == 2:
                self.control.pause()
        self.launch(hook)
        self.assertTrue(self.paused.wait(10))
        reading, release = threading.Event(), threading.Event()
        failures = []
        out = self.root/"snapshot.xlsx"
        def progress(n, total):
            if n == 1:
                reading.set()
                if not release.wait(10):
                    raise TimeoutError("snapshot barrier")
        def render():
            try:
                export_run(self.repo, self.rid, out, progress)
            except Exception as exc:
                failures.append(exc)
        reader = threading.Thread(target=render)
        reader.start()
        try:
            self.assertTrue(reading.wait(10))
            self.control.resume()
            self.finish()
            self.assertEqual(self.status(), "COMPLETED")
        finally:
            release.set()
            reader.join(10)
        self.assertFalse(reader.is_alive())
        self.assertFalse(failures, failures)
        rows = workbook_rows(out, SHEETS[0])
        self.assertEqual(sum(r["PROCESSING_STATUS"] == "COMPLETED" for r in rows), 2)
        self.assertTrue(all(r["BATCH_STATUS"] == "PAUSED" for r in rows))
