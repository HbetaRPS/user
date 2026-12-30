# EMAIL-LOOKUP 2.0.3 - Manual de Usuario

## 1. Propósito

EMAIL-LOOKUP busca correos en Outlook, descarga adjuntos seleccionados y organiza los resultados en archivos, reportes y documentos maestros.

La versión 2.0.3 conserva el procesamiento individual existente y añade una etapa final para generar:

- Maestro Excel
- Maestro PDF
- Maestro Markdown
- Tres campos adicionales en la hoja `EMAIL SEARCH QUEUE`

## 2. Requisitos

- Windows
- Outlook Classic configurado en el equipo
- Python 3.10 o posterior
- Dependencias:
  - `tksheet==7.6.0`
  - `openpyxl`
  - `pywin32`
  - `pypdf`

## 3. Inicio

Ejecute:

```powershell
py -3.13 "EMAIL-LOOKUP - (2.0.3).py"
```

También puede iniciar el programa desde el Explorador de Windows mediante doble clic si Windows tiene asociado `.py` a Python.

La interfaz carga automáticamente la última carpeta de salida utilizada. La última configuración se guarda en el archivo de ajustes correspondiente al programa.

## 4. Configuración de búsqueda

### Lista de remitentes

Seleccione o introduzca los remitentes que desea buscar en Outlook. Cada remitente debe utilizarse en una fila independiente de la cola.

La aplicación permite configurar:

- Sender o remitente
- FROM DATE
- TO DATE

Las fechas individuales pueden utilizarse para limitar la búsqueda de cada remitente.

### Filtro global

El filtro global aplica una fecha inicial y una fecha final a la ejecución completa.

- Si no selecciona fecha inicial, no existe límite inferior.
- Si no selecciona fecha final, no existe límite superior.
- No puede elegir una fecha inicial posterior a la fecha final.

### Store de Outlook

Seleccione el buzón o Store de Outlook que desea procesar. La búsqueda recorre las carpetas disponibles según la selección realizada.

### Opciones

- **Download Attachments**: descarga los adjuntos encontrados.
- **Download MDs**: genera exportaciones Markdown individuales.

Ambas opciones pueden activarse o desactivarse independientemente.

## 5. Ejecución

1. Seleccione la carpeta de salida.
2. Configure los remitentes y filtros.
3. Seleccione el Store de Outlook.
4. Confirme las opciones de descarga.
5. Pulse **START DOWNLOAD**.

Durante la ejecución puede utilizar el botón de detención disponible en la interfaz. Las operaciones ya completadas no deben eliminarse automáticamente.

## 6. Carpeta de salida

Los resultados se organizan bajo la carpeta seleccionada:

```text
<carpeta seleccionada>/
├── Domains/
│   └── <dominio>/
│       └── <remitente>/
├── Correos MDs/
├── Excels Con metadata/
├── PDFs merge/
├── Maestro/
└── MASTER_ATTACHMENT_REPORT_YYYYMMDD_HHMMSS.xlsx
```

También se utiliza el archivo SQLite interno:

```text
.EMAIL-LOOKUP-MANIFEST.sqlite3
```

Este archivo mantiene el inventario de adjuntos y su estado dentro de la ejecución.

## 7. Archivos generados

### Lista Domain Rosetta

En **Contactos, opciones y actividad > Domain Rosetta**, pegue desde una hoja de cálculo las dos columnas `List A` y `List Match`, y pulse **Guardar lista**. `List A` contiene el dominio del remitente y `List Match` el texto que se mostrará como traducción. La lista se conserva en `settings/domain_rosetta.json`.

Los Excel metadata incluyen la columna `DOMAIN ROSETTA`; se completa con `List Match` cuando el dominio del remitente coincide con `List A`. El dominio se compara sin distinguir mayúsculas y minúsculas y sin exigir el prefijo `@`. `RECEIVED DATE` se guarda como texto literal `MM/DD/YYYY`, sin componente de hora. `TIME` se guarda aparte, como texto, y ambos valores provienen del mismo `ReceivedTime` de Outlook.

### Adjuntos originales

Los adjuntos exitosos se almacenan bajo:

```text
Domains/<dominio>/<remitente>/
```

Los nombres se conservan cuando no existe una colisión. Si el nombre ya existe, se asigna una variante única.

### Copias Excel con metadatos

Las copias procesadas se guardan en:

```text
Excels Con metadata/
```

El Excel original no se sustituye ni se elimina.

### ZIP individuales

Cada ZIP generado para los PDFs de un correo se guarda junto a los adjuntos del remitente:

```text
Domains/<dominio>/<remitente>/<nombre>.zip
```

Los ZIP no se guardan dentro de `PDFs merge/`.

### PDF individual combinado

El PDF combinado de cada correo se guarda en:

```text
PDFs merge/
```

### Markdown individual

Si la opción está activada, los archivos Markdown individuales se generan en:

```text
Correos MDs/
```

## 8. Maestros finales

La consolidación final comienza después de completar la búsqueda, la descarga, las recuperaciones y las exportaciones individuales.

Los maestros se generan en:

```text
Maestro/
```

Nombres:

```text
maestro-<rango-fechas>-<timestamp>.xlsx
maestro-<rango-fechas>-<timestamp>.pdf
maestro-<rango-fechas>-<timestamp>.md
```

### Maestro Excel

