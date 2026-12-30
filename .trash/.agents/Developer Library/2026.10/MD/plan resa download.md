# RESA — System Design & Engineering Plan

Diseño base establecido

Implementación modular

Vamos a construir RESA como una implementación nueva. El diseño será la referencia técnica para desarrollar las piezas siguientes; no voy a improvisar la arquitectura de cada script por separado.

## 1. Objetivo del sistema

Procesar automáticamente cada email que llegue a Outlook Classic:

1. Detectarlo.
    
2. Descargar y verificar su HTML/MHTML.
    
3. Procesarlo mediante Rosetta y actualizar Excel.
    
4. Identificar los enlaces de documentos.
    
5. Descargar los documentos.
    
6. Marcar el email como completado.
    

Cada email tendrá su propio estado y podrá avanzar independientemente de los demás.

## 2. Arquitectura propuesta

#chatgpt-mermaid-_r_12g3_{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-size:14px;fill:rgb(255, 255, 255);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_12g3_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_12g3_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_12g3_ .error-icon{fill:rgba(255, 255, 255, 0.03);}#chatgpt-mermaid-_r_12g3_ .error-text{fill:rgb(255, 255, 255);stroke:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_12g3_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_12g3_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_12g3_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_12g3_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_12g3_ .marker{fill:rgba(255, 255, 255, 0.498);stroke:rgba(255, 255, 255, 0.498);}#chatgpt-mermaid-_r_12g3_ .marker.cross{stroke:rgba(255, 255, 255, 0.498);}#chatgpt-mermaid-_r_12g3_ svg{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-size:14px;}#chatgpt-mermaid-_r_12g3_ p{margin:0;}#chatgpt-mermaid-_r_12g3_ .label{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .cluster-label text{fill:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .cluster-label span{color:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-_r_12g3_ .label text,#chatgpt-mermaid-_r_12g3_ span{fill:rgb(255, 255, 255);color:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .node rect,#chatgpt-mermaid-_r_12g3_ .node circle,#chatgpt-mermaid-_r_12g3_ .node ellipse,#chatgpt-mermaid-_r_12g3_ .node polygon,#chatgpt-mermaid-_r_12g3_ .node path{fill:rgb(26, 40, 61);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .rough-node .label text,#chatgpt-mermaid-_r_12g3_ .node .label text,#chatgpt-mermaid-_r_12g3_ .image-shape .label,#chatgpt-mermaid-_r_12g3_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-_r_12g3_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .rough-node .label,#chatgpt-mermaid-_r_12g3_ .node .label,#chatgpt-mermaid-_r_12g3_ .image-shape .label,#chatgpt-mermaid-_r_12g3_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-_r_12g3_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-_r_12g3_ .root .anchor path{fill:rgba(255, 255, 255, 0.498)!important;stroke-width:0;stroke:rgba(255, 255, 255, 0.498);}#chatgpt-mermaid-_r_12g3_ .arrowheadPath{fill:rgba(255, 255, 255, 0.498);}#chatgpt-mermaid-_r_12g3_ .edgePath .path{stroke:rgba(255, 255, 255, 0.498);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .flowchart-link{stroke:rgba(255, 255, 255, 0.498);fill:none;}#chatgpt-mermaid-_r_12g3_ .edgeLabel{background-color:rgb(24, 24, 24);text-align:center;}#chatgpt-mermaid-_r_12g3_ .edgeLabel p{background-color:rgb(24, 24, 24);}#chatgpt-mermaid-_r_12g3_ .edgeLabel rect{opacity:0.5;background-color:rgb(24, 24, 24);fill:rgb(24, 24, 24);}#chatgpt-mermaid-_r_12g3_ .labelBkg{background-color:rgba(24, 24, 24, 0.5);}#chatgpt-mermaid-_r_12g3_ .cluster rect{fill:rgba(255, 255, 255, 0.03);stroke:rgba(255, 255, 255, 0.082);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .cluster text{fill:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ .cluster span{color:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-size:12px;background:rgba(255, 255, 255, 0.03);border:1px solid rgba(255, 255, 255, 0.082);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-_r_12g3_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(255, 255, 255);}#chatgpt-mermaid-_r_12g3_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-_r_12g3_ .icon-shape,#chatgpt-mermaid-_r_12g3_ .image-shape{background-color:rgb(24, 24, 24);text-align:center;}#chatgpt-mermaid-_r_12g3_ .icon-shape p,#chatgpt-mermaid-_r_12g3_ .image-shape p{background-color:rgb(24, 24, 24);padding:2px;}#chatgpt-mermaid-_r_12g3_ .icon-shape .label rect,#chatgpt-mermaid-_r_12g3_ .image-shape .label rect{opacity:0.5;background-color:rgb(24, 24, 24);fill:rgb(24, 24, 24);}#chatgpt-mermaid-_r_12g3_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-_r_12g3_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-_r_12g3_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_12g3_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_12g3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_12g3_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_12g3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_12g3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_12g3_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_12g3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_12g3_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_12g3_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_12g3_ .node tspan[font-weight="normal"],#chatgpt-mermaid-_r_12g3_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-_r_12g3_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .node rect,#chatgpt-mermaid-_r_12g3_ .node circle,#chatgpt-mermaid-_r_12g3_ .node ellipse,#chatgpt-mermaid-_r_12g3_ .node polygon,#chatgpt-mermaid-_r_12g3_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-_r_12g3_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-_r_12g3_ .mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-_r_12g3_ .edgePaths .flowchart-link{stroke:rgba(255, 255, 255, 0.498);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-_r_12g3_ .marker{fill:rgba(255, 255, 255, 0.498);stroke:rgba(255, 255, 255, 0.498);}#chatgpt-mermaid-_r_12g3_ :root{--mermaid-font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;}OUTLOOK CLASSICEMAIL LISTENERSQLITE COREHTML QUEUEHTML WORKERHTML / MHTMLROSETTA QUEUEROSETTA WORKEREXCEL WORKBOOKDOCUMENT QUEUEDOWNLOAD WORKERPDF / DOCUMENTSPIPELINE STATUS

