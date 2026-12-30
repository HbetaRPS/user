\# ANÁLISIS ARQUITECTÓNICO

\## Signal Flow como fundamento del diseño de procesos secuenciales y paralelos



\*\*Proyecto de referencia:\*\* Email Classifier  

\*\*Aplicación:\*\* Arquitectura de procesos, orquestación, automatización y workers independientes  

\*\*Objetivo:\*\* Establecer un modelo general para diseñar, ejecutar, supervisar y validar flujos de trabajo confiables.



\---



\# 1. Principio fundamental



Un proceso automatizado no debe diseñarse como una colección de scripts que se ejecutan por separado. Debe diseñarse como un \*\*sistema de señales, dependencias, contratos y resultados verificables\*\*.



Cada componente debe conocer:



\- Qué información recibe.

\- De dónde proviene esa información.

\- Qué condiciones deben cumplirse antes de comenzar.

\- Qué transformación o tarea tiene autorización para realizar.

\- Qué resultado debe producir.

\- Cómo comunicar su estado.

\- Qué sucede cuando termina, falla, se omite o no puede continuar.

\- Qué componente puede consumir su resultado.



El signal flow representa esas relaciones y establece las condiciones bajo las cuales puede avanzar la ejecución.



\*\*Regla central:\*\* ningún proceso debe comenzar una operación dependiente sin verificar que sus precondiciones y entradas sean válidas.



Esta regla no obliga a ejecutar todo en serie. Obliga a respetar las dependencias reales.



\# 2. Anatomía de un signal flow



Todo flujo debe poder describirse mediante las siguientes etapas conceptuales.



\## 2.1 Source — origen



Identifica el recurso del que procede la información.



Ejemplos:



\- Un libro de Excel.

\- Un archivo PDF.

\- Una carpeta de documentos.

\- Una base de datos.

\- Una API.

\- El resultado de otro worker.



Debe definir la ubicación, el formato esperado, el modo de acceso y las restricciones de modificación.



En Email Classifier, el workbook Universe es la fuente de entrada y debe permanecer de solo lectura.



\## 2.2 Discovery — descubrimiento



Determina qué elementos existen y cuáles deben procesarse.



Puede identificar:



\- Hojas de Excel.

\- Archivos.

\- Mensajes.

\- Registros.

\- Trabajos pendientes.

\- Nuevas entidades o configuraciones.



El descubrimiento no debe confundirse con la transformación. Identificar una hoja nueva no autoriza a modificar automáticamente una hoja existente.



\## 2.3 Validation — validación



Comprueba que los requisitos necesarios para continuar estén satisfechos.



Puede validar:



\- Existencia y accesibilidad de los archivos.

\- Esquema y columnas.

\- Tipos de datos.

\- Configuración.

\- Permisos.

\- Identidad del trabajo.

\- Disponibilidad de dependencias.

\- Compatibilidad entre entrada y salida.



Una entrada inválida debe producir un error explícito, no una salida aparentemente correcta.



\## 2.4 Routing — enrutamiento



Decide qué ruta seguirá cada elemento.



Ejemplos:



\- Una hoja corresponde a una bitácora.

\- Un documento pertenece a una categoría.

\- Un registro requiere un matcher determinado.

\- Un trabajo puede ejecutarse en paralelo.

\- Un elemento debe enviarse a revisión manual.



El enrutamiento debe ser determinista cuando las mismas entradas, configuraciones y reglas deban producir la misma decisión.



\## 2.5 Processing — procesamiento



Ejecuta el trabajo asignado a cada componente.



Cada worker debe tener una responsabilidad delimitada. No debe apropiarse de las tareas de otros workers ni duplicar la lógica del orquestador.



\## 2.6 Persistence — persistencia



Guarda los resultados cuando el contrato de ese componente lo autoriza.



La persistencia debe definir:



\- Qué recurso puede modificarse.

\- Qué cambios están permitidos.

\- Si la operación es incremental o una reconstrucción.

\- Cómo se previenen duplicados.

\- Cómo se recupera el sistema ante una interrupción.

\- Cómo se valida el resultado después de escribirlo.



No todos los workers necesitan escribir datos. Un worker puede producir un resultado en memoria para que otro componente lo consuma.



\## 2.7 Verification — verificación



Comprueba que el resultado real satisface el contrato esperado.



Por ejemplo:



