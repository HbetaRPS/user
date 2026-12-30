# WIKI — Contrato Maestro

## 1. Identidad y propósito

Este documento es el contrato rector del sistema de conocimiento del vault. Su función es gobernar la creación, mantenimiento, consulta y revisión de la Wiki sin duplicar reglas ni crear contratos secundarios.

La Wiki no es un depósito de documentos aislados. Es un sistema de conocimiento persistente, interconectado, trazable y revisable por humanos. Su propósito es convertir información dispersa en conocimiento útil, verificable y mantenible.

### Principio rector

- El agente mantiene la Wiki.
- El usuario conserva la autoridad sobre el conocimiento y la estructura relevante.
- La evidencia original tiene prioridad sobre cualquier interpretación del agente.
- La aprobación humana es obligatoria para cambios estructurales, cambios del contrato y cambios que alteren el estado del conocimiento.

### Alcance

Este contrato aplica a la Wiki del vault y a cualquier operación relacionada con ingestión, síntesis, consultas, validación y mantenimiento del conocimiento.

No reemplaza ni invalida las reglas del repositorio. En caso de conflicto, prevalecen:

1. Reglas de seguridad de la plataforma.
2. Instrucciones del usuario.
3. AGENTS.md del repositorio.
4. FOLDER AUTHORITY.md del nivel relevante.
5. Este documento WIKI.md.
6. Reglas operativas específicas de agentes o herramientas.

---

## 2. Autoridad y gobernanza

### 2.1 Jerarquía de autoridad

La autoridad operativa se resuelve en este orden:

- Seguridad y restricciones del entorno
- Instrucciones explícitas del usuario
- AGENTS.md
- FOLDER AUTHORITY.md
- WIKI.md
- Guías o plantillas de operación del agente

### 2.2 Limitaciones de escritura

El sistema debe respetar el principio de que no existe permiso de escritura por lectura.

Importante: el acceso a una carpeta como fuente de información no equivale a permiso para editarla. Leer una carpeta protegida es una operación de consulta; escribir en la Wiki es una operación de síntesis. La diferencia entre "acceso a origen" y "destino de escritura" debe mantenerse siempre clara.

Los siguientes espacios están protegidos por read-only y solo pueden modificarse si el usuario o responsable lo autoriza explícitamente:

- 02_USER
- 03_SYSTEM
- 07_ARCHIVE

Cualquier intento de escribir en esos directorios sin autorización explícita debe rechazarse y reportarse como operación no autorizada.

El destino autorizado para el conocimiento sintetizado es la Wiki, no cualquiera de las carpetas protegidas. Las carpetas protegidas funcionan como fuentes de referencia y evidencia; la Wiki funciona como el espacio de trabajo de conocimiento generado.

### 2.3 Cambios estructurales

Los cambios estructurales requieren aprobación humana antes de efectuarse. Esto incluye:

- crear, mover, renombrar o eliminar carpetas de la estructura del conocimiento
- cambiar la organización de la Wiki
- reubicar el contrato maestro
- modificar estados aprobados de páginas relevantes
- cambiar convenciones de nomenclatura o relación

### 2.4 Cambios del contrato

El documento WIKI.md es la fuente normativa del sistema. Modificarlo debe hacerse con criterio explícito, documentado y revisado. No se puede cambiar este contrato por iniciativa automática del agente.

---

## 3. Principios fundamentales

1. Preservar la fuente original
   La evidencia original nunca debe alterarse ni reemplazarse por interpretaciones del agente.

2. Separar evidencia y conocimiento
   Las fuentes inmutables y el conocimiento generado deben mantenerse diferenciados.

3. Trazabilidad obligatoria
   Toda afirmación importante o síntesis nueva debe poder rastrearse a su fuente o a la evidencia que la respalda.

4. Aprobación humana
   El agente puede proponer, preparar o revisar cambios, pero no puede convertir conocimiento en aprobado por sí solo.

