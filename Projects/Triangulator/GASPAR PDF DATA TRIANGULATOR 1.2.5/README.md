# GASPAR PDF DATA TRIANGULATOR 1.2.5

Abre START_GASPAR.bat. En FORMAT MANAGER selecciona un formato y abre
Reglas / White List para editar sus reglas. Comparar motores permite elegir
el formato NATIVE y ejecutar NATIVE, LEGACY o COMPARE BOTH.

La plantilla ORDEN Y MANDAMIENTO — V1 contiene reglas declarativas editables.
Los formatos nuevos empiezan sin reglas. NATIVE ejecuta las reglas del formato
seleccionado mediante GASPAR. LEGACY conserva el script original independiente.
Las diferencias pueden guardarse como oportunidades de mejora para revisión.

Consulta TEMPLATE_ARCHITECTURE.md para la edición, las dependencias y la migración.

---

# GASPAR PDF DATA TRIANGULATOR 1.2.4

Abre START_GASPAR.bat y entra en FORMAT MANAGER → Comparar motores o READ FOLDER → NATIVE / LEGACY.
Selecciona un motor, los PDF o una carpeta y el número de workers por motor. El monitor
muestra el resumen, las etapas, los workers, el registro y los resultados disponibles.
Cancelar detiene la asignación de nuevos documentos. Los documentos activos terminan
antes de cerrar el proceso. El informe parcial se puede exportar al finalizar.

La barra mide tareas de documento por motor resueltas. Los errores y cancelaciones
se muestran por separado. La ETA aparece cuando hay suficientes tareas terminadas.
El total de páginas procede de la validación de PDF. El contador de páginas de
documentos terminados no representa páginas OCR procesadas. El detalle interno de
OCR, texto y reglas permanece indeterminado cuando el motor no lo comunica.

LEGACY ejecuta el script original en un proceso aislado por documento. NATIVE conserva
sus reglas y su bloqueo compartido de OCR. Los workers nativos adicionales esperan
ese recurso. El registro conserva las últimas 2.000 entradas visibles.
La arquitectura y las limitaciones se describen en MONITOR_ARCHITECTURE.md.

---

# GASPAR PDF DATA TRIANGULATOR 1.2.3

Abre START_GASPAR.bat. En FORMAT MANAGER o READ FOLDER pulsa Comparar motores / NATIVE / LEGACY.
Selecciona NATIVE, LEGACY o COMPARE BOTH y elige un PDF, varios o una carpeta.
El panel permite exportar el informe de comparación y abrir el PDF seleccionado.
El formato ORDEN Y MANDAMIENTO se instala al iniciar si aún no existe.

La lista de reglas y dependencias está en ORDEN_MAPPING.md. El script original se conserva
en legacy_reference con verificación SHA-256. El motor LEGACY requiere las dependencias
originales y Tesseract. Puede tardar varios minutos por las pasadas OCR.
Los resultados completos se guardan en SQLite. Excel limita las cadenas a 500 caracteres,
con 497 caracteres y ... cuando se recortan. Los informes de recorte se guardan junto al
Excel como .truncation.json. Los datos originales permanecen intactos.

---


Aplicación de escritorio para enseñar formatos de PDF mediante ejemplos visuales, validar reglas y clasificar carpetas con resultados auditables.

## Abrir la aplicación

Haz doble clic en **START_GASPAR.bat**. La carpeta completa debe permanecer junta.

## Reglas y revisión de candidatos

En **FORMAT MANAGER → Reglas / White List**, selecciona el campo y el tipo de regla.

- **NEAR-EXACT VALUE** busca el texto esperado completo. La normalización estándar ignora diferencias de mayúsculas y acentos. La tolerancia OCR ampliada se activa explícitamente.
- **VARIABLE** conserva las estrategias de ancla, expresión regular, contexto, posición, espacio, ejemplos múltiples y combinación. Revisa las sugerencias antes de guardarlas.
- **NORMALIZED TEXT WHITELIST** valida el candidato completo mediante coincidencia normalizada exacta o comparación difusa controlada. El umbral difuso va de 0.85 a 1.00. La salida conserva el texto original salvo que se configure un valor canónico.

En el editor de la lista, abre la revisión de candidatos, selecciona los PDF y configura la extracción. Puedes inspeccionar texto, normalización, frecuencia, archivo, página, contexto y estado. Selecciona un candidato para añadirlo, editarlo, rechazarlo o probarlo en los PDF elegidos. Las decisiones se guardan con su evidencia. También puedes importar y exportar entradas CSV.

Guarda el borrador, compara versiones y valida con documentos independientes antes de publicar. Las versiones publicadas permanecen congeladas. Los candidatos rechazados se conservan para inspección en las pruebas de campo.

La estrategia **PHRASE_SPANS** extrae líneas completas con varias palabras. Para OCR con una palabra por línea, forma fragmentos según el número de palabras configurado. La lista evalúa después cada fragmento completo. Para documentos donde el contexto requiera límites distintos, configura una estrategia con ancla o expresión regular y revisa sus resultados.

