# Índice de 07_ARCHIVE

**Corte del inventario:** 2026-11-02  
**Propósito:** localizar material histórico, identificar relaciones entre copias y orientar una consolidación futura.  
**Estado:** mapa inicial; no se han movido ni modificado los archivos archivados.

## Alcance y método

`07_ARCHIVE` conserva material histórico y proyectos de distinta procedencia. Este índice organiza la navegación, no establece autoridad ni certifica que un proyecto esté vigente.

El inventario recursivo encontró **1.363 archivos** en las ocho ramas. **25** tienen tamaño cero. Para detectar coincidencias exactas se calcularon hashes SHA-256 de archivos no vacíos `.md`, `.txt`, `.py`, `.ps1`, `.html`, `.json` y `.csv`: **606 candidatos**, **582 comparados** y **24 no comparados** por errores de acceso/ruta. Entre los comparados aparecen **132 grupos exactos**, con 394 archivos en esos grupos. El recuento excluye los archivos vacíos y no evalúa otros tipos como XLSX, PDF, ZIP o binarios. Una coincidencia de hash confirma igualdad de esos archivos, no que dos carpetas o proyectos completos sean equivalentes.

No se abrió ni extrajo material de hojas de cálculo, PDF o archivos comprimidos para este barrido. Los resultados y respaldos pueden contener datos personales; revisar su contenido solo cuando sea necesario.

## Mapa de carpetas

| Rama | Archivos | Contenido observado | Orientación inicial |
|---|---:|---|---|
| [Dev tools](Dev%20tools/) | 90 | Utilidades, exportaciones de carpetas y una copia de `PRIME-PROTOCOL-main`. | Mantener utilidades y proyectos completos en el archivo; evaluar por separado cualquier guía reutilizable. |
| [Flagship](Flagship/) | 110 | Proyectos y resultados operativos: Email System, OCR/notificaciones, hojas de cálculo y `unireader`. | Conservar código junto con sus datos de prueba, logs y backups. |
| [Flagships](Flagships/) | 90 | Proyectos separados como EMRPS, GASPAR, OCR READER y herramientas Excel. | Tratar como copias de proyecto; comparar versiones antes de elegir una fuente vigente. |
| [GREAT CODE](GREAT%20CODE/) | 2 | Dos scripts OCR de la familia V8.3. | Mantener las versiones diferenciadas; no fusionar por similitud de nombre. |
| [GUI](GUI/) | 3 | Tres variantes HTML de Rush Execution System Access. | Revisar diferencias visuales y funcionales antes de designar una variante principal. |
| [Rua](Rua/) | 4 | Probe CSV, worker pass-through y archivo XLSX asociado. | Mantener el conjunto unido; hay copias exactas de algunos archivos en otras ramas. |
| [Shredder](Shredder/) | 582 | Gran colección de scripts, sistemas, notas, proyectos comprimidos, datos, logs y respaldos. | No consolidar por nombre de archivo; clasificar por proyecto y preservar las relaciones internas. |
| [x-archivo-x](x-archivo-x/) | 482 | Archivo histórico con notas, proyectos, instalaciones, backups, logs y material de agentes. | Usar como fuente de contexto; promover a Wiki solo conocimiento revisado y todavía útil. |

## Grupos relacionados y candidatos

Los grupos siguientes son hallazgos de hashes o relaciones visibles en las rutas. “Exacto” describe solo los archivos comparados; “relacionado” indica que se necesita comparar contenido y contexto.

