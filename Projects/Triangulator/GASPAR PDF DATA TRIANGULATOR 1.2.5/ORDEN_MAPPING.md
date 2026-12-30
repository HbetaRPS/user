# ORDEN Y MANDAMIENTO — V1

Referencia histórica `legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py`.
Cabecera V8.1.9-U8, VERSION V8.3.2-BANCA-FRASE.
SHA-256 `655830b721597c205f12240adb8004cdafe1fb41d26a1a19b5ae926fbb98c45f`.

La fuente declarativa es `templates/orden_y_mandamiento_v1.json`. Los identificadores
de campo de la plantilla son estables. Las claves SQLite son locales a cada base.
Las reglas instaladas se editan y versionan desde el administrador de reglas.

| FIELD_ID | Campo | Estrategias y dependencias |
|---|---|---|
| `orden_mandamiento.disponible` | Disponible | condition · CASO CIVIL |
| `orden_mandamiento.numero_superior_1` | NUMERO SUPERIOR 1 | header_numbers · CASO CIVIL |
| `orden_mandamiento.numero_superior_2` | NUMERO SUPERIOR 2 | header_numbers · CASO CIVIL |
| `orden_mandamiento.numero_control` | NUMERO CONTROL | regex |
| `orden_mandamiento.dias` | DIAS | regex |
| `orden_mandamiento.tipo_documento` | TIPO DOCUMENTO | regex |
| `orden_mandamiento.caso_civil` | CASO CIVIL | regex |
| `orden_mandamiento.demandado` | DEMANDADO | near_label |
| `orden_mandamiento.municipio` | MUNICIPIO | lexicon |
| `orden_mandamiento.patrono` | PATRONO | regex |
| `orden_mandamiento.crim` | CRIM | regex |
| `orden_mandamiento.banca` | BANCA | regex |
| `orden_mandamiento.congelacion` | CONGELACION | segment_regex, field · BANCA, DIAS |
| `orden_mandamiento.hacienda` | HACIENDA | regex |
| `orden_mandamiento.aaa` | AAA | regex |
| `orden_mandamiento.luma` | LUMA | regex |
| `orden_mandamiento.trabajo` | TRABAJO | regex |
| `orden_mandamiento.dtop` | DTOP | regex |

Las condiciones, patrones, exclusiones, límites y valores predeterminados se
definen en cada regla JSON. La evidencia procede del texto leído por GASPAR.
El OCR especializado del original permanece en LEGACY. La plantilla inicial
requiere revisión de las discrepancias observadas en el informe de pruebas.
Consulta `TEMPLATE_ARCHITECTURE.md` para los detalles de ejecución y migración.