La regresión incluida usa **tests/fixtures/TEST.csv** y una copia de la base original con el documento guardado. El diagnóstico se ejecuta con

~~~powershell
& $python tests/diagnose_122.py --database "C:\ruta\a\la\base.sqlite3"
~~~

El diagnóstico utiliza una lista de ejemplo explícita y no cambia las reglas de producción. Para usarla en producción, revisa y guarda las entradas autorizadas del campo correspondiente.

Para instalar las dependencias en Windows con Python 3.13, abre PowerShell en esta carpeta y ejecuta

~~~powershell
$python = "$env:USERPROFILE\AppData\Local\Programs\Python\Python313\python.exe"
& $python -m pip install -r requirements.txt
& $python triangulator.py
~~~

Si Python está instalado en otra ruta, sustituye el valor de `$python` por su ejecutable. También puedes ejecutar `START_GASPAR.bat --check` para comprobar las dependencias de Python. No requiere un instalador ni permisos de administrador para los paquetes Python.

## Recorrido recomendado

1. En **FORMAT MANAGER**, crea un formato y sus campos.
2. En **DOCUMENT WORKSPACE**, abre un PDF. Arrastra sobre las palabras o selecciona texto en el panel lateral. Elige el campo y pulsa **Confirmar selección**. Repite con otros documentos.
3. En **LEARNING CENTER**, pulsa **Generar reglas de aprendizaje**. Revisa las sugerencias, acepta las útiles y prueba campos individuales. Las anclas son opcionales. Los controles avanzados permiten editar estrategias y cardinalidad.
4. En **VALIDATION LAB**, prueba el formato con documentos independientes. Confirma los valores esperados. Cuando cumpla los criterios configurados podrás publicarlo.
5. En **READ FOLDER**, selecciona origen, subcarpetas y destino de salida. Pulsa **START**. Usa **PAUSE** para detener la cola al terminar el PDF actual y **RESUME** para continuar. **CANCEL** termina el PDF actual y conserva el lote. **RENDER EXCEL** exporta los resultados guardados mientras el lote está activo, pausado, cancelado, terminado o en error.
6. **TRIANGULATION** compara extracción, estructura y fiabilidad entre documentos de un formato. **EXPORT CENTER** permite volver a exportar lotes guardados.

Una clasificación confirmada por el usuario se registra como revisión. **Confirmar campo** y **ADD TRAINING PDF** permiten incorporar ejemplos explícitos. Los resultados automáticos nunca se convierten en ejemplos por sí solos.

## Documentos de entrenamiento y pruebas

Selecciona un formato y abre **LEARNING CENTER → TRAINING DOCUMENTS**.
La tabla muestra documentos asociados, campos, versiones de reglas, validación
y fechas. **ADD TRAINING PDF** solicita un valor y una página confirmados.
**REMOVE FROM TRAINING** excluye el documento del aprendizaje conservando su
historial. **REPROCESS DOCUMENT** vuelve a leer el PDF y guarda una nueva
ejecución de extracción. **VIEW ASSOCIATED RULES** muestra las versiones con
evidencia registrada.

**UPDATE TRAINING** genera propuestas revisables. Selecciona una propuesta
para comparar su configuración con la anterior y consultar los ejemplos.
Aceptar modifica el borrador. Valídalo con documentos independientes y usa
**Publicar formato** en VALIDATION LAB para activar la nueva versión. READ
FOLDER conserva la última versión publicada hasta entonces. Los formatos que
aún no se han publicado siguen disponibles para clasificación con sus reglas
actuales.

**Probar campo** y **TEST ALL FIELDS** están disponibles en VALIDATION LAB.
Selecciona uno o varios PDF para ver la tabla y exportarla a CSV. Cada
resultado identifica página, texto, regla y estado. Las coincidencias múltiples
se muestran por separado. La confianza procede del indicador de validez del
motor de extracción y no es una probabilidad calibrada.

El porcentaje de éxito es `EXTRACTED / (PDF seleccionados × campos probados)`.
Cada par PDF/campo cuenta una vez. Los resultados ambiguos, ausentes y fallidos
quedan fuera del numerador. Las pruebas guardan su historial y no modifican
las reglas.

## OCR

Los PDF con texto nativo funcionan con PyMuPDF. Para escaneos se necesita el ejecutable externo de Tesseract y los idiomas correspondientes. El idioma predeterminado es `spa+eng`.

En **VALIDATION LAB → OCR CONFIGURATION** puedes cambiar y guardar la ruta
de Tesseract. El valor predeterminado para esta cuenta de Windows es
`C:/Users/Hamilton Betancourt/AppData/Local/Programs/Tesseract-OCR/tesseract.exe`.
Si no está disponible se prueba
`C:/Users/Hamilton Betancourt/AppData/Local/Tesseract-OCR/tesseract.exe`.
La ventana muestra la ruta detectada, versión, idiomas y estado. Se prefiere
`spa+eng` y se informa si solo hay un idioma disponible. **TEST OCR** prueba
la ruta introducida. También puedes configurar `tessdata_path` en
`settings/config.json`.

