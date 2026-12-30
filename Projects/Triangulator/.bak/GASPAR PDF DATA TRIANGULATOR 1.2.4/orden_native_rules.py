"""Native field strategies ported from V8.3.2-BANCA-FRASE. Independent of legacy runtime."""
import re
import unicodedata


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