El maestro Excel considera los archivos Excel exitosos descargados o sus copias enriquecidas con metadatos.

El archivo tiene una sola pestaña (`CONSOLIDATED`). La columna A se llama `Read` y numera consecutivamente las filas con datos desde 1. Se detecta la fila con mayor cantidad de encabezados originales en las primeras filas, para omitir títulos de documentos que no son encabezados de columna. Las columnas originales aparecen después de `Read`, en el orden de su primera aparición, y sus datos se apilan uno debajo de otro bajo un encabezado común. Las cinco columnas de metadatos (`SUBJECT`, `SENDER`, `RECEIVED DATE`, `TIME`, `SENDER DOMAIN`) van al final de las columnas amarillas; `TIME` contiene la hora de recepción. Las columnas de trazabilidad (`SOURCE FILE`, `SOURCE SHEET`, `SOURCE ROW`, `SOURCE ATTACHMENT` y `SOURCE EMAIL`) quedan después. Las columnas originales y de metadatos se relacionan por el nombre de encabezado, no por su posición; los nombres equivalentes por formato (por ejemplo, mayúsculas, espacios o signos) se agrupan. Sus encabezados se destacan en amarillo con letra negra.

Las primeras columnas identifican el archivo, la hoja y la fila de origen, además del adjunto y el correo. Así se pueden rastrear los datos sin dividir el maestro en pestañas adicionales.

### Maestro PDF

El maestro PDF incluye todos los PDFs originales exitosos y válidos encontrados durante la ejecución.

El documento:

- Se ordena por fecha de recepción, de más antigua a más reciente.
- Conserva el orden de los adjuntos dentro de cada correo.
- Incluye todas las páginas válidas.
- No utiliza ZIP como fuente.
- No reemplaza los PDFs combinados individuales.

### Maestro Markdown

El maestro Markdown:

- Recopila los archivos Markdown individuales generados.
- Conserva el contenido completo y los metadatos YAML.
- Utiliza orden cronológico determinista.
- Evita entradas duplicadas.
- Conserva el separador visual establecido.

## 9. Reporte maestro

El reporte `MASTER_ATTACHMENT_REPORT_YYYYMMDD_HHMMSS.xlsx` se escribe directamente en la carpeta de salida seleccionada.

Hojas principales:

- `ATTACHMENTS`
- `EMAIL SEARCH QUEUE`
- `ERRORS`
- `EMAIL EXPORTS`
- `EMAILS FOUND`
- `MASTER FILES`
- `MASTER CONSOLIDATION`

### Fecha y rango en EMAIL SEARCH QUEUE

La hoja `EMAIL SEARCH QUEUE` contiene las siguientes columnas:

- `SEARCH DATE`
- `DATE RANGE START`
- `DATE RANGE END`

`SEARCH DATE` es la fecha del sistema escrita como texto con formato `MM/DD/YYYY`. Es la misma para todas las filas de la ejecución.

`DATE RANGE START` y `DATE RANGE END` muestran las fechas globales seleccionadas. Cuando no existe una fecha límite, la celda permanece vacía.

## 10. Recuperación

El programa conserva mecanismos de recuperación independientes para:

- Descargas de adjuntos
- ZIP PDF
- PDF combinado
- Copia Excel con metadatos
- Reportes
- Markdown
- Procesos maestros finales

Un fallo no debe impedir que las demás operaciones continúen.

Los errores pueden consultarse en:

- Hoja `ERRORS`
- Hoja `MASTER CONSOLIDATION`
- Archivo de registro `EMAIL-LOOKUP.log`

## 11. Duplicados

Los correos duplicados se controlan mediante la identidad disponible de Outlook.

Un adjunto o mensaje no se trata como un documento nuevo solamente porque fue encontrado desde otra carpeta. Los archivos legítimamente separados conservan su propia identidad.

## 12. Resultados exitosos

Un resultado maestro se registra como exitoso solamente si:

- El archivo existe
- El archivo no está vacío
- El archivo puede abrirse o validarse según su formato
- Las cantidades esperadas pueden comprobarse cuando aplica

## 13. Limitaciones conocidas

- La generación completa de maestros debe verificarse con datos reales de Outlook.
- Los formatos Excel menos comunes pueden requerir una aplicación Excel real o un motor específico para su lectura.
- Las aplicaciones de validación offline no sustituyen una prueba con Outlook COM.
- Un correo sin adjuntos puede aparecer en los inventarios, pero no genera adjuntos ni exportaciones individuales.
- Los procesos de recuperación conservan los resultados existentes y no deben destruir archivos originales válidos.

## 14. Solución básica de problemas

### Outlook no responde

- Confirme que Outlook está abierto.
- Confirme que Outlook permite la automatización COM.
- Confirme que el Store seleccionado sigue disponible.

### Falta un adjunto

Revise:

- Hoja `ATTACHMENTS`
- Hoja `ERRORS`
- Estado en SQLite
- Carpeta `Domains/<dominio>/<remitente>/`

### Falta un ZIP, PDF o Excel

Revise la hoja `MASTER CONSOLIDATION` y la hoja `ERRORS`. Las operaciones están aisladas, por lo que una puede fallar sin invalidar las demás.

### Falta un maestro

Confirme que existen entradas válidas y revise el diagnóstico de la operación correspondiente. Un maestro no se declara exitoso si no existe y no pasa la validación.