## Configuración

Los pesos describen compatibilidad y no probabilidades calibradas. Las opciones omitidas utilizan los valores predeterminados.

Las reglas avanzadas admiten ANCHOR, REGEX, CONTEXT, POSITION, SPATIAL, MULTI_EXAMPLE y COMBINED. Una regla COMBINED puede usar `INTERSECTION` o `UNION` con dos o más estrategias configuradas.

~~~json
{
  "matching": {
    "threshold": 0.65,
    "margin": 0.10,
    "weights": {
      "semantic": 20, "field": 20, "anchor": 15, "context": 15,
      "pattern": 15, "spatial": 5, "structure": 5, "validation": 5
    }
  },
  "readiness": {
    "min_documents": 2, "min_precision": 0.9, "min_recall": 0.9,
    "min_coverage": 1, "max_ambiguity": 0.1,
    "min_field_precision": 0.9, "min_field_recall": 0.9
  },
  "anchor_context_window": 160,
  "ocr_languages": "spa+eng",
  "ocr_dpi": 220,
  "ocr_psm": 6,
  "appearance": "System"
}
~~~

MATCH exige evidencia de al menos dos campos con intervalos distintos y dos documentos de entrenamiento. REVIEW indica evidencia insuficiente o candidatos similares. UNKNOWN indica ausencia de coincidencia suficiente. ERROR identifica un fallo de procesamiento. La extracción puede requerir revisión aunque la clasificación sea MATCH.

Los resultados de un formato sin publicar se marcan para revisión. La hoja de extracción indica si la versión utilizada está publicada.

## Datos y salidas

La configuración y SQLite se guardan en `cache/GASPAR PDF DATA TRIANGULATOR/settings/`. Los respaldos previos a una migración quedan en `settings/backups/`. Los manifiestos de ejecución se guardan en `cache/GASPAR PDF DATA TRIANGULATOR/runs/`.

Al completar el lote se genera un Excel automáticamente en el destino elegido o en una carpeta bajo `cache/GASPAR PDF DATA TRIANGULATOR/runs/`. Con **RENDER EXCEL** puedes elegir otro archivo en cualquier momento después del primer resultado guardado. La barra de Excel muestra su progreso por separado e indica la ruta final o el error.

El informe contiene DOCUMENT CLASSIFICATION, FORMAT COMPARISON, EXTRACTION RESULTS y REVIEW REQUIRED. Las columnas BATCH_STATUS, REPORT_SCOPE y PROCESSING_STATUS identifican el estado y los documentos pendientes, cancelados o fallidos. Los documentos sin procesar tienen sus campos de extracción vacíos. Los informes parciales reflejan una instantánea de SQLite al comenzar la exportación. El archivo se reabre y verifica antes de publicar la salida.

El libro incluye también **MASTER** y una hoja por formato representado.
MASTER combina campos únicamente cuando comparten identidad. Los campos
de formatos distintos conservan columnas separadas hasta que establezcas una
equivalencia en **FORMAT MANAGER → Identidad de campos**. Las diferencias de
mayúsculas, espacios y guiones bajos se normalizan en los encabezados visibles.
Las hojas por formato conservan sus campos originales. Los valores ambiguos
se incluyen con sus candidatos y estado. Si un valor excede los límites de
Excel, la exportación informa del error y conserva el archivo anterior.

Cada PDF terminado se guarda en una transacción breve. Tras reiniciar, usa **Recuperar lote** para seleccionar un lote guardado y exportarlo sin reanudarlo. **RESUME** continúa con los documentos pendientes y conserva los resultados anteriores. Los errores de documentos ya registrados se conservan como resultados. Si un archivo pendiente cambió en disco, se procesa su contenido actual.

SQLite utiliza el modo WAL para permitir informes mientras continúa el procesamiento. Conserva juntos los archivos de la base de datos si copias una instalación en uso, o cierra la aplicación antes de copiarla.

Consulta `MIGRATION.md`, `CHANGELOG.md` y `TEST_REPORT.md` para detalles de migración, cambios y pruebas.

## Pruebas

~~~powershell
& $python -m compileall -q .
& $python -m unittest discover -s tests -v
& $python tests/gui12_smoke.py
& $python tests/gui_batch_smoke.py
& $python tests/gui_features_smoke.py
& $python tests/ocr_real_smoke.py
~~~

La prueba de interfaz usa una base temporal. La prueba de 1.200 PDF sintéticos comprueba persistencia incremental.

## Límites conocidos

- El reconocimiento real depende de Tesseract, sus idiomas y la calidad de la imagen. La prueba OCR automatizada usa respuestas simuladas.
- La inferencia de patrones y la similitud semántica utilizan reglas y términos frecuentes. Revisa sugerencias y valida con PDF independientes.
- Las expresiones regulares complejas pueden tardar mucho. Evita patrones con retroceso excesivo.
- Las rutas de los PDF se mantienen en memoria durante el descubrimiento. La evidencia y los resultados se guardan incrementalmente.
- Los ejemplos heredados sin documento y contexto requieren una nueva confirmación visual.
