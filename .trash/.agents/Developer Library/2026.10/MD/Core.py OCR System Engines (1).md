# Comparación técnica: Script A vs. Script B

Script A

OCR PDF → EXCEL — NOTIFICACIONES

V8.1.8-PLUGIN-CASO-CIVIL · Encabezado CODENAME: NOTIFICACIONES

Script B

OCR PDF → EXCEL — ORDEN Y MANDAMIENTO

V8.3.2-BANCA-FRASE · Archivo identificado como V8.1.9-U8

## 1. Conclusión principal

Los dos scripts comparten una misma arquitectura conceptual: leer PDFs, recuperar texto mediante extracción nativa y OCR, identificar campos judiciales, validar resultados y generar reportes Excel.

Sin embargo, sus motores de extracción tienen objetivos distintos:

- Script A está diseñado alrededor de recuperar correctamente el número de caso civil y el tribunal, con múltiples niveles de OCR progresivamente más intensos.
    
- Script B está diseñado para identificar el contenido de órdenes y mandamientos, especialmente las entidades a las que se dirige una orden judicial y los plazos de congelación bancaria.
    

No son simplemente dos versiones consecutivas del mismo programa. Son dos aplicaciones especializadas que comparten una base de diseño.

## 2. Arquitectura compartida

|Componente|Script A|Script B|Evaluación|
|---|---|---|---|
|Lectura PDF|PyMuPDF (`fitz`)|PyMuPDF (`fitz`)|Mismo enfoque|
|OCR|Tesseract|Tesseract|Mismo motor|
|Procesamiento de imágenes|Pillow|Pillow|Misma familia de herramientas|
|Extracción nativa|Primera página y documento completo|Primera página y documento completo|Misma estrategia|
|OCR progresivo|Sí, múltiples niveles|Sí, pasadas y PSM alternativos|Implementaciones diferentes|
|Paralelismo|8 trabajadores|8 trabajadores|Mismo diseño|
|Interfaz|Tkinter|Tkinter|Mismo enfoque|
|Excel|openpyxl|openpyxl|Mismo motor|
|Selección de carpetas|Origen y destino|Origen y destino|Mismo flujo|
|Validación|Campos judiciales|Campos judiciales|Concepto compartido|
|Reportes|Maestro, aceptados y fallos|Maestro, aceptados y fallos|Mismo concepto|

Origen común observable: ambos siguen el patrón de extracción nativa → OCR → extracción de campos → validación → reportes. También comparten nombres y estructuras de funciones, como `normalize_text`, `fast_pass`, `content_pass`, `ocr_pass`, `extract_civil_case` y `process_pdf`.

Esto demuestra una arquitectura común, pero no basta por sí solo para afirmar que uno fue copiado directamente del otro o que ambos proceden de un mismo archivo fuente.

## 3. Diferencias funcionales

|Área|Script A — Notificaciones|Script B — Órdenes y mandamientos|
|---|---|---|
|Caso civil|Sí|Sí|
|Tribunal|Extracción detallada y clasificación|Validación de presencia del tribunal|
|Demandado|No aparece como campo de salida|Sí|
|Número superior 1 y 2|No|Sí|
|Número de control|No|Sí|
|Días|Sí|Sí|
|Contexto de días|Sí|Función de contexto más limitada|
|Fecha detectada|Sí|Sí|
|Tipo documental|No como campo principal|RESOLUCION, ORDEN, MANDAMIENTO|
|Municipio|Integrado en la extracción del tribunal|Campo independiente|
|Patrono|No|Sí|
|CRIM|No|Sí|
|Banca|No|Sí|
|Congelación|No|Sí|
|Hacienda|No|Sí|
|AAA|No|Sí|
|LUMA|No|Sí|
|Trabajo|No|Sí|
|DTOP|No|Sí|
|Clasificación adicional|OPERATING / MIDLAND y tipo de tribunal|Entidades institucionales ordenadas|

La diferencia fundamental es que A intenta comprender y recuperar la información judicial básica de la notificación, mientras que B intenta identificar qué instrucciones contiene el documento y a quiénes van dirigidas.

## 4. Diferencias en el motor OCR

Esta es una de las diferencias técnicas más importantes.