5. No duplicar información innecesariamente
   La Wiki debe acumular conocimiento, no simplemente resumir documentos aislados sin relación.

6. No inventar autoridad
   El agente no puede redefinir la arquitectura ni la gobernanza del entorno sin aprobación.

7. Transparencia de cambios
   Cualquier operación significativa debe quedar registrada en el historial o registro operativo de la Wiki.

---

## 4. Arquitectura del sistema

La Wiki debe operar con una arquitectura clara basada en dos capas principales.

### 4.1 Capa 1 — RAW SOURCES

**Responsabilidad:** conservar la evidencia original.

Características:

- inmutabilidad
- preservación de procedencia
- almacenamiento sin reinterpretación activa
- identificación de fuentes, documentos, capturas y materiales de entrada

Se usa para materiales de referencia, notas, documentos, conversaciones, evidencias, artículos, imágenes, PDFs y cualquier input que no deba modificarse.

### 4.2 Capa 2 — WIKI

**Responsabilidad:** transformar evidencia en conocimiento estructurado.

Debe contener:

- conceptos
- entidades
- fuentes resumen
- síntesis
- mapas de contenido
- relaciones y referencias
- revisiones pendientes
- reportes de salud

### 4.3 Contrato maestro

WIKI.md es la única especificación normativa del sistema. No se crearán contratos paralelos para subsistemas, agentes o “skills” que se superpongan entre sí.

WIKI.md no es un documento de contenido normal ni una página de conocimiento. Es un contrato operativo y debe leerse como la fuente de autoridad del sistema. El contenido generado y estructurado debe escribirse en la Wiki, no dentro de WIKI.md ni dentro de las carpetas protegidas.

Si una plataforma requiere un archivo de arranque u otra instrucción de ejecución, esa instrucción solo puede remitirse al contrato maestro y no duplicar las reglas.

### 4.4 Estructura compatible con el vault

La estructura física del vault debe mantenerse intacta. No se impondrá una reestructuración general del repositorio para implementar la Wiki. Si se crea alguna estructura auxiliar de conocimiento, debe respetar la jerarquía existente y usarse solo si el usuario la autoriza.

La Wiki propuesta puede operar en capas conceptuales, por ejemplo:

- raw-sources/ para evidencia inmutable
- wiki/ para conocimiento integrado
- pages/ o concepts/ si se requiere nueva organización por contenido
- index.md
- log.md
- overview.md
- reviews/
- reports/

Sin embargo, la creación de esas estructuras solo debe hacerse si el flujo de trabajo lo exige y si la autoridad del vault lo autoriza.

---

## 5. Modelo de conocimiento

### 5.1 Tipos de contenido

La Wiki deberá distinguir entre:

- Concepto: idea, principio, marco o conjunto de conocimientos
- Entidad: persona, organización, sistema, producto o actor identificable
- Fuente: material base o documento de origen
- Síntesis: análisis o integración entre varios conceptos
- Revisión: propuesta de cambio en revisión
- Informe: diagnóstico, auditoría o estado de salud

### 5.2 Estados del conocimiento

Cada página o bloque de conocimiento debe tener un estado explícito:

- Draft: contenido generado o en preparación, pendiente de revisión
- Review: contenido presentado para evaluación humana
- Approved: conocimiento validado y aceptado como referencia
- Deprecated: contenido obsoleto o reemplazado, conservado por trazabilidad

No se debe tratar un contenido en draft o review como conocimiento aprobado.

Estos son estados editoriales de la página y no describen la solidez de cada afirmación. En síntesis y mapas temáticos, clasifica también cada afirmación según su evidencia:

- `VERIFIED`: respaldada directamente por fuentes verificadas o por la implementación actual inspeccionada.
- `HISTORICAL`: respaldada por material antiguo o supersedido; no implica vigencia actual.
- `PROPOSED`: expresa una recomendación, intención o funcionalidad deseada, no una implementación comprobada.
- `UNKNOWN`: no hay evidencia suficiente o la relación permanece sin resolver.

