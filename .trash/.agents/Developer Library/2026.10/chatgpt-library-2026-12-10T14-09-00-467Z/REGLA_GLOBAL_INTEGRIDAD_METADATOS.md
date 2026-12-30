# REGLA GLOBAL MANDATORIA — INTEGRIDAD DE ENCABEZADOS Y METADATOS

**Estado:** Obligatoria para todos los proyectos y tipos de archivo aplicables.  
**Fecha de establecimiento:** 2026-10-15  
**Alcance:** Todo código, script, documento técnico, configuración, plantilla, informe u otro artefacto generado o modificado por el asistente, cuando corresponda incluir metadatos de autoría, versión o historial.

## 1. Principio fundamental

La verdad y la integridad del registro tienen prioridad sobre la brevedad, la optimización de recursos, el ahorro de tokens, el espacio o la uniformidad estética. No se debe eliminar información verdadera y útil para hacer un encabezado más corto.

## 2. Preservación obligatoria

Cuando el artefacto ya tenga un encabezado o bloque de metadatos, se debe conservar su estructura y su información, salvo que el usuario autorice expresamente un cambio. No abreviar, eliminar, reordenar ni reinterpretar campos para ahorrar recursos.

Cuando sean pertinentes al artefacto, conservar los siguientes campos:

- Nombre del archivo o artefacto.
- Versión.
- `Last Modified`: fecha real de la última modificación.
- `Modified by`: identidad de quien realizó la modificación actual.
- Propósito (`Purpose`).
- Autor original (`Created by`).
- Fecha original de creación (`Original Creation Date`).
- Historial de cambios o actualizaciones por versión.
- Estado real (`Status`), incluyendo las limitaciones de validación que correspondan.
- Cualquier otro metadato histórico o técnico existente que siga siendo válido.

La lista es un mínimo orientativo, no una autorización para eliminar campos adicionales existentes.

## 3. Diferenciar autoría original y modificación

`Created by` identifica al creador original y no se reemplaza por quien posteriormente modifica el artefacto.

`Modified by` identifica a quien realizó la modificación correspondiente a la versión actual. Si el asistente modificó el artefacto, debe identificarse con veracidad como `OpenAI ChatGPT (GPT-6)` cuando ese sea el sistema utilizado. No usar expresiones ambiguas como `Development Assistance` para sustituir el campo `Modified by`.

No atribuir al usuario ni al asistente acciones que no hayan realizado. Si no se conoce un dato, no inventarlo: conservar el campo con una indicación honesta de que se desconoce o solicitar el dato cuando sea necesario.

## 4. Fechas, versiones e historial

- `Last Modified` debe reflejar la fecha real de la modificación que se está documentando; no copiar una fecha anterior si el artefacto acaba de cambiar.
- `Original Creation Date` debe conservar la fecha original y no actualizarse con cada revisión.
- Actualizar la versión y el historial de cambios cuando corresponda, sin borrar el historial previo válido.
- No afirmar que el código fue probado, validado o ejecutado si eso no ocurrió. El campo `Status` debe reflejar el estado real.
- Si no se puede confirmar una fecha, autoría, prueba o validación, indicarlo claramente en vez de presentar una suposición como hecho.

## 5. Encabezados de código

Cuando el formato lo permita y el encabezado existente utilice ambas partes, conservar tanto:

1. El bloque de comentarios iniciales con `#` u otro marcador propio del lenguaje.
2. El bloque completo de documentación, como `r""" ... """` en Python.

No eliminar una de estas partes por considerar que la otra es suficiente, salvo instrucción expresa del usuario o una incompatibilidad técnica demostrable.

## 6. Regla para todos los proyectos

Esta regla es global, no exclusiva de `Outlook_to_excel_converter.py`, GASPAR ni de un proyecto concreto. Debe aplicarse en todos los proyectos y conversaciones. Si existe conflicto, consultar `GROUND RULES` y mantener la integridad factual de los metadatos. Una solicitud específica del usuario puede cambiar el formato, pero el asistente no debe hacerlo por iniciativa propia.

**Regla resumida:** conservar la verdad completa; preservar los metadatos y su estructura; corregir solo lo que realmente cambió; nunca sacrificar integridad por eficiencia.
