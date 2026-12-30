"""Desktop smoke for training, OCR configuration and field previews."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import app12
import triangulator as legacy
from learning import DocumentReader, confirm_example, query


def wait_for(app, predicate):
    end=time.monotonic()+20
    while not predicate() and time.monotonic()<end:
        app.update()
        time.sleep(.02)
    assert predicate(), "GUI timed out"
    app.update()


with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    legacy.DATA_DIR=root/"cache"
    legacy.SETTINGS_DIR=legacy.DATA_DIR/"settings"
    legacy.DB_PATH=legacy.SETTINGS_DIR/"profiles.sqlite3"
    legacy.CONFIG_PATH=legacy.SETTINGS_DIR/"config.json"
    path=root/"sample.pdf"
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72,72),"CASE123")
        pdf.save(path)
    app=app12.App12()
    errors=[]
    app.report_callback_exception=lambda *args:errors.append(str(args[1]))
    try:
        pid=app.repository.create_profile("Smoke")
        app.repository.save_field(pid,"CASE","","CASE[0-9]+",[])
        fid=app.repository.get_fields(pid)[0]["id"]
        confirm_example(app.repository,fid,DocumentReader({}).read(path),1,"CASE123")
        app.select_profile(pid)
        app.tabs.set("LEARNING CENTER")
        app.training_manager()
        app.ocr_settings()
        wait_for(app,lambda:all(not j.is_alive() for j in app.jobs))
        with patch.object(app12.filedialog,"askopenfilenames",return_value=(str(path),)), \
             patch.object(app12.simpledialog,"askstring",return_value="CASE"):
            app.field_preview(False)
        wait_for(app,lambda:len(query(app.repository,"SELECT id FROM field_test_runs"))==1)
        wait_for(app,lambda:all(not j.is_alive() for j in app.jobs))
        app.field_preview  # All-fields action uses the same preview.
        with patch.object(app12.filedialog,"askopenfilenames",return_value=(str(path),)):
            app.field_preview(True)
        wait_for(app,lambda:len(query(app.repository,"SELECT id FROM field_test_runs"))==2)
        wait_for(app,lambda:all(not j.is_alive() for j in app.jobs))
        assert not errors,errors
        print("OCR settings, training manager and field previews GUI PASS")
    finally:
        app.on_close()