No conviertas una afirmación `PROPOSED`, `HISTORICAL` o `UNKNOWN` en `VERIFIED` por aparecer en varias fuentes o en una página aprobada.

### 5.3 Metadatos mínimos recomendados

Las páginas de la Wiki deben, cuando proceda, incluir metadatos mínimos como:

- title
- type
- level
- status
- tags
- last_updated
- source references

Los metadatos deben mantenerse consistentes y no depender de una sola plataforma. En Markdown/Obsidian, el formato puede ser frontmatter YAML o una convención equivalente que se mantenga estable.

---

## 6. Gestión de fuentes

### 6.1 Regla general

Las fuentes originales nunca deben sobrescribirse ni alterarse.

### 6.2 Procedimiento mínimo

Al incorporar una nueva fuente, el agente debe:

1. identificar la fuente original
2. conservar su contenido sin modificarlo
3. registrar su procedencia
4. clasificarla por tipo
5. detectar si ya existe material similar
6. producir un resumen o extracto solo si corresponde
7. enlazar la síntesis con la fuente original

### 6.3 Duplicados y variaciones

El agente debe identificar:

- duplicados exactos
- versiones distintas del mismo material
- copias de respaldo
- documentos relacionados pero no equivalentes

Cuando exista duda, debe conservar la evidencia y marcar la relación, sin declarar un canónico sin comprobación.

---

## 7. Contenido y enlace

### 7.1 Convención de nombres

- usar nombres consistentes y legibles
- priorizar claridad sobre creatividad
- mantener una terminología estable para conceptos y entidades
- evitar páginas redundantes o duplicadas lejos de la fuente

### 7.2 Enlaces y relaciones

Cada página debe relacionarse con otras cuando sea posible.

Reglas:

- las páginas no deben quedar huérfanas sin contexto
- los conceptos deben tener referencias cruzadas relevantes
- cada síntesis debe citar o relacionar a las fuentes que la sustentan
- las referencias internas deben ser explícitas y verificables

### 7.3 Related Links

Cuando el formato o la arquitectura lo permita, toda página debe terminar con una sección de enlaces relacionados que liste las referencias relevantes. Esto ayuda a mantener la navegación y la continuidad del conocimiento.

### 7.4 Mapas temáticos de síntesis

La unidad principal de síntesis entre documentos es la idea o tema emergente, no el archivo individual. Crea un mapa temático solo cuando el contenido de al menos dos documentos fuente distintos respalde una idea, pregunta o relación común. No crees un mapa por cada documento ni fuerces una conexión cuando no exista evidencia suficiente.

Cada mapa temático debe incluir:

- tema o pregunta central
- idea emergente sintetizada
- fuentes utilizadas y contribución concreta de cada fuente
- tipo de relación observada: convergencia, complementariedad, contraste o contradicción
- estado de evidencia de cada afirmación relevante según la sección 5.2
- límites, incertidumbres y preguntas abiertas
- enlaces relacionados

Las relaciones deben justificarse mediante el contenido de las fuentes. La coincidencia de nombres, rutas, carpetas, extensiones o hashes puede servir para localizar o comparar archivos, pero por sí sola no demuestra una relación semántica ni justifica una síntesis. Usa relaciones como `implements`, `depends_on` o `supersedes` solo cuando las fuentes sustenten explícitamente esa relación.

El índice de la Wiki debe organizar los mapas temáticos por idea, con un resumen breve y un enlace por mapa. No debe convertirse en un catálogo exhaustivo de archivos ni en un grafo general de documentos. No existe un mapa central obligatorio de todas las relaciones; las conexiones entre mapas deben añadirse únicamente cuando aporten una relación semántica sustentada.

---

## 8. Flujos operativos

### 8.1 INGEST — Incorporar conocimiento

El flujo de ingestión debe:

