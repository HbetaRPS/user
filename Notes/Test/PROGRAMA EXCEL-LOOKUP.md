Actúa como un Senior Python Software Engineer especializado en:

- Python Desktop Applications
- CustomTkinter
- OpenPyXL
- Excel Data Mining
- Recursive File Discovery
- High Performance Search Engines
- Windows Desktop Utilities

Genera una aplicación Python completa siguiendo el mismo estilo arquitectónico, visual, modular y profesional del script disponible en el library `file-vlookup.py`.# SCRIPT VERSION: v1.3.1

---

# SCRIPT NAME

excel-case-vlookup.py

# SCRIPT VERSION

v1.0.0

# PROJECT

GASPAR OS

---

# PURPOSE

Buscar uno o múltiples CASE IDs introducidos por el usuario.

Realizar búsqueda recursiva dentro de una carpeta seleccionada.

Examinar todos los archivos Excel encontrados.

Detectar en qué archivos y hojas aparece cada CASE ID.

Generar un Excel consolidado con todos los resultados encontrados.

---

# SEARCH TARGET

Buscar los CASE IDs dentro de:

- .xlsx
- .xlsm
- .xls

Todas las hojas de cada workbook.

La búsqueda debe inspeccionar: header ' enocntrar ' [case id] [Case ID] y [Case ID**]
en esa columna, buscar
- valores visibles de las celdas
- números
- texto
- IDs almacenados como string
- IDs almacenados como número

Las comparaciones deben ser exactas.

Ejemplo:

CASE ID buscado:

313184946

Coincidencias válidas:

313184946

No válidas:

313184946A

XX313184946

313184946_TEST

---

# USER INPUT

Reutilizar exactamente el concepto del script original:

- Grid de 100 filas
- Compatible con copiar y pegar desde Excel
- Una fila = un CASE ID
- Drag selection
- Copy / Paste
- Clear Grid

---

# SEARCH FOLDER

Permitir seleccionar un folder raíz.

Realizar búsqueda recursiva completa.

Ignorar:

- carpetas ocultas
- archivos temporales de Excel:
    - ~$*.xlsx
    - ~$*.xlsm
    - ~$*.xls

---

# PERFORMANCE REQUIREMENTS

El usuario puede procesar:

- miles de archivos Excel
- cientos de miles de filas

Optimizar para velocidad.

Requisitos:

- indexación eficiente
- lectura en modo read_only cuando sea posible
- minimizar memoria
- evitar cargar workbooks innecesariamente

Mostrar progreso en tiempo real.

---

# RESULTS DATABASE

Por cada coincidencia encontrada registrar:

CASE ID

FILE NAME

FILE PATH

WORKSHEET NAME

CELL ADDRESS

CELL VALUE

MATCH TYPE

ROW NUMBER

COLUMN NUMBER

---

# MATCH TYPE

Agregar columna:

MATCH TYPE

Valores posibles:

EXACT TEXT

EXACT NUMBER

---

# OUTPUT STRUCTURE

Crear automáticamente:

excel-case-vlookup-cache

Dentro generar:

CASE_SEARCH_YYYYMMDD_HHMMSS

---

# OUTPUT FILE

Generar:

case-search-report_YYYYMMDD_HHMMSS.xlsx

---

# REPORT SHEET

Nombre:

CASE SEARCH REPORT

Columnas:

SEARCH ROW

CASE ID

FILE NAME

FILE PATH

WORKSHEET

CELL ADDRESS

CELL VALUE

MATCH TYPE

ROW

COLUMN

STATUS

DETAILS

---

# STATUS VALUES

FOUND

NOT FOUND

ERROR

---

# REPORT FORMAT

Aplicar formato profesional usando OpenPyXL:

- encabezados en azul oscuro
- texto blanco
- auto filter
- freeze panes
- widths ajustadas automáticamente
- formato consistente con file-vlookup-report.xlsx

---

# SUMMARY PAGE

Agregar segunda hoja:

SUMMARY

Contenido:

SCRIPT NAME

SCRIPT VERSION

GENERATED DATETIME

SEARCH FOLDER

TOTAL CASE IDS

TOTAL MATCHES

FILES SCANNED

WORKSHEETS SCANNED

ERRORS

PROCESSING TIME

---

# USER INTERFACE

Mantener exactamente el estilo visual del script original:

- CustomTkinter
- GASPAR OS branding
- Appearance Mode
    - System
    - Light
    - Dark
- Status Bar
- Browse Button
- Large Run Button

---

# MAIN BUTTON

Texto:

SEARCH CASE IDs

---

# STATUS UPDATES

Mostrar mensajes como:

Indexing Excel files...

Scanning workbook 25 of 187...

Searching Case ID 313184946...

Generating report...

Completed.

---

# EXTRA FEATURE

Agregar checkbox:

UNIQUE FILES ONLY

OFF:

Reportar todas las coincidencias.

ON:

Reportar solamente una coincidencia por archivo para cada CASE ID.

Ejemplo:

CASE ID aparece 50 veces en un mismo Excel.

Solo registrar la primera coincidencia encontrada.

---

# EXTRA FEATURE

Agregar checkbox:

PARTIAL SEARCH

OFF:

Coincidencia exacta.

ON:

Permitir que el CASE ID aparezca contenido dentro de otro texto.

Ejemplo:

Buscar:

313184946

Coincide con:

CASE-313184946-A

ID:313184946

REF313184946REF

---

# ERROR HANDLING

Manejar correctamente:

- archivos corruptos
- hojas dañadas
- archivos protegidos
- permisos insuficientes
- formatos incompatibles

Registrar errores en el reporte.

La aplicación nunca debe cerrarse por un error individual.

---

# DEPENDENCIES

Instalar automáticamente si faltan:

customtkinter

openpyxl

xlrd

---

# CODE REQUIREMENTS

Generar el script completo.

No generar fragmentos.

No omitir funciones.

No usar pseudocódigo.

Entregar una implementación lista para ejecutar.

Seguir el mismo patrón arquitectónico, organización por secciones, naming conventions, comentarios y estilo profesional utilizados por `file-vlookup.py`.

El resultado debe ser un único script Python autocontenido listo para producción.