# 1.2.5

- Elimina la ejecución especializada de ORDEN del motor NATIVE.
- Instala la plantilla declarativa ORDEN Y MANDAMIENTO — V1.
- Añade reglas configurables con condiciones, dependencias y validaciones.
- La comparación utiliza el formato seleccionado y permite registrar oportunidades.
- Convierte reglas retiradas con respaldo y conserva su historial.

# 1.2.4

- Controlador común con progreso por documento y motor, cancelación cooperativa y cola de eventos.
- Monitor integrado de flujo, workers, registro filtrable y resultados progresivos.
- Descubrimiento y validación de PDF en segundo plano.
- Exportación de comparación supervisada y manejo de errores independientes.

# 1.2.3

- Formato nativo ORDEN Y MANDAMIENTO y recuperación OCR por etapas.
- Adaptador aislado del script original y comparación por identificador SHA-256.
- Panel integrado y exportación Excel de comparación.
- Límite global de 500 caracteres con diagnóstico de recortes.

# Historial de cambios

## 1.2.2 — Refinamiento del motor de reglas

- Conservación de fragmentos completos, posiciones y contexto de origen.
- Clasificación de reglas por valor esperado, variable y lista normalizada.
- Validación exacta o difusa controlada de candidatos completos.
- Descubrimiento y revisión de candidatos desde PDF, con historial de decisiones.
- Pruebas de campo con valores originales, normalizados y motivos de coincidencia.
- Regresión con TEST.csv y migración aditiva de SQLite a la versión 4.

## 1.2.0 — OCR, entrenamiento y análisis

- Configuración OCR con detección de versión, idiomas, alternativa y prueba real.
- Gestión de documentos de entrenamiento y versiones de reglas con evidencia.
- Propuestas revisables y publicación mediante validación independiente.
- MASTER y hojas por formato con equivalencias explícitas de campos.
- Pruebas individuales y de todos los campos con vista tabular y exportación CSV.
- Migración SQLite aditiva con respaldo previo.

## 1.2.0 — Corrección de READ FOLDER

- Pausa y cancelación cooperativas al terminar el documento actual.
- Exportación independiente durante el procesamiento, la pausa, la cancelación o un error.
- Informes parciales con estado del lote, documentos pendientes y referencias estables.
- Lectura consistente de SQLite y publicación de Excel tras verificar el archivo temporal.
- Recuperación de lotes sin iniciar el procesamiento y progreso separado para Excel.
- Pruebas de regresión de cancelación, pausa, exportación repetida, errores y reinicio.

## 1.2.0 — 2026-12-28

- Navegación lateral con ocho espacios de trabajo y visor PDF con selección de palabras nativas y OCR.
- Aprendizaje guiado con sugerencias revisables de anclas, reglas y estrategias espaciales.
- Clasificación con contenido, etiquetas, contexto, patrones, posición, estructura e historial independiente.
- Validación con precisión, recuperación, cobertura, ambigüedad y criterios de publicación por versión.
- Lotes con persistencia por documento, cola limitada, recuperación, revisión y exportación Excel verificada.
- Triangulación de extracción, estructura y fiabilidad.
- Migración aditiva con respaldo e integridad SQLite comprobada.
- Lanzador Windows y documentación actualizada.

## 1.1.0

- Anclas opcionales, reglas versionadas, clasificación por carpeta y reportes de cuatro hojas.

## 1.0.0

- Aplicación CustomTkinter con lector PDF, OCR opcional, perfiles, resaltado y triangulación.
