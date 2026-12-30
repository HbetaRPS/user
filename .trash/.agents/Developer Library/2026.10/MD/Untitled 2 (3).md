Exactamente. Lo que estás pidiendo es un DICCIONARIO DE CONTRATOS TÉCNICOS: una norma que establezca qué nombre debe utilizar cada componente, qué método debe implementar, qué información debe recibir y qué información debe entregar.

No basta con decir «los scripts deben comunicarse». Hay que establecer que, si HTML publica `get_status()`, el Supervisor debe llamar exactamente a `get_status()` y saber qué campos recibirá.

Propongo que esto sea una norma obligatoria para todo RESA.

# RESA — DICCIONARIO MAESTRO DE CONTRATOS

Propuesta de estándar obligatorio

Versión 1.0.0

## 1. Glosario de métodos obligatorios

Estos nombres deben ser uniformes en todos los scripts. Se prohíben nombres alternativos para una misma función.

|Método|Significado|Obligación|
|---|---|---|
|`__init__()`|Inicializar componente|Todos|
|`start()`|Iniciar componente|Todos los workers y Supervisor|
|`stop(timeout=30)`|Detener componente|Todos los workers|
|`get_status()`|Obtener estado actual|Todos|
|`is_running()`|Consultar si está activo|Contrato recomendado|
|`health_check()`|Verificar funcionamiento|Todos|
|`reset_error()`|Limpiar condición de error recuperable|Según componente|

Regla: los nombres, parámetros y tipos de retorno son contratos. No se pueden cambiar unilateralmente.

## 2. Diccionario por componente

Esta es la parte fundamental: qué debe entregar cada script a los demás.

### A. RESA_EMAIL_LISTENER.py

|Elemento|Contrato|
|---|---|
|Clase|`RESAEmailListener`|
|Iniciar|`start()`|
|Detener|`stop(timeout=30)`|
|Estado|`get_status()`|
|Estado de ejecución|`running`|
|Última consulta|`last_poll_at`|
|Último éxito|`last_success_at`|
|Correos detectados|`total_discovered`|
|Correos registrados|`total_registered`|
|Duplicados|`total_duplicates`|
|Errores|`total_failed_polls`, `last_error`|

### B. RESA_HTML_WORKER.py

|Elemento|Contrato|
|---|---|
|Clase|`RESAHTMLWorker`|
|Iniciar|`start()`|
|Detener|`stop(timeout=30)`|
|Estado|`get_status()`|
|Estado de ejecución|`running`|
|Procesados|`processed`|
|Fallidos|`failed`|
|Reutilizados|`reused`|
|Directorio de salida|`output_dir`|

Ejemplo obligatorio de retorno:

```
def get_status(self):    return {        "script": "RESA_HTML_WORKER.py",        "version": self.VERSION,        "worker_id": self.worker_id,        "running": self.running,        "processed": self.processed,        "failed": self.failed,        "reused": self.reused,        "output_dir": str(self.output_dir)    }
```

### C. RESA_ROSETTA_WORKER.py

|Elemento|Contrato|
|---|---|
|Clase|`RESARosettaWorker`|
|Iniciar|`start()`|
|Detener|`stop(timeout=30)`|
|Estado|`get_status()`|
|Estado de ejecución|`running`|
|Procesados|`processed`|
|Fallidos|`failed`|
|Libro Excel|`workbook`|
|Log|`log_file`|

### D. RESA_DOCUMENT_WORKER.py

|Elemento|Contrato|
|---|---|
|Clase|`RESADocumentWorker`|
|Iniciar|`start()`|
|Detener|`stop(timeout=120)`|
|Estado|`get_status()`|
|Estado de ejecución|`running`|
|Procesados|`processed`|
|Fallidos|`failed`|
|Chrome activo|`chrome_active`|
|Directorio de descarga|`download_root`|

Nota: los nombres anteriores corresponden a los contratos observados en los scripts de referencia. Los métodos adicionales propuestos deben incorporarse formalmente antes de exigirlos.

## 3. Diccionario de comunicación entre componentes

Aquí establecemos quién llama a quién y qué información utiliza.

|Emisor|Receptor|Método / mecanismo|
|---|---|---|
|GUI|Supervisor|`get_status()`|
|GUI|Core|`get_queue_counts()`|
|Supervisor|Listener|`start()`, `stop()`, `get_status()`|
|Supervisor|HTML|`start()`, `stop()`, `get_status()`|
|Supervisor|Rosetta|`start()`, `stop()`, `get_status()`|
|Supervisor|Document|`start()`, `stop()`, `get_status()`|
|Listener|Core|`register_email()`|
|HTML|Core|`claim_job()`, `complete_html()`|
|Rosetta|Core|`claim_job()`, `complete_rosetta()`|
|Document|Core|`claim_job()`, `complete_document()`|