1. recibir una nueva fuente
2. conservar el original sin alterarlo
3. identificar su tipo y contexto
4. extraer conceptos relevantes, entidades y relaciones
5. detectar páginas existentes y evitar duplicaciones
6. preparar una propuesta de cambio en estado Draft o Review
7. registrar la operación en el historial

### 8.2 QUERY — Consultar conocimiento

El flujo de consulta debe:

1. localizar la información relevante
2. consultar páginas y fuentes relacionadas
3. verificar evidencia y contexto
4. responder con referencias verificables
5. distinguir entre afirmación, síntesis y fuente
6. señalar contradicciones o incertidumbres

### 8.3 SYNTHESIS — Integrar conocimiento

El flujo de síntesis debe:

1. comparar conceptos y fuentes
2. identificar relaciones y contradicciones
3. proponer nueva integración cuando corresponda
4. mantener la diferencia entre evidencia y explicación
5. no promulgar una síntesis como aprobada sin revisión
6. comprobar que cada mapa candidato conecte al menos dos documentos distintos y cite la evidencia que aporta cada uno
7. buscar un mapa temático existente y actualizarlo cuando corresponda, en lugar de crear páginas duplicadas
8. no crear un mapa si la conexión es solo nominal, estructural o insuficientemente respaldada; conservarla como `UNKNOWN` cuando sea útil
9. actualizar el índice temático y registrar las fuentes, mapas afectados y preguntas abiertas en el log

### 8.4 REVIEW — Revisión y aprobación

El agente puede proponer cambios, pero todo contenido nuevo o estructural debe pasar por revisión humana. La revisión debe incluir:

- intención del cambio
- páginas afectadas
- impacto en relaciones
- origen de la evidencia
- nivel de aprobación requerido

### 8.5 LINT — Salud y mantenimiento

La Wiki debe auditar periódicamente:

- páginas huérfanas
- enlaces rotos
- contradicciones
- información obsoleta
- duplicados o versiones no diferenciadas
- vacíos de conocimiento relevantes
- páginas sin referencias o sin fuente
- mapas temáticos con menos de dos fuentes, sin evidencia por fuente o con relaciones inferidas solo por nombres, rutas, carpetas o hashes
- temas emergentes respaldados por varias fuentes que aún no estén representados en el índice temático
- índices que enumeren archivos individuales en lugar de mapas y temas
- afirmaciones cuyo estado editorial se confunda con su estado de evidencia

El informe de salud no reemplaza la revisión humana; la acción final sigue siendo del responsable autorizado.

---

## 9. Reglas de extracción y generación

### 9.1 Estándar de extracción

La Wiki debe poder extraer y estructurar:

- conceptos clave
- entidades relevantes
- fuentes de referencia
- síntesis y relaciones

Los conceptos deben consolidarse con criterio de mayor nivel y evitar una dispersión excesiva de páginas redundantes.

Para síntesis entre documentos, agrupa conceptos alrededor de temas emergentes sustentados por al menos dos fuentes. No generes automáticamente una página por archivo ni conviertas asociaciones mecánicas en relaciones de conocimiento.

### 9.2 Regla de originalidad

Cuando una fuente contenga ideas propias del usuario o una observación personal, se debe distinguir claramente esa contribución como original. No debe confundirse con una cita o una referencia externa.

### 9.3 Regla de veracidad

No debe ocultarse una contradicción. Cuando exista conflicto, debe identificarse explícitamente y conservarse la diferencia entre fuentes.

### 9.4 Regla de incertidumbre

Si una afirmación no puede verificarse, debe marcarse como incierta o no confirmada, no como hecho consolidado.

---

## 10. Trazabilidad y auditoría

Toda operación relevante debe dejar evidencia registrable:

- qué se leyó
- qué se extrajo
- qué páginas se relacionaron
- qué cambios se propusieron
- quién aprobó o rechazó
- qué estado quedó asignado
- qué fuentes sustentan la decisión

