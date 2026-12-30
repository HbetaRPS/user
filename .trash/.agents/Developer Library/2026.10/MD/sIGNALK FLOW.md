
# SIGNAL FLOW

## Estándar contextual para diagramas de procesos, datos y sistemas

**Propósito:** establecer un estándar reutilizable para crear, documentar y mantener diagramas Mermaid que representen el funcionamiento real de programas, automatizaciones, procesos de datos y arquitecturas de sistemas.

El estándar define tanto las reglas visuales como las reglas contextuales y semánticas necesarias para producir diagramas coherentes entre proyectos.

---

# 1. PRINCIPIO FUNDAMENTAL

Un Signal Flow debe explicar cómo funciona un sistema, cómo circula la información y cómo se relacionan sus componentes.

El diagrama no es una ilustración decorativa. Es una representación visual del comportamiento del sistema.

Cada diagrama debe responder, según corresponda, a las siguientes preguntas:

- ¿Cuál es la fuente de los datos?
    
- ¿Qué entradas recibe el sistema?
    
- ¿Qué procesos transforman o validan esas entradas?
    
- ¿Qué decisiones modifican el flujo?
    
- ¿Qué resultados produce cada proceso?
    
- ¿Dónde se almacenan o registran los resultados?
    
- ¿Qué validaciones garantizan la integridad de las salidas?
    
- ¿Cómo se relacionan los componentes y las etapas?
    
- ¿Qué sucede cuando ocurre un error o una validación falla?
    

No todos los diagramas necesitan responder todas las preguntas. La estructura debe corresponder al alcance real del sistema representado.

# 2. CUÁNDO APLICAR EL ESTÁNDAR

Utilizar este estándar cuando se solicite representar visualmente:

- Flujos de datos entre archivos, aplicaciones y componentes.
    
- Procesos de automatización.
    
- Arquitecturas de programas.
    
- Pipelines de extracción, transformación y generación de datos.
    
- Procesos de importación y exportación.
    
- Flujos de validación y manejo de errores.
    
- Sistemas con múltiples fuentes de datos.
    
- Procesos de generación de documentos y reportes.
    
- Integraciones entre aplicaciones.
    
- Secuencias operacionales con entradas, procesos y salidas.
    

Seleccionar el tipo de diagrama que mejor represente la necesidad.

**Regla:** el término Signal Flow identifica el estándar de representación utilizado en el proyecto; no obliga a representar todos los sistemas como una secuencia lineal si existen ramas, ciclos, procesos paralelos o decisiones.

# 3. REGLAS CONTEXTUALES

## 3.1. Fidelidad al sistema

El contenido del diagrama debe derivarse de los requisitos, las especificaciones, el código o el comportamiento verificado del sistema.

- No inventar componentes, funciones, archivos o integraciones.
    
- No presentar propuestas como si fueran funcionalidades implementadas.
    
- No omitir etapas críticas que cambien el resultado.
    
- No confundir fuentes de datos con procesos de transformación.
    
- No confundir archivos de salida con etapas de procesamiento.
    
- Representar las validaciones cuando formen parte de los requisitos.
    
- Diferenciar las operaciones actuales de las funcionalidades propuestas.
    
- Mantener la lógica del sistema aunque sea necesario reorganizar visualmente el diagrama.
    

Cuando existan incertidumbres relevantes, documentarlas o solicitar aclaración en lugar de asumir una arquitectura inexistente.

## 3.2. Representación de datos

Cuando un flujo procese información, representar explícitamente las etapas pertinentes:

1. Entrada o adquisición.
    
2. Lectura y detección de estructura.
    
3. Normalización y transformación.
    
4. Validación.
    
5. Procesamiento.
    
6. Generación de resultados.
    
7. Persistencia o exportación.
    
8. Verificación y entrega.
    

Esta secuencia es una guía, no una obligación. Las etapas se deben incluir, omitir o reordenar según el funcionamiento real.

## 3.3. Relaciones y dependencias

Las flechas deben representar relaciones reales entre componentes.

- Una flecha indica una dependencia, transferencia de datos o secuencia de ejecución.
    
- Las bifurcaciones deben mostrar las rutas alternativas cuando sean relevantes.
    
- Los ciclos deben representarse cuando exista repetición.
    
