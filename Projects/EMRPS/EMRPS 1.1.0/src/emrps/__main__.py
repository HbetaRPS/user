"""EMRPS ENTRY POINT — guarded application startup and diagnostics.

AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
VERSION: 1.1.0
"""

from __future__ import annotations

import os
import traceback
from pathlib import Path
from tkinter import messagebox


def _diagnostic_directory() -> Path:
    if getattr(__import__("sys"), "frozen", False):
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "EMRPS"
    return Path(__file__).resolve().parents[2] / "data"


def main() -> int:
    app_data_dir = _diagnostic_directory()
    try:
        # Import inside the guarded block so import-time failures are also logged.
        from emrps.app import App, APP_DATA_DIR

        app_data_dir = APP_DATA_DIR
        App().mainloop()
        return 0
    except Exception as exc:
        details = traceback.format_exc()
        diagnostic = app_data_dir / "logs" / "startup_error.txt"
        try:
            diagnostic.parent.mkdir(parents=True, exist_ok=True)
            diagnostic.write_text(details, encoding="utf-8")
            message = f"{exc}\n\nDetails saved to:\n{diagnostic}"
        except OSError:
            message = f"{exc}\n\n{details}"
        try:
            messagebox.showerror("EMRPS could not open", message)
        except Exception:
            print(message)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
