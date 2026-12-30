import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import triangulator as legacy
import app12
import customtkinter as ctk
from ui_rules122 import RuleEditor
from format_designer import FieldDesigner, OutputContractDesigner, TemplateRuleDesigner


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    legacy.DATA_DIR=root/"cache"; legacy.SETTINGS_DIR=legacy.DATA_DIR/"settings"
    legacy.DB_PATH=legacy.SETTINGS_DIR/"profiles.sqlite3"; legacy.CONFIG_PATH=legacy.SETTINGS_DIR/"config.json"
    app=app12.App12()
    try:
        editor=RuleEditor(app)
        editor.rules.current(1); editor.load_selected(); app.update()
        strategy,config=editor.config()
        assert strategy=="TEMPLATE_RULE" and config["steps"]
        with patch.object(app12.messagebox,"showinfo"): editor.save()
        app.update()
        app.inspect_template_rules(); app.update()
        viewer=next(w for w in app.winfo_children()
                    if isinstance(w,ctk.CTkToplevel) and w.title().startswith("Reglas efectivas"))
        detail=next(w for w in descendants(viewer) if isinstance(w,ctk.CTkTextbox))
        assert "orden_mandamiento.disponible" in detail.get("1.0","end")
        assert "migration_status" in detail.get("1.0","end")
        fields=FieldDesigner(app)
        rules=TemplateRuleDesigner(app)
        output=OutputContractDesigner(app)
        app.update()
        assert fields.win.winfo_exists()
        assert rules.win.winfo_exists()
        assert output.win.winfo_exists()
        assert output.locked
        print("Template editor GUI PASS")
    finally: app.on_close()
