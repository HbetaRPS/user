# HANDOFF TÉCNICO — REDISEÑO DEL GUI RESA

## Supervisión independiente de los ciclos de procesamiento

**PROYECTO:** RESA — Automated Email Processing Pipeline  
**ARCHIVO DE TRABAJO:** `RESA_PIPELINE_FIXED(2).zip`  
**OBJETIVO:** Rediseñar `RESA_GUI.py` para supervisar visualmente cada componente del pipeline de manera independiente.  
**PRIORIDAD:** Visibilidad operativa, detección de bloqueos, trazabilidad y control seguro de los componentes.

---

# 1. MISIÓN

Analiza el ZIP completo y desarrolla una nueva versión de `RESA_GUI.py`.

No quiero simplemente una interfaz con indicadores generales.

Quiero poder abrir el GUI y ver claramente:

- Qué programas están ejecutándose.
    
- Qué programas están esperando trabajo.
    
- Qué programas están procesando un trabajo.
    
- Qué programas llevan demasiado tiempo sin avanzar.
    
- Qué programas están fallando.
    
- Cuáles están terminando trabajos correctamente.
    
- Cuáles están ejecutándose, pero no están produciendo resultados.
    

La interfaz debe permitir identificar rápidamente dónde se encuentra detenido el pipeline.

**La unidad de supervisión debe ser cada componente individual, no solamente el pipeline completo.**

# 2. ESTRUCTURA DEL GUI

Crear una interfaz con navegación por pestañas.

## TAB 1 — OVERVIEW

Panel principal de supervisión.

Debe mostrar:

- Estado general del pipeline.
    
- Estado individual de cada componente.
    
- Total de correos detectados.
    
- Total de correos registrados.
    
- Trabajos pendientes.
    
- Trabajos completados.
    
- Trabajos fallidos.
    
- Última actividad.
    
- Último procesamiento exitoso.
    
- Tiempo de ejecución.
    
- Alertas y errores recientes.
    

Mostrar tarjetas independientes para:

1. EMAIL LISTENER
    
2. HTML DOWNLOADER
    
3. ROSETTA
    
4. ATTACHMENT DOWNLOADER
    

También mostrar el estado del Supervisor y de SQLite.

## TAB 2 — EMAIL LISTENER

Supervisar `RESA_EMAIL_LISTENER.py`.

Mostrar:

- Estado del Listener.
    
- Conexión con Outlook.
    
- Store seleccionado.
    
- Folder seleccionado.
    
- Último escaneo.
    
- Próximo escaneo.
    
- Cantidad de correos encontrados.
    
- Cantidad de correos registrados.
    
- Duplicados detectados.
    
- Último cursor.
    
- Duración del último ciclo.
    
- Errores.
    
- Última actividad.
    

Debe permitir identificar si Outlook dejó de responder o si el Listener continúa ejecutándose sin descubrir nuevos correos.

## TAB 3 — HTML DOWNLOADER

Supervisar `RESA_HTML_WORKER.py`.

Mostrar:

- Estado del Worker.
    
- Job actual.
    
- Email que está procesando.
    
- Subject del correo.
    
- Received Time.
    
- Tiempo transcurrido del trabajo.
    
- Total procesados.
    
- Total exitosos.
    
- Total fallidos.
    
- Jobs pendientes.
    
- Último archivo MHTML generado.
    
- Último éxito.
    
- Último error.
    

Debe ser posible distinguir entre un Worker esperando correos y uno atascado procesando un correo.

## TAB 4 — ROSETTA

Supervisar `RESA_ROSETTA_WORKER.py`.

Mostrar:

- Estado del Worker.
    
- Job actual.
    
- Email actual.
    
- Subject.
    
- Received Time.
    
- MHTML que está procesando.
    
- Estado de Excel.
    
- Workbook utilizado.
    
- Última escritura exitosa.
    
- Filas registradas.
    
- Hyperlinks extraídos.
    
- Trabajos completados.
    
- Trabajos fallidos.
    
- Trabajos pendientes.
    
