# RESA — Plan de actualización

Propuesta de implementación

Preservar datos existentes

Objetivo: actualizar RESA para manejar Inbox con 15,000 o más correos, respetar el orden cronológico de recepción y organizar los archivos HTML según la fecha original del correo.

La actualización debe integrarse con la arquitectura actual, sin reconstruir el proyecto ni perder el trabajo acumulado en SQLite.

## 1. Comportamiento objetivo

El flujo quedará así:

```
OUTLOOK INBOX
     |
     v
EMAIL LISTENER
     |
     |-- Escaneo por lotes
     |-- Orden cronológico ReceivedTime
     |-- Identificación de duplicados
     |
     v
SQLITE — PERSISTENT QUEUE
     |
     |-- Correos pendientes
     |-- Orden más antiguo primero
     |-- Recuperación después de reinicios
     |
     +----------------------+
     |                      |
     v                      v
HTML WORKER             ROSETTA
     |                      |
     |                      v
     |                  DOCUMENT QUEUE
     |                      |
     v                      v
HTML ARCHIVE           DOCUMENT WORKER
```

La prioridad es que el Listener pueda registrar un Inbox grande sin bloquear los trabajadores y que los trabajadores respeten el orden cronológico.

## 2. Actualizaciones por componente

|Componente|Actualización|
|---|---|
|`RESA_EMAIL_LISTENER.py`|Escaneo cronológico y por lotes|
|`RESA_PIPELINE_CORE.py`|Prioridad cronológica de las colas|
|`RESA_HTML_WORKER.py`|Carpetas basadas en ReceivedTime|
|`RESA_GUI.py`|Monitoreo del backlog y progreso|
|`RESA_CONFIG.py`|Configuración persistente de Store y carpeta|
|`RESA_CONFIG.json`|Guardar selección de Outlook|
|`RESA_SUPERVISOR.py`|Coordinación y recuperación de trabajadores|

## 3. Fase 1 — Listener: procesar Inbox de 15,000 correos

Prioridad crítica

### Nuevo comportamiento

1. Conectar al Store y carpeta seleccionados.
    
2. Obtener los mensajes ordenados por `ReceivedTime`, ascendente.
    
3. Examinar los mensajes por lotes, inicialmente de 500.
    
4. Extraer los identificadores y metadatos necesarios.
    
5. Registrar los correos nuevos en SQLite.
    
6. Ignorar los ya registrados sin alterar sus trabajos.
    
7. Continuar hasta completar el Inbox.
    
8. Seguir monitoreando los correos nuevos.
    

### Consideraciones

- No cargar los 15,000 mensajes completos en memoria.
    
- No utilizar el día del escaneo como fecha de recepción.
    
- No perder correos si RESA se cierra durante el escaneo.
    
- Mantener la identificación única mediante `email_key`.
    
- Evitar que un cursor avance antes de confirmar el registro correspondiente.
    

Resultado esperado: RESA puede descubrir los 15,000 correos sin duplicarlos y sin depender del orden en que Outlook los entregue inicialmente.

## 4. Fase 2 — Pipeline Core: prioridad cronológica

Prioridad crítica

Actualmente, el código que compartiste utiliza:

```
ORDER BY job_id ASC
```

Esto significa que procesa según el orden de inserción en SQLite, no necesariamente según la fecha original del correo.

### Cambio propuesto

La selección de trabajos debe considerar:

1. `emails.received_at` — fecha original de recepción.
    
2. `jobs.job_id` — desempate determinista.
    

Conceptualmente:

```
SELECT j.*
FROM jobs AS j
JOIN emails AS e
    ON e.email_key = j.email_key
WHERE j.stage = ?
  AND j.status = 'PENDING'
  AND j.available_at <= ?
ORDER BY e.received_at ASC, j.job_id ASC
LIMIT 1;
```

Esto permite que los correos más antiguos tengan prioridad aunque hayan sido registrados después.

### Persistencia

Se conservarán:

- `resa_pipeline.db`
    
- Todas las tablas actuales.
    
- Los identificadores de correo.
    
- Los trabajos completados.
    
- Los trabajos pendientes.
    
- Los intentos y errores.
    
- Los cursores del proveedor.
    

No se eliminarán ni reconstruirán las tablas.

También se añadirá un índice apropiado para mejorar las consultas cronológicas.

## 5. Fase 3 — HTML Worker: carpetas por ReceivedTime

Prioridad crítica

El `RESA_HTML_WORKER.py` actual ya consulta `received_at` para construir la ruta. Sin embargo, si la fecha no puede interpretarse, utiliza `datetime.now()`.

Ese fallback es precisamente lo que debemos corregir.

### Estructura definitiva

HTML

2024

08

15

Correo_001.mht

Correo_002.mht

### Reglas

- Fecha: `MailItem.ReceivedTime`.
    
- Guardar la fecha normalizada en SQLite.
    