Los nombres de las operaciones del Core deben cotejarse con sus definiciones reales antes de congelar esta tabla como contrato definitivo.

## 4. Diccionario de nombres de datos

Este estándar es especialmente importante porque evita que dos scripts llamen de manera diferente al mismo dato.

|Concepto|Nombre único|
|---|---|
|Identificador del correo|`email_key`|
|Identificador del trabajo|`job_id`|
|Identificador del worker|`worker_id`|
|Identificador del proveedor|`provider_name`|
|Estado del trabajo|`status`|
|Etapa del pipeline|`stage`|
|Fecha de recepción|`received_at`|
|Fecha de actualización|`updated_at`|
|Último error|`last_error`|
|Número de intentos|`attempts`|
|Fecha de vencimiento del bloqueo|`lease_until`|
|Ruta del archivo HTML|`html_path`|
|Resultado Excel|`excel_result`|

Regla absoluta: un mismo concepto no puede tener nombres distintos entre componentes.

Por ejemplo, se prohíbe utilizar indistintamente:

```
processedtotal_processedprocessed_countcompleted_count
```

Se debe elegir un nombre canónico y utilizarlo en todo RESA.

## 5. Diccionario de estados

Los estados también deben ser idénticos en todos los módulos.

|Tipo|Valores permitidos|
|---|---|
|Job|`PENDING`|
|Job|`LEASED`|
|Job|`DONE`|
|Job|`FAILED`|
|Email|`HTML_PENDING`|
|Email|`EXCEL_PENDING`|
|Email|`DOCUMENTS_PENDING`|
|Email|`COMPLETED`|
|Email|`ERROR`|
|Componente|`STOPPED`|
|Componente|`RUNNING`|
|Componente|`WAITING`|
|Componente|`DEGRADED`|
|Componente|`ERROR`|

Los estados de Job y Email pertenecen al Core. Los estados operativos de los componentes pertenecen al Supervisor.

No deben mezclarse.

## 6. Diccionario de respuestas del Supervisor

El Supervisor debe publicar un contrato estable para la GUI.

```
{    "script": "RESA_SUPERVISOR.py",    "version": "1.0.0",    "state": "RUNNING",    "running": True,    "components": {        "RESA_EMAIL_LISTENER": {            "state": "RUNNING",            "running": True,            "details": {                "total_registered": 10,                "total_discovered": 12            }        },        "RESA_HTML_WORKER": {            "state": "RUNNING",            "running": True,            "details": {                "processed": 10,                "failed": 0,                "reused": 0            }        }    }}
```

Es una representación conceptual abreviada, no una sustitución del retorno real completo.

Regla: la GUI no puede inventar ni reinterpretar los campos. Debe leer el contrato publicado por el Supervisor y el Core.

## 7. Reglas de cumplimiento obligatorio

Propongo que cada script tenga un contrato verificable:

1. No se puede cambiar el nombre de un método público sin actualizar sus consumidores.
    
2. No se pueden cambiar los nombres de los campos de retorno sin actualizar sus consumidores.
    
3. Todos los métodos deben respetar sus tipos de entrada y salida.
    
4. Todos los workers deben publicar `get_status()`.
    
5. El Supervisor debe consumir los contratos reales de todos los workers.
    
6. La GUI debe consumir los contratos del Supervisor y del Core.
    
7. El Core es la autoridad de los estados persistentes.
    
8. Ningún script puede crear una segunda versión paralela de un método que ya existe en el Core.
    
9. Todo cambio de contrato debe acompañarse de pruebas de integración.
    
10. Un script que no cumpla su contrato no puede considerarse integrado.
    

## 8. La herramienta que debe acompañar este glosario

Recomiendo desarrollar un archivo:

`RESA_CONTRACT_VALIDATOR.py`

Su responsabilidad será comprobar automáticamente:

- Si existen las clases esperadas.
    
- Si existen los métodos obligatorios.
    
- Si sus parámetros son correctos.
    
- Si `get_status()` devuelve los campos requeridos.
    
- Si los estados publicados pertenecen al diccionario oficial.
    
- Si los imports y dependencias son compatibles.
    
- Si el Supervisor puede comunicarse con cada worker.
    
- Si la GUI puede interpretar los datos recibidos.
    

## ESTÁNDAR FINAL PROPUESTO

# CONTRACT-FIRST DEVELOPMENT

Primero se define el contrato. Después se desarrolla el componente. Finalmente se valida su integración.

Ningún desarrollador ni agente de IA puede modificar unilateralmente los contratos de RESA.

Mi recomendación: convertir este glosario en el documento maestro `RESA_TECHNICAL_CONTRACTS.md`, acompañado por `RESA_CONTRACT_VALIDATOR.py` y pruebas automáticas. Así, Claude, ChatGPT o cualquier otro desarrollador recibirán reglas técnicas concretas, no simples recomendaciones de estilo.