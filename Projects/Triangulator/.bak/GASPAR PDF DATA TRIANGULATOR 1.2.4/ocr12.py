"""Bounded Tesseract discovery and configuration shared by all OCR callers."""
import functools
import os
import subprocess
import threading
from pathlib import Path

PRIMARY = str(Path.home() / "AppData/Local/Programs/Tesseract-OCR/tesseract.exe")
SECONDARY = str(Path.home() / "AppData/Local/Tesseract-OCR/tesseract.exe")
OCR_LOCK = threading.RLock()


@functools.lru_cache(maxsize=16)
def _probe(executable, tessdata):
    def run(args):
        return subprocess.run([executable, *args], capture_output=True, text=True,
                              timeout=8, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    version = run(["--version"]).splitlines()[0]
    args = ["--list-langs"]
    if tessdata:
        args += ["--tessdata-dir", tessdata]
    languages = sorted({line.strip() for line in run(args).splitlines()
                        if line.strip() and not line.startswith("List of available languages")})
    return version, languages


def detect(config, refresh=False):
    if refresh:
        _probe.cache_clear()
    requested = config.get("ocr_languages") or "spa+eng"
    primary = config.get("tesseract_path") or PRIMARY
    errors = []
    for candidate in dict.fromkeys((primary, PRIMARY, SECONDARY)):
        if not Path(candidate).is_file():
            errors.append(f"No existe {candidate}")
            continue
        try:
            version, languages = _probe(str(candidate), config.get("tessdata_path") or "")
            wanted = requested.split("+")
            selected = [lang for lang in wanted if lang in languages]
            if not selected:
                selected = [lang for lang in ("spa", "eng") if lang in languages][:1]
            return {"path": str(candidate), "version": version, "languages": languages,
                    "selected": "+".join(selected), "requested": requested,
                    "status": "OK" if selected and selected == wanted and str(candidate) == str(primary)
                              else "DEGRADED" if selected else "UNAVAILABLE",
                    "detail": "; ".join(errors) or ("Idiomas solicitados no disponibles" if selected != wanted else "")}
        except (OSError, subprocess.SubprocessError, IndexError) as exc:
            errors.append(f"{candidate}: {exc}")
    return {"path": "", "version": "", "languages": [], "selected": "", "requested": requested,
            "status": "UNAVAILABLE", "detail": "; ".join(errors)}


def recognize(image, config, options, output_data=False):
    import pytesseract
    info = detect(config)
    if not info["path"] or not info["selected"]:
        raise RuntimeError("OCR no disponible. " + info["detail"])
    if config.get("tessdata_path"):
        options += ' --tessdata-dir "' + config["tessdata_path"] + '"'
    # pytesseract exposes a process-global executable setting.
    with OCR_LOCK:
        pytesseract.pytesseract.tesseract_cmd = info["path"]
        if output_data:
            return pytesseract.image_to_data(image, lang=info["selected"], config=options,
                                             output_type=pytesseract.Output.DICT, timeout=90)
        return pytesseract.image_to_string(image, lang=info["selected"], config=options, timeout=90)