- Duración de procesamiento.
    
- Último error.
    

Debe ser evidente cuando Rosetta está activo, pero no consigue escribir resultados en Excel.

**IMPORTANTE:** Rosetta debe seguir ejecutándose secuencialmente. El GUI no debe crear instancias adicionales del Worker.

## TAB 5 — ATTACHMENT DOWNLOADER

Supervisar `RESA_DOCUMENT_WORKER.py`.

Mostrar:

- Estado del Worker.
    
- Job actual.
    
- URL actual.
    
- Documento que intenta descargar.
    
- Caso asociado.
    
- Estado de Chrome.
    
- Tiempo transcurrido.
    
- Detección automática de descarga.
    
- Estado del fallback manual.
    
- Último archivo descargado.
    
- Tamaño del último archivo.
    
- Total de documentos descargados.
    
- Total fallidos.
    
- Total pendientes.
    
- Último éxito.
    
- Último error.
    

Debe distinguir entre:

- Buscando documentos.
    
- Abriendo una URL.
    
- Esperando una descarga.
    
- Descargando.
    
- Verificando el archivo.
    
- Descarga completada.
    
- Descarga fallida.
    
- Atascado.
    

**IMPORTANTE:** Debe conservarse la ejecución secuencial del Document Worker y evitar sesiones simultáneas de Chrome.

## TAB 6 — LOGS

Crear un panel centralizado de registros.

Debe permitir:

- Ver logs de todos los componentes.
    
- Filtrar por componente.
    
- Filtrar por nivel: INFO, WARNING, ERROR y CRITICAL.
    
- Mostrar fecha y hora.
    
- Mostrar el mensaje completo.
    
- Identificar el Job relacionado.
    
- Actualizar los registros automáticamente.
    

No ocultar errores ni convertir excepciones en mensajes genéricos.

# 3. INDICADORES DE SALUD

Cada componente debe tener un estado operativo independiente.

Estados propuestos:

|Estado|Significado|
|---|---|
|STOPPED|Componente detenido|
|STARTING|Inicializando|
|WORKING|Procesando activamente|
|WAITING|Esperando trabajo|
|SLOW|Trabajo excede el tiempo esperado|
|STALLED|Sin progreso durante el límite establecido|
|DEGRADED|Funciona parcialmente|
|ERROR|Error de ejecución|
|STOPPING|Deteniéndose|

No determinar el estado únicamente mediante `thread.is_alive()`.

Utilizar información real del componente:

- Heartbeat.
    
- Última actividad.
    
- Inicio del Job.
    
- Finalización del Job.
    
- Último éxito.
    
- Último error.
    
- Cambios en contadores.
    
- Estado de la cola SQLite.
    

Diferenciar correctamente:

1. Un Worker que no tiene trabajo y está esperando.
    
2. Un Worker que está trabajando normalmente.
    
3. Un Worker que lleva demasiado tiempo procesando.
    
4. Un Worker que terminó, pero no produjo el resultado esperado.
    
5. Un Worker que dejó de responder.
    

Los límites de tiempo deben ser configurables y no deben producir falsos positivos durante operaciones legítimas de Outlook, Excel o Chrome.

# 4. CONTROLES INDEPENDIENTES

Cada pestaña debe tener controles para:

- START
    
- STOP
    
- RESTART
    

Estos controles deben operar sobre el componente correspondiente mediante el Supervisor.

No crear ni iniciar Workers directamente desde el GUI.

El Supervisor debe conservar la responsabilidad sobre:

- Instanciación.
    
- Ciclo de vida.
    
- Threads.
    
- Shutdown.
    
- Reinicios.
    
- Estado de los componentes.
    

También debe existir un control general:

- START PIPELINE
    
- STOP PIPELINE
    

El inicio general debe respetar las dependencias y el orden seguro de inicialización.

El apagado debe coordinarse para no perder trabajos ni interrumpir operaciones críticas innecesariamente.

Antes de permitir el reinicio de un componente, comprobar que su instancia anterior terminó realmente.