- Conservar la zona horaria para evitar cambios de día incorrectos.
    
- Utilizar la fecha original para construir la carpeta.
    
- No sustituir silenciosamente una fecha inválida por la fecha actual.
    
- Mantener la identificación única de cada archivo.
    

Si un correo no tiene una fecha válida, debe generar un error identificable y quedar sujeto a recuperación, no archivarse en una fecha inventada.

## 6. Fase 4 — Configuración y GUI

La configuración permitirá seleccionar y conservar:

|Parámetro|Persistencia|
|---|---|
|Outlook Store|Sí|
|Outlook Folder|Sí|
|HTML Output Directory|Sí|
|Database Path|Sí|
|Batch Size|Sí|
|Poll Interval|Sí|

La GUI también mostrará:

- Total de correos registrados.
    
- Correos pendientes.
    
- Correos procesados.
    
- Correos fallidos.
    
- Progreso del escaneo inicial.
    
- Estado de cada Worker.
    
- Store y carpeta activos.
    

El cambio de Store o carpeta no debe provocar el reinicio de SQLite ni la pérdida de las colas existentes.

## 7. Fase 5 — Supervisor y recuperación

El Supervisor será responsable de:

- Iniciar los componentes en el orden correcto.
    
- Evitar instancias duplicadas.
    
- Supervisar los Workers.
    
- Detectar procesos detenidos.
    
- Permitir detener RESA de forma controlada.
    
- Recuperar trabajos cuyo lease haya expirado.
    

No se deben reiniciar automáticamente los trabajos que ya estén en estado `FAILED` sin una acción de recuperación explícita.

## 8. Fase 6 — Pruebas de aceptación

Antes de considerar terminada la actualización, se ejecutarán estas pruebas:

|Prueba|Resultado esperado|
|---|---|
|Inbox con 15,000 correos|Escaneo completo|
|Correos de distintas fechas|Orden cronológico|
|Correos duplicados|Una sola entrada|
|Reinicio durante el escaneo|Continuación sin pérdida|
|Reinicio durante procesamiento|Recuperación mediante leases|
|Correo recibido hace dos años|Carpeta de hace dos años|
|Correos recibidos el mismo día|Misma carpeta|
|Cambio de Store|Nueva selección persistente|
|Fecha inválida|Error registrado, sin fecha inventada|
|15,000 trabajos pendientes|Procesamiento sin cargar toda la cola en memoria|

También verificaremos que HTML, Rosetta y Document Worker no procesen simultáneamente el mismo trabajo.

## 9. Orden de implementación

1. RESA_PIPELINE_CORE.py
    
    Corregir prioridad cronológica, normalización de fechas e índices.
    
2. RESA_EMAIL_LISTENER.py
    
    Implementar escaneo inicial por lotes y registro ordenado.
    
3. RESA_HTML_WORKER.py
    
    Implementar archivo por ReceivedTime y manejo de fechas inválidas.
    
4. RESA_SUPERVISOR.py
    
    Integrar la recuperación y coordinación.
    
5. RESA_CONFIG.py y RESA_CONFIG.json
    
    Incorporar configuración persistente.
    
6. RESA_GUI.py
    
    Integrar controles, indicadores y monitoreo.
    
7. Pruebas integrales
    
    Validar con la base de datos existente y una muestra representativa de correos.
    

## 10. Entrega y protección de datos

La actualización se entregará como un conjunto coherente, con:

- Scripts completos.
    
- Versiones identificadas.
    
- Logs identificados por nombre de script.
    
- Configuración documentada.
    
- Verificación de sintaxis y dependencias.
    
- Pruebas de integración.
    
- Respaldo previo de SQLite, incluyendo sus archivos WAL/SHM cuando corresponda.
    

No se sustituirá la base de datos de producción durante las pruebas.

## 11. Material necesario para comenzar

Ya tengo el contenido de `RESA_PIPELINE_CORE.py` v1.1.0 y `RESA_HTML_WORKER.py` v1.1.0 que compartiste.

Necesito las versiones actuales de:

1. `RESA_EMAIL_LISTENER.py`
    
2. `RESA_SUPERVISOR.py`
    
3. `RESA_GUI.py`
    
4. `RESA_CONFIG.py`, si ya existe.
    
5. Los demás componentes que interactúen con el registro de correos o las colas.
    

Mi recomendación: trabajar sobre los scripts actuales, no inventar una implementación paralela. Así preservamos los contratos existentes y evitamos regresiones.

Criterio de finalización

RESA podrá recibir un Inbox de 15,000 correos, comenzar por el más antiguo pendiente, procesar continuamente los nuevos y archivar cada MHTML en la fecha real de recepción, independientemente de cuándo se ejecute el programa.

Como paso posterior, también puedo preparar un monitoreo periódico de errores y trabajos atascados de RESA.

⚙️Monitorear errores de RESA semanalmenteTap to set up