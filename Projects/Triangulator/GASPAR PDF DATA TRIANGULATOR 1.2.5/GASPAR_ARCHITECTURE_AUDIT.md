# GASPAR OCR Reader — Auditoría integral de arquitectura

## Alcance y método

Auditoría realizada sin modificar código, plantillas, base de datos ni archivos de producción.
Se inspeccionaron las rutas reales de importación y ejecución, el script histórico V8.3.2,
la plantilla declarativa, el monitor, el contrato Excel y las pruebas existentes.
Las etiquetas usadas en el informe son:

- **VERIFICADO**: confirmado directamente en código, base de datos o ejecución.
- **INFERIDO**: conclusión fuerte, pendiente de evidencia adicional.
- **DESCONOCIDO**: no puede confirmarse con la evidencia disponible.

## Actualización posterior a la reparación

**CORRECCIÓN CRÍTICA**: la declaración previa de PASS basada en 22 columnas queda invalidada.
El contrato Excel no es compartido. COMPARE BOTH exporta un único workbook con dos hojas
independientes: `LEGACY 8.3.2` y `NATIVE FORMAT`.

**VERIFICADO**: el template fue actualizado de V1 a V2 con recuperación OCR configurada,
mejoras en `DEMANDADO`, recuperación de `CASO CIVIL` fragmentado y el contrato
operativo Excel común. Los cinco PDF HECI disponibles coinciden con LEGACY en los 18 campos
comparados y en `Estado`. HECI201500674 no fue localizado en el workspace.

## 1. Arquitectura actual

### 1.1 Entrada y composición de la aplicación

**VERIFICADO**: el lanzador principal es `triangulator.py`, que inicia `App12` desde `app12.py`.
`app12.py` hereda la aplicación clásica y agrega los módulos modernos.

Los módulos modernos se registran en `MODULES`:

1. `DASHBOARD`
2. `FORMAT MANAGER`
3. `DOCUMENT WORKSPACE`
4. `LEARNING CENTER`
5. `VALIDATION LAB`
6. `READ FOLDER`
7. `TRIANGULATION`
8. `EXPORT CENTER`

**VERIFICADO**: al iniciar, `App12.__init__` instala o actualiza la plantilla desde
`templates/orden_y_mandamiento_v1.json`, selecciona el primer formato disponible y deja
la navegación por módulos en `app12.py`.

La arquitectura real es híbrida:

- `triangulator.py`: aplicación clásica, repositorio, PDF, reglas históricas y exportación clásica.
- `app12.py`: capa 1.2.5, navegación moderna y operación de lote.
- `learning.py`: lector NATIVE, reglas, dependencias y extracción.
- `template_rules.py`: intérprete declarativo de plantillas.
- `template_catalog.py`: instalación y conversión de plantillas.
- `engine_compare.py`: coordinador independiente de LEGACY/NATIVE.
- `legacy_worker.py`: aislación de procesos de la implementación histórica.
- `execution_monitor.py`: ejecución paralela observable por documento.
- `compare_ui.py`: interfaz del OCR READER/comparador.
- `excel12.py` y `excel_cells.py`: informes modernos de lotes.
- `legacy_reference/...V8_3_2...py`: implementación LEGACY original.

### 1.2 Dependencias y rutas reales

**VERIFICADO**:

- NATIVE importa `DocumentReader` y `ExtractionEngine` desde `learning.py`.
- LEGACY carga dinámicamente el script original y ejecuta `process_pdf`.
- COMPARE BOTH no usa el `run_engines` histórico de forma conjunta; ejecuta ambos motores
  y luego alinea los valores por nombre de campo.
- El monitor adapta `run_engines` por documento y motor.
- El script LEGACY no es importado por NATIVE.
- NATIVE no importa `OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py`.

## 2. Navegación real de GUI y controles

**VERIFICADO**:

- El botón superior **NATIVE / LEGACY** aparece en `READ FOLDER` y abre el OCR READER
  con `app12.compare_engines`.
