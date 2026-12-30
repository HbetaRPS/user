

Voy a darte el objetivo primero, luego mi descripcion del projecto, y al final mi ejecucion actual. quiero que me orientes sobre lo que estoy creando, me brindes alternativas, y me dejes saber si este scope es muy ambicioso o ya hay herramientas que lo cumplen exactamente.





TITLE



GASPAR EXPLORER



Script Name: Gaspar explorer

V: v0.0.1 (Concept) 

Creation Time: 10/15/2026 10:16am

creator: hbetancourt@rushparalegals.com 











Quiero crear un specialized explorerque tenga un notepad y un terminal integrado



Asi, en el notepad puedo, editar codigo

Crear columnas para generar busquedas avanzadas en el indice del directorio

Ejemplo, poner columna a columna b, return all maching a and B, or return all match a or b true (selectable mode) y, poner rows, para, find row 1,2,3,4,..... 



las columnas y rows pueden ser variables, se construyen en el notepad mismo. 



El terminal es para poder los runtime scripts que esten ocurriendo al momento de inicializar la busqueda o algun otro script



El explorer funciona por su propio database, no elimina archivos, los remueve del view, usando un LMDB or DuckDB como repository y un SQLITE como batch relay, viewer relay, sq lite tiene varios tables, uno para view on, uno para "registry updates" de los scan del dir, y otro para otras utilidades que no he definido muy bien



ojo, el programa si puede editar archivos en el view, inicializarlos. Puede moverlos entre folders de su view, pero estos son folders virtuales que no afectan el dir, los write de contenido interno si afectan el dir. siempre que ocurra un write, debe guardar una copia del archivo original en dir/"C:\\Users\\Hamilton Betancourt\\Documents\\hbetancourt@rushparalegals.com\\xxxxxxxxxxxxxxxxxxxedenxxxxxxxxxxxxxxxxxxxxxx\\dir\_backups\_explorer" las copias originales se vuelven ineditables por el programa, pero se pueden hacer callback para "restore backup" importante, restore backup no supersede, ni elimina el archivo nuevo, tampoco muevo de lugar el archivo stored en \[dir/bakcup], el restore backup, crea una copia al lado del archivo nuevo, y te permite audicionar entre el backup y el nuevo, si se escoge el archivo nuevo por encima del backup, la segunda copia creada, la que esta al lado del nuevo, se elimina, si se escoge el archivo viejo por encima del nuevo, se envia el archivo viejo al \[dir/backup] todos con timestamps para poder referenciarlos en caso. esto aplica para scripts y archivos ligeros de menos de 25mb, archivos mas pesados deberan ser reconsiderados en un futuro update. 





idea



Necesito un file explorer que solo vea





db

md

py

toml

json



y otros formatos que utilizamos en los md Y SCRIPTS PYTHON





ese file explorer debe tener un txt editor coupled al lado izquierdo,y un terminal below. Darle control al terminal no lo borra.  el objetivo es, poder explorar, lanzar, y editar scripts desde una misma ventana. 





maybe puede ser literal un script que abra las 3 cosas juntas y sea un windows explorer, un notepad y un terminal justo como son, no como lo codifiquemos, y podemos crear codigo para atarlos juntos. como un puppeteer, o un signal flow. si lee columna en notepad, le envia ese search request a explorer, y los resultados los trae en un segundo window aparte manejado por un SQLite relay, no tiene que ser nada muy pesado, lo que si pido es el formato

