# TECHNICAL CONTRACT ARCHITECT

## Extracción de infraestructura — `HTML_DOWNLOADER.py v1.1.1`

CÓDIGO FUENTE RECIBIDO

ANÁLISIS ESTÁTICO

Objetivo: convertir la infraestructura comprobada del HTML Downloader en contratos reutilizables para otros componentes de GASPAR OS, especialmente `OUTLOOK_ATTACHMENT_DOWNLOADER`.

La regla arquitectónica principal será:

> Separar el mecanismo de captura de Outlook del trabajo que cada downloader realiza con el correo.

El HTML Downloader seguirá siendo el sistema de referencia. No propongo modificarlo ni asumir que sus componentes ya son módulos independientes.

## 1. Arquitectura extraída

PRESENTATION LAYER

`DownloaderGUI` — selección, controles, indicadores y logs

APPLICATION / ORCHESTRATION LAYER

`HTMLDownloader` — ciclo de vida, coordinación y procesamiento

OUTLOOK ADAPTER

Store estricto, MAPI, COM, eventos, carpetas y reconciliación.

IDENTITY ADAPTER

SMTP, Exchange, Message-ID, EntryID y huella alternativa.

REGISTRY ADAPTER

`MasterExcel` — índice, registros, estadísticas y persistencia.

OUTPUT ADAPTER

Sanitización, estructura de carpetas y rutas de salida.

PROCESSOR / PROVIDER

`HTMLBody` → validación HTML → `SaveAs(OL_MHTML)` → `.mht`

Esta es una separación lógica extraída del código actual; no significa que ya existan esos adaptadores como archivos independientes.

## 2. Inventario de infraestructura

|Componente actual|Responsabilidad|Clasificación|
|---|---|---|
|`load_stores()`|Descubrir Stores de Outlook|Reutilizable|
|`connect_outlook()`|Conectar al Store seleccionado|Reutilizable|
|`verify_store()`|Verificar aislamiento por StoreID|Reutilizable|
|`attach_events()`|Suscribir eventos de nuevas entradas|Reutilizable|
|`OutlookItemsEvents`|Recibir notificaciones de Outlook|Reutilizable|
|`scan_folder()`|Recorrido recursivo de carpetas|Reutilizable|
|`reconcile()`|Redescubrimiento periódico|Reutilizable|
|`process_event_queue()`|Consumir notificaciones pendientes|Reutilizable|
|`smtp_address()`|Resolver dirección SMTP|Reutilizable|
|`sender_info()`|Resolver identidad y dominio del remitente|Reutilizable|
|`email_identity()`|Generar identificador estable|Reutilizable|
|`MasterExcel`|Registro maestro e índice|Reutilizable con contrato|
|`build_output_path()`|Construcción de rutas|Reutilizable y configurable|
|`html_state()`|Determinar si existe contenido HTML|Específico|
|`SaveAs(OL_MHTML)`|Exportación MHTML|Específico|
|`DownloaderGUI`|Interfaz del downloader|Reutilizable como patrón|

## 3. Contrato maestro de infraestructura

EXTRAÍDO DEL CÓDIGO

Nombre propuesto del contrato: `OUTLOOK_CAPTURE_INFRASTRUCTURE`

Responsabilidad: descubrir, identificar, monitorear y entregar objetos de correo de un Store específico de Outlook Classic, sin decidir qué producto final debe generarse a partir de cada correo.

### 3.1 Contrato de entrada

|Campo|Tipo|Obligatorio|Regla|
|---|---|---|---|
|`store_name`|`str`|Sí|Nombre visible del Store seleccionado|
|`store_id`|`str`|Sí|Identificador exacto; no se permite fallback|
|`destination`|`Path`|Sí|Raíz de almacenamiento y registro|
|`events`|`queue.Queue`|Sí|Canal de comunicación con la GUI|
|`stop_event`|`threading.Event`|Sí|Señal de terminación|
|`poll_interval`|`int`|Configurado|Actualmente 60 segundos|
|`event_pump_interval`|`float`|Configurado|Actualmente 0.25 segundos|

El `store_id` es la autoridad de selección. El nombre del Store es descriptivo, no sirve como identificador único.

### 3.2 Contrato de salida

La infraestructura actual produce:

- Descubrimiento de correos del Store seleccionado.
    
- Notificaciones de nuevos correos mediante eventos de Outlook.
    
- Reconciliación periódica mediante escaneo recursivo.
    
- Identidad única por correo.
    
- Metadatos de remitente y carpeta.
    
