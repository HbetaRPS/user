"""Desktop smoke test using an isolated temporary database and generated PDF."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import triangulator as legacy
from app12 import App12, MODULES
from learning import query


def wait_for(app,predicate,seconds=20):
    deadline = time.monotonic()+seconds
    while not predicate() and time.monotonic()<deadline:
        app.update()
        time.sleep(0.02)
    assert predicate(), "Timed out waiting for GUI operation"


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    legacy.DATA_DIR = root/"cache"
    legacy.SETTINGS_DIR = legacy.DATA_DIR/"settings"
    legacy.DB_PATH = legacy.SETTINGS_DIR/"profiles.sqlite3"
    legacy.CONFIG_PATH = legacy.SETTINGS_DIR/"config.json"
    app = App12()
    errors = []
    app.report_callback_exception = lambda *args:errors.append(str(args[1]))
    try:
        app.update()
        pid = app.repository.create_profile("Smoke")
        app.repository.save_field(pid,"CASE","","",[])
        app.select_profile(pid)
        for module in MODULES:
            app.tabs.set(module)
            app.update()
        pdf = root/"sample.pdf"
        with fitz.open() as doc:
            doc.new_page().insert_text((72,72),"CASE: 12345")
            doc.save(pdf)
        app.tabs.set("DOCUMENT WORKSPACE")
        app.viewer.open_pdf(pdf)
        wait_for(app,lambda:app.viewer.doc is not None)
        app.viewer.field.set("CASE")
        page = app.viewer.doc.pages[0]
        app.viewer.set_selection("12345",page.text.index("12345"))
        app.viewer.confirm()
        assert len(query(app.repository,"SELECT * FROM training_examples"))==1
        app.tabs.set("LEARNING CENTER")
        app.generate_learning()
        app.tabs.set("READ FOLDER")
        app.batch.root = root
        app.batch.scan()
        wait_for(app,lambda:not app.batch.scanning)
        app.batch.start()
        wait_for(app,lambda:not app.batch.running and not app.batch.exporting)
        assert len(query(app.repository,"SELECT * FROM batch_index"))==1
        assert not errors,errors
        if os.environ.get("GASPAR_SCREENSHOT"):
            import ctypes
            from ctypes import wintypes
            from PIL import ImageGrab
            ctypes.windll.user32.GetParent.restype = wintypes.HWND
            hwnd = ctypes.windll.user32.GetParent(wintypes.HWND(app.winfo_id())) or app.winfo_id()
            target = Path(os.environ["GASPAR_SCREENSHOT"])
            for module in ("DASHBOARD","DOCUMENT WORKSPACE","LEARNING CENTER","READ FOLDER"):
                app.tabs.set(module)
                app.update()
                ImageGrab.grab(window=hwnd).save(target.with_name(target.stem+"_"+module.replace(" ","_")+".png"))
        print("GUI 1.2 smoke PASS")
    finally:
        app.on_close()
