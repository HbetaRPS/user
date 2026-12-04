# =============================================================================
# SCRIPT NAME: OCR_PDF_EXCEL_V8_1_9_U8_DETECTOR_ORDENES_CORREGIDO.py
# VERSION: V8.1.9-U8
# PURPOSE: Extracción OCR de notificaciones judiciales de Puerto Rico.
# CODENAME: ORDEN Y MANDAMIENTO
# CAMBIOS:
#   - Nueva columna DEMANDADO.
#   - Columnas mandatorias PATRONO, CRIM, BANCA, CONGELACION, HACIENDA, AAA, LUMA, TRABAJO y DTOP.
#   - Recuperación OCR independiente por columna; PSM alternativos limitados y con salida por falta de progreso.
#   - Extracción del demandado antes de "Demandado" o "Parte Demandada".
#   - Manejo de nombres en la misma línea que "SOBRE: COBRO DE DINERO".
#   - Limpieza de etiquetas judiciales y encabezados mezclados por OCR.
#   - Validación estricta de números superiores.
#   - Clasificación de RESOLUCION, ORDEN y MANDAMIENTO.
#   - Barra de progreso fija.
#   - Ctrl+C cooperativo.
#   - Guardado incremental cada 500 documentos.
#   - Escritura segura de Excel mediante archivo temporal.
#   - Columnas mandatorias vacías se muestran como NO DETECTADO.
#   - Formato pastel verde para detecciones y pastel rojo para NO DETECTADO.
#   - Escaneo recursivo de PDF.
# =============================================================================

import os
import re
import sys
import time
import csv
import tempfile
import threading
import unicodedata
from pathlib import Path
from datetime import datetime
from concurrent.futures import (
    ThreadPoolExecutor,
    as_completed,
    CancelledError,
)

import fitz
import pytesseract

from PIL import Image, ImageOps, ImageEnhance
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from tkinter import Tk, filedialog


# =============================================================================
# -- CONFIGURACION --
# =============================================================================

VERSION = "V8.3.2-BANCA-FRASE"

MAX_WORKERS = 8
DPI = 250
MIN_NATIVE_TEXT_CHARS = 35
CHECKPOINT_EVERY = 100

OCR_LANG = "spa+eng"
OCR_PSMS = (6, 4, 11, 3)

OUTPUT_MASTER = "OCR_PDF_MAESTRO.xlsx"
OUTPUT_ACCEPTED_PREFIX = "OCR_PDF_ACEPTADOS"
OUTPUT_FAILURE_PREFIX = "OCR_PDF_FALLOS"

