# NATIVE rule migration - ORDEN Y MANDAMIENTO V1

Template version: 6
Source of truth: `legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py`

## Output contract

The NATIVE result worksheet is driven by the template's `output_contract` and mirrors the original V8.3.2 master worksheet (`MASTER_HEADERS`), with 22 columns. The original also generates an accepted-only worksheet with 19 `EXCEL_HEADERS`; LEGACY retains its original multi-file export behavior. NATIVE's single operational worksheet uses the master contract.

| # | Column |
|---:|---|
| 1 | Disponible |
| 2 | NUMERO SUPERIOR 1 |
| 3 | NUMERO SUPERIOR 2 |
| 4 | NUMERO CONTROL |
| 5 | DIAS |
| 6 | TIPO DOCUMENTO |
| 7 | CASO CIVIL |
| 8 | DEMANDADO |
| 9 | MUNICIPIO |
| 10 | PATRONO |
| 11 | CRIM |
| 12 | BANCA |
| 13 | CONGELACION |
| 14 | HACIENDA |
| 15 | AAA |
| 16 | LUMA |
| 17 | TRABAJO |
| 18 | DTOP |
| 19 | Filename |
| 20 | Estado |
| 21 | Intentos OCR |
| 22 | Diagnóstico |

The JSON also declares the per-column type, source, empty-value policy, default, formatting settings, worksheet name, and 500-character cell cap. `Filename` is the input basename. The nine mandatory entity fields use `NO DETECTADO` when no value was extracted; this display value is separate from the field's raw value and evidence.

The previous 19-column NATIVE description was incorrect for the master workbook and has been superseded by this template contract.

## OCR migration

The JSON configures the native reader to retain the original pass order: extract native text across the PDF; when case/type is missing, OCR page 1, then all pages, then PSM 6/4/11/3 on up to two pages with completion checks; if no ordered entity is found, OCR all pages with PSM 6; when entity fields remain incomplete, try PSM 4/11/3 on up to three pages and stop only when all nine entities are present. Scanned pages use the V8.3.2 250-DPI grayscale/autocontrast/1.25-contrast preprocessing and PSM fallback threshold of 35 characters. The schedule and gates are read from the template JSON; no LEGACY extraction function is invoked by NATIVE.

## Field-by-field rules

`MIGRATED` records declarative implementation status. `VALIDATED` is limited to fields with real non-empty evidence matching V8.3.2 in the six-document run; `PENDING` means the sample contained no non-empty evidence for that field. The six-document rerun on template v6 recorded 30 `MATCH` and 78 `BOTH_EMPTY` comparisons, including HECI201500674. This is evidence for that sample only, not proof of total equivalence. See [NATIVE_EQUIVALENCE_REPORT.md](./NATIVE_EQUIVALENCE_REPORT.md) for document/field results and limits.

### Disponible