### Script A: recuperación escalonada por dificultad

A utiliza siete niveles de recuperación:

|Nivel|DPI|Procesamiento|PSM|
|---|---|---|---|
|1|—|Texto nativo primera página|—|
|2|—|Texto nativo completo|—|
|3|250|OCR básico|6|
|4|300|Contraste 1.15|6|
|5|350|Contraste 1.60, threshold 170, sharpen|6 / 4|
|6|400|Contraste 2.0, threshold 150, sharpen|4 / 6 / 11|
|7|450|Contraste 2.2, threshold 140, sharpen|1 / 3 / 4 / 5 / 6 / 7 / 8 / 9 / 10 / 11 / 12 / 13|

- Aumenta progresivamente la intensidad del procesamiento.
    
- Busca recuperar documentos difíciles mediante diferentes resoluciones y segmentaciones.
    
- Detiene la recuperación cuando encuentra los dos campos críticos: caso civil y tribunal.
    
- Conserva los valores previamente extraídos y completa los campos que todavía están vacíos.
    

Concepto: recuperación progresiva según la dificultad del documento.

### Script B: recuperación orientada a campos pendientes

B utiliza otro patrón:

1. Extrae texto nativo de la primera página.
    
2. Extrae texto nativo completo.
    
3. Ejecuta OCR de la primera página si faltan caso civil o tipo documental.
    
4. Ejecuta OCR completo si todavía faltan esos campos.
    
5. Prueba PSM 6, 4, 11 y 3 sobre las primeras dos páginas.
    
6. Si no detecta ninguna entidad institucional, ejecuta OCR PSM 6 en todas las páginas.
    
7. Prueba PSM 4, 11 y 3 en las primeras tres páginas si todavía faltan entidades.
    

Concepto: recuperación dirigida por el contenido que necesita encontrar.

La diferencia es importante: A concentra su esfuerzo en recuperar información judicial crítica; B amplía el procesamiento para encontrar instrucciones que pueden aparecer en cualquier parte del documento.

### Comparación de estrategias

|Criterio|Script A|Script B|
|---|---|---|
|Aumento de DPI|Progresivo hasta 450|Fijo en 250|
|Mejora de contraste|Varios niveles|Autocontraste y contraste 1.25|
|Threshold|Sí, en niveles avanzados|No|
|Sharpen|Sí|No|
|PSM alternativos|Amplia variedad|6, 4, 11 y 3|
|OCR de todas las páginas|En las etapas previstas, limitado a las primeras páginas|Sí, para recuperación de entidades|
|Condición de parada|Caso civil + tribunal|Caso civil + tipo documental en la recuperación inicial|
|Recuperación de entidades|No es su objetivo principal|Sí|

Observación: B tiene una recuperación más extensa por páginas, pero A tiene una recuperación más intensa por calidad de imagen. Son dos formas distintas de atacar documentos difíciles.

## 5. Validaciones y criterios de aceptación

|Validación|Script A|Script B|
|---|---|---|
|Caso civil|Debe cumplir longitud y contener dígitos|Debe extraerse un candidato que cumpla el patrón|
|Tribunal|Debe identificar un municipio judicial válido|Comprueba que exista un marcador de tribunal|
|Tipo documental|No es criterio principal|Se extrae, pero no es requisito de aceptación|
|Entidades institucionales|No aplica|Se identifican independientemente|
|Documento aceptado|Caso civil + tribunal|Caso civil + marcador de tribunal|

Hay una distinción que merece atención:

- A tiene una validación del tribunal más elaborada, basada en municipios reconocidos y contexto judicial.
    
- B utiliza `validate_tribunal()`, que comprueba si aparece alguno de los textos `TRIBUNAL DE PRIMERA INSTANCIA`, `TRIBUNAL DE APELACIONES` o `TRIBUNAL SUPREMO`.
    

Por tanto, la validación de tribunal de A es más específica respecto al municipio, mientras que la de B comprueba principalmente la presencia de un encabezado judicial.

También es importante no confundir la condición que detiene el OCR con la condición que acepta el documento. En B, el OCR inicial puede detenerse al encontrar caso civil y tipo documental, aunque todavía falte información del tribunal o de las entidades institucionales.