- Registro maestro Excel.
    
- Eventos de estado, progreso, errores y finalización.
    
- Objetos de correo Outlook entregados al procesador interno.
    

No produce por sí sola: PDF, archivos adjuntos, documentos descargados, extracción de texto ni procesamiento jurídico.

### 3.3 Contrato del objeto de correo

La unidad lógica de trabajo que entrega la infraestructura debe conservar estos campos:

|Campo|Origen|Uso|
|---|---|---|
|`store_id`|Outlook Store|Aislamiento|
|`store_name`|Catálogo Outlook|Trazabilidad|
|`entry_id`|MailItem|Acceso al correo|
|`internet_message_id`|MAPI PropertyAccessor|Identidad alternativa|
|`folder_path`|Recorrido de carpetas|Trazabilidad|
|`received_time`|`ReceivedTime`|Clasificación temporal|
|`sender_email`|Resolución SMTP|Identidad del remitente|
|`sender_name`|`SenderName`|Visualización|
|`domain`|Dirección SMTP|Organización de salida|
|`subject`|`Subject`|Clasificación|
|`email_id`|`email_identity()`|Identificador interno|

El contrato debe conservar tanto los identificadores originales de Outlook como el identificador interno. No deben confundirse.

## 4. Contratos funcionales por subsistema

### A. Outlook Store Adapter

Implementación actual: `load_stores()`, `connect_outlook()` y `verify_store()`.

- Descubre los Stores disponibles.
    
- Conecta con Outlook Classic mediante COM/MAPI.
    
- Localiza el Store por coincidencia exacta de `StoreID`.
    
- Obtiene su carpeta raíz.
    
- Verifica el mismo identificador antes de cada reconciliación.
    
- Detiene el monitoreo si desaparece el Store seleccionado.
    

Invariante: ninguna operación de descubrimiento puede cambiar silenciosamente de Store.

### B. Folder Discovery Adapter

Implementación actual: `scan_folder()`.

- Comienza en la raíz del Store seleccionado.
    
- Recorre `Items` usando `GetFirst()` y `GetNext()`.
    
- Registra solamente elementos cuya clase sea `OL_MAIL`.
    
- Recorre todas las subcarpetas recursivamente.
    
- Suscribe eventos a `folder.Items`.
    
- Conserva la ruta lógica de cada carpeta.
    

Invariante: la búsqueda debe permanecer dentro del Store seleccionado.

### C. Event & Reconciliation Adapter

Implementación actual: `OutlookItemsEvents`, `attach_events()`, `enqueue()`, `process_event_queue()` y `reconcile()`.

|Mecanismo|Función|Frecuencia|
|---|---|---|
|Outlook `OnItemAdd`|Notificación de correo nuevo|Por evento|
|Cola interna|Desacoplar evento y procesamiento|Continua|
|`PumpWaitingMessages()`|Atender mensajes COM|0.25 s|
|Reconciliation|Volver a escanear el Store|60 s|

Principio: los eventos aceleran la detección; la reconciliación es el mecanismo de recuperación ante eventos perdidos.

### D. Identity & Sender Adapter

Implementación actual: `smtp_address()`, `sender_info()`, `message_id()` y `email_identity()`.

Orden de resolución SMTP:

1. `SenderEmailType == "SMTP"` y `SenderEmailAddress`.
    
2. `Sender.GetExchangeUser().PrimarySmtpAddress`.
    
3. `Sender.GetExchangeDistributionList().PrimarySmtpAddress`.
    
4. MAPI `PropertyAccessor`, propiedad `0x39FE001E`.
    

Orden de identidad:

1. `StoreID + EntryID`.
    
2. `StoreID + Internet Message ID`.
    
3. Huella de `StoreID + folder + received + sender + subject`.
    

Regla de diseño: el dominio debe proceder de la dirección SMTP resuelta. El fallback `unknown-domain.local` es una categoría técnica del código actual, no un dominio real del remitente.

### E. Registry Adapter

Implementación actual: `MasterExcel`.

El libro contiene cuatro hojas:

|Hoja|Función|
|---|---|
|`MASTER`|Registro individual de cada correo|
|`SENDERS`|Estadísticas agrupadas por dominio y remitente|
|`FOLDERS`|Inventario de carpetas del Store|
|`SYSTEM`|Versión, Store y estado operativo|

Reglas:

- `EMAIL ID` es la clave del índice en memoria.
    
- Si ya existe, actualiza la fila existente.
    
