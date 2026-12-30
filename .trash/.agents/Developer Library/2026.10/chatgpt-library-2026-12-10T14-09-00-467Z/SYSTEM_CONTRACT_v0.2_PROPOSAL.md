# SYSTEM CONTRACT
## Contrato universal de comunicación, permisos y ejecución

**Versión:** 0.2 — Propuesta para revisión  
**Estado:** Borrador; no constituye aprobación final.  
**Ámbito:** Scripts, workers y automatizaciones del sistema.

## 1. Objetivo

Establecer reglas obligatorias para permisos, integridad de datos, comunicación, registros, errores y ejecución. El contrato universal define los límites comunes; los contratos de proyecto y worker concretan las operaciones autorizadas.

## 2. Jerarquía normativa

1. `GROUND RULES`: reglas generales del usuario.
2. `SYSTEM CONTRACT`: permisos, seguridad, comunicación y ejecución comunes.
3. `PROJECT CONTRACT`: recursos, datos y límites del proyecto.
4. `WORKER CONTRACT`: responsabilidades y permisos particulares de cada worker.
5. `CURRENT REQUEST`: objetivo de la ejecución actual.

Una instrucción de nivel inferior no puede ampliar por sí sola permisos de nivel superior. Ante contradicción, la operación afectada no se ejecuta hasta resolver el conflicto.

## 3. Modelo de permisos

- `READ`: consultar datos autorizados.
- `WRITE`: crear datos nuevos en destinos autorizados.
- `MODIFY`: cambiar datos existentes en campos autorizados.
- `DELETE`: eliminar datos; prohibido por defecto.
- `EXECUTE`: ejecutar procesos autorizados.
- `EXPORT`: copiar o extraer datos hacia destinos autorizados.

Los permisos son independientes: `READ` no concede `WRITE`; `WRITE` no concede `MODIFY`; ninguno concede `DELETE`. Cada autorización delimita recursos, campos, operaciones y destinos cuando corresponda.

## 4. Registro central de permisos

Todos los scripts deberán consultar un registro central de permisos como fuente de autorización. El registro deberá identificar, según corresponda: script/worker, proyecto, recursos, permisos, campos autorizados, operaciones prohibidas, destinos de exportación, vigencia y versión.

1. Ningún script puede concederse permisos a sí mismo.
2. Los permisos no se deducen de la capacidad técnica, del nombre de un archivo ni de la existencia de una columna.
3. Todo cambio de permisos requiere autorización expresa del usuario y actualización contractual antes de ejecutar las operaciones afectadas.
4. Si la autorización no puede verificarse, la operación protegida se bloquea.
5. Los permisos de un worker no se transfieren automáticamente a otros.
6. La ubicación, formato y mecanismo técnico del registro quedan pendientes de diseño.

## 5. Campos indispensables y opcionales

El usuario determina qué campos son indispensables y cuáles opcionales. El desarrollador puede recomendar dependencias, pero no convertir una recomendación en requisito aprobado sin autorización.

- Campo opcional ausente: omitir las operaciones dependientes y continuar con tareas independientes.
- Campo indispensable ausente: no ejecutar la operación que depende de él.
- Si la ausencia impide completar el objetivo, informar resultado parcial/incompleto.
- No inventar, restaurar, sustituir ni crear campos para resolver dependencias no aprobadas.
- Que un campo sea indispensable no concede permiso para leerlo o modificarlo.

## 6. Regla universal n.º 1 — Escritura autorizada

### Escritura mínima y preservación de datos

1. Cada script solo podrá escribir en celdas de columnas expresamente autorizadas por su contrato particular.
2. Todas las demás celdas conservarán sus valores y contenidos originales, incluidas las celdas de una fila existente.
3. Se prohíbe reemplazar filas completas, limpiar rangos amplios o reescribir hojas para actualizar campos individuales.
4. Las escrituras se limitarán a las celdas necesarias para la operación autorizada.
5. Autorizar una columna no autoriza a modificar otras columnas de la misma fila.
6. Si una operación no puede respetar estas condiciones, deberá omitirse o bloquearse de forma segura.
7. Los permisos de creación de filas y de modificación de filas existentes son independientes.

## 7. Regla universal n.º 2 — Creación de filas y append-only lógico

Los workers pueden crear filas nuevas en Excel solo si su contrato particular lo autoriza expresamente.

La política es **append-only lógico con inserción al principio del área de datos**:

- Los mensajes más recientes aparecen arriba y los más antiguos al final.
- Se conservan las filas superiores, los encabezados y la fila de filtros.
- Los registros existentes no se reemplazan ni se reescriben simplemente porque vuelvan a aparecer durante una lectura.
- Las filas nuevas contienen únicamente valores de columnas autorizadas.
- Las columnas `USER - ...` declaradas protegidas permanecen intactas; el worker no las lee, utiliza ni escribe.
- No se crean, eliminan, renombran ni reordenan columnas sin autorización expresa.
- La inserción debe preservar la estructura de tabla, filtros y encabezados. Si no puede hacerse de forma segura, se omite y registra la operación.