- **FORMAT MANAGER** contiene el botón **Comparar motores**, que abre el mismo panel.
- Dentro del OCR READER:
  - **Un PDF**, **Varios** y **Carpeta** seleccionan entrada.
  - **Formato** selecciona el perfil NATIVE.
  - **Modo** ofrece `NATIVE`, `LEGACY`, `COMPARE BOTH`.
  - **Workers por motor** usa 1–8 threads.
  - **Ejecutar**, **Cancelar** y **Exportar Excel** controlan la ejecución.
  - Las pestañas **Resumen**, **Flujo**, **Workers**, **Registro** y **Resultados**
    muestran estado y evidencia.
- **FORMAT MANAGER → Reglas / White List** abre el editor de reglas.
- El formato activo global puede seleccionarse desde el encabezado y el selector de formato
  del OCR READER se inicializa con ese formato.

## 3. Flujo LEGACY

### 3.1 Invocación

**VERIFICADO**:

1. `engine_compare.run_engines` valida el checksum SHA-256 del script histórico.
2. El SHA esperado es
   `655830b721597c205f12240adb8004cdafe1fb41d26a1a19b5ae926fbb98c45f`.
3. Configura `PATH` con el directorio de Tesseract.
4. Ejecuta `legacy_worker.py` como un subprocess independiente.
5. `legacy_worker.main` carga el script original mediante `importlib`.
6. Se llama a `configure_tesseract()`.
7. Por cada documento se llama a `process_pdf(path, language)`.

### 3.2 Entrada e aislamiento

**VERIFICADO**: LEGACY recibe la misma ruta PDF por documento y la misma configuración
Tesseract que NATIVE recibe para OCR general. No existe una segunda transformación de PDF.
Sin embargo, los motores no comparten contenido OCR: cada uno crea su propia pasada:

- LEGACY usa las pasadas y PSM especializados del script original.
- NATIVE usa `DocumentReader` y el texto disponible mediante el lector general.

### 3.3 Threading, progreso y errores

**VERIFICADO**:

- El monitor crea workers de adaptación por motor con `threading.Thread`.
- Cada worker consume una cola por motor.
- LEGACY se ejecuta dentro de un único `subprocess.run` por documento.
- El progreso visible se cuenta por documento completado, no por página.
- El subprocess redirige `stdout` del script original a `stderr` del worker.
- El payload de `legacy_worker.py` contiene resultados, métrica de tiempo y versión.
- `CalledProcessError` se transforma en un error por documento.
- Las excepciones internas de `process_pdf` se capturan por documento y se devuelven
  como `traceback.format_exc()`.
- La cancelación fija un evento, evita asignar tareas nuevas y espera terminar las activas.

### 3.4 Diagnóstico de visibilidad LEGACY

**VERIFICADO**: el resultado original no ofrece callbacks por página, por PSM ni por worker interno.
La implementación V8.3.2 sí usa hasta 8 threads `ThreadPoolExecutor`, pero esos workers están
dentro del proceso aislado y no son visibles en el monitor.

**VERIFICADO**: la visibilidad insuficiente no proviene de que LEGACY use un thread sin reportar;
proviene de que el adaptador consulta el proceso completo por lote/documento y el script original
no expone eventos intermedios. El monitor representa correctamente workers de adaptación,
pero no puede representar workers OCR internos.

**INFERIDO**: el error percibido de falta de ejecución visible se intensifica porque
`subprocess.run` bloquea hasta terminar el documento y el payload llega solo al final.

## 4. Flujo NATIVE

### 4.1 Lectura y selección

**VERIFICADO**: NATIVE ejecuta `DocumentReader(config).read(path)` y luego
`ExtractionEngine().extract(doc, profile)`.

**VERIFICADO**: el perfil viene del selector de la GUI. En el flujo moderno se congela una
copia del perfil al iniciar `ExecutionController`; esto evita cambios simultáneos de reglas
durante una ejecución.