- Field ID: `orden_mandamiento.disponible`
- Extraction type: `CONDITION`; priority `100`
- Migration: `MIGRATED`; real-data validation: `VALIDATED`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `["CASO CIVIL"]`
- Validation: `^(SI|NO)$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 process_pdf: case number plus validate_tribunal
- Default: `NO`

Effective declarative steps:

```json
[
  {
    "kind": "condition",
    "when": {
      "all": [
        {
          "field": "CASO CIVIL",
          "nonempty": true
        },
        {
          "regex": "TRIBUNAL DE (?:PRIMERA INSTANCIA|APELACIONES)|TRIBUNAL SUPREMO"
        }
      ]
    },
    "value": "SI"
  }
]
```

### NUMERO SUPERIOR 1

- Field ID: `orden_mandamiento.numero_superior_1`
- Extraction type: `HEADER_NUMBER`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `["CASO CIVIL"]`
- Validation: `^\d{5,12}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_superior_numbers: first independent header candidate
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "header_numbers",
    "index": 0,
    "header_lines": 35,
    "search_lines": 8,
    "candidate_lines": 8,
    "pattern": "\\d{5,12}",
    "stop": [
      "ESTADO LIBRE ASOCIADO",
      "TRIBUNAL DE PRIMERA INSTANCIA",
      "TRIBUNAL DE APELACIONES",
      "TRIBUNAL SUPREMO",
      "CENTRO JUDICIAL",
      "SALA SUPERIOR",
      "SALA MUNICIPAL"
    ],
    "exclude_field": "CASO CIVIL"
  }
]
```

### NUMERO SUPERIOR 2

- Field ID: `orden_mandamiento.numero_superior_2`
- Extraction type: `HEADER_NUMBER`; priority `90`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `["CASO CIVIL"]`
- Validation: `^\d{5,12}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_superior_numbers: second unique header candidate
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "header_numbers",
    "index": 1,
    "header_lines": 35,
    "search_lines": 8,
    "pattern": "\\d{5,12}",
    "stop": [
      "ESTADO LIBRE ASOCIADO",
      "TRIBUNAL DE PRIMERA INSTANCIA",
      "TRIBUNAL DE APELACIONES",
      "TRIBUNAL SUPREMO",
      "CENTRO JUDICIAL",
      "SALA SUPERIOR",
      "SALA MUNICIPAL"
    ],
    "exclude_field": "CASO CIVIL"
  }
]
```

### NUMERO CONTROL

- Field ID: `orden_mandamiento.numero_control`
- Extraction type: `ORDERED_REGEX`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^[A-Z0-9-]{5,25}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_control_number
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "(?:NUMERO\\s+DE\\s+CONTROL|NUM\\.\\s*CONTROL|CONTROL\\s+NUM)\\s*[:#.-]?\\s*([A-Z0-9-]{5,25})",
      "\\bCONTROL\\s*[:#]\\s*([A-Z0-9-]{5,25})"
    ],
    "group": 1
  }
]
```

### DIAS

- Field ID: `orden_mandamiento.dias`
- Extraction type: `ORDERED_REGEX`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^\d{1,3}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_days
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\b(\\d{1,3})\\s+DIAS?\\b",
      "\\bPLAZO\\s+(?:DE\\s+)?(\\d{1,3})\\s+DIAS?\\b",
      "\\bDENTRO\\s+DE\\s+(\\d{1,3})\\s+DIAS?\\b",
      "\\b(?:POR|DURANTE)\\s+(?:LOS?\\s+)?(?:PROXIMOS?\\s+)?(\\d{1,3})\\s+DIAS?\\b"
    ],
    "group": 1
  }
]
```

### TIPO DOCUMENTO

- Field ID: `orden_mandamiento.tipo_documento`
- Extraction type: `PRIORITIZED_TITLE`; priority `100`
- Migration: `MIGRATED`; real-data validation: `VALIDATED`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^(RESOLUCION|MANDAMIENTO|ORDEN)$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_document_type
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bRESOLUCION\\s+(?:Y|&)\\s+ORD\\w*\\b"
    ],
    "value": "RESOLUCION",
    "lines": 100
  },
  {
    "kind": "regex",
    "patterns": [
      "^[\\W_]*MANDAMIENTO[\\W_]*$"
    ],
    "value": "MANDAMIENTO",
    "lines": 100
  },
  {
    "kind": "regex",
    "patterns": [
      "^[\\W_]*ORDEN[\\W_]*$"
    ],
    "value": "ORDEN",
    "lines": 100
  }
]
```

### CASO CIVIL

