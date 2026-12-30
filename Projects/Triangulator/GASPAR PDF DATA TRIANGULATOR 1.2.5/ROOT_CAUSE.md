# Investigación del flujo READ FOLDER

Se reprodujo el fallo antes de modificar la implementación con una prueba
de interfaz sobre la versión original, usando cuatro PDF sintéticos y SQLite aislado.
Tras guardar el primer documento se mantuvo el segundo en ejecución. CANCELAR
seguido de EXPORTAR no abrió el diálogo ni generó el archivo. El estado terminó
en CANCELLED. Una vez terminado el trabajador, la exportación manual sí funcionó.

La causa inmediata es la condición `if not self.rid or self.running: return`
de `BatchWorkspace.export`. El trabajador mantiene `running` hasta que la
interfaz recibe su callback final. Además, el trabajador solo exportaba
automáticamente al completar el lote. El lector recibía la señal de cancelación
durante la lectura del PDF, por lo que podía abandonar el documento en curso.
Los resultados anteriores se habían confirmado por documento en SQLite y el
identificador del lote seguía disponible. No se observó borrado de resultados.

El exportador recorría resultados confirmados, pero no el manifiesto pendiente,
ni incluía el estado del lote. Su lectura paginada sobre la conexión compartida
no establecía una instantánea consistente frente a escrituras simultáneas.
La generación ya utilizaba un archivo temporal y validación antes de reemplazar.

## Corrección

`batch12.py` controla las transiciones en límites de documento. `excel12.py`
lee una instantánea independiente de SQLite en modo de solo lectura y publica
el archivo únicamente tras verificarlo. `app12.py` habilita Excel según los
resultados guardados y muestra su progreso por separado. `core12.py` asigna
identificadores estables y guarda el manifiesto junto con el lote.
El modo WAL se habilita al abrir la base. No se añadió una migración de esquema.