- Si no existe, agrega una fila.
    
- Los encabezados anteriores se conservan y los campos faltantes se agregan al final.
    
- Guarda primero en `HTML_MASTER.tmp.xlsx`.
    
- Usa `os.replace()` para reemplazar el archivo maestro.
    
- Si el guardado falla, conserva `dirty=True` para volver a intentarlo.
    

### F. Output Path Adapter

Implementación actual: `clean()`, `digest()` y `build_output_path()`.

Estructura:

```
DESTINATION/
└── DOMAIN/
    └── SENDER/
        └── YYYY-MM/
            └── YYYY-MM-DD-HH-MM_SUBJECT_HASH.mht
```

La estructura de carpetas es una política de almacenamiento del HTML Downloader. La infraestructura reutilizable debería aceptar una política de rutas configurable, en lugar de imponer `.mht` o una organización por remitente.

## 5. Contrato de estados

El HTML Downloader no utiliza una máquina de estados formal independiente. Sus estados se expresan mediante la columna `STATUS` de `MASTER`.

Estos son los valores que el código escribe:

|Estado|Significado|Tratamiento actual|
|---|---|---|
|`PENDING`|Correo registrado, pendiente de procesamiento|Elegible para procesar|
|`EXPORTED`|Archivo MHTML creado y validado|Completo si el archivo todavía existe y no está vacío|
|`NO_HTML`|El correo no contiene HTML utilizable|Se considera completo y no se reintenta|
|`EXPORT_ERROR`|Falló la lectura HTML o la exportación|Se vuelve a intentar en una reconciliación posterior|

Observación arquitectónica: `PENDING`, `EXPORTED`, `NO_HTML` y `EXPORT_ERROR` mezclan el estado de captura con el resultado del procesador MHTML. Para reutilizar la infraestructura, conviene separar ambos conceptos:

- `DISCOVERY_STATUS`: si el correo fue identificado y registrado.
    
- `PROCESSING_STATUS`: qué ocurrió al procesar ese correo para un propósito específico.
    

Así, el Attachment Downloader no tendría que adoptar estados como `NO_HTML` o `EXPORTED`, que no representan su trabajo.

## 6. Contrato de comunicación

### Eventos emitidos hacia la GUI

|Evento|Payload actual|Consumidor|
|---|---|---|
|`LOG`|`str`|Registro de actividad|
|`ERROR`|`str`|Registro de errores|
|`GUI_ERROR`|`str`|Errores de conexión/catálogo|
|`STORES`|`list[dict]` con `name`, `id`|Selector de Store|
|`PROGRESS`|`dict` de contadores|Indicadores|
|`FINISHED`|`dict` de contadores|Estado final|

Los contadores actuales son:

`found`, `exported`, `no_html`, `retried`, `errors`, `complete`.

### Eventos entrantes

`OutlookItemsEvents.OnItemAdd()` envía a la cola:

```
(entry_id, folder_path)
```

El consumidor recupera el correo con:

```
namespace.GetItemFromID(entry_id, store_id)
```

Contrato de seguridad COM: los objetos COM de Outlook deben permanecer en el hilo propietario de su inicialización COM. No se deben enviar objetos `MailItem`, `Folder`, `Items` o `Namespace` a la GUI ni a otros hilos. Para comunicación entre hilos, se envían identificadores y datos serializables.

Esto es especialmente importante si se extrae la infraestructura para compartirla con un Attachment Downloader.

## 7. Contrato de ciclo de vida

1. INITIALIZE
    
    Inicializa COM, crea el destino y abre o crea el Master Excel.
    
2. CONNECT
    
    Localiza el Store por `StoreID` y verifica su identidad.
    
3. DISCOVER
    
    Escanea la raíz y todas las subcarpetas; registra eventos.
    
4. MONITOR
    
    Bombea mensajes COM, consume la cola y ejecuta reconciliaciones cada 60 segundos.
    
5. STOP
    
    Recibe `stop_event` y sale del ciclo de monitoreo.
    
6. FINALIZE
    
    Libera los sinks, actualiza el estado del registro, guarda y cierra el workbook, libera referencias COM y ejecuta `CoUninitialize()`.
    

La secuencia es la que implementa el motor actual. La liberación y el cierre deben manejarse con cuidado: cerrar la GUI no equivale necesariamente a que el hilo COM haya terminado su trabajo.

## 8. Matriz de validación y observaciones técnicas