\- El archivo se puede abrir nuevamente.

\- Las columnas requeridas están presentes.

\- Los registros esperados existen.

\- La clave de deduplicación funciona.

\- El archivo de salida pertenece al trabajo correcto.

\- No se modificó una fuente protegida.



Que una función termine sin lanzar una excepción no demuestra, por sí solo, que el resultado sea correcto.



\## 2.8 Reporting — reporte



Comunica el resultado de la ejecución.



Como mínimo, debe registrar:



\- Identificador del trabajo.

\- Componente ejecutado.

\- Entradas y salidas relevantes.

\- Estado final.

\- Cantidades procesadas.

\- Errores y advertencias.

\- Operaciones omitidas.

\- Duración, cuando sea útil.

\- Evidencia de validación.



El reporte debe distinguir entre trabajo ejecutado, trabajo omitido y trabajo que falló.



\---



\# 3. Los contratos entre componentes



El elemento más importante del diseño no es solamente el orden de ejecución, sino el contrato entre cada productor y su consumidor.



Cada contrato debe definir:



| Elemento | Pregunta que responde |

|---|---|

| Input | ¿Qué recibe el componente? |

| Preconditions | ¿Qué debe cumplirse antes de ejecutarlo? |

| Operation | ¿Qué tiene permitido hacer? |

| Output | ¿Qué resultado debe entregar? |

| Postconditions | ¿Qué debe ser cierto al terminar? |

| Failure | ¿Qué ocurre si no puede completar el trabajo? |

| Side effects | ¿Qué recursos puede modificar? |

| Idempotency | ¿Puede repetirse sin generar efectos incorrectos? |



Por ejemplo, si Matcher entrega registros a Cleaner, el contrato debe especificar si entrega los registros originales, registros transformados o referencias a datos almacenados. Cleaner no debe depender de supuestos implícitos sobre la salida de Matcher.



Los contratos deben ser independientes de la interfaz gráfica. Tanto el GUI como la línea de comandos deben invocar el mismo comportamiento de negocio.



\# 4. Cómo determinar si un proceso debe ser secuencial o paralelo



La decisión debe derivarse de las dependencias y los efectos secundarios, no de la cantidad de scripts disponibles.



\## 4.1 Ejecución secuencial



Un proceso debe esperar al anterior cuando necesita su resultado o cuando existe una dependencia de estado.



Ejemplo:



<escape>Universe → Validación → Clasificación → Matcher → Cleaner → Formatter → Verificación</escape>



Este recorrido es apropiado si cada etapa necesita la salida de la anterior.



Ventajas:



\- Es más sencillo de entender y depurar.

\- Facilita la atribución de errores.

\- Permite definir puntos de control claros.

\- Reduce las condiciones de carrera entre etapas dependientes.



Desventajas:



\- Puede aumentar el tiempo total.

\- Un componente lento retrasa las etapas posteriores.

\- Un fallo puede detener una cadena completa si no existe una estrategia de recuperación.



\*\*Importante:\*\* un orden visual en un diagrama no demuestra por sí solo una dependencia. Esta debe justificarse por el contrato de datos o por la seguridad de las operaciones.



\## 4.2 Ejecución paralela



Dos tareas pueden ejecutarse simultáneamente cuando sus dependencias están satisfechas y sus operaciones son compatibles.



Ejemplo:



<escape>                         ┌→ Analizar hoja A ─┐

Universe → Validar → Descubrir ──┼→ Analizar hoja B ─┼→ Consolidar resultados

&#x20;                        └→ Analizar hoja C ─┘</escape>



Las tareas pueden ejecutarse en paralelo si cada una:



\- Tiene entradas disponibles.

\- No necesita el resultado de otra tarea todavía en curso.

\- No modifica un recurso compartido de forma incompatible.

\- Mantiene identificadores y límites de trabajo independientes.

\- Puede comunicar su resultado y sus errores por separado.



El paralelismo no implica que todos los workers deban ejecutarse simultáneamente. Puede limitarse por memoria, CPU, bloqueos de archivos, capacidad de la base de datos o límites de servicios externos.



\## 4.3 Ejecución híbrida



Es el patrón habitual en sistemas de automatización reales.



<escape>Validar fuente

&#x20;   ↓

Descubrir trabajos

&#x20;   ↓

Distribuir trabajos independientes

