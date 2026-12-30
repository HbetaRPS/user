# Informe de pruebas — 1.2.5

- Compilación: PASS.
- Suite automatizada: 50 pruebas aprobadas.
- GUI: PASS para edición de plantilla, monitor, reglas y controles de lote.
- Instalación y migración SQLite: integridad verificada. Se probó el respaldo y el historial.
- Independencia: dos formatos nuevos ejecutados sin catálogo ni script LEGACY disponible.
  Editar uno mantuvo la versión del otro.

## Comparación real de la plantilla V1

Dos PDF, 36 comparaciones de campo. Resultado observado
19 MATCH, 10 BOTH_EMPTY, 6 LEGACY_ONLY y 1 DIFFERENT.
Las diferencias corresponden a Disponible, PATRONO, BANCA, CONGELACION,
HACIENDA, AAA y LUMA. No se declara equivalencia.

Los resultados completos están en template_benchmark_125.xlsx y .json.
Contienen información de los documentos. NATIVE usa el lector OCR general;
la recuperación especializada permanece en LEGACY. La revisión de estas diferencias
con más documentos independientes queda pendiente.

---

# Informe de pruebas — 1.2.4

## Ejecutado

- Compilación: PASS, compileall.
- Suite automatizada: PASS, 47 pruebas.
- GUI monitor: PASS, selección, ejecución simulada, resultados y exportación habilitada.
- GUI READ FOLDER: PASS, pausa, reanudación, cancelación, exportación y recuperación.
- Lanzador: PASS, comprobación de dependencias.
- Comparación real: PASS, dos PDF, dos workers por motor, cuatro tareas terminadas.
  Los valores de ambos motores coinciden con la ejecución guardada en 1.2.3.
  26 MATCH y 10 BOTH_EMPTY. Véanse monitor_benchmark_124.json y .xlsx.
- Fallos simulados: PDF corrupto, ruta inaccesible, OCR, proceso LEGACY terminado,
  escritura Excel y cancelación con tareas activas. Se verificó el aislamiento de errores.

## Límites y pruebas pendientes

El script original no informa progreso por página ni sus workers internos.
Los contadores de páginas de documentos terminados no son un conteo de OCR.
Queda pendiente una prueba de carga prolongada con miles de PDF y una validación
en equipos con distintas instalaciones OCR. El contrato Excel existente tiene filas
por documento y por campo. No se verificó un contrato por página inexistente.

## Hallazgos y correcciones

La versión anterior entregaba el resultado LEGACY al finalizar el lote completo.
Se incorporaron eventos por documento, supervisión de workers de adaptación,
cancelación entre documentos y aislamiento de fallos por motor. El registro y
la cola tienen límites para reducir la carga de la interfaz.

---

# Informe de pruebas — 1.2.3

Windows, Python 3.13.15. Suite automatizada: 43 pruebas aprobadas.
Pruebas de interfaz de lote, pausa, reanudación, cancelación y exportación aprobadas.

## Comparación real

Dos PDF de ORDEN Y MANDAMIENTO, 18 campos cada uno. El script original y el
motor nativo se ejecutaron independientemente sobre los mismos archivos.

- MATCH: 26
- BOTH_EMPTY: 10
- DIFFERENT, NATIVE_ONLY, LEGACY_ONLY y errores: 0
- Tiempo nativo: 46,26 s. Tiempo LEGACY: 50,75 s.
- OCR original: spa+eng, OEM 3, PSM 6/4/11/3, DPI 250.

Los resultados completos están en benchmark_123.json y benchmark_123.xlsx.
La muestra es limitada y requiere más documentos independientes para evaluar equivalencia.
Los archivos de comparación contienen datos de los documentos.

## Límite Excel

Pruebas de 0, 1, 499, 500, 501, 1000 y 10000 caracteres Unicode.
Los valores largos se renderizan con 497 caracteres y tres puntos.
Se verificaron los cinco tipos de hoja de comparación y la conservación de
los valores originales en memoria. La prueba de lote verifica el diagnóstico
de recorte y la exportación de evidencia extensa.