**VERIFICADO**: la plantilla predefinida se instala en SQLite como perfil
`ORDEN Y MANDAMIENTO — V1`, con campos y reglas `TEMPLATE_RULE`.

### 4.2 Dependencias del template

**VERIFICADO**: la resolución de campos es recursiva por nombre.
Las dependencias faltantes, circulares o inexistentes producen un error explícito.
Los formatos no consultan campos de otro formato.

### 4.3 Tipos de regla soportados

**VERIFICADO**: el motor soporta:

- `regex`
- `condition`
- `field`
- `header_numbers`
- `near_label`
- `lexicon`
- `segment_regex`

El almacenamiento general también admite reglas `ANCHOR`, `REGEX`, `CONTEXT`, `POSITION`,
`SPATIAL`, `MULTI_EXAMPLE`, `COMBINED`, `NEAR_EXACT_VALUE` y
`NORMALIZED_TEXT_WHITELIST`. El intérprete NATIVE específico de plantillas está limitado
a los siete tipos anteriores.

### 4.4 Exact Match, Variable y Normalized Text Whitelist

**VERIFICADO**:

- **Variable** corresponde a reglas variables de tipo `ANCHOR`, `REGEX`, `CONTEXT`,
  `POSITION`, `SPATIAL`, `MULTI_EXAMPLE` y `COMBINED`.
- **Exact Match** corresponde a `NEAR_EXACT_VALUE`.
- **Normalized Text Whitelist** corresponde a `NORMALIZED_TEXT_WHITELIST`.
- `NORMALIZED_TEXT_WHITELIST` normaliza entradas, puede exigir coincidencia exacta o fuzzy
  controlada, detecta ambigüedades y puede convertir un valor a su valor canónico.
- Una whitelist activa actúa como guardia sobre candidatos producidos por otras reglas.

**VERIFICADO**: la plantilla ORDEN usa principalmente `TEMPLATE_RULE`, no
`NEAR_EXACT_VALUE` ni `NORMALIZED_TEXT_WHITELIST`.

### 4.5 Prioridad y validación de candidatos

**VERIFICADO**:

- Los pasos de una regla se ejecutan en el orden declarado.
- `TEMPLATE_RULE` devuelve el primer paso que produce un valor no vacío.
- Los candidatos se ordenan por `rank_score`, página y posición.
- Los candidatos deben pasar validación de patrón.
- Las políticas `AMBIGUOUS`, `FIRST` y `ALL` afectan la selección múltiple.
- El resultado final puede ser `EXTRACTED`, `AMBIGUOUS`, `VALIDATION_FAILED`,
  `WHITELIST_MISMATCH`, `OCR_UNAVAILABLE` o `NOT_FOUND`.

**VERIFICADO**: los diagnósticos quedan en `candidate_count`, `occurrence_count`,
`reason`, `errors`, `validation_result`, `diagnostic_status`, página y offsets.
Existen diagnósticos por campo y candidato, pero no toda la interfaz los presenta por defecto.

### 4.6 Independencia de plantillas

**VERIFICADO**: los formatos pueden contener campos y reglas independientes. Las pruebas
verifican que editar o ejecutar un formato no cambia otro formato.
Las dependencias se resuelven dentro del perfil seleccionado.
La única dependencia compartida del tiempo de ejecución es el lector OCR y la configuración
Tesseract, no reglas de otro formato.

**VERIFICADO**: al migrar una versión histórica, se conserva el historial y se crea una copia
de seguridad antes de convertir `ORDEN_NATIVE` a `TEMPLATE_RULE`.

## 5. COMPARE BOTH

**VERIFICADO**:

