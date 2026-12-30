"""F: exercise actual desktop controls with an isolated database and generated PDFs."""
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fitz
import triangulator as legacy
import app12
import batch12
from core12 import process_document
from test_batch_workflow import workbook_rows
from excel12 import SHEETS


def wait_for(app, predicate, seconds=30):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        app.update()
        time.sleep(.01)
    assert predicate(), "GUI timed out"


def check(app, state, **enabled):
    assert app.batch.state == state, (app.batch.state, state)
    for label, expected in enabled.items():
        actual = app.batch.controls[label].cget("state") == "normal"
        assert actual == expected, (state, label, actual, expected)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    legacy.DATA_DIR = root/"cache"
    legacy.SETTINGS_DIR = legacy.DATA_DIR/"settings"
    legacy.DB_PATH = legacy.SETTINGS_DIR/"profiles.sqlite3"
    legacy.CONFIG_PATH = legacy.SETTINGS_DIR/"config.json"
    paths = root/"pdfs"
    paths.mkdir()
    for i in range(6):
        with fitz.open() as pdf:
            pdf.new_page().insert_text((72,72), f"CASE {i}")
            pdf.save(paths/f"{i}.pdf")
    entered = {i:threading.Event() for i in (1,3)}
    release = {i:threading.Event() for i in (1,3)}
    def slow(path,*args):
        i = int(path.stem)
        if i in entered:
            entered[i].set()
            if not release[i].wait(20):
                raise TimeoutError("GUI barrier")
        return process_document(path,*args)
    def run(*args,**kwargs):
        return batch12.run_batch(*args,**kwargs,processor=slow)
    app = app12.App12()
    errors = []
    app.report_callback_exception = lambda *args:errors.append(str(args[1]))
    try:
        check(app,"IDLE",START=True,PAUSE=False,RESUME=False,CANCEL=False,**{"RENDER EXCEL":False})
        with patch.object(app12,"run_batch",run):
            app.batch.root = paths
            app.batch.scan()
            wait_for(app,lambda:not app.batch.scanning)
            app.batch.controls["START"].invoke()
            wait_for(app,lambda:entered[1].is_set() and app.batch.completed == 1)
            check(app,"RUNNING",START=False,PAUSE=True,RESUME=False,CANCEL=True,**{"RENDER EXCEL":True})
            # Export while a document is still being processed.
            running = root/"running.xlsx"
            with patch.object(app12.filedialog,"asksaveasfilename",return_value=str(running)):
                app.batch.controls["RENDER EXCEL"].invoke()
                wait_for(app,lambda:not app.batch.exporting)
            assert len(workbook_rows(running,SHEETS[0])) == 6
            app.batch.controls["PAUSE"].invoke()
            release[1].set()
            wait_for(app,lambda:app.batch.state == "PAUSED")
            check(app,"PAUSED",START=False,PAUSE=False,RESUME=True,CANCEL=True,**{"RENDER EXCEL":True})
            assert app.batch.completed == 2
            partial = root/"paused.xlsx"
            with patch.object(app12.filedialog,"asksaveasfilename",return_value=str(partial)):
                app.batch.controls["RENDER EXCEL"].invoke()
                wait_for(app,lambda:not app.batch.exporting)
            app.batch.controls["RESUME"].invoke()
            wait_for(app,lambda:entered[3].is_set() and app.batch.completed == 3)
            app.batch.controls["CANCEL"].invoke()
            release[3].set()
            wait_for(app,lambda:not app.batch.running)
            check(app,"CANCELLED",START=True,PAUSE=False,RESUME=True,CANCEL=False,**{"RENDER EXCEL":True})
            cancelled = root/"cancelled.xlsx"
            with patch.object(app12.filedialog,"asksaveasfilename",return_value=str(cancelled)):
                app.batch.controls["RENDER EXCEL"].invoke()
                wait_for(app,lambda:not app.batch.exporting)
            assert cancelled.exists()
            assert sum(r["PROCESSING_STATUS"]=="COMPLETED" for r in workbook_rows(cancelled,SHEETS[0])) == 4
            rid = app.batch.rid
            with patch.object(app12,"export_run",side_effect=PermissionError("locked")), \
                 patch.object(app12.messagebox,"showerror") as error:
                app.batch.export_to(root/"failed.xlsx")
                wait_for(app,lambda:not app.batch.exporting)
                error.assert_called_once()
        assert not errors, errors
    finally:
        for event in release.values():
            event.set()
        app.on_close()
    # Reopen and select the saved batch without starting processing.
    app = app12.App12()
    try:
        with patch.object(app12.simpledialog,"askstring",return_value=rid):
            app.batch.controls["Recuperar lote"].invoke()
        check(app,"CANCELLED",RESUME=True,**{"RENDER EXCEL":True})
        app.batch.controls["RESUME"].invoke()
        wait_for(app,lambda:not app.batch.running and not app.batch.exporting)
        check(app,"COMPLETED",START=True,PAUSE=False,RESUME=False,CANCEL=False,**{"RENDER EXCEL":True})
        def fail(path,*args):
            if path.stem == "1":
                raise RuntimeError("processing failure")
            return process_document(path,*args)
        def failing_run(*args,**kwargs):
            return batch12.run_batch(*args,**kwargs,processor=fail)
        with patch.object(app12,"run_batch",failing_run), patch.object(app12.messagebox,"showerror") as error:
            app.batch.controls["START"].invoke()
            wait_for(app,lambda:not app.batch.running)
            error.assert_called_once()
        check(app,"ERROR",START=True,PAUSE=False,RESUME=True,CANCEL=False,**{"RENDER EXCEL":True})
        recovered_error = root/"error.xlsx"
        with patch.object(app12.filedialog,"asksaveasfilename",return_value=str(recovered_error)):
            app.batch.controls["RENDER EXCEL"].invoke()
            wait_for(app,lambda:not app.batch.exporting)
        assert recovered_error.exists()
        print("GUI batch controls, export, failure and restart PASS")
    finally:
        app.on_close()
