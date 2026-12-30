"""Exercise the embedded monitor on a temporary database."""
import sys
import tempfile
import time
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import triangulator as legacy
import app12
from compare_ui import open_comparison
from engine_compare import LEGACY_FIELDS as FIELDS


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    legacy.DATA_DIR=root/"cache"; legacy.SETTINGS_DIR=legacy.DATA_DIR/"settings"
    legacy.DB_PATH=legacy.SETTINGS_DIR/"profiles.sqlite3"; legacy.CONFIG_PATH=legacy.SETTINGS_DIR/"config.json"
    path=root/"sample.pdf"
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72,72),"Sample")
        pdf.save(path)
    app=app12.App12()
    errors=[]; app.report_callback_exception=lambda *args:errors.append(str(args[1]))
    try:
        open_comparison(app); app.update()
        def button(text):
            return next(w for w in descendants(app) if isinstance(w,ttk.Button) and w.cget("text")==text)
        selectors=[w for w in descendants(app) if isinstance(w,ttk.Combobox)]
        with patch("compare_ui.filedialog.askopenfilename",return_value=str(path)):
            button("Un PDF").invoke()
        selectors[1].set("LEGACY 8.3.2")
        def execute(adapter,item):
            time.sleep(.05)
            return {"result":{f:"sample" for f in FIELDS}},{}
        with patch("execution_monitor.EngineAdapter.execute",execute):
            button("COMPARE").invoke()
            end=time.monotonic()+10
            while button("COMPARE").instate(["disabled"]) and time.monotonic()<end:
                app.update(); time.sleep(.01)
            app.update()
        assert not button("COMPARE").instate(["disabled"])
        assert not button("Exportar Excel").instate(["disabled"])
        assert not errors,errors
        print("Monitor GUI PASS")
    finally: app.on_close()