1. La GUI crea el `ExecutionController` con el modo seleccionado.
2. Identifica y deduplica archivos por SHA-256.
3. Valida PDFs y cuenta páginas con PyMuPDF.
4. Crea colas separadas para NATIVE y LEGACY.
5. Ejecuta `EngineAdapter.execute` una vez por documento y motor.
6. Al finalizar, alinea campos por nombre sin distinguir mayúsculas.
7. Clasifica `MATCH`, `BOTH_EMPTY`, `LEGACY_ONLY`, `NATIVE_ONLY`,
   `DIFFERENT`, `NATIVE_ERROR` y `LEGACY_ERROR`.
8. Guarda la ejecución completa en SQLite.
9. Exporta un informe comparativo con cinco hojas.

**VERIFICADO**: ambos motores reciben la misma ruta de archivo y el mismo
configuración OCR relevante. NATIVE no ejecuta código LEGACY.

**VERIFICADO**: COMPARE BOTH actualmente compara valores por campo; no conserva automáticamente
el contrato Excel original completo de V8.3.2.

## 6. Plantilla `ORDEN Y MANDAMIENTO — V1`

**VERIFICADO**: la plantilla contiene 18 campos:

- Disponible
- NUMERO SUPERIOR 1
- NUMERO SUPERIOR 2
- NUMERO CONTROL
- DIAS
- TIPO DOCUMENTO
- CASO CIVIL
- DEMANDADO
- MUNICIPIO
- PATRONO
- CRIM
- BANCA
- CONGELACION
- HACIENDA
- AAA
- LUMA
- TRABAJO
- DTOP

**VERIFICADO**: el conocimiento V8.3.2 fue traducido a reglas declarativas para los campos,
pero la pasada OCR especializada permanece exclusiva de LEGACY.

**VERIFICADO**: las reglas actuales son:

- `Disponible`: `condition`, depende de CASO CIVIL.
- Números superiores: `header_numbers`, dependen de CASO CIVIL.
- NUMERO CONTROL: `regex`.
- DIAS: `regex`.
- TIPO DOCUMENTO: varios pasos `regex`.
- CASO CIVIL: varios patrones `regex` con transformación `COMPACT`.
- DEMANDADO: `near_label`.
- MUNICIPIO: `lexicon`.
- PATRONO, CRIM, BANCA, HACIENDA, AAA, LUMA, TRABAJO y DTOP: `regex`.
- CONGELACION: `segment_regex` seguido de recuperación desde DIAS.

**INFERIDO**: la plantilla es una traducción declarativa parcial, no una reproducción total
del script original. Las estrategias históricas basadas en OCR múltiple, recuperación de
entidades y decisión por texto agregado no tienen un equivalente directo completo en el JSON.

## 7. Contrato Excel original V8.3.2

### 7.1 Estructura original

**VERIFICADO**: `MASTER_HEADERS` contiene, en este orden exacto:

1. Disponible
2. NUMERO SUPERIOR 1
3. NUMERO SUPERIOR 2
4. NUMERO CONTROL
5. DIAS
6. TIPO DOCUMENTO
7. CASO CIVIL
8. DEMANDADO
9. MUNICIPIO
10. PATRONO
11. CRIM
12. BANCA
13. CONGELACION
14. HACIENDA
15. AAA
16. LUMA
17. TRABAJO
18. DTOP
19. Filename
20. Estado
21. Intentos OCR
22. Diagnóstico

**VERIFICADO**:

- El libro maestro usa una hoja llamada `Resultados`.
- El libro de aceptados usa una hoja llamada `Resultados`.
- El libro de fallos usa una hoja llamada `Resultados` y además crea CSV.
- Los archivos incluyen nombre dinámico basado en carpeta/fecha.
- Hay una fila por documento, no una fila por página.
- Los 18 campos tienen valores vacíos en `""` cuando no se extraen.
- Las nueve columnas obligatorias reciben `NO DETECTADO` en el archivo Excel si están vacías.
- `Estado` es `ACEPTADO`, `FALTA CASO CIVIL`, `FALTA TRIBUNAL`,
  `INCOMPLETO` o `CANCELADO`.
