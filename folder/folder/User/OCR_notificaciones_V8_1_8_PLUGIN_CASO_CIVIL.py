# OCR PDF -> EXCEL | V8.8
# CODENAME: NOTIFICACIONES
# FLUJO:
#   PASS 1: texto nativo de la primera página.
#   PASS 2: texto nativo de todas las páginas.
#   PASS 3: OCR básico rápido.
#   PASS 4: Fuzz 10%.
#   PASS 5: Fuzz 30%.
#   PASS 6: Fuzz 50%.
#   PASS 7: Fuzz 70%, con PSM 1,3,4,5,6,7,8,9,10,11,12,13.
#
# REGLAS:
#   - Ejecutar los pases en orden; nunca comenzar por 50% o 70%.
#   - OCR únicamente cuando falte Caso civil o Tribunal.
#   - Generar una extracción OCR nueva en cada intento.
#   - Reextraer los campos después de cada intento.
#   - Conservar los valores válidos recuperados previamente.
#   - Detener la recuperación al validar Caso civil y Tribunal.
#   - Los campos secundarios no determinan la aceptación.
#   - Crear Excel maestro, Excel de aceptados y Excel de fallos.
#   - Conservar el CSV de fallos.
#
# DEPENDENCIAS:
#   py -m pip install pymupdf pillow pytesseract openpyxl
#
# REQUISITO:
#   Tesseract OCR instalado en Windows.

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import shutil
import tempfile
import threading
import traceback
import unicodedata

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Optional

import fitz
import pytesseract
import tkinter as tk

from tkinter import filedialog, messagebox
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


# ============================================================
# CONFIGURACIÓN
# ============================================================

VERSION = "V8.1.8-PLUGIN-CASO-CIVIL"
MAX_WORKERS = 8
MIN_NATIVE_TEXT_CHARS = 35
OCR_MAX_PAGES = 3

OUTPUT_PREFIX = "OCR_PDF_"
MASTER_PREFIX = "OCR_PDF_MAESTRO_"
FAILURE_PREFIX = "OCR_PDF_FALLOS_"

OCR_CACHE_DIR = os.path.join(
    tempfile.gettempdir(),
    "notif_ocr_cache",
)

# Cada nivel se procesa desde un renderizado nuevo del PDF.
# No se reutiliza OCR de niveles anteriores como entrada.

OCR_PROFILES = {
    "BASICO": {
        "dpi": 250,
        "contrast": 1.0,
        "threshold": None,
        "sharpen": False,
        "psm": (6,),
    },
    10: {
        "dpi": 300,
        "contrast": 1.15,
        "threshold": None,
        "sharpen": False,
        "psm": (6,),
    },
    30: {
        "dpi": 350,
        "contrast": 1.60,
        "threshold": 170,
        "sharpen": True,
        "psm": (6, 4),
    },
    50: {
        "dpi": 400,
        "contrast": 2.00,
        "threshold": 150,
        "sharpen": True,
        "psm": (4, 6, 11),
    },
    70: {
        "dpi": 450,
        "contrast": 2.20,
        "threshold": 140,
        "sharpen": True,
        "psm": (1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13),
    },
}

HEADERS = [
    "Disponible",
    "Caso civil",
    "Deudor",
    "Tribunal",
    "Fecha detectada",
    "Contexto de días",
    "Nombre del PDF",
]

MASTER_HEADERS = HEADERS + [
    "Estado",
    "Intentos OCR",
    "Diagnóstico",
]

print_lock = threading.Lock()


# ============================================================
# CONSOLA
# ============================================================

def log(message: str) -> None:
    with print_lock:
        print(message, flush=True)


# ============================================================
# SELECCIÓN DE CARPETAS
# ============================================================

def choose_folder(title: str) -> Path:
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        selected = filedialog.askdirectory(
            title=title,
            mustexist=True,
        )
    finally:
        root.destroy()

    if not selected:
        raise SystemExit("Selección cancelada.")

    return Path(selected).resolve()


# ============================================================
# TESSERACT
# ============================================================

def configure_tesseract() -> None:
    candidates = []

    detected = shutil.which("tesseract")
    if detected:
        candidates.append(Path(detected))

    local_app_data = os.environ.get("LOCALAPPDATA")

    if local_app_data:
        candidates.append(
            Path(local_app_data)
            / "Programs"
            / "Tesseract-OCR"
            / "tesseract.exe"
        )

    candidates.extend([
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    ])

    for candidate in candidates:
        if candidate.is_file():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            log(f"Tesseract encontrado: {candidate}")
            return

    raise FileNotFoundError(
        "No se encontró tesseract.exe. "
        "Instale Tesseract OCR o agréguelo al PATH."
    )


def _tesseract(img: Image.Image, config: str) -> str:
    try:
        return pytesseract.image_to_string(
            img,
            lang="spa+eng",
            config=config,
        ) or ""
    except pytesseract.TesseractError as exc:
        log(f"[OCR] spa+eng no disponible: {exc}")
        return pytesseract.image_to_string(
            img,
            config=config,
        ) or ""


# ============================================================
# NORMALIZACIÓN
# ============================================================

def normalize_text(text: Optional[str]) -> str:
    text = unicodedata.normalize("NFC", text or "")
    return text.replace("\r", "").replace("\xa0", " ")


