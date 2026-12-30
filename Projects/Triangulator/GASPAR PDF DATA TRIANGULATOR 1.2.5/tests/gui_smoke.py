"""Run explicitly on a Windows desktop with Python tests/gui_smoke.py."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import fitz

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import triangulator as app_module

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    app_module.DATA_DIR = root
    app_module.SETTINGS_DIR = root
    app_module.DB_PATH = root/"profiles.sqlite3"
    app_module.CONFIG_PATH = root/"config.json"
    app = app_module.App()
    app.withdraw()
    try:
        app.repository.create_profile("Smoke")
        app.repository.save_field(1,"CASE","","",[])
        app.refresh_profiles(select_id=1)
        app.on_profile_select()
        for tab in ("FORMATOS","LECTOR PDF","DATA HIGHLIGHTER","RULE ENGINE","TRIANGULACIÓN","READ FOLDER"):
            app.tabs.set(tab)
            app.update_idletasks()
        app.anchor_window()
        app.rule_window()
        app.update_idletasks()
        pdf_path = root/"sample.pdf"
        with fitz.open() as pdf:
            pdf.new_page().insert_text((72,72),"CASE: 12345")
            pdf.save(pdf_path)
        app.current_document = app.pdf_engine.read(pdf_path)
        app.load_current_into_highlighter()
        start = app.current_document.text.index("12345")
        app.highlight_text.tag_add("sel",f"1.0 + {start} chars",f"1.0 + {start+5} chars")
        app.column_entry.insert(0,"CASE")
        with patch("tkinter.messagebox.showwarning",side_effect=AssertionError("Highlight warning")):
            app.assign_selection()
        from learning import query
        assert len(query(app.repository,"SELECT * FROM training_examples")) == 1
        app.batch_folder = root
        app.scan_batch()
        deadline = time.monotonic()+15
        while not app.batch_paths and time.monotonic()<deadline:
            app.update()
            time.sleep(0.02)
        assert len(app.batch_paths)==1
        app.start_batch()
        while (not app.batch_results or (app.batch_thread and app.batch_thread.is_alive())) and time.monotonic()<deadline:
            app.update()
            time.sleep(0.02)
        assert len(app.batch_results)==1
        print("GUI smoke PASS")
    finally:
        app.on_close()