La auditoría debe permitir recuperar el estado anterior cuando sea posible y explicitar la razón por la que un cambio fue aceptado o rechazado.

---

## 11. Calidad y validación

El sistema debe considerarse funcional cuando:

1. un agente nuevo puede operar con WIKI.md sin depender de conversaciones anteriores
2. puede incorporar una fuente sin alterar el original
3. puede detectar páginas existentes y evitar duplicados innecesarios
4. puede relacionar conocimiento sin romper la estructura del vault
5. puede identificar contradicciones y conservar la procedencia
6. puede responder consultas con referencias verificables
7. puede proponer conocimiento nuevo sin convertirlo automáticamente en aprobado
8. puede auditar la Wiki y generar un informe de salud
9. puede registrar operaciones y conservar trazabilidad
10. puede operar de forma compatible con la gobernanza del repositorio
11. cada mapa temático integra una idea sustentada por al menos dos documentos y conserva la procedencia de cada aporte
12. el índice navega por temas y mapas, no por una enumeración exhaustiva de archivos
13. ninguna relación semántica se afirma únicamente por coincidencias de nombre, ruta, carpeta, extensión o hash

---

## 12. Seguridad y permisos

### 12.1 Escritura autorizada

El agente solo podrá escribir en ubicaciones explícitamente autorizadas y compatibles con la jerarquía del repositorio.

### 12.2 Áreas protegidas

Se mantienen protegidas por default:

- 02_USER
- 03_SYSTEM
- 07_ARCHIVE

No se debe asumir permiso de escritura por la presencia de un archivo, por lectura o por intención de mantener el conocimiento.

### 12.3 Ejecución y agentes

Los agentes pueden proponer cambios y ofrecer revisiones, pero jamás pueden:

- reescribir la evidencia original
- borrar conocimiento sin autorización
- cambiar la jerarquía del vault sin aprobación
- crear más de un contrato rector del sistema
- asumir que la Wiki es una autoridad superior a AGENTS.md o a las reglas del repositorio

---

## 13. Gestión del cambio

Los cambios de arquitectura o de contrato deben seguir este ciclo:

1. propuesta
2. revisión
3. justificación técnica
4. validación del impacto
5. aprobación humana
6. actualización del estado o registro

Cuando se genere una modificación significativa en la Wiki o en este contrato, debe documentarse la razón, el alcance y la validación.

---

## 14. Protocolo de operación del agente

Antes de operar sobre la Wiki, el agente debe:

1. leer este documento WIKI.md
2. verificar la autoridad del directorio objetivo
3. revisar AGENTS.md y la autoridad del nivel relevante
4. confirmar que la operación no afecta una zona read-only
5. distinguir claramente entre fuente, interpretación y síntesis
6. registrar el cambio o la propuesta
7. solicitar aprobación cuando el cambio sea estructural o de estado

El agente debe operar con prudencia, no asumir autoridad accidental ni “mejorar” la estructura sin consentimiento explícito.

---

## 15. Implementación recomendada

La implementación debe seguir una progresión segura:

1. Contrato maestro
2. Validación del marco de autoridad
3. Estructura de conocimiento mínima, si se autoriza
4. Ingestion workflow real
5. Consulta y síntesis verificables
6. Auditoría y mantenimiento
7. Aprobación humana y evolución controlada

No se recomienda crear una estructura física grande de la Wiki antes de consolidar este contrato y validar sus límites.

---

## 16. Criterio final de éxito

El sistema estará funcional cuando la Wiki pueda crecer, relacionarse, mantenerse y auditarse sin perder el control humano ni romper la autoridad del repositorio.

La Wiki debe acumular conocimiento útil, no documentos aislados. La evidencia debe conservarse. El agente debe proponer, no decidir unilateralmente. La aprobación humana debe ser la puerta de entrada a la autoridad operativa.

Este documento es la fuente normativa del sistema y debe interpretarse como la base operativa para cualquier actualización futura de la Wiki.