&#x20;   ├── Trabajo A: Matcher → Cleaner → Formatter → Verificación

&#x20;   ├── Trabajo B: Matcher → Cleaner → Formatter → Verificación

&#x20;   └── Trabajo C: Matcher → Cleaner → Formatter → Verificación

&#x20;   ↓

Consolidar estados

&#x20;   ↓

Reporte final</escape>



En este ejemplo, las bitácoras son independientes y pueden procesarse en paralelo. Dentro de cada bitácora, las etapas siguen respetando sus dependencias.



No debe asumirse que todas las etapas pueden paralelizarse: el orden real dependerá de las transformaciones, de los archivos compartidos y de los contratos.



\---



\# 5. Modelo de dependencias: un grafo dirigido



La representación más general de un signal flow es un grafo dirigido.



\- \*\*Nodos:\*\* tareas, validaciones, workers, decisiones o puntos de persistencia.

\- \*\*Aristas:\*\* dependencias, transferencias de datos o condiciones de activación.

\- \*\*Ramas:\*\* rutas alternativas.

\- \*\*Puntos de convergencia:\*\* tareas que esperan resultados de varios componentes.

\- \*\*Condiciones:\*\* reglas que determinan qué ruta está habilitada.



Si el grafo no contiene ciclos, puede representarse como un DAG (grafo dirigido acíclico), lo que facilita identificar el orden válido de ejecución y las tareas que pueden ejecutarse en paralelo.



No todos los procesos son DAG puros. Los ciclos de reintento, la supervisión continua y los procesos iterativos requieren representar explícitamente los bucles y sus condiciones de terminación.



El diseño debe identificar:



1\. Qué nodos pueden comenzar inmediatamente.

2\. Qué nodos dependen de otros.

3\. Qué nodos pueden ejecutarse en paralelo.

4\. Qué nodos requieren exclusión mutua.

5\. Qué resultados deben estar disponibles antes de continuar.

6\. Qué sucede si un nodo falla.

7\. Qué condiciones permiten terminar el flujo.



\---



\# 6. Estados normalizados de ejecución



Un sistema confiable no debe reducir todos los resultados a `True` o `False`.



Se recomienda distinguir, como mínimo, estos estados:



\- `PENDING`: todavía no se ha ejecutado.

\- `READY`: las precondiciones están satisfechas.

\- `RUNNING`: está en ejecución.

\- `SUCCEEDED`: terminó y pasó la validación.

\- `SKIPPED`: se omitió intencionalmente por una regla explícita.

\- `FAILED`: falló la operación.

\- `BLOCKED`: no puede continuar porque una dependencia falló o no está disponible.

\- `CANCELLED`: se canceló mediante una decisión autorizada.



La transición entre estados debe estar controlada. Por ejemplo, un componente `BLOCKED` no puede reportarse como `SUCCEEDED` porque otro componente haya terminado correctamente.



El estado global debe derivarse de los estados individuales y de los requisitos de éxito del trabajo.



Una ejecución puede terminar con éxito parcial si esa política está definida. En ese caso, el reporte debe decirlo claramente.



\# 7. Configuración y semántica de null



La configuración forma parte del contrato de ejecución.



Es necesario distinguir entre:



1\. \*\*Configuración activa:\*\* ejecutar las operaciones declaradas.

2\. \*\*`null` explícito:\*\* aplicar únicamente la semántica de omisión definida para ese componente.

3\. \*\*Configuración ausente:\*\* no existe el archivo o la sección esperada.

4\. \*\*Configuración inválida:\*\* el contenido no satisface el esquema.

5\. \*\*Configuración no compatible:\*\* declara una operación que el componente no soporta.



Estos estados no son intercambiables.



En Email Classifier se establecieron los siguientes contratos:



\- Matcher con `contract = "null"`: conservar los datos originales, sin matching ni transformación, y mantener las siete columnas placeholder.

\- Cleaner con `null`: no ejecutar limpieza ni escribir el workbook.

\- Formatter con `null`: no ejecutar formato, ordenamiento ni otras operaciones de presentación; no escribir el workbook.

\- Classifier con `null`: semántica todavía por definir explícitamente antes de implementarla.



El concepto se generaliza a cualquier pipeline: la ausencia de configuración no debe interpretarse silenciosamente como una orden para omitir, ejecutar o aplicar valores por defecto.