|busqueda a|02\_termino de busqueda b|02\_termino de busqueda c|03\_termino de busqueda d|
|-|-|-|-|
|01\_{a}|01\_{a}\_01\_{b}|01\_{a}\_02\_{c}||
|02\_{a}|02\_{a}\_01\_{b}{if duplicates add "\_0x"|02\_{a}\_02\_{b}{if duplicates add "\_0x"||
|03\_{a}||03\_{a}\_02\_{c}||
|03\_{a}|??|??|??|



output



|output|
|-|
|01\_{a}\_01\_{b}|
|01\_{a}\_02\_{c}|
|02\_{a}\_01\_{b}{if duplicates add "\_0x"|
|02\_{a}\_01\_{b}{if duplicates add "\_0x"|
|02\_{a}\_02\_{b}{if duplicates add "\_0x"|
|02\_{a}\_02\_{b}{if duplicates add "\_0x"|
|03\_{a}\_02\_{c}|
|03\_{a}|







































El Gui





En el centro se ve como el file explorer normal de windows

Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

File Explorer Window	Ventana principal	Contiene toda la interfaz.	Raíz de la jerarquía; obtener sus límites actuales.

Title Bar / Window Title	Barra de título	Identifica la ventana.	Parte superior; normalmente ocupa el ancho de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Anclados arriba a la derecha; usar controles semánticos.

Tab Strip	Franja de pestañas	Agrupa pestañas abiertas.	Debajo de la zona superior; ancho ligado a la ventana.

Tab / Tab Item	Pestaña	Cambia de ubicación abierta.	Dentro de Tab Strip; posición cambia al agregar pestañas.

New Tab Button	Nueva pestaña	Abre otra pestaña.	Al final de la franja de pestañas.

Back Button	Atrás	Vuelve a la ubicación anterior.	Inicio de la zona de navegación.

Forward Button	Adelante	Avanza en el historial.	Junto a Back Button.

Up Button	Subir nivel	Abre la carpeta padre.	Junto a los botones de navegación.

Refresh Button	Actualizar	Actualiza la vista.	Cerca de la barra de dirección, según la versión.

Address Bar	Barra de dirección	Muestra o recibe una ruta.	Zona superior de navegación; ancho variable.

Breadcrumb Bar	Ruta por segmentos	Permite saltar a carpetas superiores.	Dentro de Address Bar; los segmentos cambian con la ruta.

Search Box	Campo de búsqueda	Busca archivos y carpetas.	Normalmente arriba a la derecha; anclaje derecho.

Command Bar / Toolbar	Barra de comandos	Agrupa acciones de archivos.	Debajo de la zona de navegación; ancho del contenido.

New Button	Crear	Crea carpetas y elementos.	Dentro de la barra de comandos.

Cut / Copy / Paste	Portapapeles	Mueve o copia elementos.	Dentro de la barra de comandos o menú contextual.

Rename Command	Cambiar nombre	Renombra un elemento.	Barra de comandos o menú contextual.

Share Command	Compartir	Comparte un elemento.	Barra de comandos o menú contextual.

Delete Command	Eliminar	Elimina un elemento.	Barra de comandos o menú contextual.

Sort Menu	Ordenar	Cambia el orden de los elementos.	Barra de comandos; puede estar en un menú desplegable.

View Menu	Cambiar vista	Modifica cómo se muestran los elementos.	Barra de comandos.

Navigation Pane	Panel izquierdo	Accede a carpetas y unidades.	Anclado a la izquierda; ancho ajustable en muchas configuraciones.

Tree View	Árbol de carpetas	Representa la jerarquía de ubicaciones.	Dentro de Navigation Pane.

Content Pane / Items View	Panel de contenido	Muestra archivos y carpetas.	Área restante a la derecha del panel de navegación.

File Item	Archivo	Permite seleccionar y abrir un archivo.	Dentro de Content Pane; depende del modo de vista y del orden.

Folder Item	Carpeta	Permite navegar a una carpeta.	Dentro de Content Pane o del árbol de navegación.

Column Headers	Encabezados	Identifican nombre, fecha, tipo y tamaño.	Parte superior de la vista cuando se usa Detalles.

Sort Indicator	Indicador de orden	Muestra el orden de una columna.	Dentro del encabezado correspondiente.

Selection	Elementos seleccionados	Define sobre qué elementos actuar.	Asociada al elemento, no a coordenadas fijas.

Context Menu	Menú contextual	Muestra acciones relevantes.	Relativo al elemento o punto de clic; puede cambiar de ubicación para caber en pantalla.

Details Pane	Panel de detalles	Muestra propiedades del elemento.	Lateral derecho cuando está habilitado.

Preview Pane	Panel de vista previa	Previsualiza archivos compatibles.	Lateral derecho cuando está habilitado; puede compartir espacio con otros paneles según la versión.

Status Bar	Barra de estado	Informa sobre elementos y selección.	Borde inferior de la ventana.

Scroll Bar	Barra de desplazamiento	Desplaza el contenido.	Borde del área desplazable; su posición depende del contenido.

File Picker	Selector de archivos	Selecciona archivos para abrir o guardar.	Ventana o diálogo independiente; recalcular su geometría.

Tooltip	Texto emergente	Explica un control.	Cerca del cursor o control; ubicación dinámica.

Ejemplo de localización adaptable: para encontrar Search Box, primero identificar la ventana de File Explorer y luego buscar un control de búsqueda dentro de ella. Si no está accesible semánticamente, localizar la zona superior derecha de la ventana y recalcular las coordenadas después de cada cambio de tamaño.

2\. Windows Terminal

La referencia principal es la ventana de Terminal; después se identifica la pestaña y el panel de sesión correspondiente.

Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

Terminal Window	Ventana principal	Contiene las sesiones de terminal.	Raíz de la jerarquía; obtener límites actuales.

Title Bar	Barra de título	Identifica la ventana.	Borde superior; ancho de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Arriba a la derecha.

Tab Strip / Tab Row	Franja de pestañas	Agrupa sesiones abiertas.	Zona superior, debajo o integrada con la barra de título según configuración.

Tab	Pestaña de sesión	Cambia de sesión.	Dentro de Tab Strip; su posición cambia con las pestañas abiertas.

New Tab Button	Nueva pestaña	Abre otra sesión.	Próximo a la franja de pestañas.

New Tab Dropdown	Selector de perfil	Elige el entorno que se abrirá.	Asociado al botón de nueva pestaña.

Tab Close Button	Cerrar pestaña	Cierra una sesión.	Dentro de la pestaña correspondiente.

Tab Context Menu	Menú de pestaña	Presenta acciones para la sesión.	Relativo a la pestaña seleccionada.

Terminal Pane	Panel de terminal	Aloja una sesión de shell.	Región interna; sus límites dependen de la distribución de paneles.

Pane Splitter	Separador	Ajusta el espacio entre paneles.	Frontera entre dos paneles; cambia con la distribución.

Pane Focus	Panel activo	Determina dónde se envía la entrada.	Estado del panel; identificar mediante foco, no solo por posición.

Terminal Surface	Superficie de terminal	Muestra texto de entrada y salida.	Ocupa el área disponible del panel.

Text Buffer	Búfer de texto	Mantiene contenido de la sesión.	No tiene una posición física única; es contenido lógico.

Scrollback Buffer	Historial de salida	Permite recorrer líneas anteriores.	Asociado a la superficie de terminal.

Command Line	Línea de comandos	Recibe comandos del usuario.	Dentro de la superficie; depende del prompt y del contenido.

Caret / Cursor	Cursor de entrada	Indica la posición de escritura.	Coordenada de carácter dentro de la superficie, no coordenada de pantalla fija.

Text Selection	Texto seleccionado	Permite copiar salida.	Asociada al texto seleccionado.

Scrollbar	Barra de desplazamiento	Recorre el historial disponible.	Borde del panel cuando se muestra.

Command Palette	Paleta de comandos	Busca y ejecuta acciones.	Panel emergente; normalmente aparece dentro de la ventana.

Settings Menu	Menú de configuración	Accede a opciones.	Asociado a la zona superior de Terminal.

Settings UI	Interfaz de configuración	Edita perfiles y preferencias.	Puede ocupar una pestaña dentro de Terminal.

Settings JSON	Archivo de configuración	Permite editar la configuración textual.	Archivo lógico; no tiene posición fija en la interfaz.

Profile	Perfil de terminal	Define shell, argumentos y apariencia.	Objeto de configuración, no control posicional.

Profile Dropdown	Selector de perfil	Permite elegir un perfil.	Anclado al botón que lo abre.

Copy / Paste	Portapapeles	Copia o pega texto.	Acciones asociadas al panel activo o a su menú.

Find Bar	Buscar en salida	Localiza texto de la sesión.	Panel superpuesto o zona interna, según versión.

Color Scheme	Esquema de colores	Configura texto y fondo.	Configuración del perfil; no es una región de pantalla.

Font Settings	Configuración de fuente	Cambia fuente y tamaño.	Configuración del perfil o de la interfaz.

Progress Indicator	Indicador de progreso	Representa progreso comunicado por la sesión.	Normalmente asociado a la pestaña o ventana.

Quake Mode Window	Ventana desplegable	Muestra Terminal mediante acceso rápido.	Geometría especial; calcular a partir de la ventana actual, no de la pantalla completa.



\------



A la izquierda  se ve como notepad



Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

Notepad Window	Ventana principal	Contiene la aplicación y el documento activo.	Raíz de la jerarquía; obtener límites actuales.

Title Bar / Window Title	Barra de título	Identifica la ventana y el documento.	Borde superior; ancho de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Anclados arriba a la derecha.

Tab Strip	Franja de pestañas	Agrupa documentos abiertos.	Zona superior; puede integrarse con la barra de título.

Tab / Tab Item	Pestaña de documento	Cambia entre documentos abiertos.	Dentro de Tab Strip; posición variable.

New Tab Button	Nuevo documento	Crea una pestaña nueva.	Próximo a las pestañas existentes.

Tab Close Button	Cerrar pestaña	Cierra el documento correspondiente.	Dentro de la pestaña activa.

Menu Bar	Barra de menús	Agrupa comandos de la aplicación cuando está presente.	Zona superior de la interfaz.

File Menu	Menú Archivo	Crear, abrir, guardar e imprimir.	Dentro de la zona de menús.

Edit Menu	Menú Editar	Editar, seleccionar y buscar texto.	Dentro de la zona de menús.

View Menu	Menú Ver	Controla opciones de visualización.	Dentro de la zona de menús.

Settings	Configuración	Cambia preferencias de la aplicación.	Acceso de la interfaz; ubicación variable.

Editor Pane	Panel de edición	Contiene el documento editable.	Ocupa el área central disponible.

Text Area / Edit Control	Área editable	Recibe y modifica texto.	Dentro del editor; obtener sus límites actuales.

Caret / Text Cursor	Cursor de inserción	Indica dónde se escribirá el texto.	Posición lógica dentro del documento; cambia al editar.

Text Selection	Selección de texto	Identifica el texto afectado por una acción.	Asociada al rango seleccionado, no a una coordenada fija.

Line	Línea de texto	Unidad lógica de texto.	Posición definida por línea y columna.

Line Numbers	Números de línea	Facilita localizar líneas.	Margen del editor si está habilitado.

Word Wrap	Ajuste de línea	Ajusta visualmente líneas largas al ancho disponible.	Depende del ancho del editor y de la configuración.

Scroll Bar	Barra de desplazamiento	Recorre el documento.	Borde del área de edición.

Find Bar / Find Panel	Panel de búsqueda	Busca coincidencias.	Panel emergente o zona interna, según versión.

Search Field	Campo de búsqueda	Recibe el texto que se busca.	Dentro del panel de búsqueda.

Find Next	Buscar siguiente	Navega a la siguiente coincidencia.	Botón dentro del panel de búsqueda.

Find Previous	Buscar anterior	Navega a la coincidencia previa.	Botón dentro del panel de búsqueda.

Replace Panel	Panel de reemplazo	Permite buscar y sustituir texto.	Dentro del editor o en un panel de búsqueda ampliado.

Replace Field	Campo de reemplazo	Recibe el texto sustituto.	Dentro del panel de reemplazo.

Replace All	Reemplazar todo	Sustituye todas las coincidencias aplicables.	Dentro del panel de reemplazo.

Match Case	Distinguir mayúsculas	Restringe las coincidencias por capitalización.	Control de opción dentro del panel de búsqueda.

Context Menu	Menú contextual	Muestra acciones sobre el texto o la selección.	Cerca del cursor o selección; puede reposicionarse para caber en pantalla.

Undo	Deshacer	Revierte la última acción admitida.	Comando de menú, botón o atajo de teclado.

Redo	Rehacer	Reaplica una acción deshecha.	Comando de menú o atajo, según versión.

Cut / Copy / Paste	Portapapeles	Edita el texto seleccionado o inserta contenido.	Acciones de menú, teclado o menú contextual.

Select All	Seleccionar todo	Selecciona el contenido completo.	Comando de menú o atajo de teclado.

Status Bar	Barra de estado	Presenta información del documento.	Borde inferior si está habilitada.

Line and Column Indicator	Posición del cursor	Muestra la línea y columna actuales.	Dentro de la barra de estado, si está disponible.

Character Count	Recuento de caracteres	Informa sobre la extensión del texto cuando se admite.	Zona de estado o interfaz informativa, según versión.

Zoom Control	Control de zoom	Ajusta la escala visual.	Zona inferior o menú de visualización, según versión.

Text Encoding	Codificación	Identifica la codificación del archivo.	Información o configuración del documento; no necesariamente un control visible permanente.

Line Ending Format	Fin de línea	Representa CRLF, LF u otro formato admitido.	Información o menú de configuración del documento.

Font Settings	Fuente	Cambia tipografía y tamaño cuando está disponible.	Configuración o menú de opciones.

Theme	Tema visual	Cambia el aspecto claro u oscuro.	Configuración de la aplicación.

Open Dialog	Diálogo Abrir	Permite elegir un archivo.	Ventana independiente; calcular sus límites al abrirse.

Save Dialog	Diálogo Guardar	Permite definir nombre y ubicación.	Ventana independiente; calcular sus límites al abrirse.

File Name Field	Nombre de archivo	Introduce el nombre al guardar.	Dentro del diálogo de archivo.

File Type Filter	Filtro de archivos	Filtra las extensiones mostradas.	Dentro del diálogo Abrir o Guardar.

Tooltip	Texto emergente	Explica un control.	Cerca del control o del cursor.

Ejemplo de localización adaptable: para reemplazar una frase, identificar la ventana de Notepad, abrir el panel de búsqueda y localizar los campos por su nombre o jerarquía. Es preferible utilizar el control de texto y sus operaciones de edición que calcular clics sobre el texto visible.

4\. Controles compartidos: equivalencias reales

Esta tabla identifica las funciones que pueden modelarse de forma común en Gaspar, aunque cada aplicación implemente el control de manera distinta.

Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

Window	Ventana	Contenedor de la aplicación.	Obtener límites y estado de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Normalmente anclados en la esquina superior derecha.

Title Bar	Barra de título	Identifica la ventana.	Zona superior; puede variar según la integración de pestañas.

Tab / Tab Item	Pestaña	Cambia de contexto.	Buscar dentro del contenedor de pestañas.

Tab Strip	Franja de pestañas	Agrupa contextos abiertos.	Relativa a la zona superior de la ventana.

Button	Botón	Ejecuta una acción.	Preferir búsqueda por nombre y rol; usar límites actuales como alternativa.

Dropdown Button	Botón desplegable	Abre opciones.	Relativo al control que lo contiene.

Menu	Menú	Agrupa comandos.	Localizar después de abrirlo; no asumir posición fija.

Menu Item	Opción de menú	Ejecuta una acción.	Dentro del menú activo.

Context Menu	Menú contextual	Presenta acciones relacionadas con el contexto.	Cerca del elemento o cursor, sujeto a reposicionamiento automático.

Scroll Bar	Barra de desplazamiento	Recorre contenido.	Borde del contenedor desplazable.

Selection	Selección	Define los elementos afectados.	Asociada al objeto o al rango seleccionado.

Caret / Text Cursor	Cursor de inserción	Indica dónde se recibe texto.	Posición lógica del documento o terminal.

Search Field	Campo de búsqueda	Recibe un término de búsqueda.	Localizar dentro del panel de búsqueda activo.

Copy	Copiar	Copia contenido.	Preferir la acción o atajo; no necesita coordenadas si se puede invocar directamente.

Paste	Pegar	Inserta contenido.	Depende del control con foco.

Cut	Cortar	Corta texto o prepara elementos para moverlos.	Acción contextual; comportamiento distinto según el tipo de contenido.

Settings	Configuración	Modifica preferencias.	Buscar por nombre o mediante el menú correspondiente.

Dialog Box	Diálogo	Solicita opciones o datos.	Ventana independiente o modal; recalcular al aparecer.

Tooltip	Ayuda emergente	Explica un control.	Posición dinámica respecto al control o cursor.

Keyboard Shortcut	Atajo de teclado	Ejecuta acciones rápidamente.	No requiere coordenadas, pero sí el foco correcto.

Focus / Focused Control	Foco	Determina dónde llega la entrada.	Es un estado, no una posición; verificar antes de escribir.

Pane	Panel	Región funcional de una interfaz.	Relativo a la ventana padre y a los paneles vecinos.

Status Bar	Barra de estado	Informa sobre el contexto actual.	Generalmente anclada abajo, si existe.

Text Content	Contenido textual	Texto que se muestra o edita.	Utilizar patrones, rangos, líneas o coordenadas de caracteres cuando estén disponibles.









Abajo tiene un see through window que muestra el terminal cuandos se iniializa un script que abre el terminal 



Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

Notepad Window	Ventana principal	Contiene la aplicación y el documento activo.	Raíz de la jerarquía; obtener límites actuales.

Title Bar / Window Title	Barra de título	Identifica la ventana y el documento.	Borde superior; ancho de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Anclados arriba a la derecha.

Tab Strip	Franja de pestañas	Agrupa documentos abiertos.	Zona superior; puede integrarse con la barra de título.

Tab / Tab Item	Pestaña de documento	Cambia entre documentos abiertos.	Dentro de Tab Strip; posición variable.

New Tab Button	Nuevo documento	Crea una pestaña nueva.	Próximo a las pestañas existentes.

Tab Close Button	Cerrar pestaña	Cierra el documento correspondiente.	Dentro de la pestaña activa.

Menu Bar	Barra de menús	Agrupa comandos de la aplicación cuando está presente.	Zona superior de la interfaz.

File Menu	Menú Archivo	Crear, abrir, guardar e imprimir.	Dentro de la zona de menús.

Edit Menu	Menú Editar	Editar, seleccionar y buscar texto.	Dentro de la zona de menús.

View Menu	Menú Ver	Controla opciones de visualización.	Dentro de la zona de menús.

Settings	Configuración	Cambia preferencias de la aplicación.	Acceso de la interfaz; ubicación variable.

Editor Pane	Panel de edición	Contiene el documento editable.	Ocupa el área central disponible.

Text Area / Edit Control	Área editable	Recibe y modifica texto.	Dentro del editor; obtener sus límites actuales.

Caret / Text Cursor	Cursor de inserción	Indica dónde se escribirá el texto.	Posición lógica dentro del documento; cambia al editar.

Text Selection	Selección de texto	Identifica el texto afectado por una acción.	Asociada al rango seleccionado, no a una coordenada fija.

Line	Línea de texto	Unidad lógica de texto.	Posición definida por línea y columna.

Line Numbers	Números de línea	Facilita localizar líneas.	Margen del editor si está habilitado.

Word Wrap	Ajuste de línea	Ajusta visualmente líneas largas al ancho disponible.	Depende del ancho del editor y de la configuración.

Scroll Bar	Barra de desplazamiento	Recorre el documento.	Borde del área de edición.

Find Bar / Find Panel	Panel de búsqueda	Busca coincidencias.	Panel emergente o zona interna, según versión.

Search Field	Campo de búsqueda	Recibe el texto que se busca.	Dentro del panel de búsqueda.

Find Next	Buscar siguiente	Navega a la siguiente coincidencia.	Botón dentro del panel de búsqueda.

Find Previous	Buscar anterior	Navega a la coincidencia previa.	Botón dentro del panel de búsqueda.

Replace Panel	Panel de reemplazo	Permite buscar y sustituir texto.	Dentro del editor o en un panel de búsqueda ampliado.

Replace Field	Campo de reemplazo	Recibe el texto sustituto.	Dentro del panel de reemplazo.

Replace All	Reemplazar todo	Sustituye todas las coincidencias aplicables.	Dentro del panel de reemplazo.

Match Case	Distinguir mayúsculas	Restringe las coincidencias por capitalización.	Control de opción dentro del panel de búsqueda.

Context Menu	Menú contextual	Muestra acciones sobre el texto o la selección.	Cerca del cursor o selección; puede reposicionarse para caber en pantalla.

Undo	Deshacer	Revierte la última acción admitida.	Comando de menú, botón o atajo de teclado.

Redo	Rehacer	Reaplica una acción deshecha.	Comando de menú o atajo, según versión.

Cut / Copy / Paste	Portapapeles	Edita el texto seleccionado o inserta contenido.	Acciones de menú, teclado o menú contextual.

Select All	Seleccionar todo	Selecciona el contenido completo.	Comando de menú o atajo de teclado.

Status Bar	Barra de estado	Presenta información del documento.	Borde inferior si está habilitada.

Line and Column Indicator	Posición del cursor	Muestra la línea y columna actuales.	Dentro de la barra de estado, si está disponible.

Character Count	Recuento de caracteres	Informa sobre la extensión del texto cuando se admite.	Zona de estado o interfaz informativa, según versión.

Zoom Control	Control de zoom	Ajusta la escala visual.	Zona inferior o menú de visualización, según versión.

Text Encoding	Codificación	Identifica la codificación del archivo.	Información o configuración del documento; no necesariamente un control visible permanente.

Line Ending Format	Fin de línea	Representa CRLF, LF u otro formato admitido.	Información o menú de configuración del documento.

Font Settings	Fuente	Cambia tipografía y tamaño cuando está disponible.	Configuración o menú de opciones.

Theme	Tema visual	Cambia el aspecto claro u oscuro.	Configuración de la aplicación.

Open Dialog	Diálogo Abrir	Permite elegir un archivo.	Ventana independiente; calcular sus límites al abrirse.

Save Dialog	Diálogo Guardar	Permite definir nombre y ubicación.	Ventana independiente; calcular sus límites al abrirse.

File Name Field	Nombre de archivo	Introduce el nombre al guardar.	Dentro del diálogo de archivo.

File Type Filter	Filtro de archivos	Filtra las extensiones mostradas.	Dentro del diálogo Abrir o Guardar.

Tooltip	Texto emergente	Explica un control.	Cerca del control o del cursor.







\--------- 





en general la ventana tiene todas las herramientas windows como 



Nombre oficial / técnico	Nombre conceptual	Uso y utilidad	Posición adaptable

Window	Ventana	Contenedor de la aplicación.	Obtener límites y estado de la ventana.

Window Controls	Controles de ventana	Minimizar, maximizar y cerrar.	Normalmente anclados en la esquina superior derecha.

Title Bar	Barra de título	Identifica la ventana.	Zona superior; puede variar según la integración de pestañas.

Tab / Tab Item	Pestaña	Cambia de contexto.	Buscar dentro del contenedor de pestañas.

Tab Strip	Franja de pestañas	Agrupa contextos abiertos.	Relativa a la zona superior de la ventana.

Button	Botón	Ejecuta una acción.	Preferir búsqueda por nombre y rol; usar límites actuales como alternativa.

Dropdown Button	Botón desplegable	Abre opciones.	Relativo al control que lo contiene.

Menu	Menú	Agrupa comandos.	Localizar después de abrirlo; no asumir posición fija.

Menu Item	Opción de menú	Ejecuta una acción.	Dentro del menú activo.

Context Menu	Menú contextual	Presenta acciones relacionadas con el contexto.	Cerca del elemento o cursor, sujeto a reposicionamiento automático.

Scroll Bar	Barra de desplazamiento	Recorre contenido.	Borde del contenedor desplazable.

Selection	Selección	Define los elementos afectados.	Asociada al objeto o al rango seleccionado.

Caret / Text Cursor	Cursor de inserción	Indica dónde se recibe texto.	Posición lógica del documento o terminal.

Search Field	Campo de búsqueda	Recibe un término de búsqueda.	Localizar dentro del panel de búsqueda activo.

Copy	Copiar	Copia contenido.	Preferir la acción o atajo; no necesita coordenadas si se puede invocar directamente.

Paste	Pegar	Inserta contenido.	Depende del control con foco.

Cut	Cortar	Corta texto o prepara elementos para moverlos.	Acción contextual; comportamiento distinto según el tipo de contenido.

Settings	Configuración	Modifica preferencias.	Buscar por nombre o mediante el menú correspondiente.

Dialog Box	Diálogo	Solicita opciones o datos.	Ventana independiente o modal; recalcular al aparecer.

Tooltip	Ayuda emergente	Explica un control.	Posición dinámica respecto al control o cursor.

Keyboard Shortcut	Atajo de teclado	Ejecuta acciones rápidamente.	No requiere coordenadas, pero sí el foco correcto.

Focus / Focused Control	Foco	Determina dónde llega la entrada.	Es un estado, no una posición; verificar antes de escribir.

Pane	Panel	Región funcional de una interfaz.	Relativo a la ventana padre y a los paneles vecinos.

Status Bar	Barra de estado	Informa sobre el contexto actual.	Generalmente anclada abajo, si existe.

Text Content	Contenido textual	Texto que se muestra o edita.	Utilizar patrones, rangos, líneas o coordenadas de caracteres cuando estén disponibles.







\------------- 







Diseno graqfico



Propiedad	Significado

Editable Content	Permite modificar el contenido, como el texto de Notepad.

Resizable	Permite cambiar el tamaño de una ventana, panel o control.

Movable	Permite cambiar la posición del objeto, si la interfaz lo admite.

Configurable	Permite modificar opciones, como fuente, perfil o vista.

Selectable	Permite seleccionar el objeto o contenido.

Focusable	Puede recibir el foco de teclado.

Invokeable	Puede ejecutar una acción, como un botón.

Scrollable	Permite desplazarse por contenido.



En vez de guardar únicamente coordenadas, cada control podría tener una definición conceptual como esta:

Campo	Ejemplo

application	FileExplorer

control\_name	Search Box

control\_type	Edit

parent	File Explorer Window

locator\_strategy	Semantic → Relative → Normalized

anchor	Top-Right

normalized\_position	0.85, 0.08

editable	True, si se verifica

resizable	Según el control y la interfaz

fallback	Volver a inspeccionar controles si cambia la geometría





\----- 





implementacion actual











r"""

GASPAR2 - simple Python script launcher for Windows.



Flow: load memory.json -> (optional) SCAN the paths in config.toml ->

&#x20;     double-click a script to select it -> RUN.



\- Standard library only (tkinter, tomllib, subprocess, threading, ...).

&#x20; Needs Python 3.11+ because of tomllib.

\- Files next to this script:

&#x20;     config.toml   your settings (scan paths, excluded folders, interpreter)

&#x20;     memory.json   GASPAR2's memory (inventory, favorites, last selection)

\- Discovered scripts are never modified, moved, deleted or rewritten.

\- Nothing is executed automatically at startup.

"""



import codecs

import json

import os

import queue

import subprocess

import sys

import threading

import time

from datetime import datetime

import tkinter as tk

from tkinter import ttk, messagebox

from tkinter.scrolledtext import ScrolledText



try:

&#x20;   import tomllib

except ImportError:  # Python < 3.11

&#x20;   tomllib = None



BASE\_DIR = os.path.dirname(os.path.abspath(\_\_file\_\_))

CONFIG\_FILE = os.path.join(BASE\_DIR, "config.toml")

MEMORY\_FILE = os.path.join(BASE\_DIR, "memory.json")



DEFAULT\_CONFIG = r"""# GASPAR2 configuration



\[scan]

\# Folders to search recursively (several allowed).

\# Use single quotes so backslashes need no escaping.

paths = \[

&#x20; # 'C:\\Users\\YourName\\Scripts',

&#x20; # 'D:\\Projects',

]

\# Folder names skipped anywhere in the tree (saves scan time).

exclude\_dirs = \['\_\_pycache\_\_', '.git', '.venv', 'venv', 'site-packages', 'node\_modules']



\[run]

\# Python interpreter used to run scripts. Empty = the Python running GASPAR2.

python = ''

"""



COLORS = {

&#x20;   "Idle": "#666666",

&#x20;   "Scanning": "#1f6feb",

&#x20;   "Running": "#d97706",

&#x20;   "Completed": "#15803d",

&#x20;   "Failed": "#c0392b",

}



\_isjunction = getattr(os.path, "isjunction", lambda p: False)  # Python 3.12+





\# ----------------------------------------------------------------- config --

def read\_config():

&#x20;   """Return (cfg, error). Creates a default config.toml if it is missing."""

&#x20;   cfg = {"paths": \[], "exclude": set(), "python": ""}

&#x20;   if not os.path.exists(CONFIG\_FILE):

&#x20;       try:

&#x20;           with open(CONFIG\_FILE, "x", encoding="utf-8") as f:

&#x20;               f.write(DEFAULT\_CONFIG)

&#x20;       except OSError:

&#x20;           pass

&#x20;   try:

&#x20;       with open(CONFIG\_FILE, "rb") as f:

&#x20;           data = tomllib.load(f)

&#x20;   except (OSError, ValueError) as e:

&#x20;       return cfg, f"config.toml: {e}"



&#x20;   scan = data.get("scan", {})

&#x20;   run = data.get("run", {})

&#x20;   scan = scan if isinstance(scan, dict) else {}

&#x20;   run = run if isinstance(run, dict) else {}



&#x20;   raw = scan.get("paths", \[])

&#x20;   raw = \[raw] if isinstance(raw, str) else raw

&#x20;   seen = set()

&#x20;   for p in raw if isinstance(raw, list) else \[]:

&#x20;       if not isinstance(p, str) or not p.strip():

&#x20;           continue

&#x20;       full = os.path.abspath(os.path.expanduser(os.path.expandvars(p.strip())))

&#x20;       if os.path.normcase(full) not in seen:

&#x20;           seen.add(os.path.normcase(full))

&#x20;           cfg\["paths"].append(full)



&#x20;   excl = scan.get("exclude\_dirs", \[])

&#x20;   cfg\["exclude"] = {s.lower() for s in excl if isinstance(s, str)} if isinstance(excl, list) else set()

&#x20;   py = run.get("python", "")

&#x20;   cfg\["python"] = py.strip() if isinstance(py, str) else ""

&#x20;   return cfg, ""





def python\_exe(configured):

&#x20;   exe = configured or sys.executable

&#x20;   if os.path.basename(exe).lower() == "pythonw.exe":

&#x20;       alt = os.path.join(os.path.dirname(exe), "python.exe")

&#x20;       if os.path.exists(alt):

&#x20;           exe = alt

&#x20;   return exe





\# ----------------------------------------------------------------- memory --

def load\_memory():

&#x20;   try:

&#x20;       with open(MEMORY\_FILE, "r", encoding="utf-8") as f:

&#x20;           data = json.load(f)

&#x20;   except (OSError, ValueError):

&#x20;       data = {}

&#x20;   if not isinstance(data, dict):

&#x20;       data = {}

&#x20;   scripts = \[

&#x20;       {"name": s\["name"], "path": s\["path"]}

&#x20;       for s in data.get("scripts", \[])

&#x20;       if isinstance(s, dict) and isinstance(s.get("name"), str) and isinstance(s.get("path"), str)

&#x20;   ] if isinstance(data.get("scripts"), list) else \[]

&#x20;   favs = \[p for p in data.get("favorites", \[]) if isinstance(p, str)] \\

&#x20;       if isinstance(data.get("favorites"), list) else \[]

&#x20;   paths = \[p for p in data.get("scanned\_paths", \[]) if isinstance(p, str)] \\

&#x20;       if isinstance(data.get("scanned\_paths"), list) else \[]

&#x20;   last = data.get("last\_selected", "")

&#x20;   return {

&#x20;       "version": 2,

&#x20;       "scanned\_at": data.get("scanned\_at", "") if isinstance(data.get("scanned\_at"), str) else "",

&#x20;       "scanned\_paths": paths,

&#x20;       "scripts": scripts,

&#x20;       "favorites": favs,

&#x20;       "last\_selected": last if isinstance(last, str) else "",

&#x20;   }





def save\_memory(mem):

&#x20;   tmp = MEMORY\_FILE + ".tmp"

&#x20;   with open(tmp, "w", encoding="utf-8") as f:

&#x20;       json.dump(mem, f, indent=1, ensure\_ascii=False)

&#x20;   os.replace(tmp, MEMORY\_FILE)





\# -------------------------------------------------------------------- app --

class Gaspar2:

&#x20;   def \_\_init\_\_(self, root):

&#x20;       self.root = root

&#x20;       self.q = queue.Queue()

&#x20;       self.scanning = False

&#x20;       self.running = False

&#x20;       self.proc = None



&#x20;       self.cfg = {"paths": \[], "exclude": set(), "python": ""}

&#x20;       self.roots = \[]

&#x20;       self.\_norm\_roots = \[]

&#x20;       self.mem = load\_memory()

&#x20;       self.favs = set(self.mem\["favorites"])

&#x20;       self.selected = self.mem\["last\_selected"]

&#x20;       self.open\_dirs = set()

&#x20;       self.\_search\_job = None

&#x20;       self.\_ctx\_path = ""



&#x20;       root.title("GASPAR2")

&#x20;       root.geometry("1050x760")

&#x20;       root.minsize(760, 500)

&#x20;       root.protocol("WM\_DELETE\_WINDOW", self.on\_close)



&#x20;       self.\_build\_ui()

&#x20;       self.set\_status("Idle")

&#x20;       err = self.apply\_config()

&#x20;       if err:

&#x20;           self.set\_status("Failed", err)

&#x20;       self.\_update\_selected\_label()

&#x20;       self.\_apply\_filter()

&#x20;       self.root.after(50, self.\_poll)



&#x20;   # ---- config

&#x20;   def apply\_config(self):

&#x20;       cfg, err = read\_config()

&#x20;       if err:

&#x20;           return err

&#x20;       old = set(self.roots)

&#x20;       self.cfg = cfg

&#x20;       self.roots = cfg\["paths"]

&#x20;       self.\_norm\_roots = \[(os.path.normcase(r).rstrip("\\\\/"), r) for r in self.roots]

&#x20;       for r in self.roots:

&#x20;           if r not in old:

&#x20;               self.open\_dirs.add("d:" + r)

&#x20;       return ""



&#x20;   def \_root\_for(self, path):

&#x20;       p = os.path.normcase(path)

&#x20;       best, best\_len = None, -1

&#x20;       for nr, r in self.\_norm\_roots:

&#x20;           if (p == nr or p.startswith(nr + os.sep)) and len(nr) > best\_len:

&#x20;               best, best\_len = r, len(nr)

&#x20;       return best



&#x20;   # ---- UI

&#x20;   def \_build\_ui(self):

&#x20;       top = ttk.Frame(self.root, padding=(8, 8, 8, 2))

&#x20;       top.pack(fill="x")

&#x20;       self.scan\_btn = ttk.Button(top, text="SCAN", width=10, command=self.start\_scan)

&#x20;       self.scan\_btn.pack(side="left")

&#x20;       self.run\_btn = ttk.Button(top, text="RUN", width=10, command=self.run\_selected)

&#x20;       self.run\_btn.pack(side="left", padx=6)

&#x20;       ttk.Button(top, text="\\u2605 FAVORITE", command=self.toggle\_favorite).pack(side="left")

&#x20;       self.status\_lbl = tk.Label(top, text="Idle", font=("Segoe UI", 10, "bold"))

&#x20;       self.status\_lbl.pack(side="right")



&#x20;       sel = ttk.Frame(self.root, padding=(8, 0, 8, 4))

&#x20;       sel.pack(fill="x")

&#x20;       ttk.Label(sel, text="Selected:").pack(side="left")

&#x20;       self.sel\_name = tk.Label(sel, text="(none)", font=("Segoe UI", 10, "bold"))

&#x20;       self.sel\_name.pack(side="left", padx=(6, 8))

&#x20;       self.sel\_path = tk.Label(sel, text="", fg="#666666")

&#x20;       self.sel\_path.pack(side="left")



&#x20;       srch = ttk.Frame(self.root, padding=(8, 0, 8, 4))

&#x20;       srch.pack(fill="x")

&#x20;       ttk.Label(srch, text="Search:").pack(side="left")

&#x20;       self.search\_var = tk.StringVar()

&#x20;       self.search\_var.trace\_add("write", self.\_on\_search)

&#x20;       self.search\_entry = ttk.Entry(srch, textvariable=self.search\_var)

&#x20;       self.search\_entry.pack(side="left", fill="x", expand=True, padx=6)

&#x20;       self.search\_entry.bind("<Escape>", lambda e: self.search\_var.set(""))

&#x20;       self.root.bind("<Control-f>", lambda e: (self.search\_entry.focus\_set(), "break")\[1])

&#x20;       ttk.Button(srch, text="\\u2715", width=3, command=lambda: self.search\_var.set("")).pack(side="left")

&#x20;       self.count\_lbl = ttk.Label(srch, text="", width=16, anchor="e")

&#x20;       self.count\_lbl.pack(side="left", padx=(6, 0))



&#x20;       pane = ttk.PanedWindow(self.root, orient="vertical")

&#x20;       pane.pack(fill="both", expand=True, padx=8, pady=(0, 4))



&#x20;       self.nb = ttk.Notebook(pane)

&#x20;       # Scripts tab (folder tree)

&#x20;       f1 = ttk.Frame(self.nb)

&#x20;       self.tree = ttk.Treeview(f1, columns=("path",), show="tree headings", selectmode="browse")

&#x20;       self.tree.heading("#0", text="Folder / script")

&#x20;       self.tree.heading("path", text="Full path")

&#x20;       self.tree.column("#0", width=380, anchor="w")

&#x20;       self.tree.column("path", width=620, anchor="w")

&#x20;       self.\_attach\_tree(f1, self.tree)

&#x20;       self.nb.add(f1, text="Scripts")

&#x20;       # Favorites tab

&#x20;       self.fav\_frame = ttk.Frame(self.nb)

&#x20;       self.fav\_tree = ttk.Treeview(

&#x20;           self.fav\_frame, columns=("name", "path"), show="headings", selectmode="browse"

&#x20;       )

&#x20;       self.fav\_tree.heading("name", text="Script")

&#x20;       self.fav\_tree.heading("path", text="Full path")

&#x20;       self.fav\_tree.column("name", width=280, anchor="w")

&#x20;       self.fav\_tree.column("path", width=720, anchor="w")

&#x20;       self.\_attach\_tree(self.fav\_frame, self.fav\_tree)

&#x20;       self.nb.add(self.fav\_frame, text="\\u2605 Favorites")

&#x20;       pane.add(self.nb, weight=3)



&#x20;       for t in (self.tree, self.fav\_tree):

&#x20;           t.tag\_configure("sel", background="#cfe8ff")

&#x20;           t.tag\_configure("missing", foreground="#999999")

&#x20;           t.bind("<Double-1>", lambda e, t=t: self.\_on\_double(e, t))

&#x20;           t.bind("<Button-3>", lambda e, t=t: self.\_on\_context(e, t))

&#x20;       self.tree.bind("<<TreeviewOpen>>", lambda e: self.\_track\_open(True))

&#x20;       self.tree.bind("<<TreeviewClose>>", lambda e: self.\_track\_open(False))



&#x20;       self.menu = tk.Menu(self.root, tearoff=0)

&#x20;       self.menu.add\_command(label="Select", command=lambda: self.select\_script(self.\_ctx\_path))

&#x20;       self.menu.add\_command(label="Mark / unmark favorite",

&#x20;                             command=lambda: self.toggle\_favorite(self.\_ctx\_path))



&#x20;       con = ttk.Frame(pane)

&#x20;       self.console = ScrolledText(

&#x20;           con, state="disabled", wrap="word", height=10, font=("Consolas", 10),

&#x20;           background="#111111", foreground="#e6e6e6",

&#x20;       )

&#x20;       self.console.pack(fill="both", expand=True)

&#x20;       self.console.tag\_configure("stderr", foreground="#ff6b6b")

&#x20;       self.console.tag\_configure("info", foreground="#8aa0b8")

&#x20;       pane.add(con, weight=2)



&#x20;       self.info\_var = tk.StringVar()

&#x20;       tk.Label(self.root, textvariable=self.info\_var, fg="#666666", anchor="w").pack(

&#x20;           fill="x", padx=8, pady=(0, 4)

&#x20;       )



&#x20;   @staticmethod

&#x20;   def \_attach\_tree(frame, tree):

&#x20;       vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)

&#x20;       hs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)

&#x20;       tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)

&#x20;       tree.grid(row=0, column=0, sticky="nsew")

&#x20;       vs.grid(row=0, column=1, sticky="ns")

&#x20;       hs.grid(row=1, column=0, sticky="ew")

&#x20;       frame.rowconfigure(0, weight=1)

&#x20;       frame.columnconfigure(0, weight=1)



&#x20;   def set\_status(self, state, detail=""):

&#x20;       text = state + (f" - {detail}" if detail else "")

&#x20;       self.status\_lbl.configure(text=text, fg=COLORS.get(state, "#000000"))



&#x20;   def \_append(self, text, tag=None):

&#x20;       c = self.console

&#x20;       c.configure(state="normal")

&#x20;       c.insert("end", text, tag)

&#x20;       if int(c.index("end-1c").split(".")\[0]) > 50000:  # keep the widget light

&#x20;           c.delete("1.0", "10000.0")

&#x20;       c.see("end")

&#x20;       c.configure(state="disabled")



&#x20;   # ---- search / lists

&#x20;   def \_tokens(self):

&#x20;       return self.search\_var.get().lower().split()



&#x20;   def \_on\_search(self, \*\_):

&#x20;       if self.\_search\_job:

&#x20;           self.root.after\_cancel(self.\_search\_job)

&#x20;       self.\_search\_job = self.root.after(150, self.\_apply\_filter)



&#x20;   def \_apply\_filter(self):

&#x20;       self.\_search\_job = None

&#x20;       total, shown = self.\_rebuild\_tree()

&#x20;       self.\_rebuild\_favs()

&#x20;       self.count\_lbl.configure(

&#x20;           text=f"{shown} / {total}" if self.\_tokens() else f"{total} scripts"

&#x20;       )

&#x20;       self.\_update\_info()



&#x20;   def \_label(self, path):

&#x20;       return ("\\u2605 " if path in self.favs else "") + os.path.basename(path)



&#x20;   def \_rebuild\_tree(self):

&#x20;       tree = self.tree

&#x20;       tree.delete(\*tree.get\_children())

&#x20;       tokens = self.\_tokens()

&#x20;       filtering = bool(tokens)

&#x20;       nodes = {}

&#x20;       total = shown = 0

&#x20;       for s in self.mem\["scripts"]:

&#x20;           root = self.\_root\_for(s\["path"])

&#x20;           if root is None:

&#x20;               continue

&#x20;           total += 1

&#x20;           name\_l = s\["name"].lower()

&#x20;           if tokens and not all(t in name\_l for t in tokens):

&#x20;               continue

&#x20;           shown += 1

&#x20;           parts = os.path.relpath(s\["path"], root).split(os.sep)

&#x20;           node = nodes.setdefault(root, {"dirs": {}, "files": \[]})

&#x20;           for d in parts\[:-1]:

&#x20;               node = node\["dirs"].setdefault(d, {"dirs": {}, "files": \[]})

&#x20;           node\["files"].append(s)

&#x20;       for root in sorted(nodes, key=str.lower):

&#x20;           iid = "d:" + root

&#x20;           tree.insert("", "end", iid=iid, text=root, values=("",), tags=("folder",),

&#x20;                       open=filtering or iid in self.open\_dirs)

&#x20;           self.\_insert\_node(iid, root, nodes\[root], filtering)

&#x20;       return total, shown



&#x20;   def \_insert\_node(self, parent, path, node, filtering):

&#x20;       tree = self.tree

&#x20;       for dname in sorted(node\["dirs"], key=str.lower):

&#x20;           dpath = os.path.join(path, dname)

&#x20;           iid = "d:" + dpath

&#x20;           tree.insert(parent, "end", iid=iid, text=dname, values=("",), tags=("folder",),

&#x20;                       open=filtering or iid in self.open\_dirs)

&#x20;           self.\_insert\_node(iid, dpath, node\["dirs"]\[dname], filtering)

&#x20;       for s in sorted(node\["files"], key=lambda s: s\["name"].lower()):

&#x20;           tags = ("file", "sel") if s\["path"] == self.selected else ("file",)

&#x20;           tree.insert(parent, "end", iid="f:" + s\["path"], text=self.\_label(s\["path"]),

&#x20;                       values=(s\["path"],), tags=tags)



&#x20;   def \_rebuild\_favs(self):

&#x20;       fav = self.fav\_tree

&#x20;       fav.delete(\*fav.get\_children())

&#x20;       tokens = self.\_tokens()

&#x20;       for p in sorted(self.favs, key=lambda p: (os.path.basename(p).lower(), p.lower())):

&#x20;           name = os.path.basename(p)

&#x20;           if tokens and not all(t in name.lower() for t in tokens):

&#x20;               continue

&#x20;           tags = \["file"]

&#x20;           if p == self.selected:

&#x20;               tags.append("sel")

&#x20;           if not os.path.isfile(p):

&#x20;               tags.append("missing")

&#x20;           fav.insert("", "end", iid="fav:" + p, values=(name, p), tags=tuple(tags))

&#x20;       self.nb.tab(self.fav\_frame, text=f"\\u2605 Favorites ({len(self.favs)})")



&#x20;   def \_track\_open(self, is\_open):

&#x20;       if self.\_tokens():  # while searching everything is forced open

&#x20;           return

&#x20;       iid = self.tree.focus()

&#x20;       if iid.startswith("d:"):

&#x20;           (self.open\_dirs.add if is\_open else self.open\_dirs.discard)(iid)



&#x20;   def \_update\_info(self):

&#x20;       if not self.roots:

&#x20;           msg = "No scan paths in config.toml - edit it and press SCAN"

&#x20;       elif not self.mem\["scanned\_at"]:

&#x20;           msg = "No inventory yet - press SCAN"

&#x20;       else:

&#x20;           msg = f"Scanned {self.mem\['scanned\_at']}"

&#x20;           old = {os.path.normcase(p) for p in self.mem\["scanned\_paths"]}

&#x20;           new = {os.path.normcase(p) for p in self.roots}

&#x20;           if old != new:

&#x20;               msg += " - config.toml paths changed, press SCAN"

&#x20;       self.info\_var.set(msg)



&#x20;   # ---- selection / favorites

&#x20;   def \_tag\_sel(self, path, on):

&#x20;       for tree, iid in ((self.tree, "f:" + path), (self.fav\_tree, "fav:" + path)):

&#x20;           if tree.exists(iid):

&#x20;               tags = set(tree.item(iid, "tags"))

&#x20;               (tags.add if on else tags.discard)("sel")

&#x20;               tree.item(iid, tags=tuple(tags))



&#x20;   def select\_script(self, path):

&#x20;       if not path:

&#x20;           return

&#x20;       if self.selected:

&#x20;           self.\_tag\_sel(self.selected, False)

&#x20;       self.selected = path

&#x20;       self.mem\["last\_selected"] = path

&#x20;       self.\_tag\_sel(path, True)

&#x20;       self.\_update\_selected\_label()



&#x20;   def \_update\_selected\_label(self):

&#x20;       if not self.selected:

&#x20;           self.sel\_name.configure(text="(none)")

&#x20;           self.sel\_path.configure(text="double-click a script to select it")

&#x20;           return

&#x20;       self.sel\_name.configure(text=os.path.basename(self.selected))

&#x20;       note = "" if os.path.isfile(self.selected) else "   (file not found)"

&#x20;       self.sel\_path.configure(text=self.selected + note)



&#x20;   def \_on\_double(self, event, tree):

&#x20;       iid = tree.identify\_row(event.y)

&#x20;       if iid and (iid.startswith("f:") or iid.startswith("fav:")):

&#x20;           self.select\_script(tree.set(iid, "path"))



&#x20;   def \_on\_context(self, event, tree):

&#x20;       iid = tree.identify\_row(event.y)

&#x20;       if not iid:

&#x20;           return

&#x20;       path = tree.set(iid, "path")

&#x20;       if not path:

&#x20;           return

&#x20;       tree.selection\_set(iid)

&#x20;       self.\_ctx\_path = path

&#x20;       try:

&#x20;           self.menu.tk\_popup(event.x\_root, event.y\_root)

&#x20;       finally:

&#x20;           self.menu.grab\_release()



&#x20;   def \_highlighted\_script(self):

&#x20;       on\_fav = self.nb.index(self.nb.select()) == 1

&#x20;       tree = self.fav\_tree if on\_fav else self.tree

&#x20;       sel = tree.selection()

&#x20;       return (tree.set(sel\[0], "path") or None) if sel else None



&#x20;   def toggle\_favorite(self, path=None):

&#x20;       path = path or self.\_highlighted\_script() or self.selected

&#x20;       if not path:

&#x20;           messagebox.showinfo("GASPAR2", "Highlight or double-click a script first.")

&#x20;           return

&#x20;       if path in self.favs:

&#x20;           self.favs.discard(path)

&#x20;       else:

&#x20;           self.favs.add(path)

&#x20;       self.mem\["favorites"] = sorted(self.favs)

&#x20;       self.\_save()

&#x20;       iid = "f:" + path

&#x20;       if self.tree.exists(iid):

&#x20;           self.tree.item(iid, text=self.\_label(path))

&#x20;       self.\_rebuild\_favs()



&#x20;   def \_save(self):

&#x20;       try:

&#x20;           save\_memory(self.mem)

&#x20;           return True

&#x20;       except OSError as e:

&#x20;           self.set\_status("Failed", f"memory.json: {e}")

&#x20;           return False



&#x20;   # ---- scan

&#x20;   def start\_scan(self):

&#x20;       if self.scanning:

&#x20;           return

&#x20;       err = self.apply\_config()

&#x20;       if err:

&#x20;           self.set\_status("Failed", err)

&#x20;           return

&#x20;       if not self.roots:

&#x20;           self.\_update\_info()

&#x20;           self.set\_status("Failed", "no paths in config.toml")

&#x20;           return

&#x20;       self.scanning = True

&#x20;       self.scan\_btn.state(\["disabled"])

&#x20;       self.set\_status("Scanning", "0 folders, 0 scripts")

&#x20;       threading.Thread(

&#x20;           target=self.\_scan\_worker,

&#x20;           args=(list(self.roots), set(self.cfg\["exclude"])),

&#x20;           daemon=True,

&#x20;       ).start()



&#x20;   def \_scan\_worker(self, roots, exclude):

&#x20;       scripts, seen, missing = \[], set(), \[]

&#x20;       dirs = skipped = 0

&#x20;       last = time.time()

&#x20;       try:

&#x20;           for root in roots:

&#x20;               if not os.path.isdir(root):

&#x20;                   missing.append(root)

&#x20;                   continue

&#x20;               stack = \[root]

&#x20;               while stack:

&#x20;                   d = stack.pop()

&#x20;                   dirs += 1

&#x20;                   try:

&#x20;                       it = os.scandir(d)

&#x20;                   except OSError:          # access denied, vanished, etc.

&#x20;                       skipped += 1

&#x20;                       continue

&#x20;                   with it:

&#x20;                       while True:

&#x20;                           try:

&#x20;                               entry = next(it)

&#x20;                           except StopIteration:

&#x20;                               break

&#x20;                           except OSError:

&#x20;                               skipped += 1

&#x20;                               break

&#x20;                           try:

&#x20;                               name\_l = entry.name.lower()

&#x20;                               if entry.is\_symlink() or \_isjunction(entry.path):

&#x20;                                   continue

&#x20;                               if entry.is\_dir(follow\_symlinks=False):

&#x20;                                   if name\_l not in exclude:

&#x20;                                       stack.append(entry.path)

&#x20;                               elif name\_l.endswith(".py") and entry.is\_file(follow\_symlinks=False):

&#x20;                                   key = os.path.normcase(entry.path)

&#x20;                                   if key not in seen:

&#x20;                                       seen.add(key)

&#x20;                                       scripts.append({"name": entry.name, "path": entry.path})

&#x20;                           except OSError:

&#x20;                               skipped += 1

&#x20;                   now = time.time()

&#x20;                   if now - last > 0.25:

&#x20;                       last = now

&#x20;                       self.q.put(("scan\_progress", dirs, len(scripts)))

&#x20;           if len(missing) == len(roots):

&#x20;               raise OSError("none of the configured paths exists")

&#x20;           stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

&#x20;           self.q.put(("scan\_done", scripts, stamp, skipped, missing, ""))

&#x20;       except Exception as e:  # whole scan failed: keep the old inventory

&#x20;           self.q.put(("scan\_done", None, "", skipped, missing, str(e)))



&#x20;   # ---- run

&#x20;   def run\_selected(self):

&#x20;       if self.running:

&#x20;           messagebox.showinfo("GASPAR2", "A script is already running.")

&#x20;           return

&#x20;       if not self.selected:

&#x20;           messagebox.showinfo("GASPAR2", "Double-click a script to select it first.")

&#x20;           return

&#x20;       path = self.selected

&#x20;       if not os.path.isfile(path):

&#x20;           self.set\_status("Failed", "file not found")

&#x20;           self.\_append(f"\[file not found: {path}]\\n", "stderr")

&#x20;           return

&#x20;       cfg, err = read\_config()

&#x20;       if err:

&#x20;           self.set\_status("Failed", err)

&#x20;           return



&#x20;       env = os.environ.copy()

&#x20;       env\["PYTHONUNBUFFERED"] = "1"

&#x20;       env\["PYTHONIOENCODING"] = "utf-8"

&#x20;       exe = python\_exe(cfg\["python"])

&#x20;       self.console.configure(state="normal")

&#x20;       self.console.delete("1.0", "end")

&#x20;       self.console.configure(state="disabled")

&#x20;       self.\_append(f"\[{exe} -u {path}]\\n", "info")

&#x20;       try:

&#x20;           self.proc = subprocess.Popen(

&#x20;               \[exe, "-u", path],

&#x20;               cwd=os.path.dirname(path),

&#x20;               stdin=subprocess.DEVNULL,

&#x20;               stdout=subprocess.PIPE,

&#x20;               stderr=subprocess.PIPE,

&#x20;               env=env,

&#x20;               creationflags=getattr(subprocess, "CREATE\_NO\_WINDOW", 0),

&#x20;           )

&#x20;       except OSError as e:

&#x20;           self.set\_status("Failed", "could not start")

&#x20;           self.\_append(f"\[could not start: {e}]\\n", "stderr")

&#x20;           return



&#x20;       self.running = True

&#x20;       self.run\_btn.state(\["disabled"])

&#x20;       self.set\_status("Running", os.path.basename(path))

&#x20;       self.\_save()

&#x20;       threading.Thread(target=self.\_watch, args=(self.proc,), daemon=True).start()



&#x20;   def \_watch(self, proc):

&#x20;       t\_out = threading.Thread(target=self.\_pump, args=(proc.stdout, "stdout"), daemon=True)

&#x20;       t\_err = threading.Thread(target=self.\_pump, args=(proc.stderr, "stderr"), daemon=True)

&#x20;       t\_out.start()

&#x20;       t\_err.start()

&#x20;       code = proc.wait()

&#x20;       t\_out.join(5)

&#x20;       t\_err.join(5)

&#x20;       self.q.put(("exit", code))



&#x20;   def \_pump(self, pipe, stream):

&#x20;       dec = codecs.getincrementaldecoder("utf-8")("replace")

&#x20;       try:

&#x20;           while True:

&#x20;               chunk = pipe.read1(4096)  # returns as soon as any data is available

&#x20;               if not chunk:

&#x20;                   break

&#x20;               text = dec.decode(chunk)

&#x20;               if text:

&#x20;                   self.q.put(("out", stream, text))

&#x20;       except (OSError, ValueError):

&#x20;           pass



&#x20;   # ---- event loop

&#x20;   def \_poll(self):

&#x20;       try:

&#x20;           for \_ in range(300):

&#x20;               self.\_handle(self.q.get\_nowait())

&#x20;       except queue.Empty:

&#x20;           pass

&#x20;       self.root.after(50, self.\_poll)



&#x20;   def \_handle(self, ev):

&#x20;       kind = ev\[0]

&#x20;       if kind == "out":

&#x20;           self.\_append(ev\[2], "stderr" if ev\[1] == "stderr" else None)

&#x20;       elif kind == "exit":

&#x20;           code = ev\[1]

&#x20;           self.running = False

&#x20;           self.run\_btn.state(\["!disabled"])

&#x20;           self.\_append(f"\\n\[process exited with code {code}]\\n", "info")

&#x20;           if code == 0:

&#x20;               self.set\_status("Completed", "exit code 0")

&#x20;           else:

&#x20;               self.set\_status("Failed", f"exit code {code}")

&#x20;       elif kind == "scan\_progress":

&#x20;           self.set\_status("Scanning", f"{ev\[1]} folders, {ev\[2]} scripts")

&#x20;       elif kind == "scan\_done":

&#x20;           \_, scripts, stamp, skipped, missing, err = ev

&#x20;           self.scanning = False

&#x20;           self.scan\_btn.state(\["!disabled"])

&#x20;           if scripts is None:

&#x20;               self.set\_status("Failed", f"scan: {err}")

&#x20;               return

&#x20;           self.mem\["scripts"] = scripts

&#x20;           self.mem\["scanned\_at"] = stamp

&#x20;           self.mem\["scanned\_paths"] = list(self.roots)

&#x20;           saved = self.\_save()

&#x20;           self.\_apply\_filter()

&#x20;           if saved:

&#x20;               extra = ""

&#x20;               if skipped:

&#x20;                   extra += f", {skipped} inaccessible skipped"

&#x20;               if missing:

&#x20;                   extra += f", {len(missing)} path(s) not found"

&#x20;               self.set\_status("Completed", f"scan: {len(scripts)} scripts{extra}")



&#x20;   def on\_close(self):

&#x20;       if self.running and not messagebox.askokcancel(

&#x20;           "GASPAR2", "A script is still running. Close GASPAR2 anyway?"

&#x20;       ):

&#x20;           return

&#x20;       self.\_save()

&#x20;       self.root.destroy()





def main():

&#x20;   root = tk.Tk()

&#x20;   if tomllib is None:

&#x20;       messagebox.showerror("GASPAR2", "GASPAR2 needs Python 3.11 or newer (tomllib).")

&#x20;       return

&#x20;   Gaspar2(root)

&#x20;   root.mainloop()





if \_\_name\_\_ == "\_\_main\_\_":

&#x20;   main()









