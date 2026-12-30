"""Exercise the actual launcher entry point with an isolated database."""
import runpy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import customtkinter as ctk
import triangulator as legacy

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    legacy.DATA_DIR = root
    legacy.SETTINGS_DIR = root
    legacy.DB_PATH = root/"profiles.sqlite3"
    legacy.CONFIG_PATH = root/"config.json"
    original = ctk.CTk.mainloop
    def short_mainloop(self,*args,**kwargs):
        self.after(200,self.on_close)
        return original(self,*args,**kwargs)
    ctk.CTk.mainloop = short_mainloop
    try:
        runpy.run_path(str(Path(legacy.__file__)),run_name="__main__")
    finally:
        ctk.CTk.mainloop = original
print("Entrypoint smoke PASS")