def clean_value(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip(
        " \t:;|,.-"
    )


def merge_texts(*texts: str) -> str:
    return "\n".join(
        text for text in texts if text and text.strip()
    )


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


# ============================================================
# PASS 1 Y PASS 2: TEXTO NATIVO
# ============================================================

def fast_pass(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as doc:
        if not len(doc):
            return ""
        return doc[0].get_text("text") or ""


def content_pass(pdf_path: Path) -> str:
    with fitz.open(pdf_path) as doc:
        return "\n".join(
            doc[i].get_text("text") or ""
            for i in range(len(doc))
        )


# ============================================================
# OCR NUEVO POR NIVEL
# ============================================================

def cache_path(pdf_path: Path, level) -> Path:
    stat = pdf_path.stat()
    identity = (
        f"{pdf_path.resolve()}|{stat.st_size}|"
        f"{stat.st_mtime_ns}|{level}|{VERSION}"
    )
    digest = hashlib.sha256(
        identity.encode("utf-8", errors="replace")
    ).hexdigest()[:20]

    return Path(OCR_CACHE_DIR) / (
        f"{pdf_path.stem[:50]}_{digest}_{level}.txt"
    )


def preprocess_image(
    image: Image.Image,
    level,
) -> Image.Image:
    profile = OCR_PROFILES[level]

    gray = ImageOps.autocontrast(
        image.convert("L"),
        cutoff=1 if level in ("BASICO", 10) else 0,
    )

    if profile["contrast"] != 1.0:
        enhanced = ImageEnhance.Contrast(
            gray
        ).enhance(profile["contrast"])
        gray.close()
        gray = enhanced

    if profile["sharpen"]:
        sharpened = gray.filter(ImageFilter.SHARPEN)
        gray.close()
        gray = sharpened

    threshold = profile["threshold"]
    if threshold is not None:
        binary = gray.point(
            lambda px: 255 if px >= threshold else 0
        )
        gray.close()
        gray = binary

    return gray


def ocr_recovery_pass(pdf_path: Path, level) -> str:
    """
    Renderiza nuevamente el PDF en cada nivel.
    La caché solo sirve para auditoría: nunca se lee.
    """
    profile = OCR_PROFILES[level]
    parts = []

    with fitz.open(pdf_path) as doc:
        total_pages = min(len(doc), OCR_MAX_PAGES)

        for page_number in range(total_pages):
            original = None
            processed = None

            try:
                page = doc[page_number]
                pix = page.get_pixmap(
                    dpi=profile["dpi"],
                    alpha=False,
                )

                original = Image.open(
                    io.BytesIO(pix.tobytes("png"))
                )
                processed = preprocess_image(original, level)

                for psm in profile["psm"]:
                    text = _tesseract(
                        processed,
                        f"--oem 3 --psm {psm}",
                    )

                    log(
                        f"[OCR {level}%] {pdf_path.name} | "
                        f"página {page_number + 1}/{total_pages} | "
                        f"PSM {psm} | {len(text)} caracteres"
                        if isinstance(level, int)
                        else
                        f"[OCR {level}] {pdf_path.name} | "
                        f"página {page_number + 1}/{total_pages} | "
                        f"PSM {psm} | {len(text)} caracteres"
                    )

                    if text.strip():
                        parts.append(text)

            except Exception as exc:
                log(
                    f"[OCR ERROR] {pdf_path.name} | "
                    f"{level} | página {page_number + 1}: {exc}"
                )

            finally:
                if processed is not None:
                    processed.close()
                if original is not None:
                    original.close()

    text = merge_texts(*parts)

    try:
        os.makedirs(OCR_CACHE_DIR, exist_ok=True)
        cache = cache_path(pdf_path, level)
        temporary = cache.with_name(
            cache.name + f".{threading.get_ident()}.tmp"
        )
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, cache)
    except OSError as exc:
        log(f"[CACHÉ ERROR] {pdf_path.name}: {exc}")

    return text


# ============================================================
# EXTRACCIÓN: CASO CIVIL
# ============================================================

CASE_PATTERNS = [
    re.compile(
        r"\bCASO\s+CIVIL"
        r"(?:\s+N[ÚU]M(?:ERO)?\.?)?"
        r"\s*[:#=\-]?\s*"
        r"([A-ZÁÉÍÓÚÜÑ0-9][A-ZÁÉÍÓÚÜÑ0-9 ./\-]{4,})",
        re.I,
    ),
    re.compile(
        r"\bCASO\s+(?:N[ÚU]M(?:ERO)?\.?|NO\.?)"
        r"\s*[:#=\-]?\s*"
        r"([A-ZÁÉÍÓÚÜÑ0-9][A-ZÁÉÍÓÚÜÑ0-9 ./\-]{4,})",
        re.I,
    ),
    re.compile(
        r"\bCIVIL\s+N[ÚU]M(?:ERO)?\.?"
        r"\s*[:#=\-]?\s*"
        r"([A-ZÁÉÍÓÚÜÑ0-9][A-ZÁÉÍÓÚÜÑ0-9 ./\-]{4,})",
        re.I,
    ),
]


def extract_case(text: str) -> str:
    normalized = normalize_text(text)

    for line in normalized.splitlines():
        for pattern in CASE_PATTERNS:
            match = pattern.search(line)
            if match:
                value = clean_value(match.group(1))
                if len(value) >= 6 and re.search(r"\d", value):
                    return value

    for line in normalized.splitlines():
        if not re.search(r"\bCASO\b|\bCIVIL\b", line, re.I):
            continue

        match = re.search(
            r"\b[A-Z]{1,5}(?:[\s-]?[A-Z]{0,4})"
            r"[\s-]?\d{4}[\s-]?\d{1,8}\b",
            line,
            re.I,
        )

        if match:
            return clean_value(match.group(0))

    return ""


# ============================================================
# EXTRACCIÓN: DEUDOR
# ============================================================

DEBTOR_PATTERNS = [
    r"\bNOMBRE\s+DEL\s+DEMANDAD[OA]\s*[:#=\-]?\s*(.+)",
    r"\bDEMANDAD[OA]\s*[:#=\-]?\s*(.+)",
    r"\bPARTE\s+DEMANDAD[AO]\s*[:#=\-]?\s*(.+)",
    r"\bCONSUMIDOR(?:A)?\s*[:#=\-]?\s*(.+)",
]

DEBTOR_STOP = re.compile(
    r"\b(?:CASO|TRIBUNAL|SALA\s+DE|ABOGAD[OA]|"
    r"POR\s+TANTO|RESOLUCI[ÓO]N)\b",
    re.I,
)


def extract_debtor(text: str) -> str:
    for line in normalize_text(text).splitlines():
        for pattern in DEBTOR_PATTERNS:
            match = re.search(pattern, line, re.I)
            if not match:
                continue

            value = clean_value(match.group(1))
            value = DEBTOR_STOP.split(value)[0].strip(" :;|,-")

            if 2 <= len(value) <= 180:
                return value

    return ""


# ============================================================
# EXTRACCIÓN: TRIBUNAL DE PUERTO RICO
# ============================================================

MUNICIPIOS = [
    "ADJUNTAS", "AGUADA", "AGUADILLA", "AGUAS BUENAS",
    "AIBONITO", "ANASCO", "ARECIBO", "ARROYO",
    "BARCELONETA", "BARRANQUITAS", "BAYAMON", "CABO ROJO",
    "CAGUAS", "CAMUY", "CANOVANAS", "CAROLINA", "CATANO",
    "CAYEY", "CEIBA", "CIALES", "CIDRA", "COAMO", "COMERIO",
    "COROZAL", "CULEBRA", "DORADO", "FAJARDO", "FLORIDA",
    "GUANICA", "GUAYAMA", "GUAYANILLA", "GUAYNABO", "GURABO",
    "HATILLO", "HORMIGUEROS", "HUMACAO", "ISABELA", "JAYUYA",
    "JUANA DIAZ", "JUNCOS", "LAJAS", "LARES", "LAS MARIAS",
    "LAS PIEDRAS", "LOIZA", "LUQUILLO", "MANATI", "MARICAO",
    "MAUNABO", "MAYAGUEZ", "MOCA", "MOROVIS", "NAGUABO",
    "NARANJITO", "OROCOVIS", "PATILLAS", "PENUELAS", "PONCE",
    "QUEBRADILLAS", "RINCON", "RIO GRANDE", "SABANA GRANDE",
    "SALINAS", "SAN GERMAN", "SAN JUAN", "SAN LORENZO",
    "SAN SEBASTIAN", "SANTA ISABEL", "TOA ALTA", "TOA BAJA",
    "TRUJILLO ALTO", "UTUADO", "VEGA ALTA", "VEGA BAJA",
    "VIEQUES", "VILLALBA", "YABUCOA", "YAUCO",
]

MUNICIPALITY_MAP = {
    strip_accents(name).upper(): strip_accents(name).upper()
    for name in MUNICIPIOS
}

# Correcciones limitadas a contextos de OCR de tribunal.
OCR_CHAR_FIXES = str.maketrans({
    "0": "O",
    "1": "I",
    "|": "I",
    "!": "I",
    "5": "S",
    "8": "B",
    "_": " ",
    "[": " ",
    "]": " ",
})


def normalize_tribunal_text(text: str) -> str:
    text = strip_accents(normalize_text(text)).upper()

    # Reparar encabezados unidos por OCR.
    text = re.sub(
        r"GENERAL\s*DE\s*JUSTICIA",
        "GENERAL DE JUSTICIA",
        text,
    )
    text = re.sub(
        r"TRIBUNAL\s*GENERALDEJUSTICIA",
        "TRIBUNAL GENERAL DE JUSTICIA",
        text,
    )
    text = re.sub(
        r"TRIBUNAL\s*DE\s*PRIMERA\s*INSTANCIA",
        "TRIBUNAL DE PRIMERA INSTANCIA",
        text,
    )

    # Mantener también variantes completamente concatenadas.
    text = re.sub(
        r"TRIBUNALGENERALDEJUSTICIA",
        "TRIBUNAL GENERAL DE JUSTICIA",
        text,
    )

    return text


def canonical_municipality(candidate: str) -> str:
    candidate = strip_accents(candidate).upper()
    candidate = re.sub(r"[^A-Z ]", " ", candidate)
    candidate = re.sub(r"\s+", " ", candidate).strip()

    if candidate in MUNICIPALITY_MAP:
        return MUNICIPALITY_MAP[candidate]

    # Coincidencia por prefijo solo para municipios conocidos,
    # usada en un segmento que ya contiene contexto de sala.
    for municipality in sorted(
        MUNICIPALITY_MAP,
        key=len,
        reverse=True,
    ):
        if candidate.startswith(municipality):
            remainder = candidate[len(municipality):]

            # Evitar que una palabra larga casual se acepte
            # como municipio por coincidencia de prefijo.
            if not remainder or remainder in {
                " MUNICIPAL", " SUPERIOR", " MUNICIP",
                " SUPER", "I MUNICIPAL", "L MUNICIPAL",
            }:
                return MUNICIPALITY_MAP[municipality]

    return ""



def extract_tribunal(text: str) -> str:
    """
    Busca municipios en contexto de SALA y encabezados judiciales.
    Tolera palabras concatenadas y confusiones frecuentes de OCR.

    CAMBIO ÚNICO:
    Si aparecen dos municipios en el segmento de SALA,
    conserva todo el texto comprendido entre ambos.
    """
    normalized = normalize_tribunal_text(text)

    # Buscar primero la región que sigue a SALA.
    for match in re.finditer(r"\bSALA\b", normalized):
        segment = normalized[match.end():match.end() + 200]

        # Casos como "SALA CATAÑO EN BAYAMONiMUNICIPAL".
        segment = segment.translate(OCR_CHAR_FIXES)
        segment = re.sub(r"[^A-Z\- ]", " ", segment)
        segment = re.sub(r"\s+", " ", segment).strip()

        # ====================================================
        # NUEVO: DETECTAR DOS MUNICIPIOS Y CONSERVAR EL TEXTO
        # INTERMEDIO. NO ALTERAR LA SELECCIÓN ORIGINAL SI
        # SOLO SE ENCUENTRA UN MUNICIPIO.
        # ====================================================

        municipality_hits = []

        for municipality in sorted(
            MUNICIPALITY_MAP,
            key=len,
            reverse=True,
        ):
            escaped = re.escape(municipality)

            pattern = re.compile(
                rf"\b{escaped}"
                rf"(?=(?:I|L)?\s*(?:MUNICIPAL|SUPERIOR)\b)"
                rf"|\b{escaped}\b"
            )

            for found in pattern.finditer(segment):
                municipality_hits.append(
                    (
                        found.start(),
                        found.end(),
                        municipality,
                    )
                )

        # Ordenar por posición y priorizar nombres compuestos
        # cuando comienzan en la misma posición.
        municipality_hits.sort(
            key=lambda item: (
                item[0],
                -(item[1] - item[0]),
            )
        )

        # Eliminar coincidencias solapadas, como un municipio
        # corto contenido dentro de uno compuesto.
        unique_hits = []

        for candidate in municipality_hits:
            start, end, municipality = candidate

            if any(
                start < old_end and end > old_start
                for old_start, old_end, _ in unique_hits
            ):
                continue

            unique_hits.append(candidate)

        if len(unique_hits) >= 2:
            first_start, first_end, first_municipality = (
                unique_hits[0]
            )
            second_start, second_end, second_municipality = (
                unique_hits[1]
            )

            # Conservar todo el texto entre los dos municipios.
            result = segment[first_start:second_end]

            # Normalizar únicamente los nombres de los municipios,
            # sin modificar las palabras que existen entre ellos.
            first_name = MUNICIPALITY_MAP[first_municipality]
            second_name = MUNICIPALITY_MAP[second_municipality]

            middle = segment[first_end:second_start]

            return (
                first_name + middle + second_name
            ).strip()

        # ====================================================
        # DESDE AQUÍ: SELECCIÓN ORIGINAL PARA UN SOLO MUNICIPIO
        # ====================================================

        candidates = []

        # Buscar nombres de municipio en el segmento completo,
        # priorizando los que aparecen después de EN o DE.
        for municipality in sorted(
            MUNICIPALITY_MAP,
            key=len,
            reverse=True,
        ):
            escaped = re.escape(municipality)
            patterns = [
                rf"\b(?:DE|EN)\s*{escaped}\b",
                rf"\b{escaped}\b",
                # OCR puede unir el municipio con MUNICIPAL.
                rf"\b{escaped}(?=MUNICIPAL|SUPERIOR)\b",
            ]

            for pattern in patterns:
                found = re.search(pattern, segment)

                if found:
                    candidates.append(
                        (found.start(), municipality, found.end())
                    )
                    break

        if not candidates:
            continue

        # Comportamiento original: preferir el municipio asociado
        # a EN o DE; de lo contrario, elegir el último candidato.
        candidates.sort(key=lambda item: item[0])

        chosen = None

        for candidate in candidates:
            start, municipality, end = candidate
            prefix = segment[max(0, start - 5):start]

            if re.search(r"\bEN\s*$|\bDE\s*$", prefix):
                chosen = candidate
                break

        if chosen is None:
            chosen = candidates[-1]

        _, municipality, end = chosen
        suffix = segment[end:end + 35]

        if re.match(r"\s*(?:I|L)?\s*MUNICIPAL\b", suffix):
            return municipality + "-MUNICIPAL"

        if re.match(r"\s*(?:I|L)?\s*SUPERIOR\b", suffix):
            return municipality + "-SUPERIOR"

        # Recuperar sufijos cuando el OCR los concatena.
        suffix_compact = re.sub(r"\s+", "", suffix)

        if suffix_compact.startswith(("IMUNICIPAL", "LMUNICIPAL")):
            return municipality + "-MUNICIPAL"

        if suffix_compact.startswith(("ISUPERIOR", "LSUPERIOR")):
            return municipality + "-SUPERIOR"

        return municipality

    # ========================================================
    # RESPALDO ORIGINAL: ENCABEZADO JUDICIAL SIN "SALA"
    # ========================================================

    if re.search(
        r"TRIBUNAL\s+GENERAL\s+DE\s+JUSTICIA|"
        r"TRIBUNAL\s+DE\s+PRIMERA\s+INSTANCIA",
        normalized,
    ):
        for municipality in sorted(
            MUNICIPALITY_MAP,
            key=len,
            reverse=True,
        ):
            pattern = (
                r"\b" + re.escape(municipality) +
                r"\b(?:\s*(?:I|L)?\s*MUNICIPAL\b)?"
            )

            match = re.search(pattern, normalized)

            if match:
                suffix = normalized[match.end():match.end() + 25]

                if re.match(r"\s*(?:I|L)?\s*MUNICIPAL\b", suffix):
                    return municipality + "-MUNICIPAL"

                return municipality

    return ""


# ============================================================
# EXTRACCIÓN: FECHA
# ============================================================

MONTHS = (
    "enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
    "septiembre|setiembre|octubre|noviembre|diciembre|"
    "january|february|march|april|may|june|july|august|"
    "september|october|november|december"
)

DATE_PATTERNS = [
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", re.I),
    re.compile(
        rf"\b\d{{1,2}}\s+(?:de\s+)?(?:{MONTHS})"
        rf"\s+(?:de\s+)?\d{{4}}\b",
        re.I,
    ),
    re.compile(
        rf"\b(?:{MONTHS})\s+\d{{1,2}}(?:,)?\s+\d{{4}}\b",
        re.I,
    ),
]


def extract_date(text: str) -> str:
    lines = normalize_text(text).splitlines()
    priority = re.compile(
        r"\b(?:FECHA|DATED|DATE|NOTIFICAD[OA]|"
        r"RESUELT[OA]|FIRMAD[OA]|ENTERAD[OA])\b",
        re.I,
    )

    ordered = [line for line in lines if priority.search(line)]
    ordered.extend(lines)

    for line in dict.fromkeys(ordered):
        for pattern in DATE_PATTERNS:
            match = pattern.search(line)
            if match:
                return clean_value(match.group(0))

    return ""


# ============================================================
# EXTRACCIÓN: CONTEXTO DE DÍAS
# ============================================================

DAY_PATTERNS = [
    re.compile(
        r"\b(?:\d{1,3}|uno|una|dos|tres|cuatro|cinco|seis|"
        r"siete|ocho|nueve|diez|one|two|three|four|five|"
        r"six|seven|eight|nine|ten)\s+(?:d[ií]as?|days?)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:d[ií]as?|days?)\s+"
        r"(?:h[aá]biles|laborables|naturales|calendar\s+days)\b",
        re.I,
    ),
]


def extract_day_context(
    text: str,
    words_each_side: int = 3,
) -> str:
    snippets = []
    seen = set()

    for line in normalize_text(text).splitlines():
        words = re.findall(r"\S+", line)
        if not words:
            continue

        line_text = " ".join(words)

        for pattern in DAY_PATTERNS:
            for match in pattern.finditer(line_text):
                start, end = match.span()
                left_index = len(
                    re.findall(r"\S+", line_text[:start])
                )
                right_index = len(
                    re.findall(r"\S+", line_text[:end])
                )

                left = max(0, left_index - words_each_side)
                right = min(
                    len(words),
                    right_index + words_each_side,
                )

                snippet = " ".join(words[left:right]).strip(
                    " \t:;|,"
                )

                if snippet and snippet.casefold() not in seen:
                    seen.add(snippet.casefold())
                    snippets.append(snippet)

    return " | ".join(snippets)


# ============================================================
# VALIDACIÓN Y EXTRACCIÓN ACUMULATIVA
# ============================================================

FIELD_EXTRACTORS = {
    "caso": extract_case,
    "deudor": extract_debtor,
    "tribunal": extract_tribunal,
    "fecha": extract_date,
    "dias": extract_day_context,
}

CRITICAL_FIELDS = ("caso", "tribunal")


def valid_case(value: str) -> bool:
    value = clean_value(value)
    return len(value) >= 6 and bool(re.search(r"\d", value))


def valid_tribunal(value: str) -> bool:
    value = clean_value(value)
    if not value:
        return False

    normalized = strip_accents(value).upper()
    municipality = normalized.split("-")[0].strip()

    return municipality in MUNICIPALITY_MAP


def critical_fields_complete(result: dict[str, str]) -> bool:
    return (
        valid_case(result.get("caso", ""))
        and valid_tribunal(result.get("tribunal", ""))
    )


def merge_extracted_fields(
    result: dict[str, str],
    text: str,
) -> None:
    """
    Solo llena campos vacíos. Los valores válidos ya encontrados
    se conservan durante toda la secuencia de recuperación.
    """
    if not text.strip():
        return

    for field, extractor in FIELD_EXTRACTORS.items():
        if result.get(field, "").strip():
            continue

        try:
            value = clean_value(extractor(text))
            if not value:
                continue

            if field == "caso" and not valid_case(value):
                continue

            if field == "tribunal" and not valid_tribunal(value):
                continue

            result[field] = value

        except Exception as exc:
            log(
                f"[EXTRACTOR ERROR] {result.get('pdf', '')} | "
                f"{field}: {exc}"
            )


# ===== PLUGIN: CLASIFICACION + NORMALIZACION CASO CIVIL (INICIO) =====
# Este plugin es aditivo. PLG_ACTIVO = False desactiva sus hooks.
# La normalización solo modifica la columna Excel "Caso civil".

PLG_ACTIVO = True
PLG_COL_OPERATING = "OPERATING VS MIDLAND"
PLG_COL_TRIBUNAL = "TIPO DE TRIBUNAL"
PLG_AUDIT_SUFFIX = "_AUDITORIA_CASO_CIVIL.csv"

# Correcciones contextuales expresamente definidas.
# No agregar patrones nuevos sin validar ejemplos reales.
PLG_PATRONES_1_I_L_BARRA = [
    # GAC1 -> GACI
    (r"^([A-Z]{3})1$", r"\1I", "P1_PREFIJO_1_FINAL_A_I"),
    # GAC1nnnn -> GACInnnn (exactamente cuatro dígitos finales)
    (r"^([A-Z]{3})1([0-9]{4})$", r"\1I\2", "P1_PREFIJO_1_DIGITOS"),
    # GAC1Lnnnn / GAC1|nnnn / GAC1Innnn -> GACInnnn
    (r"^([A-Z]{3})1[L|I]([0-9]{4})$", r"\1I\2", "P1_1_L_BARRA_I"),
    # GACL1nnnn / GAC|1nnnn / GACI1nnnn -> GACInnnn
    (r"^([A-Z]{3})[L|I]1([0-9]{4})$", r"\1I\2", "P1_L_BARRA_I_1"),
]

PLG_PATRONES_Z_2 = [
    # xxxIz2nnn / xxxI2znnn -> xxxI2nnn
    (r"^([A-Z]{3})I[Z2]2?([0-9]{3,})$", r"\1I2\2", "P2_I_Z2"),
    (r"^([A-Z]{3})I2Z([0-9]{3,})$", r"\1I2\2", "P2_I2Z"),
]

# C22 -> CZ2 se solicitó explícitamente. Se permite dentro del identificador.
PLG_PATRONES_C22_M22 = [
    (r"C22", "CZ2", "P2_C22_A_CZ2"),
]
# M22 no se transforma automáticamente: el destino exacto no quedó confirmado.

# O contextual: solo los ejemplos explícitos del usuario.
PLG_PATRONES_O_D_Q_C = [
    (r"(?<=A)O(?=[0-9]{4}CV)", "D", "P3_AO_CV_A_AD_CV"),
]
PLG_PATRONES_O_0 = [
    (r"(?<=[0-9])O(?=[0-9])", "0", "P3_O_ENTRE_DIGITOS_A_CERO"),
]
PLG_PROTEGER_O = ("CO", "DO", "HO", "LO", "MO", "PO", "OR")


def plg_detect_operating(texto_ocr: str) -> str:
    """OP si OPERATING aparece en cualquier texto OCR; MCM en caso contrario."""
    return "OP" if re.search(r"OPERATING", texto_ocr or "", re.IGNORECASE) else "MCM"


def plg_detect_tribunal(caso_num: str) -> str:
    """Clasifica usando el Caso civil original, antes de normalizarlo."""
    valor = str(caso_num or "").upper()
    if "CV" in valor:
        return "Sumac"
    if "M" in valor:
        return "Municipal"
    return "Superior"


def plg_aplicar_patrones(valor: str, patrones: list[tuple[str, str, str]]):
    resultado = str(valor or "")
    reglas_aplicadas = []
    for patron, reemplazo, nombre_regla in patrones:
        nuevo, cantidad = re.subn(patron, reemplazo, resultado, flags=re.IGNORECASE)
        if cantidad and nuevo != resultado:
            resultado = nuevo
            reglas_aplicadas.append(nombre_regla)
    return resultado, reglas_aplicadas


def plg_norm_1_I_L_barra(valor: str):
    """Etapa 1: confusiones 1/I/L/| únicamente en estructuras definidas."""
    return plg_aplicar_patrones(valor, PLG_PATRONES_1_I_L_BARRA)


def plg_norm_Z_2(valor: str):
    """Etapa 2: normaliza Z/2 con excepciones CZ/MZ y patrones explícitos."""
    resultado = str(valor or "")
    reglas_aplicadas = []

    resultado, reglas = plg_aplicar_patrones(resultado, PLG_PATRONES_C22_M22)
    reglas_aplicadas.extend(reglas)

    resultado, reglas = plg_aplicar_patrones(resultado, PLG_PATRONES_Z_2)
    reglas_aplicadas.extend(reglas)

    # No cambiar Z cuando está inmediatamente precedida por C o M.
    nuevo, cantidad = re.subn(r"(?<![CM])Z", "2", resultado, flags=re.IGNORECASE)
    if cantidad and nuevo != resultado:
        resultado = nuevo
        reglas_aplicadas.append("P2_Z_A_2_FUERA_DE_CZ_MZ")

    return resultado, reglas_aplicadas


def plg_norm_O_0_D_Q_C(valor: str):
    """Etapa 3: O contextual; HOCI y AO explícitos antes de proteger secuencias."""
    resultado = str(valor or "")
    reglas_aplicadas = []

    # Excepción explícita: HOCI201500044 -> HCCI201500044.
    nuevo, cantidad = re.subn(
        r"(?<=H)O(?=CI[0-9]{4,})", "C", resultado, flags=re.IGNORECASE
    )
    if cantidad and nuevo != resultado:
        resultado = nuevo
        reglas_aplicadas.append("P3_HOCI_A_HCCI")

    # AO2018CV00068 -> AD2018CV00068.
    resultado, reglas = plg_aplicar_patrones(resultado, PLG_PATRONES_O_D_Q_C)
    reglas_aplicadas.extend(reglas)

    # Proteger las secuencias indicadas, preservando sus mayúsculas/minúsculas.
    protegidos = {}

    def plg_guardar_token(match):
        marcador = f"\x00PLGKEEP{len(protegidos)}\x00"
        protegidos[marcador] = match.group(0)
        return marcador

    patron_protegido = "|".join(
        re.escape(token) for token in sorted(PLG_PROTEGER_O, key=len, reverse=True)
    )
    resultado = re.sub(
        patron_protegido,
        plg_guardar_token,
        resultado,
        flags=re.IGNORECASE,
    )

    # O -> 0 solo si inmediatamente tiene un dígito a cada lado.
    resultado, reglas = plg_aplicar_patrones(resultado, PLG_PATRONES_O_0)
    reglas_aplicadas.extend(reglas)

    for marcador, token in protegidos.items():
        resultado = resultado.replace(marcador, token)

    return resultado, reglas_aplicadas


def plg_postprocess_caso_num(ruta_excel: Path) -> None:
    """Normaliza solo la columna Caso civil y crea CSV de auditoría si hubo cambios."""
    if not PLG_ACTIVO or not ruta_excel:
        return

    from openpyxl import load_workbook

    ruta_excel = Path(ruta_excel)
    if not ruta_excel.is_file():
        log(f"[PLUGIN] Excel no encontrado para postproceso: {ruta_excel}")
        return

    workbook = load_workbook(ruta_excel)
    auditoria = []

    try:
        for sheet in workbook.worksheets:
            headers = {
                str(cell.value).strip().casefold(): cell.column
                for cell in sheet[1]
                if cell.value is not None
            }
            columna = headers.get("caso civil")
            if not columna:
                continue

            for row_number in range(2, sheet.max_row + 1):
                cell = sheet.cell(row=row_number, column=columna)
                if cell.value is None or not str(cell.value).strip():
                    continue

                original = str(cell.value)
                nuevo = original
                reglas = []

                nuevo, aplicadas = plg_norm_1_I_L_barra(nuevo)
                reglas.extend(aplicadas)
                nuevo, aplicadas = plg_norm_Z_2(nuevo)
                reglas.extend(aplicadas)
                nuevo, aplicadas = plg_norm_O_0_D_Q_C(nuevo)
                reglas.extend(aplicadas)

                if nuevo != original:
                    cell.value = nuevo
                    auditoria.append({
                        "Hoja": sheet.title,
                        "Fila Excel": row_number,
                        "Caso civil original": original,
                        "Caso civil normalizado": nuevo,
                        "Reglas aplicadas": " | ".join(reglas),
                    })

        if auditoria:
            workbook.save(ruta_excel)
    finally:
        workbook.close()

    if auditoria:
        audit_path = ruta_excel.with_name(
            ruta_excel.stem + PLG_AUDIT_SUFFIX
        )
        with audit_path.open("w", newline="", encoding="utf-8-sig") as archivo:
            campos = [
                "Hoja", "Fila Excel", "Caso civil original",
                "Caso civil normalizado", "Reglas aplicadas",
            ]
            writer = csv.DictWriter(archivo, fieldnames=campos)
            writer.writeheader()
            writer.writerows(auditoria)
        log(f"[PLUGIN] Normalizaciones: {len(auditoria)} | Auditoría: {audit_path}")

# ===== PLUGIN: CLASIFICACION + NORMALIZACION CASO CIVIL (FIN) =====


# ============================================================
# PROCESAR UN PDF
# ============================================================

def process_pdf(pdf_path: Path) -> dict[str, str]:
    log(f"[PROCESANDO] {pdf_path.name}")

    result = {
        "caso": "",
        "deudor": "",
        "tribunal": "",
        "fecha": "",
        "dias": "",
        "pdf": pdf_path.name,
        "estado": "",
        "intentos_ocr": "0",
        "diagnostico": "",
    }

    plg_textos_ocr = []

    # --------------------------------------------------------
    # PASS 1: TEXTO NATIVO DE LA PRIMERA PÁGINA
    # --------------------------------------------------------
    try:
        native_text = fast_pass(pdf_path)
        merge_extracted_fields(result, native_text)

        log(
            f"[PASS 1 NATIVO RÁPIDO] {pdf_path.name} | "
            f"{len(native_text)} caracteres | "
            f"caso={bool(result['caso'])} | "
            f"tribunal={bool(result['tribunal'])}"
        )
    except Exception as exc:
        log(f"[PASS 1 ERROR] {pdf_path.name}: {exc}")

    # --------------------------------------------------------
    # PASS 2: TEXTO NATIVO DE TODAS LAS PÁGINAS
    # --------------------------------------------------------
    try:
        extended_text = content_pass(pdf_path)
        merge_extracted_fields(result, extended_text)

        log(
            f"[PASS 2 TEXTO COMPLETO] {pdf_path.name} | "
            f"{len(extended_text)} caracteres | "
            f"caso={bool(result['caso'])} | "
            f"tribunal={bool(result['tribunal'])}"
        )
    except Exception as exc:
        log(f"[PASS 2 ERROR] {pdf_path.name}: {exc}")

    # --------------------------------------------------------
    # PASS 3–7: OCR PROGRESIVO
    # --------------------------------------------------------
    sequence = [
        ("BASICO", "OCR básico rápido"),
        (10, "Fuzz 10%"),
        (30, "Fuzz 30%"),
        (50, "Fuzz 50%"),
        (70, "Fuzz 70%"),
    ]

    ocr_attempts = 0

    if not critical_fields_complete(result):
        for level, description in sequence:
            # Se verifica antes de iniciar cada nivel.
            if critical_fields_complete(result):
                break

            ocr_attempts += 1
            result["intentos_ocr"] = str(ocr_attempts)

            log(
                f"[RECUPERACIÓN {ocr_attempts}/5] "
                f"{pdf_path.name} | {description}"
            )

            try:
                # Siempre renderiza el PDF otra vez.
                fresh_text = ocr_recovery_pass(pdf_path, level)
                if PLG_ACTIVO and fresh_text:
                    plg_textos_ocr.append(fresh_text)

                # Ejecutar extractores del intento actual.
                merge_extracted_fields(result, fresh_text)

                log(
                    f"[RESULTADO {description}] {pdf_path.name} | "
                    f"caso={bool(result['caso'])} | "
                    f"tribunal={bool(result['tribunal'])}"
                )

            except Exception as exc:
                log(
                    f"[INTENTO OCR FALLIDO] {pdf_path.name} | "
                    f"{description}: {exc}"
                )
                result["diagnostico"] += (
                    f"{description}: {exc}; "
                )

            # Detener inmediatamente al recuperar ambos críticos.
            if critical_fields_complete(result):
                log(
                    f"[RECUPERADO] {pdf_path.name} | "
                    f"{description}"
                )
                break

    # --------------------------------------------------------
    # DECISIÓN FINAL
    # --------------------------------------------------------
    if critical_fields_complete(result):
        result["estado"] = "ACEPTADO"

        missing_secondary = [
            field for field in ("deudor", "fecha", "dias")
            if not result[field]
        ]

        if missing_secondary:
            log(
                f"[ACEPTADO; SECUNDARIOS VACÍOS] "
                f"{pdf_path.name}: {', '.join(missing_secondary)}"
            )
        else:
            log(f"[ACEPTADO] {pdf_path.name}")

    else:
        result["estado"] = "FALLIDO"

        missing = [
            field for field in CRITICAL_FIELDS
            if not (
                valid_case(result.get(field, ""))
                if field == "caso"
                else valid_tribunal(result.get(field, ""))
            )
        ]

        result["diagnostico"] += (
            "No se recuperaron los campos críticos: "
            + ", ".join(missing)
        )

        log(
            f"[EXCLUIDO] {pdf_path.name} | "
            f"faltan={', '.join(missing)} | "
            f"intentos={result['intentos_ocr']}"
        )

    # Hook del plugin: clasificar con el Caso civil ORIGINAL, antes del postproceso.
    if PLG_ACTIVO:
        plg_texto_detectores = merge_texts(
            locals().get("native_text", ""),
            locals().get("extended_text", ""),
            *plg_textos_ocr,
        )
        plg_caso_original = result.get("caso", "")
        result["plg_operating_vs_midland"] = plg_detect_operating(plg_texto_detectores)
        result["plg_tipo_tribunal"] = plg_detect_tribunal(plg_caso_original)

    return result


# ============================================================
# CREAR EXCEL
# ============================================================

def style_sheet(sheet) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E78")

    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(
            vertical="center",
            wrap_text=True,
        )

    widths = {
        1: 16,
        2: 28,
        3: 36,
        4: 36,
        5: 24,
        6: 70,
        7: 50,
        8: 16,
        9: 15,
        10: 70,
    }

    for column_number in range(1, sheet.max_column + 1):
        sheet.column_dimensions[
            get_column_letter(column_number)
        ].width = widths.get(column_number, 24)

    for row_cells in sheet.iter_rows(min_row=2):
        for cell in row_cells:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def create_workbook(
    rows: list[dict[str, str]],
    destination: Path,
    prefix: str,
    master: bool = False,
) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = destination / f"{prefix}{timestamp}.xlsx"

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "OCR Results"

    headers = list(MASTER_HEADERS if master else HEADERS)
    if PLG_ACTIVO:
        headers.extend([PLG_COL_OPERATING, PLG_COL_TRIBUNAL])
    sheet.append(headers)

    for row in rows:
        values = [
            "",
            row.get("caso", ""),
            row.get("deudor", ""),
            row.get("tribunal", ""),
            row.get("fecha", ""),
            row.get("dias", ""),
            row.get("pdf", ""),
        ]

        if master:
            values.extend([
                row.get("estado", ""),
                row.get("intentos_ocr", ""),
                row.get("diagnostico", ""),
            ])

        if PLG_ACTIVO:
            values.extend([
                row.get("plg_operating_vs_midland", ""),
                row.get("plg_tipo_tribunal", ""),
            ])

        sheet.append(values)

    style_sheet(sheet)
    workbook.save(output_path)

    return output_path


# ============================================================
# CSV DE FALLOS
# ============================================================

def create_failure_report(
    failures: list[dict[str, str]],
    destination: Path,
) -> Optional[Path]:
    if not failures:
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = destination / f"{FAILURE_PREFIX}{timestamp}.csv"

    fields = [
        "Nombre del PDF",
        "Estado",
        "Intentos OCR",
        "Caso civil",
        "Tribunal",
        "Diagnóstico",
    ]

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            extrasaction="ignore",
        )
        writer.writeheader()

        for row in failures:
            writer.writerow({
                "Nombre del PDF": row.get("pdf", ""),
                "Estado": row.get("estado", ""),
                "Intentos OCR": row.get("intentos_ocr", ""),
                "Caso civil": row.get("caso", ""),
                "Tribunal": row.get("tribunal", ""),
                "Diagnóstico": row.get("diagnostico", ""),
            })

    return output_path


