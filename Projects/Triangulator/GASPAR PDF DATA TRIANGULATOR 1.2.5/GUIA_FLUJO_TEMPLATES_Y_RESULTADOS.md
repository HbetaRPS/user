# Guía de trabajo: crear, probar y ejecutar un formato

Esta guía describe el flujo disponible en la interfaz de GASPAR PDF DATA TRIANGULATOR: desde crear un formato NATIVE hasta revisar y exportar sus resultados.

## Resumen del flujo

1. Crear un formato en **Formatos**.
2. Añadir los campos que se quieren extraer.
3. Crear y probar reglas por campo.
4. Probar el formato con PDFs independientes y confirmar los valores esperados.
5. Publicarlo cuando las métricas indiquen que está listo.
6. Elegir ese formato en la barra superior y ejecutarlo como NATIVE.
7. Revisar resultados y exportar Excel.

## 1. Crear un formato

1. En el sidebar, abre **FORMATOS**.
2. Pulsa **Crear formato** y escribe un nombre reconocible, por ejemplo, `Órdenes municipales`.
3. Selecciona el nuevo formato en la lista. El formato activo también se muestra en el selector de la barra superior.
4. Pulsa **Campos** para añadir los nombres de los datos que se quieren extraer. Los nombres se guardan en mayúsculas.
5. Usa **Diseñador de campos** para definir cardinalidad, obligatoriedad, validación, habilitar extracción, tipo de dato, normalización, valores vacíos/predeterminados y posición.
6. Usa **Diseñador de reglas** para inspeccionar las reglas efectivas o abrir el editor visual de reglas.

La pantalla **Formatos** también permite renombrar, duplicar, archivar y organizar formatos. Duplicar es útil para experimentar conservando la versión original.

La relación entre campos y columnas se guarda mediante el identificador interno del campo, no solo su nombre visible. Crear un campo añade su columna de salida; renombrarlo actualiza la columna vinculada y las referencias vigentes de reglas, conservando el ID. Al eliminarlo, GASPAR muestra las columnas y reglas dependientes. Si otras reglas aún lo necesitan, bloquea la eliminación hasta actualizarlas, evitando referencias de extracción inválidas. El contrato histórico de `ORDEN Y MANDAMIENTO V1` no permite renombrar ni eliminar campos.

### Crear reglas

En **Reglas / White List**:

1. Selecciona un campo.
2. Elige el tipo de regla y configura su estrategia, patrón, ancla, normalización o whitelist, según corresponda.
3. Pulsa **Probar PDF** para seleccionar uno o más documentos y ver los candidatos que produciría esa regla.
4. Usa **Comparar versión** para revisar la configuración actual frente a la propuesta.
5. Pulsa **Guardar borrador** cuando la regla esté lista para incorporarla al formato.

Para una regla `TEMPLATE_RULE`, el editor presenta su configuración declarativa como JSON. No guardes una regla sin probarla: una configuración aceptada por el editor todavía puede extraer valores incorrectos de documentos reales.

La GUI indica qué se puede editar con controles y qué requiere JSON declarativo: estrategias estándar tienen controles visuales; `TEMPLATE_RULE` y algunas configuraciones combinadas avanzadas requieren JSON. **Diseñador de reglas** inspecciona la configuración efectiva consumida por el motor, sin ocultar esas opciones avanzadas.

## 2. Revisar extracción y evidencia

Abre **PDF READER** para inspeccionar un PDF con el formato actualmente seleccionado:

1. Abre el documento.
2. Pulsa la acción de extracción de campos.
3. Revisa el valor, estado y página encontrados.
4. Selecciona un campo para ver su evidencia; cuando el texto OCR se pueda alinear con la página, el lector resalta la ubicación.

El lector permite ver qué encontró el formato, pero no reemplaza la validación independiente ni la publicación.

## 3. Hacer pruebas antes de publicar

Abre **FORMATOS → Validación**:

1. Pulsa **Probar formato** y selecciona un PDF que no se haya usado para entrenar el formato.
2. Confirma el valor real esperado para cada campo o marca **Sin valor esperado** cuando corresponda.
3. Guarda la validación.
4. Revisa las métricas generales y por campo: precisión, recuperación, cobertura, ambigüedad, falsos positivos y falsos negativos.
5. Repite con otros documentos representativos, incluidos casos difíciles y documentos donde algunos campos estén ausentes.
6. Usa **Probar campo** o **TEST ALL FIELDS** para investigaciones puntuales.

Una validación es más útil si los documentos se reservan para prueba y no se reutilizan como ejemplos de entrenamiento. Si la extracción falla, vuelve a **Reglas / White List**, corrige la regla, pruébala y valida nuevamente.

Cuando las métricas de readiness del proyecto indiquen **LISTO PARA PUBLICAR**, pulsa **Publicar formato**. Si aparece **REQUIERE VALIDACIÓN**, consulta las métricas y agrega evidencia independiente antes de publicar. Una publicación registra una versión del formato; los cambios posteriores deben probarse y publicarse de nuevo.

## 4. Definir las columnas y el formato Excel

### Inspeccionar lo que saldrá

