Aquí tienes la primera versión funcional de OCR\_CORE\_ENGINE.py.



Está diseñada para trabajar con OCR\_PROFILE\_BASE.py y mantener independientes los perfiles de Notificaciones y Órdenes y Mandamientos.



Esta versión incluye lectura nativa con PyMuPDF, OCR progresivo con Tesseract, procesamiento de imágenes con Pillow, ocho trabajadores configurables, extracción mediante el perfil, validación, checkpoints y exportación a Excel.



Importante: el motor no contiene reglas particulares de ninguno de los dos proyectos. Para ejecutarlo necesitarás pasarle una instancia de un perfil que implemente el contrato ExtractionProfile.





\---- notas del core





Estado de esta versión

Motor base implementado

Funcionalidad	Estado

Lectura PDF	Implementada

Extracción de texto nativo	Implementada

OCR progresivo	Implementado

Procesamiento Pillow	Implementado

Paralelismo	Implementado

Integración con perfiles	Implementada

Validación delegada	Implementada

Excel maestro / aceptados / fallos	Implementado

Checkpoints atómicos	Implementados

Reanudación automática	Pendiente

Cache OCR reutilizable	Pendiente

Cancelación inmediata de trabajos activos	Pendiente





\-----





Cómo controla el Profile el formato de Excel


El engine ahora busca un método opcional llamado format\_report() en cada profile.



Por ejemplo, un profile podría implementar:




def format\_report(

&#x20;   self,

&#x20;   workbook,

&#x20;   sheet,

&#x20;   report\_type,

&#x20;   records,

&#x20;   columns,

):



&#x20;   from openpyxl.styles import Font, PatternFill



&#x20;   # Formato de encabezados.

&#x20;   for cell in sheet\[1]:

&#x20;       cell.fill = PatternFill(

&#x20;           "solid",

&#x20;           fgColor="1F4E78",

&#x20;       )

&#x20;       cell.font = Font(

&#x20;           bold=True,

&#x20;           color="FFFFFF",

&#x20;       )



&#x20;   # Formato de filas.

&#x20;   for row\_number, record in enumerate(records, start=2):



&#x20;       color = (

&#x20;           "E2F0D9"

&#x20;           if record.get("\_ENGINE\_STATUS") == "ACEPTADO"

&#x20;           else "FCE4D6"

&#x20;       )



&#x20;       for cell in sheet\[row\_number]:

&#x20;           cell.fill = PatternFill(

&#x20;               "solid",

&#x20;               fgColor=color,

&#x20;           )









\----- notas profile notificaciones









Construiremos PROFILE\_NOTIFICACIONES.py conservando la lógica funcional del Script A: = Script A Notificaciones 8.1.8

\- Campos: Caso civil, Deudor, Tribunal, Fecha detectada y Contexto de días.

\- Criterio de completitud: Caso civil + Tribunal.

\- Validación: caso civil válido y tribunal de Puerto Rico reconocido.

\- Clasificación: OPERATING → OP; de lo contrario → MCM.

\- Tipo de tribunal: CV → SUMAC; M → MUNICIPAL; otros → SUPERIOR.

\- Normalización: reglas contextuales de confusión OCR para los números de caso.

Una precisión: tengo identificadas las reglas y el comportamiento del Script A, pero no el texto íntegro de todas sus expresiones regulares originales. Por eso esta primera implementación será una reconstrucción funcional, no una copia certificada de sus extractores originales.

