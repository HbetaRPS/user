[[update]]




# 1. Enlaces y notas

| Sintaxis | Qué hace | |---|---| | `[[Nombre]]` | Enlaza a otra nota. | | `[[Nombre de nota|Texto]]` | Enlaza a una nota, pero muestra otro texto. | | `[[Nombre#Sección]]` | Enlaza a una sección de otra nota. | | `[[#Sección]]` | Enlaza a una sección de la nota actual. | | `[[Nombre^bloque]]` | Enlaza a un bloque específico de otra nota. | | `![[Nombre]]` | Inserta el contenido de otra nota. | | `![[imagen.png]]` | Muestra una imagen dentro de la nota. | | `[[Nombre de nota.canvas]]` | Enlaza a un archivo Canvas, si existe. |











# 2. Enlaces Markdown y archivos externos

|Sintaxis|Qué hace|
|---|---|
|`[Texto](https://example.com)`|Enlace a una página web.|
|`[Texto](archivo.pdf)`|Enlace a un archivo, si la ruta es válida.|
|`![Descripción](imagen.png)`|Inserta una imagen usando Markdown.|
|`<https://example.com>`|Muestra un enlace web directo.|
|`[[Documento.pdf]]`|Enlaza a un archivo del vault, si Obsidian lo reconoce.|

Diferencia importante: `[[...]]` es la sintaxis de enlaces internos de Obsidian. `[...](...)` es la sintaxis de enlaces de Markdown.



# 3. Títulos y estructura

|Sintaxis|Qué hace|
|---|---|
|`# Título`|Título de nivel 1.|
|`## Título`|Título de nivel 2.|
|`### Título`|Título de nivel 3.|
|`#### Título`|Título de nivel 4.|
|`---`|Inserta una línea horizontal.|
|`>` Texto|Crea una cita.|
|`- Elemento`|Crea una lista con viñetas.|
|`1. Elemento`|Crea una lista numerada.|
|`- Sub elemento`|Crea un elemento anidado con sangría.|

# 4. Formato de texto

`**texto**`

Negrita

`*texto*`

Cursiva

`~~texto~~`

Tachado

`==texto==`

Texto resaltado

`` `texto` ``

`Código en línea`

`**_texto_**`

Negrita y cursiva



# 5. Listas de tareas y casillas

|Sintaxis|Qué hace|
|---|---|
|`- [ ] Tarea`|Tarea pendiente.|
|`- [x] Tarea`|Tarea completada.|
|`- [ ] Revisar [[Documento]]`|Tarea pendiente con enlace a una nota.|
|`- [ ] Tarea 1` seguido de `- [ ] Tarea 2`|Lista de tareas.|

Ejemplo:

```
## Pendientes
- [ ] Revisar expediente
- [ ] Actualizar [[CASO ID]]
- [x] Descargar documentos
```





# 6. Etiquetas o tags

|Sintaxis|Qué hace|
|---|---|
|`#trabajo`|Etiqueta o tag.|
|`#proyectos/GASPAR`|Etiqueta jerárquica.|
|`#pendiente`|Otra etiqueta para clasificar.|
|`[[Trabajo]]`|Enlace a una nota, no una etiqueta.|

Las etiquetas te permiten agrupar notas por tema sin tener que crear enlaces entre todas ellas.

Ojo: `#` también se utiliza para títulos al comienzo de una línea. `#trabajo` es un tag, mientras que `# Trabajo` es un encabezado.







# 7. Propiedades de una nota (YAML)

Al comienzo de una nota puedes escribir:

```
---
tipo: proyecto
estado: activo
fecha: 2026-10-21
tags:
  - trabajo
  - automatizacion
relacionado: "[[GASPAR]]"
---
```

Estas propiedades sirven para clasificar, filtrar y consultar notas. Los valores entre comillas que contienen enlaces pueden necesitar tratamiento especial según el plugin o la consulta que utilices.

|Propiedad|Uso habitual|
|---|---|
|`tipo:`|Tipo de documento.|
|`estado:`|Estado actual.|
|`fecha:`|Fecha relevante.|
|`tags:`|Etiquetas asociadas.|
|`relacionado:`|Nota relacionada.|





# 8. Bloques de código

Tres acentos graves abren y cierran un bloque de código:

````
```python
print("Hola, Obsidian")
```
````

También puedes indicar el lenguaje: `python`, `powershell`, `javascript`, `json`, etc. Esto activa el resaltado de sintaxis correspondiente.






# 9. Otros símbolos útiles

| Sintaxis | Qué significa | |---|---| | `%% comentario %%` | Comentario oculto en la vista de lectura de Obsidian. | | `^identificador` | Identificador de bloque, normalmente al final de un párrafo. | | `[[Nota#^identificador]]` | Enlace a ese bloque. | | `| Columna | Columna |` | Sintaxis para crear tablas Markdown. | | `$x^2$` | Fórmula matemática en línea, cuando está habilitado el renderizado matemático. | | `$$x^2$$` | Fórmula matemática en bloque. | | `&nbsp;` | Espacio no separable en contextos compatibles con HTML. |







# 10. Símbolos que parecen especiales, pero no siempre lo son

|Símbolo|Interpretación|
|---|---|
|`(texto)`|Paréntesis normales.|
|`[texto]`|Corchetes normales, salvo que formen parte de otra sintaxis.|
|`{texto}`|Llaves normales, salvo en consultas, plantillas o código.|
|`@persona`|No es un enlace interno nativo por sí solo.|
|`$variable`|No es una variable nativa general de las notas.|
|`![[Nota]]`|La exclamación sí cambia la función: incrusta la nota.|





## Los 8 que aprendería primero

[[Nota]]

Conectar notas

Copiar

![[Nota]]

Mostrar contenido de otra nota

Copiar






# Título

Organizar secciones

Copiar

**texto**

Resaltar en negrita

Copiar

- [ ] Tarea

Crear pendientes

Copiar

#etiqueta

Clasificar notas

Copiar

[Texto](URL)

Enlazar páginas web

Copiar

%% comentario %%

Añadir comentarios ocultos en lectura

Copiar

Mi recomendación: aprende primero `[[...]]`, `![[...]]`, los encabezados, las etiquetas y las propiedades. Son los que más te ayudarán a construir una biblioteca interconectada de información, en vez de tener simplemente muchas notas aisladas. Algunas funciones adicionales dependen de plugins instalados.