- Los procesos paralelos deben distinguirse de los procesos secuenciales.
    
- Las dependencias de múltiples entradas deben ser visibles.
    
- Las validaciones deben conectarse con las etapas que realmente dependen de sus resultados.
    

No conectar componentes solamente para mejorar la apariencia.

## 3.4. Errores y excepciones

Cuando el sistema requiera manejo de errores, incluir las rutas pertinentes, por ejemplo:

- Entrada inválida.
    
- Campo obligatorio ausente.
    
- Archivo inaccesible.
    
- Error de procesamiento.
    
- Resultado incompleto.
    
- Fallo de exportación.
    
- Validación fallida.
    
- Registro omitido o enviado a revisión.
    

No es necesario mostrar todas las excepciones técnicas en un diagrama de alto nivel. Los detalles pueden representarse en un diagrama complementario.

## 3.5. Nivel de detalle

Ajustar el detalle a la finalidad del diagrama.

**Nivel 1 — Conceptual:** componentes principales, entradas, procesos y resultados.

**Nivel 2 — Operacional:** etapas, dependencias, validaciones y archivos generados.

**Nivel 3 — Técnico:** componentes internos, bifurcaciones, mecanismos de control, manejo de errores y detalles de implementación.

Preferir el diagrama más sencillo que conserve toda la información necesaria para comprender el funcionamiento.

Cuando un sistema sea demasiado complejo, dividirlo en varios diagramas relacionados en lugar de reducir excesivamente el tamaño del texto.

# 4. ESTÁNDAR VISUAL APROBADO

## 4.1. Identidad visual

Todos los diagramas deben conservar una estética sobria, profesional y consistente.

Características obligatorias:

- Paleta azul suave.
    
- Fondos claros.
    
- Bordes azul grisáceo.
    
- Texto oscuro con contraste legible.
    
- Líneas y flechas discretas.
    
- Tipografía y tamaños uniformes.
    
- Jerarquía visual basada en la función de los nodos.
    
- Espaciado suficiente para facilitar la lectura.
    
- Ausencia de colores brillantes innecesarios.
    
- Ausencia de efectos decorativos que dificulten la interpretación.
    

La apariencia debe corresponder al estilo de referencia aprobado por el usuario.

## 4.2. Paleta de colores

### Procesos y etapas ordinarias

- Fondo: `#E5EFFB`
    
- Borde: `#6488B8`
    
- Texto: `#203654`
    
- Grosor del borde: `1px`
    

### Salidas y artefactos

- Fondo: `#D5E5F8`
    
- Borde: `#527BAE`
    
- Texto: `#203654`
    
- Grosor del borde: `1px`
    

### Resultado final o entrega

- Fondo: `#BFD7F2`
    
- Borde: `#416A9B`
    
- Texto: `#183451`
    
- Grosor del borde: `1.5px`
    

### Conexiones

- Color: `#6488B8`
    
- Grosor: `1px`
    

No asignar colores distintos a cada categoría de proceso sin una necesidad funcional explícita.

La intensidad del azul debe comunicar una jerarquía visual discreta, no crear un sistema de colores arbitrario.

## 4.3. Tipografía y tamaños

Mantener la tipografía, los tamaños de texto y la presentación general del diagrama de referencia aprobado.

- No introducir fuentes decorativas.
    
- No cambiar arbitrariamente el tamaño de los nodos.
    
- No aumentar el texto de determinados nodos únicamente para destacarlos.
    
- Mantener etiquetas breves y legibles.
    
- Evitar diferencias tipográficas innecesarias entre procesos, entradas y salidas.
    

Mermaid y el renderizador utilizado pueden aplicar sus propios valores tipográficos. No declarar que una fuente o un tamaño exacto están garantizados si el renderizador no los permite controlar.

## 4.4. Dirección y distribución

Utilizar `flowchart TD` como orientación predeterminada.

Esto organiza el flujo de arriba hacia abajo y favorece la lectura de las entradas hacia las salidas.

Cambiar la dirección únicamente cuando la naturaleza del sistema o la legibilidad lo justifiquen.

Evitar:

- Cruces innecesarios entre flechas.
    
- Líneas que oculten etiquetas.
    
- Nodos excesivamente largos.
    
