# OCR READER — plantillas independientes

## Responsabilidades

El motor NATIVE lee PDF mediante DocumentReader y ejecuta las reglas del formato
seleccionado con ExtractionEngine. No importa el script histórico ni ejecuta sus
pasadas OCR. LEGACY utiliza exclusivamente el adaptador de proceso aislado y
verifica el checksum del script original.

La plantilla predefinida **ORDEN Y MANDAMIENTO — V1** se instala desde
`templates/orden_y_mandamiento_v1.json`. El archivo contiene datos declarativos
derivados del análisis de V8.3.2. Cada campo tiene una regla TEMPLATE_RULE guardada
en SQLite. Una vez instalada, la ejecución usa las reglas de SQLite. Los formatos
nuevos comienzan vacíos y no heredan reglas de ORDEN.

## Edición

En FORMAT MANAGER selecciona el formato y abre Reglas / White List. Selecciona el
campo y su regla VARIABLE → TEMPLATE_RULE. El editor permite modificar el JSON,
probarlo con PDF y guardar una versión nueva. El historial de reglas conserva
las versiones anteriores. La versión del formato se calcula a partir de sus reglas.
La publicación sigue el proceso de validación existente.

La regla admite `normalization` (FOLD_UPPER o NONE), `depends_on`, `steps` y
`default`. Los pasos se prueban en orden. Los tipos disponibles son:

| Tipo | Función |
|---|---|
| regex | Patrones ordenados, grupo, valor constante, límite de líneas y unión de espacios |
| condition | Condiciones sobre texto o campos, con all, any y not |
| field | Recupera un campo dependiente cuando se cumple when |
| header_numbers | Números únicos antes de marcadores, con exclusión de un campo |
| near_label | Candidatos en la línea, anteriores y posteriores, con exclusiones y validación |
| lexicon | Catálogo con prioridad de líneas y marcadores |
| segment_regex | Busca dentro de un segmento delimitado, con conversión opcional de palabras |

Las dependencias se resuelven por nombre dentro del mismo formato. Una dependencia
circular o inexistente produce un error explícito. No se consultan campos de otro formato.

## Comparación

En Comparar motores selecciona el formato y el modo. COMPARE BOTH congela las
definiciones seleccionadas al iniciar y ejecuta LEGACY independientemente. La
comparación alinea campos por nombre sin distinguir mayúsculas. Selecciona una
diferencia y pulsa Guardar oportunidad de mejora para registrar los valores y la
versión del formato. La acción no modifica reglas ni el script original.

La plantilla inicial usa la recuperación OCR general de GASPAR. Las pasadas OCR
especializadas del script histórico permanecen exclusivamente en LEGACY. Esta
diferencia puede producir discrepancias y debe evaluarse con documentos reales.

## Migración

Antes de convertir reglas ORDEN_NATIVE se crea un respaldo SQLite verificado.
Las reglas retiradas se reemplazan por nuevas versiones declarativas conservando
su historial. Las publicaciones que dependían de esas reglas requieren nueva
validación. Los demás formatos mantienen sus reglas. Las instantáneas históricas
se conservan para auditoría.