El SQLite Core será el punto central de coordinación. Los workers no se comunicarán directamente entre sí: recibirán trabajos de SQLite y registrarán sus resultados.

## 3. Componentes y responsabilidades

|Pieza|Script|Responsabilidad|
|---|---|---|
|01|`RESA_PIPELINE_CORE.py`|Base de datos, estados, colas, leases y reintentos.|
|02|`RESA_OUTLOOK_PROVIDER.py`|Conexión COM con Outlook Classic y detección incremental.|
|03|`RESA_EMAIL_LISTENER.py`|Consultar Outlook y registrar emails nuevos.|
|04|`RESA_HTML_WORKER.py`|Exportar HTML/MHTML y verificar archivos.|
|05|`RESA_ROSETTA_WORKER.py`|Procesar emails secuencialmente y actualizar Excel.|
|06|`RESA_DOCUMENT_WORKER.py`|Procesar enlaces y descargar documentos secuencialmente.|
|07|`RESA_SUPERVISOR.py`|Iniciar, vigilar, detener y recuperar los workers.|

Cada script tendrá menos de 600 líneas. Si una pieza crece demasiado, se dividirá por responsabilidad.

## 4. Modelo de ejecución

Detección continua

Concurrente

El Listener consulta Outlook periódicamente. No espera a que terminen Rosetta ni las descargas.

HTML Worker

Procesamiento independiente

Los emails nuevos entran en la cola HTML. Cada resultado se verifica antes de avanzar.

Rosetta Worker

Un solo worker

Procesa los emails en orden de llegada. Nunca habrá dos operaciones de escritura simultáneas sobre el Excel.

Document Worker

Una sola sesión de Chrome

Procesa los documentos secuencialmente. No abre una segunda sesión mientras exista una descarga activa.

La concurrencia estará controlada por los workers, no por bloqueos artificiales del pipeline completo.

## 5. Estados y transiciones

|Estado|Significado|
|---|---|
|`HTML_PENDING`|Email registrado, pendiente de exportación.|
|`HTML_PROCESSING`|Un worker tiene reservado el trabajo.|
|`HTML_DOWNLOADED`|Archivo HTML/MHTML verificado.|
|`EXCEL_PENDING`|Pendiente de Rosetta.|
|`EXCEL_PROCESSING`|Rosetta está trabajando.|
|`EXCEL_PROCESSED`|Actualización de Excel confirmada.|
|`DOCUMENTS_PENDING`|Existen documentos por descargar.|
|`DOCUMENTS_PROCESSING`|Descarga en curso.|
|`COMPLETED`|Todas las etapas terminaron.|
|`ERROR`|Se agotaron los reintentos de una etapa.|

Los estados `PROCESSING` se reflejarán mediante leases en los trabajos de SQLite. Así podremos recuperar un trabajo abandonado después de un cierre inesperado.

## 6. Persistencia y recuperación

SQLite tendrá cuatro responsabilidades principales:

- Emails: identidad, metadatos, estado y resultados.
    
- Jobs: trabajos pendientes, activos, terminados y fallidos.
    
- Provider state: cursor de detección de Outlook.
    
- Logs de operación: eventos y errores relevantes.
    

Reglas de ingeniería:

- Transacciones para registrar emails y sus trabajos.
    
- WAL y `busy_timeout` para acceso concurrente.
    
- Leases con propietario y expiración.
    
- Renovación de leases para operaciones largas.
    
- Reintentos limitados con espera progresiva.
    
- Identificadores únicos para evitar duplicados.
    
- Transiciones atómicas: completar una etapa y crear la siguiente dentro de la misma transacción.
    
- Ningún email se marca `COMPLETED` mientras tenga documentos pendientes o fallidos.
    

Un punto importante: SQLite no puede hacer una transacción conjunta con Outlook o Excel. Por eso, cada worker deberá verificar el resultado externo antes de confirmar su trabajo. También diseñaremos la recuperación para reconocer resultados que ya existan después de una interrupción.

## 7. Plan de implementación