|Validación|Comportamiento observado|Evaluación|
|---|---|---|
|StoreID exacto|Se compara el ID completo|Implementado|
|Store alternativo|No existe fallback|Implementado|
|Revalidación del Store|Antes de cada reconciliación|Implementado|
|Escaneo recursivo|Recorre subcarpetas|Implementado|
|Eventos Outlook|`OnItemAdd` por carpeta|Implementado|
|Recuperación de eventos perdidos|Reconciliación periódica|Implementado|
|Identidad de correo|EntryID, Message-ID, fingerprint|Implementado|
|Persistencia|Excel con índice en memoria|Implementado|
|Guardado atómico|Temporal y `os.replace()`|Implementado|
|Cola de eventos|`queue.Queue()` sin límite|Riesgo de crecimiento|
|Deduplicación de eventos|Se resuelve al procesar contra el Master|No hay deduplicación previa en cola|
|Estado de escaneo por carpeta|Se registra `LAST SCANNED` al insertar, no se actualiza en cada escaneo|Incompleto|
|Cierre de GUI durante trabajo|Se destruye la GUI sin esperar la terminación del worker|Riesgo de cierre prematuro|
|Aislamiento de estados|Captura y exportación comparten `STATUS`|Acoplamiento|

### Observaciones que afectan la extracción

1. `known_ids` se carga desde Excel y se actualiza, pero no es la autoridad efectiva de deduplicación: la decisión se toma consultando `MasterExcel.get(email_id)`.
    
2. `OnItemAdd()` silencia excepciones. Esto evita interrumpir Outlook, pero puede ocultar fallos de notificación.
    
3. `NO_HTML` se considera terminal. Esa regla no debe trasladarse a un downloader de attachments.
    
4. `SENDERS` se reconstruye al cerrar, no después de cada correo.
    
5. El recorrido recursivo utiliza `GetFirst()` y `GetNext()`. No hay ordenamiento ni checkpoint individual de cada carpeta.
    
6. El libro Excel funciona como persistencia y como registro de auditoría, pero no es una cola transaccional de trabajos.
    

Estas observaciones no invalidan la versión que confirmaste como funcional; identifican límites que deben respetarse al reutilizarla.

## 9. Infraestructura que conviene extraer

PROPUESTA ARQUITECTÓNICA

No recomiendo convertir todo `HTMLDownloader` en una clase base gigantesca. Recomiendo extraer responsabilidades con contratos independientes:

|Componente propuesto|Responsabilidad exclusiva|
|---|---|
|`OutlookCatalog`|Descubrir Stores y devolver identificadores|
|`OutlookSession`|Inicializar COM y conectar al Store|
|`StoreGuard`|Garantizar el aislamiento por StoreID|
|`FolderScanner`|Descubrimiento recursivo de carpetas y correos|
|`OutlookEventMonitor`|Suscripciones y recepción de eventos|
|`ReconciliationService`|Reconciliación periódica|
|`EmailIdentityResolver`|Identidad del correo y del remitente|
|`EmailEnvelope`|Contrato normalizado de los metadatos|
|`EmailRegistry`|Interfaz de persistencia|
|`ExcelEmailRegistry`|Implementación Excel del registro|
|`OutputLayout`|Construcción configurable de rutas|
|`EmailProcessor`|Contrato para procesar un correo|
|`CaptureRuntime`|Coordinación del ciclo de vida|

### Interfaz conceptual entre infraestructura y procesador

El objetivo es que el motor no tenga que conocer si el consumidor exporta MHTML, descarga attachments o extrae información.

```
class EmailProcessor:    def process(self, email, context):        """        Receives one normalized email and its processing context.        Returns a processor-specific result.        """        raise NotImplementedError
```

El `EmailEnvelope` debería contener los metadatos normalizados y los identificadores de Outlook. Si el procesador necesita leer attachments o invocar métodos COM, deberá hacerlo en el hilo COM propietario, recuperando el correo mediante sus identificadores cuando corresponda.

No se debe pasar un objeto COM a otro hilo para facilitar la integración.

### Relación entre el HTML Downloader y el Attachment Downloader

SHARED OUTLOOK CAPTURE INFRASTRUCTURE

Store · Folder Discovery · Events · Reconciliation · Identity · Registry

HTML DOWNLOADER

PROCESSOR A

- HTML validation
    
- MHTML export
    
- `.mht` output
    
- HTML-specific status
    

ATTACHMENT DOWNLOADER

PROCESSOR B

- Attachment discovery
    
- Attachment metadata
    
- File extraction
    
- Attachment-specific status
    

INDEPENDENT OUTPUTS