| Grupo | Evidencia y ubicaciones | Disposición sugerida |
|---|---|---|
| PRIME-PROTOCOL | Se detectaron 46 grupos de archivos exactos en `Dev tools/xxxxx/PRIME-PROTOCOL-main/`, `x-archivo-x/_Agents.md/PRIME-PROTOCOL-main/` y `x-archivo-x/__TODAY__/xxxxxxxxxxarchivexxxxxxxxxxxx/Daily Log/clean/PRIME-PROTOCOL-main/`. La nota [README](Dev%20tools/xxxxx/PRIME-PROTOCOL-main/README.md) describe esta copia como borrador y advierte que no está sincronizada con el repositorio remoto. | Mantener una copia de trabajo y las copias históricas juntas hasta identificar cuál es la autoridad vigente. Los archivos con hash igual pueden documentarse como duplicados exactos; no asumir que los árboles completos son iguales. |
| EMRPS | Se detectaron 17 grupos exactos entre [Flagships/EMRPS](Flagships/EMRPS/), `x-archivo-x/x-Installation-x/Outlook/system-notificaciones/Email Sender - noreply/EMRPS/`, `.../system-outlook-controller/EMRPS/` y sus copias bajo `Outlook/Backup/`. Incluyen archivos de documentación, configuración y logs; no certifican igualdad del proyecto entero. El [README](Flagships/EMRPS/docs/README.md) identifica la carpeta como proyecto fuente. | Mantener proyecto y documentación vinculados; diferenciar versiones instaladas/de trabajo de sus backups. `Flagships/EMRPS` es candidato para revisión como proyecto fuente, no se declara canónico todavía. |
| OCR V8 y derivados | Se encontraron 4 grupos exactos de scripts OCR entre [GREAT CODE](GREAT%20CODE/) y backups de `x-archivo-x/x-Installation-x/OCR/`. Además hay generaciones con nombres/versiones distintos, por lo que la similitud nominal no prueba igualdad. | Preservar cada versión y sus fallos/resultados; considerar una guía OCR central solo después de extraer reglas que sigan vigentes. |
| RUA probes | Los tres archivos `RUA_LOAD_PROBE.csv`, `RUA_LOAD_PROBE_UPDATED.py` y `RUA_PASS_THROUGH_WORKER.py` tienen copias exactas en [Rua](Rua/), `x-archivo-x/Rua/` y `Shredder/.../Scripts/Probes/RUA DATABASE PROBE v1/`. | Mantener los tres archivos relacionados como un conjunto histórico; anotar las ubicaciones duplicadas y elegir autoridad solo tras revisar el propósito de cada copia. |
| Outlook / Email | Se detectaron 48 grupos exactos entre rutas activas y `Backup` en `x-archivo-x/x-Installation-x/Outlook/`; son grupos de archivos individuales, incluidos scripts y CSV de prueba. | Mantener cada backup con su proyecto y fecha; evitar borrar copias automáticamente, aunque los hashes coincidan. |
| Notas de Mail Merge | [Mail Merge Studio](x-archivo-x/Organizate/Mail%20Merge%20Studio.md) y [v2](x-archivo-x/Organizate/Mail%20Merge%20Studio%20v2.md) son documentos relacionados, no un duplicado exacto. La v2 contiene requisitos de proyecto, backups, reportes y preguntas aún abiertas. | Dejar ambas en el archivo como versiones históricas; si se retoma el proyecto, redactar una especificación vigente a partir de decisiones confirmadas. |
| Signal Flow y prácticas | [Signal Flow](x-archivo-x/Organizate/sIGNALK%20FLOW.md) define un estándar reutilizable. Hay material cercano de buenas prácticas y OCR en `x-archivo-x/Organizate/`. | Candidatos a revisión para `01_WIKI/` o `05_RESOURCES/`; promover solo tras revisar vigencia, duplicación y alcance. |
| Variantes GUI | [GUI](GUI/) contiene tres archivos HTML de Rush Execution System Access con sufijos de variante. | Conservar las tres; comparar comportamiento y aspecto en una revisión específica antes de elegir o consolidar. |

Los conteos por grupo se superponen: un mismo grupo puede aparecer en más de una categoría. Los 24 fallos de hash y los tipos excluidos requieren comprobación adicional para un informe exhaustivo de duplicados.

## Criterios de consolidación futura

1. **Conocimiento vigente:** revisar y promover instrucciones, estándares y procedimientos aprobados a `01_WIKI/` o `05_RESOURCES/`; preservar el original histórico hasta validar enlaces y contenido.
2. **Proyectos y código:** no separarlos de sus documentos, dependencias, pruebas, bases de datos y registros. Determinar primero cuál copia está activa y si hay datos que deban permanecer locales.
3. **Versiones y backups:** una copia exacta no implica que sea seguro eliminarla. Conservar trazabilidad, fecha, origen y dependencias; ninguna eliminación está autorizada por este índice.
4. **Tareas y notas personales:** permanecer en el archivo a menos que una revisión confirme que siguen activas y tengan un destino definido.
5. **Material sin clasificar:** marcarlo como pendiente; no inferir su destino solo por extensión, carpeta o nombre.

## Pendientes para una segunda fase

- Resolver los 24 archivos que no se pudieron comparar por hash y decidir si ampliar la comparación a otros tipos, incluidos ZIP, XLSX y PDF.
- Revisar grupos completos de PRIME-PROTOCOL y EMRPS para detectar diferencias de proyecto que los hashes de archivos individuales no muestran.
- Identificar las versiones actualmente activas de OCR, Outlook/Email, GUI y GASPAR con el usuario o con evidencia de uso reciente.
- Revisar datos de prueba, logs, configuraciones y bases antes de exponerlos en un índice más detallado.
- Aprobar destinos concretos antes de mover o fusionar cualquier contenido.

## Registro

Inventario y comparación inicial realizados el 2026-11-02. El barrido fue de solo lectura; este archivo es el único nuevo dentro de `07_ARCHIVE` en esta fase.
