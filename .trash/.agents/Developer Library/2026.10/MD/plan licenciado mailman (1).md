Perfecto. Entonces vamos a tratarlo como un proyecto nuevo, no como una modificación de los tres scripts anteriores. No necesitamos quedar atados a su estructura ni a sus limitaciones.

Voy a diseñarlo con libertad, pero respetando el flujo que ya definimos:

## RESA — Event-Driven Email Processing System

La idea central será sencilla: cada email que llega entra al sistema y avanza automáticamente por las etapas que le corresponden, sin esperar a que termine un ciclo general.

```
OUTLOOK CLASSIC
      │
      ▼
 EMAIL LISTENER
      │
      ▼
   HTML WORKER ───────► HTML / MHTML
      │
      ▼
   HTML QUEUE
      │
      ▼
 ROSETTA WORKER ──────► EXCEL
      │
      ▼
 DOCUMENT QUEUE
      │
      ▼
 DOWNLOAD WORKER ────► PDF / DOCUMENTS
      │
      ▼
   COMPLETED
```

### Decisiones de implementación

|Componente|Responsabilidad|
|---|---|
|Email Listener|Detectar emails nuevos continuamente en Outlook Classic.|
|HTML Worker|Descargar y verificar el HTML/MHTML de cada email.|
|Rosetta Worker|Procesar los emails en orden, con un solo acceso de escritura al Excel.|
|Download Worker|Descargar documentos de la cola, con una sola sesión de Chrome a la vez.|
|SQLite Core|Mantener el estado individual de cada email, colas, intentos y recuperación.|
|Supervisor|Iniciar, vigilar y recuperar los workers.|

### Reglas que voy a aplicar

- Independencia: cada email tendrá su propio progreso; uno fallido no detendrá los demás.
    
- Secuencialidad selectiva: Rosetta y el descargador de documentos tendrán un solo worker cada uno.
    
- Persistencia: cerrar o reiniciar Windows no debe perder el trabajo pendiente.
    
- Idempotencia: el sistema debe reconocer lo que ya se procesó y evitar duplicados.
    
- Recuperación: los trabajos interrumpidos se recuperarán sin comenzar todo desde cero.
    
- Separación: el core será reutilizable y no dependerá de Outlook, Excel ni Chrome.
    
- Trazabilidad: logs y registros identificarán el script responsable y el email correspondiente.
    

Mi propuesta es construirlo como un conjunto de módulos pequeños, no como un script gigantesco. Cada pieza podrá ejecutarse y probarse independientemente, y un lanzador principal coordinará todo.

Voy a asumir que queremos reemplazar también la implementación interna de los tres programas, conservando sus objetivos funcionales, y no simplemente envolver los scripts antiguos. Eso nos permitirá crear una arquitectura coherente desde el principio.