- El formato congela la primera fila, activa filtro automático y ajusta anchos.
- Las nueve columnas obligatorias usan relleno verde si están detectadas y rojo si dicen
  `NO DETECTADO`.

### 7.2 Comparación con LEGACY moderno

**VERIFICADO**: LEGACY devuelve el diccionario completo de `process_pdf`, incluyendo
`Filename`, `Estado`, `Intentos OCR` y `Diagnóstico`. Por eso conserva el contenido original
internamente.

**DEFECTO**: el exportador `engine_compare.export_comparison` no produce la estructura
original; genera:

- `DOCUMENT SUMMARY`
- `FIELD COMPARISON`
- `NATIVE RESULTS`
- `LEGACY RESULTS`
- `ENGINE METRICS`

**DEFECTO**: el informe comparativo de LEGACY no usa `Resultados`, no usa
`MASTER_HEADERS`, no crea el maestro/aceptados/fallos separados y no aplica el convenio
`NO DETECTADO` en las nueve columnas obligatorias.

### 7.3 Comparación con NATIVE

**VERIFICADO**: NATIVE devuelve solo los 18 campos de plantilla para cada documento.
No aporta `Filename`, `Estado`, `Intentos OCR` ni `Diagnóstico`.

**DEFECTO**: para cumplir exactamente el contrato V8.3.2, NATIVE debe derivar o mapear
estos campos adicionales y el exportador debe compartir el mismo contrato, no cinco hojas
comparativas.

**DESCONOCIDO**: no se ha ejecutado una comparación de Excel de punta a punta entre
V8.3.2, LEGACY moderno y NATIVE moderno con los mismos PDFs y requisitos de nombres de archivo.

## 8. Diagnóstico de trabajadores y monitor

**VERIFICADO**:

- NATIVE utiliza un semáforo global de OCR para serializar su acceso.
- COMPARE BOTH permite hasta 8 workers por motor.
- LEGACY también puede tener varios workers adaptadores, pero cada uno invoca su propio
  `subprocess.run`.
- El estado cuenta tareas por motor/documento.
- Un documento duplicado por contenido se procesa una vez.
- Los errores por documento no cancelan necesariamente el lote.
- La cancelación detiene el despacho y marca documentos pendientes.

**DEFECTO**: `ExecutionState.known_pages` cuenta páginas de los PDF validados, pero no
páginas procesadas por OCR.
- `completed_document_pages` suma páginas de documentos terminados por motor.
- No existe progreso real por página de OCR en el protocolo existente.
- Los `WORKER` mostrados son threads adaptadores, no threads internos de Tesseract ni del
  `ThreadPoolExecutor` de LEGACY.
- Las etapas `OCR EXECUTION`, `TEXT EXTRACTION` y `RULE EVALUATION` se marcan como
  detalle no disponible.

**VERIFICADO**: las pruebas cubren cancelación, fallo independiente de motores, exportación,
errores de worker y progreso desconocido.

## 9. Diagnóstico de discrepancias de extracción

Se localizaron ejecuciones guardadas en `cache/.../profiles.sqlite3` y los PDF originales
para cinco casos. Se reejecutó el template actual sobre esos archivos:

