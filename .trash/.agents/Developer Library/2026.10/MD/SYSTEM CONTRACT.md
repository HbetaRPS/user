

\# Integración al SYSTEM CONTRACT



\## Regla universal n.º 1 — Escritura autorizada y preservación de datos



1\. Cada worker solo podrá escribir en las celdas de las columnas expresamente autorizadas en su contrato particular.

2\. Todas las demás celdas deberán permanecer intactas, tanto en filas nuevas como en filas existentes.

3\. Queda prohibido reemplazar filas completas, limpiar rangos amplios o reescribir hojas para actualizar campos individuales.

4\. La autorización para escribir en una columna no concede permiso para modificar las demás columnas de la misma fila.

5\. Si una operación no puede ejecutarse sin modificar datos no autorizados, deberá omitirse o bloquearse de forma segura.

6\. Los permisos de creación de filas y los permisos de modificación de filas existentes serán independientes.



\## Regla universal n.º 2 — Incorporación de filas nuevas (append-only)



Los workers podrán incorporar filas nuevas en Excel únicamente cuando su contrato particular lo autorice expresamente.



La incorporación deberá respetar estas condiciones:



\- Sin duplicados: un correo que ya esté registrado no deberá volver a incorporarse como si fuera un correo nuevo.

\- Sin reescritura innecesaria: los correos ya registrados no se volverán a escribir simplemente porque aparezcan de nuevo durante una lectura.

\- Nuevos mensajes en conversaciones existentes: si llega un correo nuevo dentro de un thread existente, se incorporará como un mensaje nuevo, sin reemplazar los mensajes anteriores.

\- Orden cronológico descendente: los mensajes más recientes aparecerán primero y los más antiguos al final.

\- Preservación de la estructura: se conservarán el encabezado, la fila de filtros y las filas superiores existentes.

\- Columnas `USER - ...`: el worker no escribirá en estas columnas. Sus contenidos y estructura se preservarán; no se limpiarán ni se rellenarán automáticamente.

\- Escritura mínima: cada fila nueva recibirá únicamente los valores de las columnas autorizadas.



\## Regla universal n.º 3 — Inserción y orden de los mensajes



Para que los mensajes nuevos siempre aparezcan arriba, definiremos el área de datos de Excel de la siguiente manera:



1\\. Filas superiores reservadas



Se conservan los títulos, instrucciones y demás filas existentes.



2\\. Encabezado y filtros



No se sobrescriben, eliminan ni desplazan indebidamente.



3\\. Primera fila de datos



Más reciente



Los mensajes nuevos se incorporan aquí; los registros existentes se desplazan hacia abajo sin cambiar sus contenidos.



4\\. Resto del historial



Mensajes progresivamente más antiguos, hasta llegar al final.



Precisión técnica: para conseguir este orden, utilizaremos una política de append-only lógico: los correos existentes no se reemplazan ni se reescriben, pero los nuevos se insertan al principio del área de datos. No significa agregarlos físicamente al final de la hoja.



\## Regla universal n.º 4 — Identidad de los correos y prevención de duplicados



Para que las conversaciones sean legibles sin duplicar mensajes, propongo estas reglas:



1\. Identidad del mensaje: cada correo deberá identificarse mediante un identificador estable, preferiblemente `Internet Message-ID` cuando esté disponible.

2\. Verificación alternativa: si falta ese identificador, el worker deberá utilizar una estrategia alternativa de identificación y señalar los casos dudosos.

3\. Conversaciones (threads): el identificador de la conversación servirá para agrupar mensajes relacionados, pero no se utilizará por sí solo para decidir si un mensaje es duplicado.

4\. Correo ya registrado: se omite su incorporación; no se crea otra fila.

5\. Correo nuevo en un thread existente: se añade una fila para el nuevo mensaje, conservando todos los mensajes anteriores.

6\. Identidad incierta: si no es posible determinar con suficiente confianza si el correo ya existe, se evita la inserción automática y se registra el caso para revisión, según el contrato particular.



Así podremos tener varias filas correspondientes a una misma conversación, una por cada mensaje único, sin confundir una conversación existente con un correo ya procesado.



\## Resultado para el contrato universal



Quedan definidas las siguientes políticas:



\- Escritura mínima y preservación de las celdas no autorizadas.

\- Creación de filas solo con autorización expresa del contrato particular.

\- Incorporación de mensajes nuevos al principio del área de datos.

\- Orden descendente por fecha y hora de recepción, conservando el orden de llegada cuando corresponda.

\- Prevención de duplicados por identidad del mensaje, no por identidad de la conversación.

\- Prohibición de sobrescribir mensajes existentes para actualizar el inventario.

\- Preservación absoluta de las columnas `USER - ...`, sin leerlas, utilizarlas ni escribir en ellas.



La implementación del orden cronológico deberá respetar los filtros, la estructura de la tabla y las filas superiores existentes. Si no se puede insertar un mensaje sin poner en riesgo esos elementos, el worker deberá detener esa operación y registrarla.



Estado: reglas propuestas para integrar en `SYSTEM CONTRACT v0.2`. Seguimos en fase de diseño; todavía no se genera ni modifica ningún script.

