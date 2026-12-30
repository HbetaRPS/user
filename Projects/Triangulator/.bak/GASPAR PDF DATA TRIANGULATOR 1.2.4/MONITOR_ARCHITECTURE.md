# Monitor de ejecución 1.2.4

## Diagnóstico de la base 1.2.3

La aplicación principal es `triangulator.py`, que inicia `App12`. La interfaz de
comparación llamaba a `run_engines` en un thread de fondo. NATIVE procesaba documentos
secuencialmente y LEGACY ejecutaba `legacy_worker.py` mediante `subprocess.run`.
El worker importaba el script original y llamaba a `process_pdf` para cada archivo.
El resultado llegaba al terminar el lote. La aplicación ya tenía una cola de eventos
para tareas de fondo y controles de lote propios de READ FOLDER.

No se proporcionó un ejecutable OCR READER separado. Se integró el monitor en el
panel de comparación de esta aplicación, accesible desde FORMAT MANAGER y READ FOLDER.

## Integración

- `ExecutionController` descubre, identifica por SHA-256 y valida los PDF en segundo plano.
- `EngineAdapter` reutiliza `run_engines` por documento y motor. LEGACY conserva el
  original sin cambios y ejecuta un proceso aislado por tarea. El checksum se verifica
  antes de cada ejecución.
- `ProgressTracker` cuenta finalizaciones por motor. `ExecutionState` consume eventos
  en el hilo de la interfaz y calcula el avance, los documentos resueltos y la ETA.
- `WorkerMonitor` muestra los threads de adaptación reales. Los identificadores
  corresponden a esos workers, no a threads internos del script original.
- `EventLogger` publica eventos en una cola limitada. La interfaz los consume por
  tandas y conserva las últimas 2.000 entradas visibles.
- `compare_ui.py` integra resumen, flujo, workers, registro, resultados y exportación.
  Los resultados completos se guardan en SQLite al finalizar.

## Semántica y límites

El avance se mide en tareas de documento por motor. Cancelar detiene la asignación
de tareas nuevas y permite terminar las activas. Un PDF duplicado por contenido
se procesa una vez. Los errores y cancelaciones cuentan como tareas resueltas.
La ETA se calcula a partir de tareas completadas cuando hay al menos dos.

El script original no publica páginas, etapas OCR ni workers internos. El monitor
muestra esas etapas como detalle no disponible. El total de páginas procede de
abrir cada PDF; el contador de páginas de documentos terminados no mide OCR real.
NATIVE comparte el bloqueo OCR existente y los workers que esperan se identifican.
Los tiempos por motor suman tiempos de tareas y pueden superar el tiempo de reloj
cuando hay concurrencia. El tiempo total de reloj se informa por separado.

El contrato existente produce una fila por documento en resultados de motor y
una fila por campo en FIELD COMPARISON. No hay un contrato de una fila por página
en la versión 1.2.3. Se conservan esos formatos y el límite Excel de 500 caracteres.