| Caso | Resultado actual LEGACY almacenado | Resultado actual NATIVE almacenado | Resultado de reejecución NATIVE | Diagnóstico |
|---|---|---|---|---|
| HECI201500090 | DEMANDADO = ROBERTO F. HUMPHREYS DONES | DEMANDADO vacío en una ejecución posterior | DEMANDADO vacío | La expresión `near_label` rechaza puntos en iniciales |
| HECI201500154 | CASO CIVIL = HECI201500154 | CASO CIVIL vacío en una ejecución posterior | CASO CIVIL vacío | Texto fuente nativo muestra `CIVIL N�M.: HECI2015`, incompleto |
| HECI201500323 | DEMANDADO = IGNA M. CASTRO | DEMANDADO vacío en una ejecución posterior | DEMANDADO vacío | La expresión `near_label` rechaza puntos en iniciales |
| HECI201500386 | DEMANDADO = SONIA M. DELGADO GONZALEZ | DEMANDADO vacío en una ejecución posterior | DEMANDADO vacío | La expresión `near_label` rechaza puntos en iniciales |
| HECI201500668 | DEMANDADO = LUZ N. OTERO COLON | DEMANDADO vacío en una ejecución posterior | DEMANDADO vacío | La expresión `near_label` rechaza puntos en iniciales |
| HECI201500674 | DEMANDADO = LUZ? / no confirmado | DESCONOCIDO | DESCONOCIDO | PDF no encontrado en las rutas almacenadas |

**VERIFICADO**:

- El NATIVE actual encontró correctamente `DEMANDADO = ADALBERTO CASTRO DIAZ` en HECI201500154,
  cuyo texto no contiene puntos en las iniciales.
- En HECI201500090, HECI201500323, HECI201500386 y HECI201500668 el texto fuente contiene
  nombres válidos, pero el patrón NATIVE
  `[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ '\-]+`
  no admite puntos entre iniciales.
- El HECI201500154 presenta texto nativo truncado para el número civil:
  `CIVIL N�M.: HECI2015`.
  El patrón exige un número civil completo y no acepta esa forma fragmentada.
- HECI201500674 no está disponible en los PDFs indexados por las ejecuciones guardadas.

**DEFECTO**: el patrón `near_label` no trata iniciales con punto como nombres válidos.
Esto explica los vacíos actuales sin necesitar valores codificados ni casos especiales.

**INFERIDO**: HECI201500154 puede requerir recuperación OCR adicional o unión de texto
continuo, mientras que el LEGACY tiene pasadas específicas que sí recuperan el número completo.

**DESCONOCIDO**: no se puede concluir si HECI201500674 debe extraer `DEMANDADO`,
`CASO CIVIL` u otro campo sin el PDF original y sin la fila observada completa.

## 10. Pruebas existentes

### 10.1 Suite ejecutada

**VERIFICADO**: el runner estándar obtuvo 50 pruebas aprobadas:

- Comando: `py -3.13 -m unittest discover -s tests -p "test_*.py" -v`
- Resultado: `Ran 50 tests`
- Resultado final: `OK`
- Fallos: 0
- Errores: 0
- Saltadas: 0

### 10.2 Smoke tests ejecutados

**VERIFICADO**:

- `entrypoint_smoke.py`: PASS
- `gui12_smoke.py`: PASS
- `gui_batch_smoke.py`: PASS
- `gui_features_smoke.py`: PASS
- `gui_monitor_smoke.py`: PASS
- `gui_rules122_smoke.py`: PASS
- `gui_smoke.py`: PASS
- `gui_template_smoke.py`: PASS
- `ocr_real_smoke.py`: PASS con Tesseract 5.4.0.20240606 y español+inglés

`diagnose_122.py` y `verify_migration.py` requieren argumentos obligatorios y fueron
ejecutados sin ellos. Sus respuestas fueron uso/argumentos faltantes, no fallos de la lógica.

### 10.3 Compilación

**VERIFICADO**: `py -3.13 -m compileall -q` terminó sin errores de compilación.

### 10.4 `pytest`

**VERIFICADO**: `pytest` no está instalado en el entorno Python 3.13.
No se reclamó una ejecución pytest.
La suite completa disponible como `unittest` sí fue ejecutada.

### 10.5 Cobertura presente

Las pruebas cubren:

- independencia de plantillas;
- migración y preservación de historial;
- reglas, whitelist, fuzzy y normalización;
- lectura OCR sintética y coordenadas;
- cancelación y recuperación de lote;
- monitor y exportación comparativa;
- límites de 500 caracteres en Excel;
- errores independientes NATIVE/LEGACY;
- GUI mediante smoke tests;
- integridad de base temporal.