## 6. Manejo de errores y seguridad de resultados

|Área|Script A|Script B|
|---|---|---|
|Registro de errores|Sí|Sí|
|Control de concurrencia|Lock para mensajes|Lock para mensajes|
|Cancelación|Control de procesamiento|Ctrl+C cooperativo y cancelación de tareas|
|Checkpoint|Auditoría y guardado de resultados|Cada 100 documentos|
|Guardado temporal|No identificado como mecanismo principal|Sí, mediante `atomic_save_workbook()`|
|Escaneo recursivo|Según la implementación recibida|Sí, mediante `Path.rglob()`|
|Diagnóstico por documento|Sí|Sí|
|Intentos OCR|Recuperación por niveles|Campo `Intentos OCR`|
|Auditoría de normalización|CSV de cambios de caso civil|No tiene un registro equivalente|

B incorpora mecanismos operacionales que no son el centro de A: guardado atómico, checkpoint periódico y cancelación cooperativa.

A, por su parte, tiene una auditoría específica para los cambios de normalización del número de caso civil.

## 7. Diferencias de rendimiento

|Factor|Script A|Script B|
|---|---|---|
|Trabajadores|8|8|
|OCR básico|Menos costoso|Menos costoso|
|OCR avanzado|Puede llegar a 450 DPI|Mantiene 250 DPI|
|Páginas adicionales|Recuperación limitada por etapa|Puede recorrer todo el documento|
|Reprocesamiento|Repite renderizado en niveles de recuperación|Repite OCR en varias pasadas|
|Detención temprana|Cuando encuentra caso y tribunal|Cuando encuentra caso y tipo en las pasadas iniciales|
|Costo en documentos difíciles|Puede aumentar considerablemente por DPI y PSM|Puede aumentar por número de páginas y pasadas|

No sería correcto declarar que uno es universalmente más rápido sin ejecutar ambos sobre el mismo conjunto de PDFs.

Sin embargo, sí se pueden identificar sus fuentes de consumo:

- A consume más recursos cuando llega a los niveles de alta resolución.
    
- B consume más recursos cuando debe recorrer documentos completos y repetir OCR con diferentes PSM.
    
- Ambos utilizan ocho trabajadores, por lo que el consumo simultáneo de memoria puede ser considerable.
    

## 8. Diferencias en los archivos de salida

|Salida|Script A|Script B|
|---|---|---|
|Excel maestro|Sí|Sí|
|Excel aceptados|Sí|Sí|
|Excel fallidos|Sí|Sí|
|CSV de fallos|Sí|Sí|
|CSV de auditoría de normalización|Sí|No|
|Estado del documento|Sí|Sí|
|Intentos OCR|No como campo equivalente|Sí|
|Diagnóstico|Sí|Sí|
|Colores condicionales|Formato de resultados|Verde pastel y rojo pastel para entidades|
|Guardado incremental|Según su mecanismo de resultados|Cada 100 documentos|
|Identificación de carpeta de origen en nombre|No es el enfoque principal|Sí|

B tiene una ventaja operativa: identifica la carpeta de origen en los nombres de los reportes, lo que ayuda cuando se procesan distintos lotes.

A tiene una ventaja de trazabilidad de datos: registra los cambios realizados por el plugin de normalización del caso civil.

## 9. Componentes que realmente podrían compartir

Aquí es donde encuentro la oportunidad de aprovechar el diseño común sin convertir ambos programas en uno solo.

|Componente reutilizable|Qué aportaría|
|---|---|
|PDF Reader|Apertura, lectura nativa y recorrido de páginas|
|OCR Engine|Configuración de Tesseract, renderizado y preprocesamiento|
|OCR Recovery Manager|Administración de niveles, PSM, DPI y condiciones de parada|
|Text Normalizer|Normalización de acentos, espacios y caracteres|
|Validation Engine|Validación de campos y criterios de aceptación configurables|
|Excel Reporting Engine|Formatos, filtros, encabezados y generación de reportes|
|Checkpoint Manager|Guardado periódico y recuperación ante interrupciones|
|Processing Controller|Trabajadores, progreso, cancelación y errores|

Mi propuesta conceptual sería separar tres capas:

1. MOTOR COMPARTIDO

Lectura PDF · OCR · Normalización · Procesamiento paralelo · Excel

2A. PERFIL NOTIFICACIONES

Caso civil, tribunal, municipio, clasificación OPERATING/MIDLAND y normalización especializada.

2B. PERFIL ÓRDENES

Demandado, números superiores, tipo documental, entidades ordenadas y congelación.

3. RESULTADOS INDEPENDIENTES

Cada perfil conserva sus propias columnas, validaciones, reglas y reportes.

La idea es compartir infraestructura, no compartir obligatoriamente las reglas de extracción. Así, una mejora en el lector PDF podría beneficiar a ambos, sin alterar la extracción de demandados o la clasificación de notificaciones.

## 10. Observaciones técnicas importantes

Además de las diferencias funcionales, encontré varios puntos que conviene tener presentes.

Revisar

Script B

1. Recuperación independiente por columna: el encabezado anuncia recuperación independiente por columna, pero el código realmente analiza las nueve columnas en conjunto. No ejecuta un proceso OCR separado para cada una.
    
2. Salida por falta de progreso: el encabezado anuncia una salida cuando no hay progreso, pero el código continúa probando PSM alternativos. No implementa esa condición de parada.
    
3. Checkpoint: el encabezado menciona guardado cada 500 documentos, pero `CHECKPOINT_EVERY = 100`.
    
4. Orden de resultados: aunque los PDFs se descubren ordenados, los resultados se agregan mediante `as_completed()`. Por tanto, el Excel puede quedar en orden de finalización, no alfabético.
    
5. Identificación de documentos: al recuperar tareas completadas después de una interrupción, se utilizan nombres de archivo y firmas de resultados para evitar duplicados. Dos PDFs de carpetas distintas con el mismo nombre pueden provocar que uno se omita.
    

Revisar

Script A

1. La caché OCR se escribe para auditoría, pero no se utiliza para evitar repetir el procesamiento.
    
2. `MIN_NATIVE_TEXT_CHARS` está declarado, pero no participa en la lógica principal de recuperación descrita.
    
3. Hay una diferencia entre el identificador del encabezado (`V8.8`) y la versión interna (`V8.1.8-PLUGIN-CASO-CIVIL`).
    

Estos puntos son observaciones del código recibido, no resultados de pruebas de ejecución.

## 11. Evaluación general

|Dimensión|Script A|Script B|
|---|---|---|
|Recuperación de documentos difíciles|Escalonada por resolución y procesamiento|Ampliada por páginas y PSM|
|Extracción judicial|Centrada en caso y tribunal|Centrada en tipo, caso y demandado|
|Clasificación institucional|OPERATING/MIDLAND|Entidades destinatarias de órdenes|
|Normalización especializada|Caso civil|Normalización general del texto|
|Gestión de lotes|Paralelismo y reportes|Paralelismo, checkpoints y cancelación|
|Trazabilidad|Auditoría de normalización|Diagnóstico e intentos OCR|

## 12. Conclusión: qué comparten y qué debe permanecer separado

Comparten:

- La arquitectura de lectura y procesamiento PDF.
    
- El uso de Tesseract y PyMuPDF.
    
- La estrategia de extracción nativa seguida de OCR.
    
- La normalización de texto.
    
- El procesamiento paralelo.
    
- La generación de Excel y reportes de fallos.
    
- El concepto de recuperación progresiva y validación judicial.
    

Deben permanecer independientes:

- Los extractores de campos.
    
- Las reglas de validación específicas.
    
- Los criterios de aceptación.
    
- La clasificación institucional.
    
- La normalización especializada de los números de caso.
    
- Las columnas y estructuras de los reportes.
    

Mi conclusión: los dos programas pueden beneficiarse de un motor OCR compartido, pero no conviene unificar sus motores de extracción. El de A está optimizado conceptualmente para recuperar identificadores judiciales; el de B, para interpretar y clasificar órdenes institucionales.

El siguiente paso más útil sería hacer una comparación más profunda de las funciones de recuperación OCR de ambos, porque ahí está la mayor diferencia de diseño y posiblemente la mayor oportunidad de mejorar rendimiento sin perder precisión.