- Field ID: `orden_mandamiento.caso_civil`
- Extraction type: `LABELED_AND_FRAGMENTED_CASE`; priority `100`
- Migration: `MIGRATED`; real-data validation: `VALIDATED`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^[A-Z]{1,8}-?\d{4}-?\d{2,8}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_civil_case and CASE_PATTERNS
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "fragmented_case",
    "prefix_patterns": [
      "(?:CIVIL\\s+NUM|CASO\\s+NUM|NUMERO\\s+DE\\s+CASO)\\s*[:#.-]?\\s*([A-Z]{1,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{1,2})",
      "\\b([A-Z]{2,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{1,2})\\b"
    ],
    "prefix_group": 1,
    "complete_patterns": [
      "(?:CIVIL\\s+NUM|CASO\\s+NUM|NUMERO\\s+DE\\s+CASO)\\s*[:#.-]?\\s*([A-Z]{1,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{3,8})",
      "\\b([A-Z]{2,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{3,8})\\b"
    ],
    "group": 1
  },
  {
    "kind": "regex",
    "patterns": [
      "(?:CIVIL\\s+NUM|CASO\\s+NUM|NUMERO\\s+DE\\s+CASO)\\s*[:#.-]?\\s*([A-Z]{1,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{3,8})",
      "(?:CIVIL\\s+NUM|CASO\\s+NUM|NUMERO\\s+DE\\s+CASO)\\s*[:#.-]?\\s*([A-Z]{1,8}\\s*[-\u2013]\\s*\\d{4}\\s*[-\u2013]\\s*\\d{2,8})",
      "\\b([A-Z]{2,8}\\s*\\d{4}\\s*[-\u2013]?\\s*\\d{3,8})\\b",
      "\\b([A-Z]{2,8}\\s*[-\u2013]\\s*\\d{4}\\s*[-\u2013]\\s*\\d{2,8})\\b"
    ],
    "group": 1,
    "transform": "COMPACT"
  }
]
```

### DEMANDADO

- Field ID: `orden_mandamiento.demandado`
- Extraction type: `CONTEXTUAL_NEAR_LABEL`; priority `100`
- Migration: `MIGRATED`; real-data validation: `VALIDATED`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^(?=.{1,100}$)(?!.*\d)(?=.*[A-ZÁÉÍÓÚÜÑ]{2,}).+$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_debtor and _clean_defendant_candidate
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "near_label",
    "label": "\\b(?:PARTE\\s+DEMANDAD[AO]|DEMANDAD[AO])\\b",
    "fallback": "^VS\\.?$|^V\\.?$",
    "before": 5,
    "after": 3,
    "fallback_after": 4,
    "strip_suffix": "\\b(?:VS\\.?|V\\.?)\\s*$",
    "cut": "\\b(?:SOBRE|PARTE\\s+DEMANDAD[AO]|DEMANDAD[AO]|PARTE\\s+DEMANDANTE)\\b",
    "excluded": [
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
      "MANDAMIENTO"
    ],
    "pattern": "(?=.{1,100}$)(?!.*\\d)(?=.*[A-Z\u00c1\u00c9\u00cd\u00d3\u00da\u00dc\u00d1]{2,}).+",
    "min_words": 2,
    "max_words": 8,
    "transform": "SOURCE_CLEAN"
  }
]
```

### MUNICIPIO

