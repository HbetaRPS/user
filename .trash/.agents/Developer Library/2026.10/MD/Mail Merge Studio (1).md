


# 1. Estructura del Project Data Folder

Este sería el formato base del proyecto, conservando tus nombres originales:

## Nombre_del_Proyecto/

Pdf/

Documentos PDF del proyecto.

Reporte/

Copias de los Excel originales, convertidas a valores y con formato preservado. Un archivo por lote y timestamp.

Project_template.docx

Template de Word utilizado por el proyecto, susceptible de cambiar según el tipo de documento.

Project_template.xlsx

Libro principal de trabajo, con los datos acumulados del proyecto.

Backup/

Copias del libro principal antes de cada modificación de un proyecto existente.

Balance/

Carpeta reservada para el contenido que definas posteriormente.

Docx/

Documentos Word generados o procesados.

La carpeta `Project Folder` que compartiste sería la plantilla de origen. El programa crearía una copia independiente en la ubicación que selecciones, renombrando la carpeta raíz y los archivos correspondientes sin alterar el template original.

# 2. Los dos botones de Excel

## Create new mail merge from template

Proyecto nuevo

Crea un proyecto desde cero utilizando la estructura original.

1.  Seleccionar la carpeta root de destino, donde se crea el project folder y se asigna el nombre del proyecto al folder y el xlsx.
    
2. Crear una copia del Excel abierto y activo dentro de `Reporte`,convirtiendo las fórmulas en sus valores visibles y conservando el formato de las celdas. De esta copia se extraerán los datos
    
3. Copiar la estructura completa del template al nuevo directorio. Con Formulas y formato
    
4. Renombrar el libro recien creado, ahora considerado el principal y la hoja de trabajo según las reglas definidas.
    
    
5. Importar la información seleccionada al libro principal, actualizar la columna configurada y otros datos que deban ser actualizados.
    
6. Validar que el proyecto esté completo y abrir el Excel principal solamente al finalizar.
    

## Create from project

Proyecto existente

Incorpora un lote nuevo al proyecto sin eliminar ni sustituir los datos anteriores.

1. Seleccionar el Excel principal de un proyecto existente.
    
2. Seleccionar el Excel de origen que contiene el lote nuevo.
    
3. Crear primero una copia de seguridad del libro principal en `Backup`, con nombre original y timestamp.
    
4. Generar un nuevo reporte del lote en `Reporte`, sin reemplazar los reportes anteriores.
    
5. Encontrar la última fila ocupada de la columna configurada y determinar la siguiente fila disponible.
    
6. Importar y anexar los nuevos datos, aplicar el formato y validar los resultados.
    
7. Abrir el libro principal únicamente después de completar correctamente el proceso.
    

## 3. Reglas críticas para que el sistema sea confiable

Estas son las reglas que recomiendo convertir en requisitos obligatorios.

|Regla|Comportamiento|
|---|---|
|Integridad del template|Nunca modificar la plantilla original.|
|Backup previo|En proyectos existentes, respaldar el XLSX antes de cualquier escritura.|
|Acumulación|Añadir los registros nuevos a partir de la siguiente fila disponible, sin sobrescribir los anteriores.|
|Reportes históricos|Cada lote produce su propio reporte con fecha y hora.|
|Valores de Excel|Copiar resultados calculados, no las fórmulas originales, cuando se solicite Batch Copy as text.|
|Formato|Conservar el formato visual de las celdas y aplicar el formato correspondiente a las nuevas filas.|
|Apertura final|No mostrar el libro principal hasta que haya terminado el procesamiento y la validación.|
|Recuperación ante errores|Si falla una etapa, conservar el original, mantener el backup y no presentar el proyecto como completado.|
|Trazabilidad|Registrar el nombre del script o macro, el lote procesado, las rutas y el resultado de la operación.|

Importante: para el reporte, Excel debe tener disponibles los resultados calculados de las fórmulas. Si el libro de origen tiene fórmulas sin resultados almacenados o necesita actualizar datos externos, habrá que definir cómo recalcularlo antes de crear la copia.

También conviene utilizar una escritura transaccional: procesar sobre una copia temporal, validar el resultado y sustituir el libro principal solamente cuando todo esté correcto. Esto reduce el riesgo de dejar el proyecto parcialmente actualizado.

# 4. Cómo nombrar los archivos

Propongo este esquema para evitar colisiones y conservar el historial:

REPORTE

`OCR_PDF_MAESTRO_2026-10-29-085311.xlsx`

BACKUP

`Project_template_2026-10-29-085311.xlsx`

Ejemplos ilustrativos: fecha y hora del momento de creación del archivo, usando un formato ordenable. El nombre definitivo dependerá del archivo de origen y del nombre del proyecto.

Usaría `YYYY-MM-DD-HHMMSS` para que los archivos se ordenen cronológicamente. Si se procesa más de un lote en el mismo segundo, el programa deberá garantizar nombres únicos, sin reemplazar archivos existentes.

# 5. Decisiones que faltan antes de programar

La arquitectura general está definida. Lo que falta es especificar los mapeos entre los libros y las reglas de las columnas. No conviene inventarlos porque determinarán qué datos terminan en cada proyecto.

## Especificación inicial

Puedes seleccionar las opciones conocidas y dejar sin completar lo que todavía esté por definir.

1. ¿Dónde estarán los botones?

VBA dentro de Excel — botones en la cinta o en una hoja.

Programa Python con interfaz propia y acceso a Excel.

Híbrido: botones en Excel que ejecutan el motor Python.

2. ¿De dónde se obtiene el Excel original?

Del libro activo en Excel.

Mediante un selector de archivos.

Ambos métodos, según el botón.

3. ¿Cómo se determina el nombre de la hoja?

Igual al nombre del proyecto.

Un nombre fijo que definirás.

Se conserva o deriva del Excel de origen.

El usuario lo escribe al crear el proyecto.

4. ¿Qué columna determina la última fila ocupada?

CASO ID.

Una columna que se configurará por proyecto.

La última fila con datos de cualquier columna relevante.

5. ¿Qué debe contener el reporte?

Valores calculados y formato visual, sin fórmulas.

Todo convertido a texto literal, conservando el formato visual tanto como sea posible.

Valores calculados y una normalización adicional de tipos según las reglas del proyecto.

6. ¿Cuándo crear un backup?

Antes de cada ejecución de «Create from project».

Antes de cada escritura que modifique el libro principal.

7. ¿Cómo se tratará el template Word?

Copiarlo al proyecto y permitir seleccionar o cambiarlo posteriormente.

Mantener siempre el mismo template Word en cada proyecto.

Permitir elegir el template Word durante la creación.

8. Mapeo de datos

Especifica, si ya lo sabes, qué hoja y columnas del Excel original se copian a qué hoja y columnas del XLSX del proyecto.

9. Columna que debe editarse o actualizarse

Confirmar especificación inicial

Mi recomendación es mantener separados el motor de importación, el administrador de carpetas y backups y el procesador de mail merge. Así podrás cambiar el formato del Word o las columnas de un proyecto sin tener que rehacer todo el sistema.

La prioridad de la primera versión debe ser garantizar la integridad del Excel principal, la acumulación correcta de lotes y la trazabilidad. Una vez definidos los mapeos, podemos implementar los dos botones sobre esa base.