Cuando un componente se omite, debe comunicarse al orquestador. El orquestador decide si esa omisión es compatible con la continuación del flujo.



\---



\# 8. Orquestador y workers: separación de responsabilidades



\## Orquestador



El orquestador es responsable de coordinar el proceso completo.



Debe:



\- Resolver el plan de ejecución.

\- Verificar las dependencias.

\- Evaluar las condiciones de activación.

\- Ejecutar las tareas en el orden correcto.

\- Programar tareas independientes en paralelo cuando corresponda.

\- Propagar resultados y errores.

\- Aplicar políticas de reintento y cancelación.

\- Controlar los límites de concurrencia.

\- Producir un estado global verificable.



El orquestador no debería duplicar las transformaciones que pertenecen a los workers.



\## Workers



Cada worker debe implementar una responsabilidad concreta y tener un contrato verificable.



Debe poder ejecutarse de forma independiente para diagnóstico, siempre que reciba las entradas y configuraciones requeridas.



El modo independiente y el modo orquestado deben utilizar la misma lógica de negocio y los mismos validadores.



\## GUI y CLI



La interfaz gráfica y la línea de comandos son dos formas de iniciar y observar la misma ejecución.



El GUI debe mostrar el progreso, las etapas omitidas, los errores y el resultado final. No debe inventar su propio orden ni interpretar las configuraciones de forma distinta.



La CLI debe proporcionar una vía reproducible para pruebas, automatización y diagnóstico.



\---



\# 9. Seguridad, escrituras y recuperación



Los flujos de trabajo deben declarar explícitamente qué componentes pueden escribir en qué recursos.



Cada operación de escritura debe tener:



\- Un destino autorizado.

\- Una estrategia para evitar corrupción o pérdida de datos.

\- Una política de respaldo o recuperación proporcional al riesgo.

\- Una forma de verificar el resultado.

\- Un registro de lo que se modificó.



Cuando dos workers podrían escribir en el mismo archivo, no deben ejecutarse simultáneamente sin un mecanismo seguro de coordinación.



Para salidas Excel, abrir el archivo, modificarlo y guardarlo no garantiza una escritura atómica. Deben evaluarse mecanismos como escritura temporal, validación y reemplazo controlado, teniendo en cuenta los bloqueos de Windows y Excel.



Los reintentos requieren atención especial. Si una operación no es idempotente, repetirla puede crear duplicados o aplicar cambios dos veces.



La estrategia debe diferenciar entre:



\- Error transitorio que permite reintentar.

\- Error de datos que requiere corregir la entrada.

\- Error de configuración que requiere intervención.

\- Error de integridad que exige detener la escritura o recuperar el estado anterior.



\---



\# 10. Observabilidad y trazabilidad



Cada ejecución debe tener un identificador que permita correlacionar sus eventos.



El registro debería responder:



\- ¿Qué trabajo se ejecutó?

\- ¿Qué configuración utilizó?

\- ¿Qué worker procesó cada elemento?

\- ¿Cuándo comenzó y terminó?

\- ¿Qué produjo?

\- ¿Qué se omitió y por qué?

\- ¿Qué falló y por qué?

\- ¿Qué archivos se modificaron?

\- ¿Qué validaciones se aprobaron?



En ejecución paralela, los registros deben incluir el identificador del trabajo y del worker para evitar confundir los mensajes de diferentes tareas.



El log no sustituye la validación. Ambos son necesarios: el log explica lo ocurrido y la validación demuestra si el resultado cumple el contrato.



\---



\# 11. Aplicación al Email Classifier



El diseño de referencia puede expresarse así:



\*\*Fase A — Preparación\*\*



1\. Leer Universe sin modificarlo.

2\. Validar acceso y estructura.

3\. Descubrir las hojas.

4\. Resolver la identidad y configuración de cada bitácora.

5\. Validar los destinos y las configuraciones.

6\. Crear configuraciones nuevas únicamente cuando corresponda y sin sobrescribir las existentes.



\*\*Fase B — Planificación\*\*



7\. Construir el plan de ejecución por bitácora.

8\. Resolver las dependencias entre Matcher, Cleaner y Formatter.

9\. Determinar qué tareas se pueden paralelizar de forma segura.

10\. Marcar como bloqueados los trabajos cuyas precondiciones no se cumplan.



\*\*Fase C — Ejecución\*\*