**Nunca crear dos instancias del mismo componente.**

# 5. INTEGRACIÓN CON EL SUPERVISOR

Antes de modificar el GUI, auditar:

- `RESA_SUPERVISOR.py`
    
- `RESA_CONFIG.py`
    
- `RESA_PIPELINE_CORE.py`
    
- `RESA_EMAIL_LISTENER.py`
    
- `RESA_OUTLOOK_PROVIDER.py`
    
- `RESA_HTML_WORKER.py`
    
- `RESA_ROSETTA_WORKER.py`
    
- `RESA_DOCUMENT_WORKER.py`
    

Determinar qué información expone cada módulo y qué información falta.

Si el Supervisor necesita modificaciones, implementar una API coherente para:

- Obtener estado global.
    
- Obtener estado por componente.
    
- Obtener estadísticas.
    
- Obtener Job actual.
    
- Obtener último heartbeat.
    
- Obtener última actividad.
    
- Obtener último éxito.
    
- Obtener último error.
    
- Iniciar un componente.
    
- Detener un componente.
    
- Reiniciar un componente.
    
- Obtener contadores de SQLite.
    

No inventar métodos sin actualizar todos sus consumidores.

El GUI debe recibir datos reales y actualizados.

No utilizar valores ficticios ni contadores simulados.

# 6. ESTADÍSTICAS Y RESULTADOS

Los contadores deben reflejar el estado real del sistema.

Por cada componente mostrar, cuando los datos estén disponibles:

- PROCESSED
    
- SUCCESSFUL
    
- FAILED
    
- PENDING
    
- CURRENT JOB
    
- LAST ACTIVITY
    
- LAST SUCCESS
    
- LAST ERROR
    
- CYCLE DURATION
    
- OUTPUT COUNT
    

Los contadores deben actualizarse periódicamente sin bloquear la interfaz.

El GUI no debe abrir conexiones COM adicionales a Outlook ni crear conexiones adicionales a Excel para obtener estadísticas.

Utilizar el Core y los mecanismos de supervisión existentes.

Si alguna métrica no puede obtenerse con la arquitectura actual, identificarlo y documentar qué modificación es necesaria para exponerla correctamente.

# 7. DISEÑO VISUAL

Utilizar CustomTkinter.

Seguir el estándar visual GASPAR OS:

- Fuente Segoe UI.
    
- Interfaz compacta y organizada.
    
- Paneles redondeados.
    
- Separadores claros.
    
- Etiquetas visibles en MAYÚSCULAS.
    
- Colores explícitos para modo claro y oscuro.
    
- Selector persistente LIGHT / DARK / SYSTEM.
    
- Color principal `#245A81`.
    
- Color secundario `#193F5C`.
    
- Separador visual `|`.
    

El encabezado debe incluir:

- RESA PIPELINE.
    
- Estado general.
    
- Selector de apariencia.
    

Los botones principales deben estar organizados horizontalmente.

Las pestañas deben ser independientes y fáciles de identificar.

No sobrecargar el Overview con toda la información de los demás paneles. Cada componente debe tener su propia pestaña detallada.

No crear fuentes CTkFont antes de inicializar la ventana raíz.

# 8. ARQUITECTURA Y SEGURIDAD

El GUI debe ser una capa de presentación y control.

No debe:

- Ejecutar directamente lógica de procesamiento.
    
- Crear instancias duplicadas de workers.
    
- Manipular directamente los estados de SQLite.
    
- Abrir sesiones adicionales de Outlook COM.
    
- Abrir sesiones adicionales de Excel COM.
    
- Iniciar Chrome por su cuenta.
    
- Marcar trabajos como completados.
    
- Alterar el cursor del Listener.
    

Toda operación debe pasar por el Supervisor o por la API correspondiente.

No eliminar ni reinicializar `resa_pipeline.db`.

No borrar trabajos pendientes.

No alterar las colas existentes para facilitar la interfaz.

Mantener compatibilidad con la configuración actual.

# 9. PLAN DE IMPLEMENTACIÓN