### 10.6 Cobertura faltante o insuficiente

**DESCONOCIDO / DEFECTO DE COBERTURA**:

- No hay validación automatizada de los seis casos HECI sobre PDFs reales dentro de `tests/`.
- No hay una prueba que compare LEGACY y NATIVE con la estructura completa
  `MASTER_HEADERS + Estado + Intentos OCR + Diagnóstico`.
- No hay prueba que confirme equivalencia entre el archivo original V8.3.2 y el exportador moderno.
- No hay prueba real prolongada con miles de documentos.
- No hay prueba completa en máquinas con varias instalaciones OCR.
- No hay prueba de exportación original de una sola hoja `Resultados`.
- Las pruebas monitorizadas simulan eventos en varios lugares y no prueban un progreso real
  por página del script original.

## 11. Defectos identificados

1. **CRÍTICO contractual**: LEGACY/NATIVE no cumplen exactamente el contrato Excel original
   en una sola ejecución/exportación.
   Evidencia: `engine_compare.export_comparison` usa cinco hojas nuevas.

2. **CRÍTICO contractual**: NATIVE no genera `Estado`, `Intentos OCR` ni `Diagnóstico`.

3. **CRÍTICO contractual**: el exportador comparativo no usa `NO DETECTADO` para las nueve
   columnas obligatorias.

4. **ALTA**: `DEMANDADO` usa un patrón que excluye puntos en iniciales.
   Evidencia reproducida en cuatro casos.

5. **ALTA**: `CASO CIVIL` no recupera HECI201500154 porque el texto visible está fragmentado
   como `HECI2015`.

6. **ALTA**: LEGACY carece de progreso real por página/PSM porque el original no expone eventos
   y el worker no los instrumenta.

7. **MEDIA**: el monitor mezcla conceptos de tareas por motor, documentos finalizados y páginas
   conocidas, lo que puede interpretarse erróneamente como progreso OCR real.

8. **MEDIA**: COMPARE BOTH representa el resultado en hojas de comparación, no en el contrato
   operativo original.

9. **MEDIA**: el NATIVE usa lectura OCR general y no reproduce todas las pasadas históricas.

10. **BAJA**: faltan diagnósticos visibles por defecto para los candidatos de plantillas,
    pese a que el motor los conserva internamente.

11. **BAJA**: las pruebas de diagnóstico que requieren argumentos no se ejecutaron como pruebas
    completas porque carecían de entradas explícitas en este entorno.

## 12. Secuencia recomendada de implementación

Esta sección es una propuesta futura y no fue implementada durante la auditoría.

1. Definir y fijar un único contrato Excel de V8.3.2, con constantes compartidas y pruebas.
2. Crear un adaptador de salida común para LEGACY y NATIVE con los 22 encabezados originales.
3. Derivar `Estado` de NATIVE con reglas explícitas equivalentes o documentadas.
4. Añadir `Intentos OCR` y `Diagnóstico` al resultado NATIVE sin modificar el extractor histórico.
5. Corregir el patrón `near_label` para permitir puntos en iniciales, sin valores codificados.
6. Investigar y reparar la recuperación de `CASO CIVIL` fragmentado con OCR general.
7. Añadir instrumentación opcional al worker LEGACY por documento y PSM sin cambiar el proceso
   original, únicamente si el script puede emitirse de forma segura.
8. Separar claramente en GUI el progreso de tarea, páginas conocidas y progreso OCR real.
9. Agregar pruebas con los casos HECI reales o fixtures reproducibles.
10. Ejecutar una prueba de equivalencia de Excel con PDF idénticos antes de declarar equivalencia.
11. Revisar equivalencia LEGACY/NATIVE campo por campo y conservar discrepancias en el registro
    existente.
12. Solo después de las correcciones anteriores, congelar una nueva plantilla V1 y publicar versión.
