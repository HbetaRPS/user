"""Native document recovery strategies ported from the reference pipeline."""
import re, threading
from pathlib import Path
import fitz, pytesseract
from PIL import Image, ImageOps, ImageEnhance
from orden_native_rules import extract_civil_case, extract_document_type, extract_ordered_entities, extract_days
CANCEL_EVENT=threading.Event()
PRINT_LOCK=threading.Lock()
DPI=250
MIN_NATIVE_TEXT_CHARS=35
OCR_PSMS=(6,4,11,3)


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

def native_collect(pdf_path, language):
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

    return text
