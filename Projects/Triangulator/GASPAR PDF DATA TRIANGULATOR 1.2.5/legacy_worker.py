"""Isolated bridge. Executes the preserved original process_pdf unchanged."""
import contextlib
import importlib.util
import json
import platform
import sys
import time
import traceback
from pathlib import Path


def main():
    source=next((Path(__file__).parent/"legacy_reference").glob("*.py"))
    spec=importlib.util.spec_from_file_location("original_orden",source)
    mod=importlib.util.module_from_spec(spec)
    records=[]
    started=time.monotonic()
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(mod)
        language=mod.configure_tesseract()
        for item in json.load(sys.stdin):
            t=time.monotonic()
            try:
                result=mod.process_pdf(item["path"],language)
                records.append(dict(id=item["id"],result=result,seconds=time.monotonic()-t))
            except Exception:
                records.append(dict(id=item["id"],error=traceback.format_exc(),seconds=time.monotonic()-t))
    payload=dict(records=records,metrics=dict(version=mod.VERSION,python=platform.python_version(),
        language=language,ocr_config=f"OEM 3; PSM {mod.OCR_PSMS}; DPI {mod.DPI}",
        seconds=time.monotonic()-started))
    sys.stdout.buffer.write(json.dumps(payload,ensure_ascii=False).encode("utf-8"))


if __name__=="__main__":
    main()