- Ramas que no correspondan a decisiones reales.
    
- Distribuciones que obliguen a seguir conexiones ambiguas.
    

# 5. REGLAS DE NOMENCLATURA

## 5.1. Etiquetas

Utilizar etiquetas claras, específicas y breves.

Preferir:

- `Excel de entrada`
    
- `Validar CASO ID`
    
- `Normalizar mergefields`
    
- `Generar Word`
    
- `Exportar PDF`
    
- `Validar resultados`
    

Evitar etiquetas vagas como:

- `Proceso`
    
- `Datos`
    
- `Paso 1`
    
- `Sistema`
    
- `Final`
    

Las etiquetas deben describir la operación o el objeto representado.

## 5.2. Idioma

Utilizar español como idioma predeterminado para las etiquetas y las explicaciones.

Conservar nombres técnicos, identificadores, nombres de columnas, extensiones y términos propios del sistema cuando su traducción pueda introducir ambigüedad.

Por ejemplo, mantener `CASO ID`, `Mergefields`, `Word`, `PDF` y `bookmarks` cuando correspondan a los nombres utilizados en el proyecto.

## 5.3. Identificadores Mermaid

Utilizar identificadores internos simples y únicos, como `A`, `B`, `C` o nombres descriptivos.

Los identificadores internos no necesitan coincidir con los nombres visibles de los componentes.

Mantener consistencia en las declaraciones de clases y sus asignaciones.

# 6. CONVENCIONES TÉCNICAS MERMAID

Utilizar una estructura consistente:

1. Declarar el tipo de diagrama.
    
2. Definir los nodos y sus conexiones.
    
3. Declarar los estilos mediante `classDef`.
    
4. Asignar clases a los nodos.
    
5. Declarar el estilo predeterminado de las conexiones mediante `linkStyle default`.
    

Plantilla de referencia:

```
flowchart TD
    A["Entrada"] --> B["Proceso"]
    B --> C["Validación"]
    C --> D["Resultado"]

    classDef process fill:#E5EFFB,stroke:#6488B8,color:#203654,stroke-width:1px
    classDef output fill:#D5E5F8,stroke:#527BAE,color:#203654,stroke-width:1px
    classDef final fill:#BFD7F2,stroke:#416A9B,color:#183451,stroke-width:1.5px

    class A,B,C process
    class D output

    linkStyle default stroke:#6488B8,stroke-width:1px
```

La plantilla es una referencia de estilo, no una arquitectura obligatoria.

En cada diagrama, adaptar los nodos, las conexiones y las asignaciones de clases a la función real de cada componente.

# 7. CLASIFICACIÓN VISUAL DE LOS NODOS

## Procesos

Aplicar la clase `process` a las etapas de procesamiento, lectura, transformación, normalización y validación.

## Salidas

Aplicar la clase `output` a los artefactos o resultados que correspondan, como archivos, reportes, documentos o exportaciones.

## Resultado final

Aplicar la clase `final` al resultado de entrega principal cuando sea útil establecer esa jerarquía.

No es obligatorio que todos los diagramas tengan un nodo final independiente. La clasificación debe representar el significado del flujo.

Si se utilizan decisiones, subprocesos o grupos, mantener la paleta azul aprobada y evitar añadir colores nuevos sin justificación.

# 8. PRESENTACIÓN Y ENTREGA

Cuando se solicite un diagrama:

- Entregar el código fuente Mermaid.
    
- Utilizar un bloque de código identificado como `mermaid`.
    
- Mostrar la vista previa visual cuando el entorno lo permita.
    
- Mantener el código editable.
    
- Conservar la paleta y las convenciones aprobadas.
    
- No sustituir el diagrama por una descripción textual cuando se haya solicitado expresamente el diagrama.
    
- No afirmar que la vista previa se ha renderizado correctamente sin poder verificarlo.
    

Cuando se solicite un archivo `SIGNAL FLOW.md`, incluir:

1. El título y el propósito del flujo.
    
2. El contexto del sistema representado.
    
3. Las instrucciones contextuales pertinentes.
    
4. El diagrama Mermaid correspondiente.
    
5. Las convenciones visuales aplicadas.
    

