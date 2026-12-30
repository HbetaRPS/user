"""Verify the task-oriented main navigation and its preserved workspaces."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import triangulator as legacy
import app12


with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    legacy.DATA_DIR=root/"cache"
    legacy.SETTINGS_DIR=legacy.DATA_DIR/"settings"
    legacy.DB_PATH=legacy.SETTINGS_DIR/"profiles.sqlite3"
    legacy.CONFIG_PATH=legacy.SETTINGS_DIR/"config.json"
    app=app12.App12()
    try:
        expected=("DASHBOARD","FORMATOS","PDF READER","BATCH PROCESSING",
                  "VALIDATION & COMPARISON","LEGACY")
        assert tuple(app.nav_buttons)==expected
        for label,key in zip(expected,("dashboard","formats","visual","process","compare","legacy")):
            app.tabs.set(label)
            app.update()
            assert app.tabs.current==key,(label,app.tabs.current)
            assert app.nav_buttons[label].cget("fg_color")==app12.PRIMARY
        app.tabs.set("FORMAT MANAGER")
        assert app.tabs.current=="formats"
        app.tabs.set("READ FOLDER")
        assert app.tabs.current=="batch"
        app.tabs.set("EXPORT CENTER")
        assert app.tabs.current=="exports"
        app.tabs.set("TRIANGULATION")
        assert app.tabs.current=="tri"
        profile=app.profile_model()
        assert profile
        contract=app.output_contract(profile)
        from engine_compare import load_v832_contract
        assert contract and contract["columns"]==load_v832_contract()["MASTER_HEADERS"]
        assert len(contract["columns"])==22
        assert contract["columns"][0]=="Disponible"
        print("Six-area navigation, standalone LEGACY workspace routing and audited template contract PASS")
    finally:
        app.on_close()
