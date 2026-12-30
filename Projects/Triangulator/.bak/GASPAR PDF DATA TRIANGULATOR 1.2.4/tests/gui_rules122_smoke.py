"""Exercise the three-type editor and candidate review on a temporary database."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
import app12
import triangulator as legacy
from learning import query
from rules122 import entry
from ui_rules122 import RuleEditor, CandidateReview, LABELS


def wait(app,predicate):
    end=time.monotonic()+20
    while not predicate() and time.monotonic()<end:
        app.update()
        time.sleep(.02)
    assert predicate(),"GUI timed out"
    app.update()


with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    legacy.DATA_DIR=root/"cache"
    legacy.SETTINGS_DIR=legacy.DATA_DIR/"settings"
    legacy.DB_PATH=legacy.SETTINGS_DIR/"profiles.sqlite3"
    legacy.CONFIG_PATH=legacy.SETTINGS_DIR/"config.json"
    path=root/"sample.pdf"
    with fitz.open() as pdf:
        pdf.new_page().insert_text((72,72),"LABEL: ALPHA COURT")
        pdf.save(path)
    app=app12.App12()
    errors=[]
    app.report_callback_exception=lambda *a:errors.append(str(a[1]))
    try:
        pid=app.repository.create_profile("Example")
        app.repository.save_field(pid,"LABEL","","",[])
        app.select_profile(pid)
        editor=RuleEditor(app)
        for kind in ("NEAR_EXACT_VALUE","VARIABLE","NORMALIZED_TEXT_WHITELIST"):
            editor.kind.set(LABELS[kind])
            editor.render({})
            app.update()
        editor.entries.append(entry("ALPHA COURT"))
        editor.refresh_entries()
        with patch.object(app12.messagebox,"showinfo"):
            editor.save()
        assert query(app.repository,"SELECT * FROM rule_definitions122")
        editor.kind.set(LABELS["NORMALIZED_TEXT_WHITELIST"])
        editor.render({})
        review=CandidateReview(editor)
        review.anchor.set("LABEL")
        review.words.set("2")
        with patch("ui_rules122.filedialog.askopenfilenames",return_value=(str(path),)):
            review.discover()
        wait(app,lambda:bool(review.groups))
        review.tree.selection_set("0")
        review.decide("ADDED")
        assert editor.entries
        assert not errors,errors
        print("Rule editor and candidate review GUI PASS")
    finally:
        app.on_close()