|Fase|Entrega|Criterio de aceptación|
|---|---|---|
|1|Pipeline Core|SQLite, colas, transiciones, leases y reintentos probados.|
|2|Outlook Provider|Identidad estable, paginación y cursor incremental.|
|3|Email Listener|Detección continua sin registrar duplicados.|
|4|HTML Worker|Exportación y verificación de archivos.|
|5|Rosetta Worker|Escritura secuencial y recuperación segura.|
|6|Document Worker|Cola secuencial y control de Chrome.|
|7|Supervisor|Inicio, apagado, monitoreo y recuperación.|
|8|Integración|Prueba completa con emails reales y reinicios controlados.|

## 8. Protocolo de validación

Cada entrega tendrá estas verificaciones antes de considerarse terminada:

1. Compilación y validación sintáctica.
    
2. Pruebas de base de datos y transacciones.
    
3. Pruebas de duplicados y concurrencia.
    
4. Pruebas de fallos y expiración de leases.
    
5. Pruebas de recuperación tras reiniciar.
    
6. Verificación de que una etapa no se adelante a la anterior.
    
7. Confirmación de que el archivo identifica el nombre y versión del script.
    

No declararé una prueba exitosa si no se ejecutó.

# Primera pieza — `RESA_PIPELINE_CORE.py`

Implementación 01

v1.0.0 · Python 3.10+ · Solo biblioteca estándar

Esta primera pieza implementa el núcleo de persistencia y coordinación. No necesita Outlook, Excel, Chrome ni paquetes externos.

Funciones incluidas:

- Registrar emails sin duplicarlos.
    
- Crear y administrar colas independientes.
    
- Reservar trabajos mediante leases.
    
- Renovar reservas durante operaciones largas.
    
- Confirmar transiciones entre etapas.
    
- Reintentar trabajos fallidos.
    
- Recuperar trabajos abandonados.
    
- Consultar estados y estadísticas.
    

```
                job_id=row["job_id"],                stage=row["stage"],                email_key=row["email_key"],                item_key=row["item_key"],                payload=self._decode(row["payload_json"]),                attempts=row["attempts"] + 1,                worker_id=worker_id,                lease_until=lease_until,            )    def renew_lease(        self,        job: Job,        lease_seconds: int | None = None,    ) -> bool:        now = time.time()        duration = max(10, lease_seconds or self.lease_seconds)        with self._transaction() as db:            cursor = db.execute(                """                UPDATE jobs                SET lease_until = ?,                    updated_at = ?                WHERE job_id = ?                  AND status = ?                  AND worker_id = ?                  AND lease_until > ?                """,                (                    now + duration,                    now,                    job.job_id,                    LEASED,                    job.worker_id,                    now,                ),            )            return cursor.rowcount == 1    # =========================================================================    # JOB VALIDATION    # =========================================================================    def _verify_lease(        self,        db: sqlite3.Connection,        job: Job,    ):        row = db.execute(            """            SELECT status, worker_id, lease_until            FROM jobs            WHERE job_id = ?            """,            (job.job_id,),        ).fetchone()        if row is None:            raise RuntimeError(f"Unknown job: {job.job_id}")        if row["status"] != LEASED:            raise RuntimeError(f"Job is not leased: {job.job_id}")        if row["worker_id"] != job.worker_id:            raise RuntimeError(f"Lease owner mismatch: {job.job_id}")
```

## Instalación y verificación

Guarda el archivo como `RESA_PIPELINE_CORE.py`. No requiere `pip install`.

Desde PowerShell:

```
py -3 -m py_compile .\RESA_PIPELINE_CORE.py
py -3 .\RESA_PIPELINE_CORE.py
```

El segundo comando inicializa `resa_pipeline.db` junto al script y muestra el estado de las colas.

## Contrato de integración de las próximas piezas

Los módulos siguientes utilizarán esta interfaz:

|Operación|Método|
|---|---|
|Registrar email|`register_email(email)`|
|Leer cursor de Outlook|`get_provider_cursor(name)`|
|Guardar cursor|`set_provider_cursor(name, cursor)`|
|Obtener HTML pendiente|`claim_next("HTML", worker_id)`|
|Confirmar HTML|`complete_html(job, path)`|
|Obtener Rosetta pendiente|`claim_next("ROSETTA", worker_id)`|
|Confirmar Rosetta|`complete_rosetta(job, result, documents)`|
|Obtener documento pendiente|`claim_next("DOCUMENT", worker_id)`|
|Confirmar documento|`complete_document(job, path)`|
|Registrar fallo|`fail_job(job, error)`|
|Reintentar fallidos|`retry_failed(...)`|

Decisión de diseño importante: el Core no ejecuta procesos externos ni abre Outlook o Chrome. Esa separación evita que el almacenamiento quede acoplado a un proveedor o motor particular.

La siguiente pieza será `RESA_OUTLOOK_PROVIDER.py`: implementará la lectura real de Outlook Classic, la identidad de los mensajes y la detección incremental. Antes de integrarla, validaré también los casos de paginación y reinicio del cursor.