Cada procesador controla sus propios archivos, registros y reglas.

Esto permite compartir el mecanismo de captura sin obligar a ambos downloaders a compartir el mismo registro de resultados o las mismas reglas de procesamiento.

## 10. Glosario obligatorio

|Término|Definición contractual|
|---|---|
|`STORE`|Buzón o almacén de Outlook|
|`STORE ID`|Identificador único utilizado para seleccionar y aislar el Store|
|`FOLDER`|Carpeta de Outlook|
|`ENTRY ID`|Identificador del elemento dentro de Outlook|
|`INTERNET MESSAGE ID`|Identificador del mensaje de Internet|
|`EMAIL ID`|Identificador interno calculado por el sistema|
|`RECONCILIATION`|Escaneo periódico para recuperar eventos perdidos|
|`EVENT SINK`|Receptor de eventos COM de Outlook|
|`EMAIL ENVELOPE`|Representación normalizada de los metadatos del correo|
|`REGISTRY`|Persistencia de identidad y trazabilidad|
|`PROCESSOR`|Componente que realiza el trabajo específico|
|`PROVIDER`|Implementación de una capacidad detrás de un contrato|
|`COM OWNER THREAD`|Hilo responsable de inicializar y utilizar los objetos COM|

## 11. Contrato de integración propuesto

Para que otro downloader pueda utilizar esta infraestructura, deberá cumplir lo siguiente:

1. Recibir el Store seleccionado y su `StoreID` exacto.
    
2. Respetar la propiedad del hilo COM.
    
3. Utilizar el mismo contrato de identidad para reconocer correos.
    
4. Aceptar notificaciones y reconciliaciones sin depender exclusivamente de los eventos.
    
5. No modificar, mover ni eliminar correos de Outlook.
    
6. Mantener separados los metadatos del correo y los resultados del procesador.
    
7. Tener persistencia y estados específicos para su propio trabajo.
    
8. Informar errores sin detener innecesariamente la captura de otros correos.
    

### Criterios de aceptación

- El Store seleccionado permanece aislado.
    
- Se recorren todas sus carpetas y subcarpetas.
    
- Un evento y una reconciliación no generan registros duplicados.
    
- Un correo puede identificarse aunque falte EntryID o Message-ID.
    
- La identidad del remitente se resuelve sin inventar dominios.
    
- Los objetos COM permanecen en su hilo propietario.
    
- La detención libera correctamente los recursos.
    
- Un fallo de un procesador no corrompe el registro compartido.
    
- Dos procesadores pueden consumir el mismo contrato sin compartir estados incompatibles.
    

## 12. Decisión arquitectónica

Mi recomendación es establecer un contrato común denominado:

# GASPAR OUTLOOK CAPTURE CORE

NOMBRE PROPUESTO · NO IMPLEMENTADO

Propósito: infraestructura común para descubrir, identificar, monitorear y entregar correos de Outlook Classic.

No será propietario de:

- Exportación MHTML.
    
- Descarga de attachments.
    
- Extracción de hyperlinks.
    
- Clasificación jurídica.
    
- Reglas de negocio de cada downloader.
    

Será propietario de:

- Conexión y aislamiento del Store.
    
- Descubrimiento recursivo.
    
- Eventos y reconciliación.
    
- Identidad del correo y remitente.
    
- Metadatos normalizados.
    
- Ciclo de vida de captura.
    

### Estado de la extracción

|Entregable|Estado|
|---|---|
|Arquitectura actual|Extraída|
|Contratos de entrada y salida|Definidos|
|Contratos de comunicación|Definidos|
|Estados y ciclo de vida|Documentados|
|Riesgos y limitaciones|Identificados|
|Arquitectura modular futura|Propuesta|
|Código independiente del Core|No implementado|
|Pruebas de conformidad|Pendientes|

Nota sobre el skill: `TECHNICAL CONTRACT ARCHITECT` no aparece entre los skills instalados disponibles en esta sesión. Apliqué el enfoque de arquitectura contractual y las reglas de documentación técnica de GASPAR Agent MD recuperadas de tu Library.

Gaspar_Agent_MD_v1.0.6_Alpha.md

Mi recomendación final: congelar esta extracción como la especificación de referencia antes de escribir el Core. Así, `HTML_DOWNLOADER.py` conserva su funcionamiento actual y `OUTLOOK_ATTACHMENT_DOWNLOADER.py` puede adoptar la misma infraestructura sin replicar ni divergir en la lógica de Outlook.