- Field ID: `orden_mandamiento.municipio`
- Extraction type: `ORDERED_LEXICON`; priority `100`
- Migration: `MIGRATED`; real-data validation: `VALIDATED`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^[A-ZÁÉÍÓÚÜÑ ]+$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_municipality and PUERTO_RICO_MUNICIPALITIES
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "lexicon",
    "values": [
      "ADJUNTAS",
      "AGUADA",
      "AGUADILLA",
      "AGUAS BUENAS",
      "AIBONITO",
      "ANASCO",
      "ARECIBO",
      "ARROYO",
      "BARCELONETA",
      "BARRANQUITAS",
      "BAYAMON",
      "CABO ROJO",
      "CAGUAS",
      "CAMUY",
      "CANOVANAS",
      "CAROLINA",
      "CATANO",
      "CAYEY",
      "CEIBA",
      "CIALES",
      "CIDRA",
      "COAMO",
      "COMERIO",
      "COROZAL",
      "CULEBRA",
      "DORADO",
      "FAJARDO",
      "FLORIDA",
      "GUANICA",
      "GUAYAMA",
      "GUAYANILLA",
      "GUAYNABO",
      "GURABO",
      "HATILLO",
      "HORMIGUEROS",
      "HUMACAO",
      "ISABELA",
      "JAYUYA",
      "JUANA DIAZ",
      "JUNCOS",
      "LAJAS",
      "LARES",
      "LAS MARIAS",
      "LAS PIEDRAS",
      "LOIZA",
      "LUQUILLO",
      "MANATI",
      "MARICAO",
      "MAUNABO",
      "MAYAGUEZ",
      "MOCA",
      "MOROVIS",
      "NAGUABO",
      "NARANJITO",
      "OROCOVIS",
      "PATILLAS",
      "PENUELAS",
      "PONCE",
      "QUEBRADILLAS",
      "RINCON",
      "RIO GRANDE",
      "SABANA GRANDE",
      "SALINAS",
      "SAN GERMAN",
      "SAN JUAN",
      "SAN LORENZO",
      "SAN SEBASTIAN",
      "SANTA ISABEL",
      "TOA ALTA",
      "TOA BAJA",
      "TRUJILLO ALTO",
      "UTUADO",
      "VEGA ALTA",
      "VEGA BAJA",
      "VIEQUES",
      "VILLALBA",
      "YABUCOA",
      "YAUCO"
    ],
    "marker": "SALA|CENTRO JUDICIAL|TRIBUNAL",
    "lines": 40,
    "fallback_lines": 25,
    "transform": "TITLE"
  }
]
```

### PATRONO

- Field ID: `orden_mandamiento.patrono`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[PATRONO]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bUNA\\s+CUARTA\\s+PARTE\\s+DE\\s+CUALQUIER\\s+INGRESO\\b",
      "\\bSE\\s+ORDENA\\s+(?:AL|A\\s+LOS?)\\s+(?:PATRONO|EMPLEADOR)(?:S)?\\b",
      "\\bRETENCION(?:ES)?\\s+(?:DE|AL)\\s+(?:SALARIO|SUELDO|INGRESO)\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### CRIM

- Field ID: `orden_mandamiento.crim`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[CRIM]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s+A\\s+LAS?\\s+OFICINAS\\s+DE\\s+CENTRO\\s+DE\\s+RECAUDACIONES\\s+DE\\s+INGRESOS\\s+MUNICIPALES\\b",
      "\\bCENTRO\\s+DE\\s+RECAUDACIONES\\s+DE\\s+INGRESOS\\s+MUNICIPALES\\b",
      "\\bCRIM\\b",
      "\\bCENTRO\\s+DE\\s+RECAUDACION(?:ES)?\\s+DE\\s+INGRESOS\\s+MUNICIPALES\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### BANCA

- Field ID: `orden_mandamiento.banca`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[BANCA]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s*,?\\s*(?:ADEMAS\\s*,?\\s*)?A\\s+LAS?\\s+INSTITUCIONES\\s+BANCARIAS\\b",
      "\\bSE\\s+ORDENA\\s+ADEMAS\\s+A\\s+LA\\s+ENTIDAD\\s+BANCARIA\\b",
      "\\bINSTITUCIONES\\s+BANCARIAS\\s+Y/?O\\s+COOPERATIVAS\\b",
      "\\b(?:BANCOS?|COOPERATIVAS)\\s+(?:Y/?O\\s+)?(?:OTRAS?\\s+)?INSTITUCIONES\\s+FINANCIERAS\\b",
      "\\bENTIDADES?\\s+FINANCIERAS\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### CONGELACION

- Field ID: `orden_mandamiento.congelacion`
- Extraction type: `CONTEXTUAL_SEGMENT_AND_FIELD_FALLBACK`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `["BANCA", "DIAS"]`
- Validation: `^\d{1,3}$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[CONGELACION] and DIAS fallback
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "segment_regex",
    "start": [
      "\\bSE\\s+ORDENA\\s*,?\\s*(?:ADEMAS\\s*,?\\s*)?A\\s+LAS?\\s+INSTITUCIONES\\s+BANCARIAS\\b",
      "\\bINSTITUCIONES\\s+BANCARIAS\\s+Y/?O\\s+COOPERATIVAS\\b"
    ],
    "stop": "\\bSE\\s+ORDENA\\b",
    "skip": 12,
    "max_chars": 1800,
    "patterns": [
      "\\b(?:DURANTE\\s+LOS?\\s+PROXIMOS?\\s+)?(?:[A-Z]+\\s+){0,3}(\\d{1,3})\\s+DIAS?\\b"
    ],
    "group": 1,
    "word_values": {
      "CINCO": 5,
      "DIEZ": 10,
      "QUINCE": 15,
      "VEINTE": 20,
      "TREINTA": 30,
      "CUARENTA": 40,
      "CINCUENTA": 50,
      "SESENTA": 60,
      "SETENTA": 70,
      "OCHENTA": 80,
      "NOVENTA": 90,
      "CIEN": 100,
      "CIENTO VEINTE": 120
    }
  },
  {
    "kind": "field",
    "field": "DIAS",
    "when": {
      "field": "BANCA",
      "equals": "SI"
    }
  }
]
```

### HACIENDA

- Field ID: `orden_mandamiento.hacienda`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[HACIENDA]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s+AL\\s+DEPARTAMENTO\\s+DE\\s+HACIENDA\\b",
      "\\bDEPARTAMENTO\\s+DE\\s+HACIENDA\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### AAA

- Field ID: `orden_mandamiento.aaa`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[AAA]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s+A\\s+LA\\s+AUTORIDAD\\s+DE\\s+ACUEDUCTOS\\s+Y\\s+ALCANTARILLADOS\\b",
      "\\bAUTORIDAD\\s+DE\\s+ACUEDUCTOS\\s+Y\\s+ALCANTARILLADOS\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### LUMA

- Field ID: `orden_mandamiento.luma`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[LUMA]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bLUMA\\s*(?:ENERGY)?\\b",
      "\\bAUTORIDAD\\s+DE\\s+ENERGIA\\s+ELECTRICA\\b",
      "\\bAEE\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### TRABAJO

- Field ID: `orden_mandamiento.trabajo`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[TRABAJO]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s+AL\\s+DEPARTAMENTO\\s+(?:DEL?\\s+)?TRABAJO\\s+Y\\s+RECURSOS\\s+HUMANOS?\\b",
      "\\bDEPARTAMENTO\\s+(?:DEL?\\s+)?TRABAJO\\s+Y\\s+RECURSOS\\s+HUMANOS?\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

### DTOP

- Field ID: `orden_mandamiento.dtop`
- Extraction type: `ORDERED_ENTITY`; priority `100`
- Migration: `MIGRATED`; real-data validation: `PENDING`
- Normalization: `FOLD_UPPER`
- Conditions/dependencies: `[]`
- Validation: `^SI$`
- Provenance: legacy_reference/OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py - V8.3.2 extract_ordered_entities[DTOP]
- Default: ``

Effective declarative steps:

```json
[
  {
    "kind": "regex",
    "patterns": [
      "\\bSE\\s+ORDENA\\s+AL\\s+DEPARTAMENTO\\s+DE\\s+TRANSPORTACION\\s+Y\\s+OBRAS\\s+PUBLICAS\\b",
      "\\bDEPARTAMENTO\\s+DE\\s+TRANSPORTACION\\s+Y\\s+OBRAS\\s+PUBLICAS\\b",
      "\\bTRANSPORTACION\\s+Y\\s+OBRAS\\s+PUBLICAS\\b"
    ],
    "value": "SI",
    "flatten": true
  }
]
```

## Engine/GUI wiring

- `template_catalog.install` persists the JSON steps and attaches the output contract, OCR policy, source and status metadata to each effective TEMPLATE_RULE config.
- `ExtractionEngine` evaluates those TEMPLATE_RULE configs, validates values and records rule ID/version, priority, provenance, migration status and evidence.
- FORMAT MANAGER - **Inspeccionar reglas** reads the active configs from the selected profile and displays the actual rules used by ExtractionEngine.
- The NATIVE output adapter reads the template output contract; `Estado`, `Intentos OCR` and `Diagnóstico` are present only because they are part of the historical 22-column master contract.
- The historical V8.3.2 source file was not modified.

## Validation status

The final full suite passed 64 tests with no failures or skips. The five-area GUI navigation smoke test and full-project `compileall` passed. V8.3.2 and NATIVE were rerun on six HECI PDFs (including HECI201500674): 30 normalized field comparisons matched and 78 were empty in both engines; no differences or engine errors were recorded. Five fields have non-empty real-data evidence and are `VALIDATED`; thirteen remain `PENDING` because those sample documents contained no non-empty values for them. This is not a claim of total extraction equivalence. See [NATIVE_EQUIVALENCE_REPORT.md](./NATIVE_EQUIVALENCE_REPORT.md).