El archivo debe contener tanto las reglas reutilizables como el diagrama específico solicitado, sin limitarse a una muestra de colores.

# 9. VALIDACIÓN ANTES DE ENTREGAR

Antes de presentar un diagrama, comprobar:

- ¿Representa el funcionamiento real o la propuesta identificada?
    
- ¿Están incluidas las entradas principales?
    
- ¿Las transformaciones aparecen en el orden correcto?
    
- ¿Las decisiones y bifurcaciones son correctas?
    
- ¿Las salidas corresponden a los requisitos?
    
- ¿Las flechas representan dependencias reales?
    
- ¿Los nodos tienen etiquetas comprensibles?
    
- ¿Se conserva la paleta azul aprobada?
    
- ¿Los tamaños y la tipografía mantienen consistencia?
    
- ¿El código Mermaid es sintácticamente válido?
    
- ¿La vista previa funciona cuando el renderizador está disponible?
    
- ¿El nivel de detalle corresponde a la finalidad del diagrama?
    

Corregir las inconsistencias antes de entregar.

# 10. REGLA DE PRECEDENCIA

La exactitud del sistema tiene prioridad sobre la apariencia.

El estilo visual aprobado debe conservarse siempre que sea posible, pero no debe forzar una estructura incorrecta, ocultar dependencias o introducir pasos ficticios.

Si un requisito nuevo entra en conflicto con una convención visual, preservar el significado funcional y adaptar la distribución manteniendo la identidad visual.

Las modificaciones explícitas del usuario tienen prioridad sobre las preferencias predeterminadas.

---

# 11. APLICACIÓN: GASPAR MAIL MERGE — WORD + PDF

## Objetivo

Representar el flujo de datos y procesos del programa que selecciona un Excel de entrada, detecta la columna `CASO ID`, utiliza un modelo Word configurado, ejecuta el Mail Merge, genera el Word y el PDF con bookmarks por caso y produce el Reporte de Mociones.

## Diagrama

```
flowchart TD
    A["Excel de entrada"] --> B["Detectar columna CASO ID"]
    B --> C["Seleccionar modelo de Word"]
    C --> D["Normalizar mergefields"]
    D --> E["Configurar número de control"]
    E --> F["Ejecutar Mail Merge"]
    F --> G["Capturar valores finales"]
    G --> H["Word consolidado"]
    G --> I["PDF consolidado"]
    I --> J["Crear bookmarks por CASO ID"]
    G --> K["Reporte de Mociones Excel"]
    H --> L["Validar resultados"]
    J --> L
    K --> L
    L --> M["Entregar los 3 archivos"]

    classDef process fill:#E5EFFB,stroke:#6488B8,color:#203654,stroke-width:1px
    classDef output fill:#D5E5F8,stroke:#527BAE,color:#203654,stroke-width:1px
    classDef final fill:#BFD7F2,stroke:#416A9B,color:#183451,stroke-width:1.5px

    class A,B,C,D,E,F,G,L process
    class H,I,J,K output
    class M final

    linkStyle default stroke:#6488B8,stroke-width:1px
```

## Consideraciones de interpretación

- La selección del modelo debe representar la configuración real disponible en el programa.
    
- La normalización de mergefields corresponde a la configuración y equivalencia de campos, no a una sustitución arbitraria de códigos.
    
- Los valores finales deben corresponder al contenido realmente generado por Word.
    
- Los bookmarks deben señalar el comienzo del documento correspondiente a cada `CASO ID`.
    
- El reporte, el Word y el PDF deben corresponder al mismo lote de procesamiento.
    
- Las validaciones deben verificar la integridad de los tres resultados.
    

Este diagrama representa el flujo funcional previsto. La implementación debe verificarse contra el comportamiento real del programa.

---

# 12. ESTÁNDAR PERSISTENTE

El formato visual, las reglas contextuales y las convenciones técnicas de este documento constituyen el estándar predeterminado para futuros diagramas Signal Flow del proyecto.

Ante una nueva solicitud, adaptar el contenido al sistema correspondiente y conservar la identidad visual aprobada, sin exigir que el usuario vuelva a especificar los colores, las fuentes, los tamaños o las reglas generales.

**Principio final:** mismo lenguaje visual, contenido fiel al sistema y nivel de detalle adecuado al propósito.