TESSERACT_CANDIDATES = [
    os.path.join(
        os.environ.get("LOCALAPPDATA", ""),
        "Programs",
        "Tesseract-OCR",
        "tesseract.exe",
    ),
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

CANCEL_EVENT = threading.Event()
PRINT_LOCK = threading.Lock()

# DEMANDADO se incluye en todos los reportes.
EXCEL_HEADERS = [
    "Disponible",
    "NUMERO SUPERIOR 1",
    "NUMERO SUPERIOR 2",
    "NUMERO CONTROL",
    "DIAS",
    "TIPO DOCUMENTO",
    "CASO CIVIL",
    "DEMANDADO",
    "MUNICIPIO",
    "PATRONO",
    "CRIM",
    "BANCA",
    "CONGELACION",
    "HACIENDA",
    "AAA",
    "LUMA",
    "TRABAJO",
    "DTOP",
    "Filename",
]

MASTER_HEADERS = EXCEL_HEADERS + [
    "Estado",
    "Intentos OCR",
    "Diagnóstico",
]


# =============================================================================
# -- NORMALIZACION --
# =============================================================================

def normalize_text(value):
    """Normaliza texto para comparaciones sin modificar el texto original."""
    if not value:
        return ""

    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    value = value.upper()
    value = value.replace("\u00a0", " ")
    value = re.sub(r"[ \t]+", " ", value)

    return value


def clean_spaces(value):
    if not value:
        return ""

    value = str(value).replace("\u00a0", " ")
    value = re.sub(r"[ \t]+", " ", value)

    return value.strip(" \t\r\n:;,-")


def choose_pdf_folder():
    """Permite seleccionar la carpeta de origen que contiene los PDF."""
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        folder = filedialog.askdirectory(
            parent=root,
            title="Selecciona la carpeta de ORIGEN que contiene los PDF",
            mustexist=True,
        )
    finally:
        root.destroy()

    return Path(folder) if folder else None


def choose_output_folder():
    """Permite seleccionar dónde se guardarán todos los reportes."""
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        folder = filedialog.askdirectory(
            parent=root,
            title="Selecciona la carpeta de DESTINO para los archivos Excel",
            mustexist=True,
        )
    finally:
        root.destroy()

    return Path(folder) if folder else None


# =============================================================================
# -- TESSERACT --
# =============================================================================

def configure_tesseract():
    configured = False

    for candidate in TESSERACT_CANDIDATES:
        if os.path.isfile(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            configured = True
            break

    # Si está en PATH, pytesseract podrá encontrarlo normalmente.
    if not configured:
        try:
            pytesseract.get_tesseract_version()
        except Exception as exc:
            raise RuntimeError(
                "No se encontró Tesseract OCR. Instálalo o configura "
                "TESSERACT_CANDIDATES al comienzo del script."
            ) from exc

    try:
        available = pytesseract.get_languages(config="")
    except Exception:
        available = []

    if "spa" in available and "eng" in available:
        language = "spa+eng"
    elif "spa" in available:
        language = "spa"
    elif "eng" in available:
        language = "eng"
    else:
        language = "eng"

    print(f"Idioma OCR seleccionado: {language}")

    return language


def _tesseract(image, language):
    if CANCEL_EVENT.is_set():
        return ""

    for psm in OCR_PSMS:
        if CANCEL_EVENT.is_set():
            return ""

        try:
            text = pytesseract.image_to_string(
                image,
                lang=language,
                config=f"--oem 3 --psm {psm}",
            )

            if text and len(text.strip()) >= MIN_NATIVE_TEXT_CHARS:
                return text

        except Exception as exc:
            with PRINT_LOCK:
                print(f"\n[OCR] Error PSM {psm}: {exc}")

    return ""


def render_page(page, dpi=DPI):
    matrix = fitz.Matrix(dpi / 72, dpi / 72)
    pixmap = page.get_pixmap(matrix=matrix, alpha=False)

    image = Image.frombytes(
        "RGB",
        [pixmap.width, pixmap.height],
        pixmap.samples,
    )

    return image


def preprocess_image(image):
    """Preprocesamiento sencillo, sin cambiar la lógica de clasificación."""
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(1.25)

    return image


# =============================================================================
# -- EXTRACCION DE TEXTO --
# =============================================================================

def get_native_text(pdf_path, first_page_only=False):
    pages_text = []

    with fitz.open(pdf_path) as document:
        page_count = 1 if first_page_only else len(document)

        for page_index in range(page_count):
            if CANCEL_EVENT.is_set():
                break

            page = document[page_index]
            pages_text.append(page.get_text("text") or "")

    return "\n".join(pages_text)


def fast_pass(pdf_path):
    """Primera pasada: texto nativo de la primera página."""
    if CANCEL_EVENT.is_set():
        return ""

    try:
        return get_native_text(pdf_path, first_page_only=True)
    except Exception:
        return ""


def content_pass(pdf_path):
    """Segunda pasada: texto nativo de todas las páginas."""
    if CANCEL_EVENT.is_set():
        return ""

    try:
        return get_native_text(pdf_path, first_page_only=False)
    except Exception:
        return ""


def ocr_pass(pdf_path, language, max_pages=None):
    """OCR de las páginas necesarias, sin guardar imágenes intermedias."""
    output = []

    with fitz.open(pdf_path) as document:
        total_pages = len(document)

        if max_pages is not None:
            total_pages = min(total_pages, max_pages)

        for page_index in range(total_pages):
            if CANCEL_EVENT.is_set():
                break

            page = document[page_index]

            try:
                image = render_page(page)
                image = preprocess_image(image)
                text = _tesseract(image, language)

                if text:
                    output.append(text)

            except Exception as exc:
                with PRINT_LOCK:
                    print(
                        f"\n[OCR] Página {page_index + 1}: {exc}"
                    )

    return "\n".join(output)


# =============================================================================
# -- CASO CIVIL --
# =============================================================================

CASE_PATTERNS = [
    re.compile(
        r"\b([A-Z]{2,8}\s*\d{4}\s*[-–]?\s*\d{3,8})\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b([A-Z]{2,8}\s*[-–]\s*\d{4}\s*[-–]\s*\d{2,8})\b",
        re.IGNORECASE,
    ),
]


def extract_civil_case(text):
    normalized = normalize_text(text)

    labeled_patterns = [
        r"(?:CIVIL\s+NUM|CASO\s+NUM|NUMERO\s+DE\s+CASO)"
        r"\s*[:#.-]?\s*"
        r"([A-Z]{1,8}\s*\d{4}\s*[-–]?\s*\d{3,8})",

        r"(?:CIVIL\s+NUM|CASO\s+NUM|NUMERO\s+DE\s+CASO)"
        r"\s*[:#.-]?\s*"
        r"([A-Z]{1,8}\s*[-–]\s*\d{4}\s*[-–]\s*\d{2,8})",
    ]

    for pattern in labeled_patterns:
        match = re.search(pattern, normalized, re.IGNORECASE)

        if match:
            return re.sub(
                r"\s+", "", match.group(1)
            ).replace("–", "-")

    for pattern in CASE_PATTERNS:
        match = pattern.search(normalized)

        if match:
            candidate = re.sub(
                r"\s+", "", match.group(1)
            ).replace("–", "-")

            if re.search(r"\d{4}", candidate):
                return candidate

    return ""


# =============================================================================
# -- NUMEROS SUPERIORES --
# =============================================================================

def extract_superior_numbers(text):
    """
    Extrae números superiores únicamente de candidatos independientes
    que aparecen en la parte inicial del documento.
    """
    if not text:
        return "", ""

    lines = [
        clean_spaces(line)
        for line in text.splitlines()
    ]

    lines = [line for line in lines if line]

    if not lines:
        return "", ""

    normalized_lines = [
        normalize_text(line)
        for line in lines
    ]

    header_markers = (
        "ESTADO LIBRE ASOCIADO",
        "TRIBUNAL DE PRIMERA INSTANCIA",
        "TRIBUNAL DE APELACIONES",
        "TRIBUNAL SUPREMO",
        "CENTRO JUDICIAL",
        "SALA SUPERIOR",
        "SALA MUNICIPAL",
    )

    header_index = None

    for index, line in enumerate(normalized_lines[:35]):
        if any(marker in line for marker in header_markers):
            header_index = index
            break

    if header_index is None:
        search_lines = lines[:8]
    else:
        search_lines = lines[:header_index]

    if not search_lines:
        return "", ""

    civil_case = extract_civil_case(text)
    civil_digits = re.sub(r"\D", "", civil_case)

    standalone_pattern = re.compile(r"^\d{5,12}$")

    date_patterns = [
        re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
        re.compile(r"\b(?:19|20)\d{2}\b"),
    ]

    candidates = []

    for line_index, line in enumerate(search_lines):
        candidate = line.strip()

        if not standalone_pattern.fullmatch(candidate):
            continue

        digits = re.sub(r"\D", "", candidate)

        if civil_digits and digits == civil_digits:
            continue

        if any(pattern.search(candidate) for pattern in date_patterns):
            continue

        if len(digits) == 4:
            continue

        if civil_case:
            if digits in civil_digits or civil_digits in digits:
                continue

        candidates.append((line_index, digits))

    candidates = [
        value for value in candidates
        if value[0] < 8
    ]

    unique_candidates = []

    for _, number in candidates:
        if number not in unique_candidates:
            unique_candidates.append(number)

    first = unique_candidates[0] if len(unique_candidates) >= 1 else ""
    second = unique_candidates[1] if len(unique_candidates) >= 2 else ""

    return first, second


# =============================================================================
# -- TIPO DE DOCUMENTO --
# =============================================================================

def extract_document_type(text):
    """
    Identifica títulos judiciales.
    """
    if not text:
        return ""

    lines = [
        clean_spaces(line)
        for line in text.splitlines()
    ]

    lines = [line for line in lines if line]

    if not lines:
        return ""

    header_text = "\n".join(lines[:100])
    normalized = normalize_text(header_text)

    title_lines = [
        normalize_text(line).strip(" .,:;-")
        for line in lines[:100]
    ]

    title_lines = [
        line for line in title_lines if line
    ]

    resolution_order_patterns = [
        r"\bRESOLUCION\s+Y\s+ORDEN\b",
        r"\bRESOLUCION\s+&\s+ORDEN\b",
        r"\bRESOLUCION\s+Y\s+ORD\w*\b",
    ]

    for pattern in resolution_order_patterns:
        if re.search(pattern, normalized):
            return "RESOLUCION"

    for line in title_lines:
        if re.fullmatch(r"[\W_]*MANDAMIENTO[\W_]*", line):
            return "MANDAMIENTO"

    for line in title_lines:
        if re.fullmatch(r"[\W_]*ORDEN[\W_]*", line):
            return "ORDEN"

    first_lines = "\n".join(title_lines[:40])

    if re.search(r"(?m)^\s*MANDAMIENTO\s*$", first_lines):
        return "MANDAMIENTO"

    if re.search(r"(?m)^\s*ORDEN\s*$", first_lines):
        return "ORDEN"

    return ""


# =============================================================================
# -- MUNICIPIO / TRIBUNAL --
# =============================================================================

PUERTO_RICO_MUNICIPALITIES = [
    "ADJUNTAS", "AGUADA", "AGUADILLA", "AGUAS BUENAS",
    "AIBONITO", "ANASCO", "ARECIBO", "ARROYO", "BARCELONETA",
    "BARRANQUITAS", "BAYAMON", "CABO ROJO", "CAGUAS",
    "CAMUY", "CANOVANAS", "CAROLINA", "CATANO", "CAYEY",
    "CEIBA", "CIALES", "CIDRA", "COAMO", "COMERIO",
    "COROZAL", "CULEBRA", "DORADO", "FAJARDO", "FLORIDA",
    "GUANICA", "GUAYAMA", "GUAYANILLA", "GUAYNABO",
    "GURABO", "HATILLO", "HORMIGUEROS", "HUMACAO",
    "ISABELA", "JAYUYA", "JUANA DIAZ", "JUNCOS",
    "LAJAS", "LARES", "LAS MARIAS", "LAS PIEDRAS",
    "LOIZA", "LUQUILLO", "MANATI", "MARICAO", "MAUNABO",
    "MAYAGUEZ", "MOCA", "MOROVIS", "NAGUABO", "NARANJITO",
    "OROCOVIS", "PATILLAS", "PENUELAS", "PONCE",
    "QUEBRADILLAS", "RINCON", "RIO GRANDE", "SABANA GRANDE",
    "SALINAS", "SAN GERMAN", "SAN JUAN", "SAN LORENZO",
    "SAN SEBASTIAN", "SANTA ISABEL", "TOA ALTA", "TOA BAJA",
    "TRUJILLO ALTO", "UTUADO", "VEGA ALTA", "VEGA BAJA",
    "VIEQUES", "VILLALBA", "YABUCOA", "YAUCO",
]


def extract_municipality(text):
    normalized = normalize_text(text)

    for line in normalized.splitlines()[:40]:
        if not any(
            marker in line
            for marker in (
                "SALA",
                "CENTRO JUDICIAL",
                "TRIBUNAL",
            )
        ):
            continue

        for municipality in sorted(
            PUERTO_RICO_MUNICIPALITIES,
            key=len,
            reverse=True,
        ):
            if municipality in line:
                return municipality.title()

    first_part = "\n".join(normalized.splitlines()[:25])

    for municipality in sorted(
        PUERTO_RICO_MUNICIPALITIES,
        key=len,
        reverse=True,
    ):
        if municipality in first_part:
            return municipality.title()

    return ""


def validate_tribunal(text):
    normalized = normalize_text(text)

    tribunal_markers = (
        "TRIBUNAL DE PRIMERA INSTANCIA",
        "TRIBUNAL DE APELACIONES",
        "TRIBUNAL SUPREMO",
    )

    return any(
        marker in normalized
        for marker in tribunal_markers
    )


# =============================================================================
# -- NUMERO DE CONTROL / DIAS / FECHA --
# =============================================================================

def extract_control_number(text):
    normalized = normalize_text(text)

    patterns = [
        r"(?:NUMERO\s+DE\s+CONTROL|NUM\.\s*CONTROL|CONTROL\s+NUM)"
        r"\s*[:#.-]?\s*([A-Z0-9-]{5,25})",
        r"\bCONTROL\s*[:#]\s*([A-Z0-9-]{5,25})",
    ]

    for pattern in patterns:
        match = re.search(pattern, normalized)

        if match:
            return match.group(1).strip()

    return ""


def extract_days(text):
    normalized = normalize_text(text)

    patterns = [
        r"\b(\d{1,3})\s+DIAS?\b",
        r"\bPLAZO\s+(?:DE\s+)?(\d{1,3})\s+DIAS?\b",
        r"\bDENTRO\s+DE\s+(\d{1,3})\s+DIAS?\b",
        r"\b(?:POR|DURANTE)\s+(?:LOS?\s+)?(?:PROXIMOS?\s+)?(\d{1,3})\s+DIAS?\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, normalized)

        if match:
            return match.group(1)

    return ""


def extract_detected_date(text):
    patterns = [
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, text or "")

        if match:
            return match.group(1)

    return ""


# =============================================================================
# -- DEMANDADO --
# =============================================================================

def _clean_defendant_candidate(candidate):
    """
    Limpia una línea candidata a demandado.

    Ejemplos:
      ENRIQUE CRUZ CACERES CACERES SOBRE: COBRO DE DINERO
      EDWIN PEREIRA PEREZ
      ENRIQUE CRUZ CACERES CACERES Parte Demandada
    """
    if not candidate:
        return ""

    value = clean_spaces(candidate)
    normalized = normalize_text(value)

    # Cortar contenido posterior a SOBRE.
    value = re.split(
        r"\bSOBRE\b\s*[:;.-]?",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    # Eliminar rótulos de parte que el OCR puede unir al nombre.
    value = re.split(
        r"\bPARTE\s+DEMANDAD[AO]\b",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    value = re.split(
        r"\bDEMANDAD[AO]\b",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    value = re.split(
        r"\bPARTE\s+DEMANDANTE\b",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    value = re.split(
        r"\b(?:VS\.?|V\.?)\s*$",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    value = clean_spaces(value)

    if not value:
        return ""

    normalized = normalize_text(value)

    # No aceptar líneas de encabezado judicial o información del caso.
    excluded_phrases = (
        "ESTADO LIBRE ASOCIADO",
        "TRIBUNAL DE PRIMERA INSTANCIA",
        "TRIBUNAL DE APELACIONES",
        "TRIBUNAL SUPREMO",
        "CENTRO JUDICIAL",
        "SALA SUPERIOR",
        "SALA MUNICIPAL",
        "CIVIL NUM",
        "CIVIL NUMERO",
        "CASO CIVIL",
        "NUMERO DE CASO",
        "MIDLAND CREDIT MANAGEMENT",
        "MIDLAND FUNDING",
        "COBRO DE DINERO",
        "PARTE DEMANDANTE",
        "RESOLUCION Y ORDEN",
        "ORDEN",
        "MANDAMIENTO",
    )

    if any(phrase in normalized for phrase in excluded_phrases):
        return ""

    # Evitar devolver líneas que claramente contienen datos de sala.
    if re.search(
        r"\b(?:CIVIL\s+NUM|SALA\s*:?|CENTRO\s+JUDICIAL)\b",
        normalized,
    ):
        return ""

    # Un nombre debe contener letras y no ser una línea excesivamente larga.
    if len(value) > 100:
        return ""

    if not re.search(r"[A-ZÁÉÍÓÚÜÑ]{2,}", normalized):
        return ""

    # La mayoría de los nombres judiciales están compuestos por letras,
    # espacios, apóstrofes o guiones.
    if re.search(r"\d", value):
        return ""

    # Debe parecer un nombre, no una oración o una descripción.
    words = value.split()

    if not 2 <= len(words) <= 8:
        return ""

    return value.strip(" .,:;|-")


def extract_debtor(text):
    """
    Extrae el demandado de formatos como:

      EDWIN PEREIRA PEREZ
      Demandado

    o:

      ENRIQUE CRUZ CACERES CACERES SOBRE: COBRO DE DINERO
      Parte Demandada

    También intenta manejar variaciones de saltos de línea producidas por OCR.
    """
    if not text:
        return ""

    lines = [
        clean_spaces(line)
        for line in text.splitlines()
    ]

    # Conservar índices originales; no unir todas las líneas inicialmente.
    normalized_lines = [
        normalize_text(line)
        for line in lines
    ]

    labels = (
        "PARTE DEMANDADA",
        "PARTE DEMANDADO",
        "DEMANDADA",
        "DEMANDADO",
    )

    for index, normalized_line in enumerate(normalized_lines):
        if not normalized_line:
            continue

        is_label = any(
            re.search(rf"\b{re.escape(label)}\b", normalized_line)
            for label in labels
        )

        if not is_label:
            continue

        # Primero revisar la línea del rótulo.
        # Algunos OCR mezclan nombre y etiqueta en una sola línea.
        same_line = lines[index]

        same_line_candidate = re.split(
            r"\bPARTE\s+DEMANDAD[AO]\b|\bDEMANDAD[AO]\b",
            same_line,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]

        result = _clean_defendant_candidate(same_line_candidate)

        if result:
            return result

        # Formato más frecuente: el nombre está en una línea anterior.
        # Se inspeccionan hasta cinco líneas cercanas, de abajo hacia arriba.
        for candidate_index in range(index - 1, max(-1, index - 6), -1):
            candidate = lines[candidate_index]

            if not candidate:
                continue

            normalized_candidate = normalized_lines[candidate_index]

            # Saltar separadores y encabezados entre el nombre y la etiqueta.
            if normalized_candidate in ("VS", "VS.", "V", "V."):
                continue

            if normalized_candidate.startswith("SOBRE"):
                continue

            result = _clean_defendant_candidate(candidate)

            if result:
                return result

        # En algunos documentos el nombre puede aparecer inmediatamente
        # después del rótulo.
        for candidate_index in range(index + 1, min(len(lines), index + 4)):
            candidate = lines[candidate_index]

            if not candidate:
                continue

            result = _clean_defendant_candidate(candidate)

            if result:
                return result

    # Recuperación para OCR que eliminó el rótulo o mezcló varias columnas.
    # Buscar "VS." y examinar las líneas siguientes hasta el encabezado SOBRE.
    for index, normalized_line in enumerate(normalized_lines):
        if not re.fullmatch(r"VS\.?|V\.?", normalized_line):
            continue

        for candidate_index in range(index + 1, min(len(lines), index + 5)):
            candidate = lines[candidate_index]
            normalized_candidate = normalized_lines[candidate_index]

            if not candidate:
                continue

            if (
                "SOBRE" in normalized_candidate
                or "PARTE DEMANDADA" in normalized_candidate
                or normalized_candidate in ("ORDEN", "RESOLUCION Y ORDEN")
            ):
                result = _clean_defendant_candidate(candidate)

                if result:
                    return result

                continue

            result = _clean_defendant_candidate(candidate)

            if result:
                return result

    return ""


# =============================================================================
# -- CONTEXTO DE DIAS --
# =============================================================================

def extract_day_context(text, days):
    if not days:
        return ""

    normalized = normalize_text(text)

    match = re.search(
        rf"\b{re.escape(str(days))}\s+DIAS?\b",
        normalized,
    )

    if not match:
        return ""

    start = max(0, match.start() - 100)
    end = min(len(normalized), match.end() + 100)

    return clean_spaces(normalized[start:end])


# =============================================================================
# -- RETENCIONES / ENTIDADES ORDENADAS --
# =============================================================================

def extract_ordered_entities(text):
    """Detecta órdenes institucionales y extrae días de congelación bancaria."""
    normalized = normalize_text(text or "")
    # Permite que los saltos de línea del OCR funcionen como espacios en frases.
    searchable = re.sub(r"\s+", " ", normalized)

    patterns = {
        "PATRONO": (
            r"\bUNA\s+CUARTA\s+PARTE\s+DE\s+CUALQUIER\s+INGRESO\b",
            r"\bSE\s+ORDENA\s+(?:AL|A\s+LOS?)\s+(?:PATRONO|EMPLEADOR)(?:S)?\b",
            r"\bRETENCION(?:ES)?\s+(?:DE|AL)\s+(?:SALARIO|SUELDO|INGRESO)\b",
        ),
        "CRIM": (
            r"\bSE\s+ORDENA\s+A\s+LAS?\s+OFICINAS\s+DE\s+CENTRO\s+DE\s+RECAUDACIONES\s+DE\s+INGRESOS\s+MUNICIPALES\b",
            r"\bCENTRO\s+DE\s+RECAUDACIONES\s+DE\s+INGRESOS\s+MUNICIPALES\b",
            r"\bCRIM\b",
            r"\bCENTRO\s+DE\s+RECAUDACION(?:ES)?\s+DE\s+INGRESOS\s+MUNICIPALES\b",
        ),
        "BANCA": (
            r"\bSE\s+ORDENA\s*,?\s*(?:ADEMAS\s*,?\s*)?A\s+LAS?\s+INSTITUCIONES\s+BANCARIAS\b",
            r"\bSE\s+ORDENA\s+ADEMAS\s+A\s+LA\s+ENTIDAD\s+BANCARIA\b",
            r"\bINSTITUCIONES\s+BANCARIAS\s+Y/?O\s+COOPERATIVAS\b",
            r"\b(?:BANCOS?|COOPERATIVAS)\s+(?:Y/?O\s+)?(?:OTRAS?\s+)?INSTITUCIONES\s+FINANCIERAS\b",
            r"\bENTIDADES?\s+FINANCIERAS\b",
        ),
        "HACIENDA": (
            r"\bSE\s+ORDENA\s+AL\s+DEPARTAMENTO\s+DE\s+HACIENDA\b",
            r"\bDEPARTAMENTO\s+DE\s+HACIENDA\b",
        ),
        "AAA": (
            r"\bSE\s+ORDENA\s+A\s+LA\s+AUTORIDAD\s+DE\s+ACUEDUCTOS\s+Y\s+ALCANTARILLADOS\b",
            r"\bAUTORIDAD\s+DE\s+ACUEDUCTOS\s+Y\s+ALCANTARILLADOS\b",
        ),
        "LUMA": (
            r"\bLUMA\s*(?:ENERGY)?\b",
            r"\bAUTORIDAD\s+DE\s+ENERGIA\s+ELECTRICA\b",
            r"\bAEE\b",
        ),
        "TRABAJO": (
            r"\bSE\s+ORDENA\s+AL\s+DEPARTAMENTO\s+(?:DEL?\s+)?TRABAJO\s+Y\s+RECURSOS\s+HUMANOS?\b",
            r"\bDEPARTAMENTO\s+(?:DEL?\s+)?TRABAJO\s+Y\s+RECURSOS\s+HUMANOS?\b",
        ),
        "DTOP": (
            r"\bSE\s+ORDENA\s+AL\s+DEPARTAMENTO\s+DE\s+TRANSPORTACION\s+Y\s+OBRAS\s+PUBLICAS\b",
            r"\bDEPARTAMENTO\s+DE\s+TRANSPORTACION\s+Y\s+OBRAS\s+PUBLICAS\b",
            r"\bTRANSPORTACION\s+Y\s+OBRAS\s+PUBLICAS\b",
        ),
    }

    result = {
        column: ("SI" if any(re.search(pat, searchable) for pat in variants) else "")
        for column, variants in patterns.items()
    }
    result["CONGELACION"] = ""

    # La frase puede aparecer con o sin "además". Se extrae el plazo
    # exclusivamente de la orden dirigida a bancos/cooperativas.
    bank_start = re.search(
        r"\bSE\s+ORDENA\s*,?\s*(?:ADEMAS\s*,?\s*)?A\s+LAS?\s+INSTITUCIONES\s+BANCARIAS\b",
        searchable,
    )
    if not bank_start:
        bank_start = re.search(
            r"\bINSTITUCIONES\s+BANCARIAS\s+Y/?O\s+COOPERATIVAS\b",
            searchable,
        )

    if bank_start:
        tail = searchable[bank_start.start():]
        # Termina en el siguiente mandato/orden distinto, o limita la búsqueda
        # para evitar recoger un plazo ajeno a la congelación.
        next_order = re.search(r"\bSE\s+ORDENA\b", tail[12:])
        if next_order:
            tail = tail[:12 + next_order.start()]
        else:
            tail = tail[:1800]

        # Prioridad al número arábigo: "treinta 30 días" -> 30.
        numeric = re.search(
            r"\b(?:DURANTE\s+LOS?\s+PROXIMOS?\s+)?"
            r"(?:[A-Z]+\s+){0,3}(\d{1,3})\s+DIAS?\b",
            tail,
        )
        if numeric:
            result["CONGELACION"] = numeric.group(1)
        else:
            words = {
                "CINCO": 5, "DIEZ": 10, "QUINCE": 15, "VEINTE": 20,
                "TREINTA": 30, "CUARENTA": 40, "CINCUENTA": 50,
                "SESENTA": 60, "SETENTA": 70, "OCHENTA": 80,
                "NOVENTA": 90, "CIEN": 100, "CIENTO VEINTE": 120,
            }
            word_match = re.search(
                r"\b(?:DURANTE\s+LOS?\s+PROXIMOS?\s+)?"
                r"(CIENTO\s+VEINTE|CINCO|DIEZ|QUINCE|VEINTE|TREINTA|CUARENTA|"
                r"CINCUENTA|SESENTA|SETENTA|OCHENTA|NOVENTA|CIEN)\s+DIAS?\b",
                tail,
            )
            if word_match:
                result["CONGELACION"] = str(words[word_match.group(1)])

    return result


# =============================================================================
# -- PROCESAMIENTO DE UN PDF --
# =============================================================================

def process_pdf(pdf_path, language):
    result = {
        "Disponible": "",
        "NUMERO SUPERIOR 1": "",
        "NUMERO SUPERIOR 2": "",
        "NUMERO CONTROL": "",
        "DIAS": "",
        "TIPO DOCUMENTO": "",
        "CASO CIVIL": "",
        "DEMANDADO": "",
        "MUNICIPIO": "",
        "PATRONO": "",
        "CRIM": "",
        "BANCA": "",
        "CONGELACION": "",
        "HACIENDA": "",
        "AAA": "",
        "LUMA": "",
        "TRABAJO": "",
        "DTOP": "",
        "Filename": Path(pdf_path).name,
        "Estado": "",
        "Intentos OCR": 0,
        "Diagnóstico": "",
    }

    if CANCEL_EVENT.is_set():
        result["Estado"] = "CANCELADO"
        result["Diagnóstico"] = "Cancelado antes de iniciar"
        return result

    native_first = fast_pass(pdf_path)
    native_full = content_pass(pdf_path)

    # Unir texto nativo sin duplicar la primera página.
    text = native_full or native_first
    ocr_attempts = 0

    def fields_complete(source_text):
        case_number = extract_civil_case(source_text)
        document_type = extract_document_type(source_text)

        return bool(case_number and document_type)

    # OCR por etapas: detener cuando existan caso civil y tipo documental.
    if not fields_complete(text) and not CANCEL_EVENT.is_set():
        ocr_attempts += 1
        text_ocr = ocr_pass(
            pdf_path,
            language,
            max_pages=1,
        )
        text = "\n".join(
            part for part in (text, text_ocr) if part
        )

    if not fields_complete(text) and not CANCEL_EVENT.is_set():
        ocr_attempts += 1
        text_ocr = ocr_pass(
            pdf_path,
            language,
            max_pages=None,
        )
        text = "\n".join(
            part for part in (text, text_ocr) if part
        )

    # Pasadas OCR de recuperación.
    if not fields_complete(text) and not CANCEL_EVENT.is_set():
        for _psm in (6, 4, 11, 3):
            if CANCEL_EVENT.is_set() or fields_complete(text):
                break

            ocr_attempts += 1

            try:
                with fitz.open(pdf_path) as document:
                    page_limit = min(2, len(document))

                    for page_index in range(page_limit):
                        if CANCEL_EVENT.is_set():
                            break

                        page = document[page_index]
                        image = preprocess_image(render_page(page))

                        try:
                            ocr_text = pytesseract.image_to_string(
                                image,
                                lang=language,
                                config=f"--oem 3 --psm {_psm}",
                            )
                        except Exception:
                            ocr_text = ""

                        if ocr_text:
                            text += "\n" + ocr_text

                        if fields_complete(text):
                            break

            except Exception as exc:
                result["Diagnóstico"] = f"OCR: {exc}"

    # Recuperación dirigida por columnas pendientes.
    # La detección de CASO/TIPO no implica que los campos solicitados estén completos.
    # Primero se revisa todo el texto disponible; si faltan entidades, se hace OCR
    # PSM 6 de todas las páginas (las órdenes pueden aparecer después de la primera).
    entity_columns = (
        "PATRONO", "CRIM", "BANCA", "CONGELACION", "HACIENDA",
        "AAA", "LUMA", "TRABAJO", "DTOP",
    )

    def detected_order_columns(source_text):
        found = extract_ordered_entities(source_text)
        if found.get("BANCA") == "SI" and not found.get("CONGELACION"):
            detected_days = extract_days(source_text)
            if str(detected_days or "").strip().isdigit():
                found["CONGELACION"] = str(detected_days).strip()
        return {
            column for column in entity_columns
            if str(found.get(column, "")).strip()
        }

    if not CANCEL_EVENT.is_set():
        detected_before = detected_order_columns(text)
        if not detected_before:
            # Si el texto inicial no revela ninguna entidad ordenada, usar PSM 6
            # en todas las páginas: la orden puede estar fuera del encabezado.
            ocr_attempts += 1
            try:
                with fitz.open(pdf_path) as document:
                    for page_index in range(len(document)):
                        if CANCEL_EVENT.is_set():
                            break
                        page = document[page_index]
                        # Evitar OCR de páginas que ya tienen texto nativo suficiente,
                        # salvo que los campos solicitados sigan sin aparecer.
                        native_page_text = page.get_text("text") or ""
                        if len(native_page_text.strip()) >= MIN_NATIVE_TEXT_CHARS:
                            page_text = native_page_text
                        else:
                            page_text = ""
                        page_image = preprocess_image(render_page(page))
                        try:
                            piece = pytesseract.image_to_string(
                                page_image, lang=language, config="--oem 3 --psm 6"
                            )
                        except Exception as exc:
                            piece = ""
                            result["Diagnóstico"] = f"OCR órdenes página {page_index + 1}: {exc}"
                        # Conservar OCR aunque el texto nativo exista: las dos capas
                        # suelen corregirse mutuamente y no se sustituyen entre sí.
                        if piece.strip():
                            text += "\n" + piece
                        elif page_text and not text:
                            text += "\n" + page_text
                        detected_after = detected_order_columns(text)
                        if len(detected_after) > len(detected_before):
                            detected_before = detected_after
                        # No detener por falta de progreso: una orden puede estar en otra página.

            except Exception as exc:
                result["Diagnóstico"] = f"OCR recuperación de campos: {exc}"

        # Si aún faltan detecciones, probar segmentaciones alternativas en páginas iniciales.
        # No se abandona tras dos PSM sin progreso, porque cada configuración puede
        # recuperar un rótulo diferente.
        detected_before = detected_order_columns(text)
        if len(detected_before) < len(entity_columns):
            try:
                with fitz.open(pdf_path) as document:
                    page_limit = min(3, len(document))
                    for _psm in (4, 11, 3):
                        if CANCEL_EVENT.is_set():
                            break
                        ocr_attempts += 1
                        for page_index in range(page_limit):
                            if CANCEL_EVENT.is_set():
                                break
                            page_image = preprocess_image(render_page(document[page_index]))
                            try:
                                piece = pytesseract.image_to_string(
                                    page_image, lang=language,
                                    config=f"--oem 3 --psm {_psm}"
                                )
                            except Exception as exc:
                                piece = ""
                                result["Diagnóstico"] = f"OCR PSM {_psm}, página {page_index + 1}: {exc}"
                            if piece.strip():
                                text += "\n" + piece
                        detected_before = detected_order_columns(text)
                        if len(detected_before) == len(entity_columns):
                            break
            except Exception as exc:
                result["Diagnóstico"] = f"OCR alternativo de campos: {exc}"

    result["Intentos OCR"] = ocr_attempts

    if CANCEL_EVENT.is_set():
        result["Estado"] = "CANCELADO"
        result["Diagnóstico"] = "Detención solicitada"
        return result

    # Extraer campos.
    result["CASO CIVIL"] = extract_civil_case(text)
    result["TIPO DOCUMENTO"] = extract_document_type(text)

    result["NUMERO SUPERIOR 1"], result["NUMERO SUPERIOR 2"] = (
        extract_superior_numbers(text)
    )

    result["NUMERO CONTROL"] = extract_control_number(text)
    result["DIAS"] = extract_days(text)
    result["DEMANDADO"] = extract_debtor(text)
    result["MUNICIPIO"] = extract_municipality(text)

    result.update(extract_ordered_entities(text))

    # CONGELACION: reutiliza DIAS cuando la orden bancaria fue detectada.
    # En los documentos de prueba, DIAS ya extrae correctamente el plazo
    # (p. ej., 30); no se debe perder ese dato por una variación de OCR
    # dentro del párrafo bancario.
    if (
        result.get("BANCA") == "SI"
        and not str(result.get("CONGELACION", "")).strip()
        and str(result.get("DIAS", "")).strip().isdigit()
    ):
        result["CONGELACION"] = str(result["DIAS"]).strip()

    # Disponible solo si cumple los requisitos básicos.
    case_ok = bool(result["CASO CIVIL"])
    tribunal_ok = validate_tribunal(text)

    result["Disponible"] = (
        "SI" if case_ok and tribunal_ok else "NO"
    )

    if case_ok and tribunal_ok:
        result["Estado"] = "ACEPTADO"
    elif not case_ok:
        result["Estado"] = "FALTA CASO CIVIL"
    elif not tribunal_ok:
        result["Estado"] = "FALTA TRIBUNAL"
    else:
        result["Estado"] = "INCOMPLETO"

    if not result["TIPO DOCUMENTO"]:
        diagnosis = "No se identificó un título documental inequívoco"

        result["Diagnóstico"] = (
            f"{result['Diagnóstico']}; {diagnosis}"
            if result["Diagnóstico"]
            else diagnosis
        )

    if not result["DEMANDADO"]:
        diagnosis = "No se identificó el demandado"

        result["Diagnóstico"] = (
            f"{result['Diagnóstico']}; {diagnosis}"
            if result["Diagnóstico"]
            else diagnosis
        )

    return result


# =============================================================================
# -- BARRA DE PROGRESO FIJA --
# =============================================================================

def show_progress(completed, total, started, label="Procesando"):
    if total <= 0:
        return

    percent = completed / total * 100
    width = 34
    filled = int(width * completed / total)
    bar = "#" * filled + "-" * (width - filled)

    elapsed = time.time() - started

    line = (
        f"\r{label}: [{bar}] "
        f"{completed}/{total} ({percent:6.2f}%) "
        f"Tiempo: {elapsed:,.0f}s"
    )

    with PRINT_LOCK:
        sys.stdout.write(line)
        sys.stdout.flush()


def finish_progress():
    with PRINT_LOCK:
        sys.stdout.write("\n")
        sys.stdout.flush()


# =============================================================================
# -- EXCEL --
# =============================================================================

MANDATORY_ORDER_COLUMNS = (
    "PATRONO", "CRIM", "BANCA", "CONGELACION", "HACIENDA",
    "AAA", "LUMA", "TRABAJO", "DTOP",
)

# Colores pastel aplicados exclusivamente a las columnas mandatorias.
DETECTED_FILL = PatternFill(fill_type="solid", fgColor="E2F0D9")
NOT_DETECTED_FILL = PatternFill(fill_type="solid", fgColor="FCE4D6")


def style_sheet(ws):
    header_fill = PatternFill(
        fill_type="solid",
        fgColor="1F4E78",
    )

    header_font = Font(
        bold=True,
        color="FFFFFF",
    )

    header_positions = {}
    for cell in ws[1]:
        header_positions[str(cell.value or "").strip().upper()] = cell.column
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(
            vertical="center",
            wrap_text=True,
        )

    # Colorea solo las nueve columnas mandatorias; no afecta las demás.
    mandatory_positions = {
        header_positions[name]
        for name in MANDATORY_ORDER_COLUMNS
        if name in header_positions
    }
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            if cell.column not in mandatory_positions:
                continue

            value = str(cell.value or "").strip().upper()
            if value == "NO DETECTADO":
                cell.fill = NOT_DETECTED_FILL
            elif value and value not in {"", "NO", "FALSE", "0"}:
                # Incluye SI y el número de días de CONGELACION (ej. 30).
                cell.fill = DETECTED_FILL

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for column_cells in ws.columns:
        column_letter = get_column_letter(column_cells[0].column)
        max_length = 0

        for cell in column_cells[:500]:
            value = str(cell.value or "")
            max_length = max(max_length, len(value))

        ws.column_dimensions[column_letter].width = min(
            max(max_length + 2, 12),
            42,
        )


def atomic_save_workbook(workbook, destination):
    """
    Guarda primero en un archivo temporal y después reemplaza el destino.
    """
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_name = tempfile.mkstemp(
        prefix=destination.stem + "_",
        suffix=".tmp.xlsx",
        dir=str(destination.parent),
    )

    os.close(fd)

    try:
        workbook.save(temp_name)
        os.replace(temp_name, destination)

    except Exception:
        try:
            os.remove(temp_name)
        except OSError:
            pass

        raise


def write_results_excel(rows, destination, headers, use_atomic=True):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Resultados"

    worksheet.append(headers)

    for row in rows:
        excel_values = []
        for header in headers:
            value = row.get(header, "")
            if header in MANDATORY_ORDER_COLUMNS and not str(value or "").strip():
                value = "NO DETECTADO"
            excel_values.append(value)
        worksheet.append(excel_values)

    style_sheet(worksheet)

    if use_atomic:
        atomic_save_workbook(workbook, destination)
    else:
        workbook.save(destination)

    workbook.close()


def create_failure_report(rows, destination):
    failures = [
        row for row in rows
        if row.get("Estado") != "ACEPTADO"
    ]

    write_results_excel(
        failures,
        destination,
        MASTER_HEADERS,
    )

    csv_path = Path(destination).with_suffix(".csv")

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=MASTER_HEADERS,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(failures)


def safe_filename_part(value):
    """Convierte el nombre de la carpeta raíz en un sufijo seguro para archivos."""
    value = clean_spaces(value)
    value = re.sub(r'[<>:"/\\|?*]', "_", value)
    value = re.sub(r"\s+", " ", value).strip(" .-")
    return value or "CARPETA_ORIGEN"


def create_workbook(rows, output_folder, root_folder_name):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    root_suffix = safe_filename_part(root_folder_name)

    # Convención: nombre actual del Excel - nombre de la carpeta raíz.
    master_path = output_folder / f"OCR_PDF_MAESTRO - {root_suffix}.xlsx"

    accepted_path = (
        output_folder
        / f"{OUTPUT_ACCEPTED_PREFIX}_{timestamp} - {root_suffix}.xlsx"
    )

    failure_path = (
        output_folder
        / f"{OUTPUT_FAILURE_PREFIX}_{timestamp} - {root_suffix}.xlsx"
    )

    write_results_excel(
        rows,
        master_path,
        MASTER_HEADERS,
    )

    accepted = [
        row for row in rows
        if row.get("Estado") == "ACEPTADO"
    ]

    write_results_excel(
        accepted,
        accepted_path,
        EXCEL_HEADERS,
    )

    create_failure_report(
        rows,
        failure_path,
    )

    return master_path, accepted_path, failure_path


# =============================================================================
# -- ESCANEO / CHECKPOINT --
# =============================================================================

def find_pdfs(root_folder):
    return sorted(
        (
            path for path in Path(root_folder).rglob("*")
            if path.is_file()
            and path.suffix.lower() == ".pdf"
        ),
        key=lambda path: str(path).lower(),
    )


def save_checkpoint(rows, output_folder, root_folder_name):
    root_suffix = safe_filename_part(root_folder_name)
    master_path = output_folder / f"OCR_PDF_MAESTRO - {root_suffix}.xlsx"

    write_results_excel(
        rows,
        master_path,
        MASTER_HEADERS,
    )

    with PRINT_LOCK:
        print(
            f"\n[CHECKPOINT] Guardados {len(rows):,} documentos "
            f"en {master_path}"
        )


# =============================================================================
# -- MAIN --
# =============================================================================

def main():
    folder = choose_pdf_folder()

    if not folder:
        print("No se seleccionó la carpeta de origen. Proceso cancelado.")
        return

    output_folder = choose_output_folder()

    if not output_folder:
        print("No se seleccionó la carpeta de destino. Proceso cancelado.")
        return

    root_folder_name = folder.name or folder.drive or "CARPETA_ORIGEN"
    pdf_files = find_pdfs(folder)
    total = len(pdf_files)

    if not pdf_files:
        print("No se encontraron archivos PDF.")
        return

    language = configure_tesseract()

    print(f"\nVersión: {VERSION}")
    print(f"Carpeta de origen:  {folder}")
    print(f"Carpeta de destino: {output_folder}")
    print(f"PDF encontrados: {total:,}")
    print(f"Trabajadores: {MAX_WORKERS}")
    print(f"Checkpoint cada: {CHECKPOINT_EVERY:,} documentos")
    print("Presiona Ctrl+C para detener y guardar los resultados.")
    print()

    CANCEL_EVENT.clear()

    rows = []
    completed = 0
    started = time.time()
    interrupted = False

    executor = ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    )

    future_to_path = {}

    try:
        for pdf_path in pdf_files:
            if CANCEL_EVENT.is_set():
                break

            future = executor.submit(
                process_pdf,
                pdf_path,
                language,
            )

            future_to_path[future] = pdf_path

        for future in as_completed(future_to_path):
            if CANCEL_EVENT.is_set():
                break

            try:
                result = future.result()

            except CancelledError:
                continue

            except Exception as exc:
                pdf_path = future_to_path[future]

                result = {
                    "Disponible": "NO",
                    "NUMERO SUPERIOR 1": "",
                    "NUMERO SUPERIOR 2": "",
                    "NUMERO CONTROL": "",
                    "DIAS": "",
                    "TIPO DOCUMENTO": "",
                    "CASO CIVIL": "",
                    "DEMANDADO": "",
                    "MUNICIPIO": "",
                    "PATRONO": "",
                    "CRIM": "",
                    "BANCA": "",
                    "CONGELACION": "",
                    "HACIENDA": "",
                    "AAA": "",
                    "LUMA": "",
                    "TRABAJO": "",
                    "DTOP": "",
                    "Filename": pdf_path.name,
                    "Estado": "ERROR",
                    "Intentos OCR": 0,
                    "Diagnóstico": str(exc),
                }

            rows.append(result)
            completed += 1

            show_progress(
                completed,
                total,
                started,
            )

            if completed % CHECKPOINT_EVERY == 0:
                finish_progress()
                save_checkpoint(rows, output_folder, root_folder_name)

    except KeyboardInterrupt:
        interrupted = True
        CANCEL_EVENT.set()

        finish_progress()
        print("\n[DETENCION] Ctrl+C recibido. Guardando resultados...")

    finally:
        if interrupted or CANCEL_EVENT.is_set():
            CANCEL_EVENT.set()

            for future in future_to_path:
                future.cancel()

            executor.shutdown(
                wait=True,
                cancel_futures=True,
            )

        else:
            executor.shutdown(wait=True)

    # Incorporar los trabajos que terminaron antes del cierre,
    # sin duplicar resultados ya incorporados.
    processed_paths = {
        str(future_to_path[future])
        for future in future_to_path
        if future.done()
        and not future.cancelled()
        and future.exception() is None
        and any(
            row.get("Filename") == future_to_path[future].name
            for row in rows
        )
    }

    known_signatures = {
        (
            row.get("Filename", ""),
            row.get("Estado", ""),
            row.get("Diagnóstico", ""),
        )
        for row in rows
    }

    for future, pdf_path in future_to_path.items():
        if future.cancelled() or not future.done():
            continue

        if future.exception() is not None:
            continue

        # Evitar volver a incorporar una tarea ya añadida.
        if str(pdf_path) in processed_paths:
            continue

        try:
            result = future.result()
        except Exception:
            continue

        signature = (
            result.get("Filename", ""),
            result.get("Estado", ""),
            result.get("Diagnóstico", ""),
        )

        if signature not in known_signatures:
            rows.append(result)
            known_signatures.add(signature)

    finish_progress()

    # Siempre guardar un checkpoint final.
    try:
        save_checkpoint(rows, output_folder, root_folder_name)

        master_path, accepted_path, failure_path = create_workbook(
            rows,
            output_folder,
            root_folder_name,
        )

    except Exception as exc:
        print(
            f"\n[ERROR EXCEL] No se pudieron guardar todos los reportes: {exc}"
        )
        print("Los resultados permanecen en memoria durante esta ejecución.")
        return

    accepted_count = sum(
        1 for row in rows
        if row.get("Estado") == "ACEPTADO"
    )

    failure_count = len(rows) - accepted_count

    print("\n" + "=" * 72)
    print("RESUMEN FINAL")
    print("=" * 72)
    print(f"PDF encontrados:       {total:,}")
    print(f"PDF completados:       {len(rows):,}")
    print(f"Aceptados:             {accepted_count:,}")
    print(f"Pendientes / fallidos: {failure_count:,}")
    print(f"Detención solicitada:  {'Sí' if interrupted else 'No'}")
    print(f"Excel maestro:         {master_path}")
    print(f"Excel aceptados:       {accepted_path}")
    print(f"Excel fallos:          {failure_path}")
    print("=" * 72)


if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        CANCEL_EVENT.set()
        print("\nInterrupción recibida.")