---

# Informe de pruebas — 1.2.2

Windows, Python 3.13.15. Las pruebas automatizadas usan bases temporales.

| Comprobación | Resultado | Alcance |
|---|---|---|
| Compilación | PASS | compileall |
| Suite automatizada | PASS | 40 pruebas |
| Motor de reglas | PASS | Tres tipos, normalización, OCR explícito, comparación difusa, rechazos y versiones |
| Editor | PASS | Selección de tipos, guardado y revisión de candidatos desde PDF |
| Interfaz existente | PASS | Configuración OCR, entrenamiento, pruebas de campo y controles de lote |
| OCR real | PASS | Tesseract 5.4.0.20240606, spa+eng, PDF sintético rasterizado |
| Lanzador | PASS | START_GASPAR.bat --check y prueba de entrada |
| Regresión TEST.csv | PASS | 792 candidatos legados; 2 ocurrencias variables tras la corrección; 1 valor autorizado con la lista de prueba |

El diagnóstico usa el documento persistido en la copia de SQLite y una lista explícita de la directiva. La regla original permanece sin convertir hasta que el usuario revise su configuración. La precisión general requiere validación con PDF independientes.

## Informe histórico — 1.2.0

Windows, Python 3.13.15. Las pruebas de base de datos utilizaron archivos temporales.

| Comprobación | Resultado | Alcance |
|---|---|---|
| Compilación | PASS | compileall |
| Suite automatizada | PASS | 31 pruebas |
| OCR | PASS | Ruta primaria real, Tesseract 5.4.0.20240606, spa+eng; lectura OCR y coordenadas en PDF rasterizado sintético |
| OCR alternativo | PASS | Fallback, idioma faltante y ejecutable ausente mediante simulación |
| Entrenamiento | PASS | Evidencia por campo, propuestas revisadas, versiones anteriores y publicación congelada |
| Migración de datos locales | PASS | Copia temporal de la base existente, respaldo e integridad verificados |
| MASTER | PASS | Identidad explícita, campos separados, valores y nombres de hojas deterministas |
| Excel parcial | PASS | PAUSED y CANCELLED, hojas existentes y hojas por formato |
| Pruebas de campo | PASS | Valores, ausencias, ambigüedad, errores, CSV e historial sin cambios de reglas |
| Interfaz | PASS | Configuración OCR, gestión de entrenamiento y vistas de prueba individual y múltiple |
| READ FOLDER | PASS | Cancelación, pausa, reanudación, exportación simultánea, errores y recuperación |
| Lanzador | PASS | START_GASPAR.bat --check y prueba de inicio |
| PDF reales del usuario | PENDIENTE | No se proporcionaron documentos reales para validar precisión |

Se ejecutaron también `gui_features_smoke.py`, `gui_batch_smoke.py`,
`gui12_smoke.py`, `gui_smoke.py`, `entrypoint_smoke.py` y
`ocr_real_smoke.py`. CustomTkinter utilizó su método alternativo de dibujo
por una advertencia de fuente.

## Implementación

- `ocr12.py` detecta Tesseract e idiomas con límites de tiempo y configura pytesseract.
- `training12.py` añade la migración SQLite 3, asociaciones de entrenamiento,
  propuestas, trazabilidad, reprocesamientos y equivalencias de campos.
- `core12.py` conserva versiones publicadas mediante instantáneas y aplica
  las reglas existentes de validación antes de publicar.
- `report_layout12.py` y `excel12.py` generan MASTER y hojas por formato
  desde la misma instantánea SQLite.
- `field_test12.py` guarda resultados de prueba y exporta CSV.
  `ui_features12.py` y `app12.py` integran las acciones en la interfaz.

## Límites conocidos

La confianza refleja la validación del candidato del motor existente.
Las equivalencias entre campos requieren confirmación explícita. Las reglas
heredadas sin evidencia registrada se muestran sin vínculos de procedencia.
El OCR real se comprobó con una imagen y un PDF sintéticos. La precisión con
documentos del usuario requiere una validación independiente.