11\. Ejecutar cada pipeline de acuerdo con su contrato.

12\. Aplicar las semánticas explícitas de `null`.

13\. Aislar los errores por bitácora cuando sea seguro.

14\. Evitar escrituras simultáneas incompatibles.

15\. Registrar los resultados de cada etapa.



\*\*Fase D — Validación y cierre\*\*



16\. Validar las salidas que deban existir.

17\. Confirmar que las fuentes protegidas no fueron modificadas.

18\. Consolidar los estados de cada bitácora.

19\. Emitir el reporte final y las rutas de salida.



El éxito global no debe inferirse de que el GUI haya terminado ni de que un proceso Python haya devuelto el control. Debe calcularse a partir de los resultados y las validaciones requeridas.



\---



\# 12. Criterios para aprobar cualquier nuevo signal flow



Antes de implementar un proceso, debe poder responderse afirmativamente a estas preguntas:



1\. ¿Están identificadas todas las fuentes y salidas?

2\. ¿Está definido el contrato de cada componente?

3\. ¿Se conocen las dependencias reales?

4\. ¿Está justificada la decisión de ejecución secuencial, paralela o híbrida?

5\. ¿Se han definido los estados de ejecución?

6\. ¿Se distingue una omisión intencional de un fallo?

7\. ¿Las configuraciones ausentes, inválidas y explícitamente nulas tienen tratamientos diferentes?

8\. ¿Están delimitados los permisos de escritura?

9\. ¿Se ha considerado la idempotencia?

10\. ¿Los fallos pueden diagnosticarse y recuperarse de forma segura?

11\. ¿Los resultados se validan antes de declarar el éxito?

12\. ¿El GUI, la CLI y los workers independientes utilizan la misma lógica de negocio?

13\. ¿Existe un reporte final que represente fielmente lo ocurrido?

14\. ¿Las pruebas cubren las rutas normales, alternativas y de error?



Si una pregunta crítica no puede contestarse, el diseño aún tiene un requisito sin resolver.



\---



\# 13. Conclusión arquitectónica



El signal flow debe ser el modelo de referencia que conecta el diseño lógico con la ejecución real.



Su propósito no es imponer una secuencia fija a todos los programas. Es determinar qué puede ejecutarse, cuándo puede hacerlo, con qué datos, bajo qué condiciones y con qué consecuencias.



Un sistema bien diseñado puede combinar etapas secuenciales, ramas paralelas, validaciones, puntos de convergencia y recuperación sin perder trazabilidad.



\*\*Principio final: definir primero el flujo y sus contratos; después determinar la estrategia de ejecución; finalmente implementar, observar y validar el comportamiento real.\*\*



Este principio debe servir como base de diseño para el Email Classifier y para futuros sistemas de automatización, sin sustituir las reglas particulares, las pruebas ni los requisitos de seguridad de cada proyecto.



Principio	¿Está en el reporte?	Dónde se refleja
1. El flujo existe como contrato antes del código.	Sí, explícitamente.	Secciones 1, 3, 12 y 13: anatomía del flujo, contratos, criterios de aprobación y conclusión.
2. Las dependencias determinan el orden; la independencia permite paralelismo.	Sí, explícitamente.	Secciones 4 y 5: procesos secuenciales, paralelos, híbridos y grafos de dependencias.
3. Terminar no equivale a tener éxito.	Sí, explícitamente.	Secciones 6, 9, 10, 11 y 12: estados, validación, trazabilidad y criterios de aceptación.


Regla 1 — Contrato previo obligatorio
Antes de implementar un proceso, se debe documentar y aprobar su signal flow, los contratos entre componentes, sus entradas, salidas, dependencias, efectos secundarios y condiciones de fallo. La implementación no debe comenzar mientras falten decisiones críticas.



Regla 2 — Ejecución derivada de dependencias
Toda decisión de ejecución secuencial, paralela o híbrida debe justificarse a partir del grafo de dependencias, la disponibilidad de datos y la seguridad de los efectos secundarios. No se permite paralelismo inseguro ni serialización arbitraria.



Regla 3 — Éxito demostrado
Ningún proceso puede declararse exitoso únicamente porque terminó su ejecución. Debe satisfacer sus criterios de validación y comunicar con exactitud los componentes completados, omitidos, bloqueados o fallidos. Los resultados no verificados no pueden reportarse como exitosos.











