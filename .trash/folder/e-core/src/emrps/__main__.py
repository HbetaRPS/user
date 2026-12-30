from __future__ import annotations

import traceback
from tkinter import messagebox

from emrps.app import APP_DATA_DIR, App


if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception as exc:
        details = traceback.format_exc()
        diagnostic = APP_DATA_DIR / "logs" / "startup_error.txt"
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
