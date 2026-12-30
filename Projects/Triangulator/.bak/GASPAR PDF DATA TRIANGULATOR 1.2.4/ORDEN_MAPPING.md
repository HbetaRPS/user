# ORDEN Y MANDAMIENTO — 1.2.3

Referencia original `legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py`.
Cabecera V8.1.9-U8, constante VERSION V8.3.2-BANCA-FRASE.
SHA-256 `655830b721597c205f12240adb8004cdafe1fb41d26a1a19b5ae926fbb98c45f`.
El adaptador verifica el hash antes de ejecutar el original.

Las definiciones de `orden_format.definitions()` generan UUID estables por nombre.
Los identificadores SQLite siguen las claves locales de GASPAR. El orden se conserva al crear el formato.
Cada campo utiliza la extensión de estrategia ORDEN_NATIVE y una estrategia semántica propia.
La normalización nativa usa NFKD, eliminación de acentos, mayúsculas y espacios horizontales,
conservando saltos de línea para las reglas de encabezado y demandado.
La evidencia se busca en la página de origen cuando el texto coincide literalmente.
Los valores derivados y los recuperados mediante OCR pueden carecer de página verificable.

| Campo | Estrategia variable | Dependencia y validación |
|---|---|---|
| Disponible | DEPENDENT | CASO CIVIL y validate_tribunal; SI/NO derivado |
| NUMERO SUPERIOR 1 | HEADER_NUMBERS | Primer número único de 5–12 dígitos antes del encabezado, primeras 8 líneas; excluye caso y fechas |
| NUMERO SUPERIOR 2 | HEADER_NUMBERS | Segundo número único bajo las mismas restricciones |
| NUMERO CONTROL | CONTROL | extract_control_number, patrones y orden originales |
| DIAS | DAYS | extract_days, número junto a DIAS |
| TIPO DOCUMENTO | TITLE | extract_document_type, títulos y primeras líneas |
| CASO CIVIL | CIVIL | extract_civil_case, etiquetas y patrones con año |
| DEMANDADO | DEBTOR | extract_debtor y limpieza; misma línea, cinco anteriores, tres posteriores y recuperación VS; exclusiones judiciales |
| MUNICIPIO | MUNICIPALITY | extract_municipality y catálogo de municipios |
| PATRONO | ENTITIES | extract_ordered_entities, frases de retención |
| CRIM | ENTITIES | extract_ordered_entities, frases y abreviatura |
| BANCA | ENTITIES | extract_ordered_entities, orden bancaria |
| CONGELACION | ENTITIES_DAYS | Plazo del segmento bancario; si falta y BANCA=SI, reutiliza DIAS numérico |
| HACIENDA | ENTITIES | extract_ordered_entities, departamento |
| AAA | ENTITIES | extract_ordered_entities, autoridad |
| LUMA | ENTITIES | extract_ordered_entities, LUMA/AEE |
| TRABAJO | ENTITIES | extract_ordered_entities, departamento |
| DTOP | ENTITIES | extract_ordered_entities, transporte y obras públicas |

Las estrategias de campo se implementan en `orden_native_rules.py` y el coordinador
`orden_format.py`. La recuperación por etapas está portada en `orden_native_pipeline.py`,
incluyendo OCR por páginas y PSM alternativos. `extract_detected_date` y
`extract_day_context` se conservan como auxiliares y el procesamiento original no los
asigna a ninguna de las 18 columnas.

La estrategia nativa conserva las decisiones de extracción en código versionado. El editor
general no permite modificar sus condiciones internas mediante controles visuales.
La evidencia OCR no conserva una correspondencia completa de página y posición con las
pasadas concatenadas. La comparación valida resultados observados, sin establecer una
equivalencia general. El motor original conserva sus propios parámetros OCR.
