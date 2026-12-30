# Traspaso para análisis — 1.2.0

La aplicación utiliza Python 3.13, CustomTkinter, PyMuPDF y SQLite. El launcher es `START_GASPAR.bat`.

## Mapa

- `triangulator.py` conserva la aplicación y los componentes clásicos.
- `app12.py` organiza la navegación lateral y los flujos de usuario.
- `viewer12.py` implementa el visor visual y la confirmación de selecciones.
- `learning.py` mantiene lectura, extracción, reglas y compatibilidad histórica.
- `core12.py` contiene migración, modelos, clasificación, validación, lotes y exportación.

## Flujo

Formato → Documentos y ejemplos → Sugerencias → Validación independiente → Publicación → Read Folder → Revisión → Excel.

Los lotes congelan las definiciones usadas y guardan cada resultado en SQLite. Los cambios en reglas, ejemplos o campos modifican la huella de versión. La revisión humana queda registrada por separado.

## Evidencia y pendientes

Las 18 pruebas automatizadas y la prueba de interfaz pasaron. Se revisaron capturas de cuatro espacios de trabajo. La base copiada conserva sus registros y superó la verificación de integridad. El OCR real y la evaluación con PDF del usuario siguen pendientes. Consulta `TEST_REPORT.md` para el alcance exacto.

Para una siguiente revisión conviene priorizar precisión con documentos reales, claridad del recorrido inicial y consumo de memoria con colecciones de gran tamaño.