En **Formatos → Contrato Excel** puedes añadir, editar, quitar y reordenar columnas; asignar campos, metadatos o diagnósticos; y establecer tipo, valores vacíos/predeterminados, hoja, límite de caracteres y estilos. **Contrato de salida** sigue disponible como vista rápida de solo lectura.

El contrato histórico de `ORDEN Y MANDAMIENTO V1` está protegido contra cambios desde la GUI para preservar su estructura.

El exportador NATIVE utiliza el `output_contract` del formato. Los valores de presentación, como `NO DETECTADO`, no se convierten en evidencia OCR ni cambian el valor extraído internamente.

El contrato puede incluir campos extraídos y columnas de metadatos/diagnóstico que el adaptador NATIVE ya sepa generar. Añadir una columna de extracción no crea automáticamente una regla: también se necesita un campo y su configuración de extracción. Por eso, prueba el Excel real antes de usarlo en producción. La importación y exportación JSON siguen disponibles para transferir o respaldar formatos.

El exportador NATIVE aplica el máximo configurado, hasta 500 caracteres por celda. El template actual `ORDEN Y MANDAMIENTO V1` declara el contrato maestro histórico de 22 columnas; no es una plantilla vacía para copiar a ciegas si el formato nuevo requiere otra salida.

## 5. Ejecutar un formato NATIVE

### Un PDF, varios PDFs o una carpeta

1. Elige el formato en el selector **Formato activo** de la barra superior.
2. Abre **Procesar** (en la interfaz se muestra como **BATCH PROCESSING**).
3. Pulsa **Procesar PDF(s) o carpeta**.
4. En el monitor, selecciona el PDF individual, varios PDFs o una carpeta.
5. Elige el template en **Opción A** y pulsa **RUN NATIVE**.
6. Sigue el avance en **Resumen**, **Flujo**, **Workers** y **Registro**. Puedes pausar, reanudar o cancelar desde esa ventana.
7. Cuando la ejecución termine, revisa la pestaña **Resultados**. Selecciona una fila para ver sus detalles; las diferencias se pueden guardar como oportunidades de mejora cuando hay comparación.
8. Pulsa **Exportar Excel** y elige dónde guardar el archivo.

El libro conserva el esquema que declaró el template: encabezados, orden, valores vacíos, metadatos y límite de celda. La exportación de ejecución genera hojas de resultados para las opciones ejecutadas; en modo comparación cada opción conserva su propio contrato.

### Ejecutar LEGACY o comparar

- **LEGACY** en el sidebar abre su espacio de trabajo y preselecciona LEGACY. Selecciona documentos y pulsa **RUN LEGACY 8.3.2** para ejecutar solo el proceso histórico, sin seleccionar un template NATIVE.
- Desde **Procesar**, **Comparar**, o **LEGACY**, puedes elegir dos opciones independientes y pulsar **COMPARE**. La comparación genera una hoja por opción, además de las hojas de diferencias/resumen que correspondan.
- Para una ejecución individual de NATIVE, selecciona el template en **Opción A** y pulsa **RUN NATIVE**. Esa operación no ejecuta LEGACY.

## 6. Resultados guardados y exportaciones

La pestaña **Resultados** de la ejecución actual sirve para revisar los valores de ese trabajo y exportarlos. Para lotes procesados por **READ FOLDER**:

1. Desde **Dashboard**, pulsa **Historial y exportaciones** para abrir la vista de resultados guardados.
2. Selecciona un lote guardado.
3. Pulsa **Exportar Excel**.

Este flujo de lote es distinto del monitor NATIVE/LEGACY: el lote READ FOLDER clasifica documentos contra formatos publicados y conserva su historial. El botón de exportación aplica a ese lote guardado.

## Qué hacer si algo no coincide

- Confirma primero que el formato activo es el correcto.
- En **PDF READER**, revisa el valor, estado y evidencia del campo.
- En **Inspeccionar reglas**, consulta la regla efectiva, su procedencia y estado de migración/validación.
- Usa **Probar PDF** para comprobar una regla concreta.
- Usa **Validación → Probar formato** con un PDF independiente y registra el valor esperado real.
- Si una diferencia aparece en COMPARE, selecciona la fila y usa **Guardar oportunidad de mejora**. Esto registra la discrepancia para revisión; no cambia la regla automáticamente.
- Cambia columnas desde **Formatos → Contrato Excel**, no mediante la pantalla de comparación. La comparación no fuerza ambos motores a compartir un esquema Excel.

## Límites actuales de la experiencia

- El contrato histórico de `ORDEN Y MANDAMIENTO V1` es inmutable desde la GUI; los formatos nuevos y duplicados tienen contrato editable.
- La importación JSON crea un formato nuevo y no sobrescribe silenciosamente uno existente.
- La validación independiente requiere que el usuario indique los valores correctos; el OCR no puede usarse como su propia respuesta esperada.
- La publicación se habilita según los criterios de readiness configurados para la aplicación. No debe interpretarse como garantía de equivalencia universal con LEGACY.
- Las hojas de comparación mantienen los contratos individuales, pero sus encabezados y columnas no se armonizan automáticamente.