# ============================================================
# PROCESO PRINCIPAL
# ============================================================

def main() -> None:
    print("=" * 65)
    print(f"OCR PDF -> EXCEL | {VERSION}")
    print("=" * 65)

    source_folder = choose_folder(
        "Seleccione la carpeta que contiene los PDF"
    )

    configure_tesseract()

    output_folder = choose_folder(
        "Seleccione la carpeta donde se crearán los Excel"
    )

    pdfs = sorted(
        (
            path for path in source_folder.iterdir()
            if path.is_file() and path.suffix.casefold() == ".pdf"
        ),
        key=lambda path: path.name.casefold(),
    )

    if not pdfs:
        messagebox.showinfo(
            "OCR PDF -> Excel",
            f"No se encontraron PDF en:\n{source_folder}",
        )
        return

    log(f"Origen: {source_folder}")
    log(f"Destino: {output_folder}")
    log(f"PDF encontrados: {len(pdfs)}")
    log(f"Workers: {MAX_WORKERS}")
    log(f"Caché de auditoría: {OCR_CACHE_DIR}")

    results = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(process_pdf, pdf): pdf
            for pdf in pdfs
        }

        for completed, future in enumerate(
            as_completed(futures), start=1
        ):
            pdf = futures[future]

            try:
                results.append(future.result())

            except Exception as exc:
                log(f"[ERROR INESPERADO] {pdf.name}: {exc}")
                traceback.print_exc()

                results.append({
                    "caso": "",
                    "deudor": "",
                    "tribunal": "",
                    "fecha": "",
                    "dias": "",
                    "pdf": pdf.name,
                    "estado": "FALLIDO",
                    "intentos_ocr": "0",
                    "diagnostico": f"Error inesperado: {exc}",
                })

            log(f"Progreso: {completed}/{len(pdfs)}")

    order = {
        pdf.name: index for index, pdf in enumerate(pdfs)
    }

    results.sort(
        key=lambda row: order.get(row["pdf"], 10**9)
    )

    accepted = [
        row for row in results
        if row.get("estado") == "ACEPTADO"
    ]

    failures = [
        row for row in results
        if row.get("estado") != "ACEPTADO"
    ]

    # Excel maestro: todos los PDF, incluidos los fallidos.
    master_path = create_workbook(
        results,
        output_folder,
        MASTER_PREFIX,
        master=True,
    )

    # Excel aceptado: únicamente Caso civil y Tribunal válidos.
    accepted_path = create_workbook(
        accepted,
        output_folder,
        OUTPUT_PREFIX,
    )

    # Excel separado de fallos, además del CSV.
    failure_xlsx_path = None

    if failures:
        failure_xlsx_path = create_workbook(
            failures,
            output_folder,
            FAILURE_PREFIX,
            master=True,
        )

    failure_csv_path = create_failure_report(
        failures,
        output_folder,
    )

    # Hook del plugin: después de guardar los Excel finales.
    if PLG_ACTIVO:
        plg_postprocess_caso_num(master_path)
        plg_postprocess_caso_num(accepted_path)
        if failure_xlsx_path:
            plg_postprocess_caso_num(failure_xlsx_path)

    fields_found = sum(
        bool(row.get(key))
        for row in accepted
        for key in ("caso", "deudor", "tribunal", "fecha", "dias")
    )

    summary = (
        f"Proceso {VERSION} terminado.\n\n"
        f"PDF encontrados: {len(pdfs)}\n"
        f"Documentos aceptados: {len(accepted)}\n"
        f"Documentos fallidos: {len(failures)}\n"
        f"Campos detectados en aceptados: {fields_found} "
        f"de {len(accepted) * 5}\n\n"
        f"Excel maestro (todos los PDF):\n{master_path}\n\n"
        f"Excel aceptados:\n{accepted_path}\n"
    )

    if failure_xlsx_path:
        summary += (
            f"\nExcel de fallos:\n{failure_xlsx_path}\n"
        )

    if failure_csv_path:
        summary += (
            f"\nCSV de fallos:\n{failure_csv_path}\n"
        )

    summary += (
        "\nLa aceptación requiere Caso civil y Tribunal válidos. "
        "Los campos secundarios pueden quedar vacíos."
    )

    log(summary)

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        messagebox.showinfo("OCR PDF -> Excel", summary)
    finally:
        root.destroy()


if __name__ == "__main__":
    try:
        main()

    except SystemExit as exc:
        if str(exc):
            print(str(exc))

    except Exception as exc:
        print(f"ERROR FATAL: {exc}")
        traceback.print_exc()

        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("OCR PDF -> Excel", str(exc))
            root.destroy()
        except Exception:
            pass