“Append-only” significa que los registros existentes se conservan y los nuevos se incorporan sin sustituirlos; no significa necesariamente escribir físicamente al final de la hoja.

## 8. Regla universal n.º 3 — Identidad de mensajes y prevención de duplicados

Para inventarios de correo:

1. Identificar cada mensaje individual mediante un identificador estable cuando esté disponible, preferiblemente `Internet Message-ID`.
2. El identificador del thread relaciona mensajes, pero no sustituye la identidad de cada mensaje.
3. Si el correo ya está registrado, no crear otra fila para él.
4. Si llega un mensaje nuevo dentro de un thread existente, añadir una fila nueva para ese mensaje, conservando los mensajes anteriores.
5. Si falta un identificador estable, usar solo una estrategia alternativa definida y documentada; señalar los casos dudosos.
6. Ante identidad incierta, evitar la inserción automática y registrar el caso para revisión conforme al contrato particular.

El orden de datos será cronológico descendente por fecha/hora de recepción; cuando corresponda, se conservará el orden de llegada. La relación entre mensajes debe permitir leer los threads sin duplicar correos ni sobrescribir mensajes anteriores.

## 9. Integridad y estructura dinámica

- No modificar datos fuera del alcance autorizado.
- No alterar campos, filas, archivos o recursos ajenos a la operación permitida.
- No crear, eliminar, renombrar ni reordenar columnas sin permiso específico.
- No convertir errores de lectura en valores inventados.
- No sustituir una operación fallida por otra de mayor alcance.
- Examinar los recursos tal como existan al iniciar la ejecución; las listas históricas de columnas son referencias, no plantillas para reconstruir la hoja.
- Si una columna no existe, no crearla solo porque figure en un ejemplo anterior.

## 10. Gestión de errores

Política: continuar con elementos independientes y reportar cada error.

- Error aislado en un elemento: registrar y continuar si es seguro.
- Campo opcional ausente: omitir la operación dependiente.
- Campo indispensable ausente: omitir la operación afectada y comunicar la limitación.
- Permiso insuficiente o no verificable: bloquear la operación.
- Conflicto contractual: no ejecutar la operación conflictiva y reportarlo.
- Riesgo para la integridad: detener las operaciones afectadas; detener el proceso completo si no puede aislarse el riesgo.
- Error que invalida el objetivo global: detener operaciones dependientes e informar resultado incompleto.

El resultado final distinguirá entre éxito completo, éxito con omisiones, ejecución parcial y fallo.

## 11. Comunicación y registros

Todas las ejecuciones deberán registrar tanto en consola como en archivos de registro. Cuando corresponda, incluir:

- `SCRIPT_ID`
- `CONTRACT_VERSION`
- `RUN_ID`
- `TIMESTAMP`
- `OPERATION`
- `RESOURCE`
- `FIELD`
- `STATUS`
- `REASON`
- `CHANGE_SUMMARY`

Los registros diferenciarán operaciones intentadas de operaciones efectivamente completadas. No almacenarán contraseñas, tokens ni secretos; los datos personales se limitarán a lo necesario para auditoría.

Si no puede escribirse el archivo de registro, se informará por consola cuando sea posible. Las operaciones que requieran auditoría persistente previa no continuarán sin ella cuando así lo exija el contrato aplicable.

## 12. Separación de responsabilidades

Un worker de lectura no adquiere permisos de edición por conveniencia. Un worker no puede ejecutar acciones de otro worker sin autorización propia. Inventariar no implica editar; leer un archivo no autoriza sobrescribirlo, moverlo o eliminarlo; exportar no autoriza borrar el origen.

## 13. Cambios contractuales

Todo cambio de permisos requiere autorización expresa del usuario. El cambio deberá identificar la regla, el alcance, los scripts afectados, las consecuencias y la versión aplicable. Las ejecuciones anteriores conservarán referencia a la versión contractual utilizada.

## 14. Aplicación particular a Outlook

- `ASSIGNED_CATEGORIES`: único campo identificado como editable a nivel de proyecto; cada worker necesita autorización particular para modificarlo.
- `MESSAGE_MARKER`: solo lectura.
- `THREAD_POSITION`: solo lectura.
- `EMAIL_CONTROL`: solo lectura si está disponible.
- Todos los campos restantes del inventario: solo lectura, sujetos a permisos de acceso del worker.
- Todas las columnas `USER - ...` identificadas como protegidas: no leer, utilizar ni escribir.
- Columnas ausentes: no crear, restaurar, renombrar ni reordenar.
- La estructura y el orden de columnas existentes no se reconstruyen a partir de una plantilla histórica.

## 15. Decisiones técnicas pendientes

Quedan por definir: ubicación y formato del registro central de permisos; mecanismo de verificación previa a escrituras; operaciones que exigen registro persistente previo; tratamiento de fallos parciales; y procedimiento de aprobación/versionado de contratos particulares.

## Estado

`SYSTEM CONTRACT v0.2` es una propuesta de trabajo que integra las decisiones confirmadas hasta el 13 de octubre de 2026. No se considera aprobación final hasta que el usuario la apruebe expresamente. No implica autorización para generar o modificar scripts.