### FASE 1 — INVENTARIO

Extraer el ZIP y revisar todos los archivos.

Identificar las versiones reales y las dependencias.

No asumir que los contratos coinciden con versiones anteriores.

### FASE 2 — AUDITORÍA DEL GUI Y SUPERVISOR

Identificar qué información está disponible y qué información falta.

Revisar especialmente los problemas anteriores de estadísticas que aparecían en cero aunque los Workers estaban procesando.

### FASE 3 — API DE SUPERVISIÓN

Implementar los mecanismos necesarios en el Supervisor y, cuando corresponda, en los Workers y Core.

Mantener compatibilidad con el pipeline existente.

### FASE 4 — REDISEÑO DEL GUI

Crear `RESA_GUI.py` completo con las seis pestañas descritas.

No entregar métodos sueltos ni instrucciones para reemplazar partes manualmente.

### FASE 5 — VALIDACIÓN

Comprobar:

1. Imports.
    
2. Inicialización del GUI.
    
3. Inicialización del Supervisor.
    
4. START PIPELINE.
    
5. STOP PIPELINE.
    
6. START individual.
    
7. STOP individual.
    
8. RESTART individual.
    
9. Actualización de estadísticas.
    
10. Estados de salud.
    
11. Detección de errores.
    
12. Detección de inactividad.
    
13. Actualización de logs.
    
14. Ausencia de instancias duplicadas.
    
15. Shutdown seguro.
    

Cuando Outlook, Excel o Chrome no estén disponibles, utilizar mocks para validar contratos y documentar claramente las pruebas simuladas.

No afirmar que se ejecutó una prueba real si solamente se utilizó un mock.

### FASE 6 — ENTREGA

Entregar el proyecto completo y coherente.

Entregables:

1. `RESA_GUI.py` actualizado.
    
2. `RESA_SUPERVISOR.py` actualizado, si fue necesario.
    
3. Cualquier otro módulo modificado para exponer métricas o estados.
    
4. `RESA_PIPELINE_FIXED_GUI.zip`.
    
5. `RESA_GUI_IMPLEMENTATION_REPORT.md`.
    
6. `RESA_TEST_REPORT.md`.
    
7. `CHANGELOG.md`.
    

El ZIP debe incluir todos los archivos necesarios para ejecutar el proyecto, no solamente los archivos modificados.

# 10. CRITERIOS DE ACEPTACIÓN

- Cada componente tiene su propia pestaña.
    
- El Overview refleja el estado real.
    
- Se identifica el Job actual.
    
- Se muestran estadísticas reales.
    
- Se identifica cuándo un componente está esperando.
    
- Se detectan trabajos lentos.
    
- Se detectan componentes atascados.
    
- Se distinguen errores de falta de trabajo.
    
- START/STOP/RESTART funcionan individualmente.
    
- START/STOP global funcionan.
    
- No se crean Workers duplicados.
    
- Rosetta sigue siendo secuencial.
    
- Document Worker sigue siendo secuencial.
    
- Los logs se pueden filtrar.
    
- La interfaz no se bloquea durante el procesamiento.
    
- No se altera la base de datos existente.
    
- No se pierde funcionalidad del pipeline.
    
- Todos los cambios están documentados.
    

# 11. INSTRUCCIÓN FINAL

No quiero un GUI que simplemente diga que los programas están ejecutándose.

Quiero un centro de supervisión que me permita saber qué está haciendo cada programa, cuánto lleva trabajando, qué resultados está produciendo y dónde se encuentra el problema cuando algo deja de funcionar.

**El objetivo es poder identificar visualmente si el problema está en Listener, HTML Downloader, Rosetta o Attachment Downloader, sin tener que investigar manualmente todos los archivos de log.**

Analiza primero el ZIP completo, adapta la interfaz a los contratos reales del proyecto y entrega una implementación completa, integrada y validada.

No simplifiques la arquitectura para facilitar el diseño del GUI.

**La estabilidad y la integridad del pipeline tienen prioridad sobre la apariencia.**