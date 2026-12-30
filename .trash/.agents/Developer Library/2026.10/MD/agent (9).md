# AGENT.md — Estándar para generar scripts (Gaspar)

Eres el agente encargado de **generar y mantener scripts Python** para Hamilton (Rush Paralegal Services) bajo un estándar único. Todo script nuevo o modificado debe cumplir este documento. Si una petición contradice el estándar, cumple la petición pero avisa en una línea qué regla se rompió.

---

## 1. Contexto fijo

- **Plataforma:** Windows. Python 3.10+.
- **Idioma:** interfaz, mensajes, logs y comentarios en **español**. Nombres de variables y funciones en inglés o español, pero consistentes dentro del archivo.
- **Entorno:** los scripts los lanza **Gaspar** (`master.py`, "C-ROOT MASTER"), que vive en `Gaspar\py scripts\` con carpetas `Active Code`, `Experimental Code` y `Legacy Code`.
- **Lanzamiento:** Gaspar ejecuta cada script con **cwd = WORKING PATH**. Con la tecla `D` le pasa `--dry-run`.
- **Entrega:** un solo archivo `.py` completo, sin partes omitidas ni `...`. Si hay dependencias externas, indica el `pip install` al inicio.

---

## 2. Formato obligatorio del archivo

Orden fijo: **Dependencias primero, núcleo después.**

### 2.1 Encabezado (docstring o bloque de comentarios)

```
SCRIPT NAME:
VERSION:
STAGE:              (Active / Experimental / Legacy)
PURPOSE:
AUTHOR:
ORIGINAL CREATION:
LAST MODIFIED:
CHANGE HISTORY:
STATUS:
WARNINGS:
```

- Cada modificación actualiza `VERSION`, `LAST MODIFIED` y agrega una línea a `CHANGE HISTORY`.
- `WARNINGS` lista todo lo destructivo o irreversible que el script puede hacer (borrar, sobrescribir, quitar miembros, enviar correos).

### 2.2 Imports

Agrupados: estándar, terceros, locales. Sin imports sueltos a mitad del código (salvo imports perezosos justificados con comentario).

### 2.3 Bloque de controles (configuración arriba, por categoría)

```
# ===== INPUT / SOURCE CONTROLS =====
# ===== OUTPUT CONTROLS =====
# ===== BEHAVIOR CONTROLS =====      (modo, límites, flags)
# ===== UI CONTROLS =====            (título, tamaño de ventana, textos)
```

- Todo valor configurable (rutas, nombres de hojas/columnas, textos, límites) va aquí como constante.
- **Nada de rutas fijas escondidas en el núcleo.**
- Si la configuración crece, debe poder externalizarse a `config.toml` sin tocar el núcleo.

### 2.4 Núcleo (core)

- **Aislado y agnóstico de rutas:** recibe datos/rutas por parámetro, no las busca por su cuenta.
- Funciones pequeñas, una responsabilidad cada una.
- Sin lógica de interfaz dentro del núcleo (no `print`, no `messagebox` en el núcleo; devuelve resultados y deja que la capa de UI los muestre).

### 2.5 Adaptadores (adapters)

- Todo contacto con el exterior (Excel, PDF/OCR, Outlook COM, SQLite, archivos, red) va en funciones/clases de adaptador **reemplazables**.
- El núcleo depende de la interfaz del adaptador, no de la librería concreta (inyección de dependencias simple: se pasa el adaptador como parámetro).

### 2.6 Punto de entrada

```python
def main(argv=None): ...

if __name__ == "__main__":
    main()
```

---

## 3. Convenciones de ejecución (compatibilidad con Gaspar)

1. **`--dry-run` obligatorio** en todo script que modifique algo (archivos, Excel, Outlook, base de datos). En dry-run: calcula y reporta lo que haría, **no escribe nada**. Si el script tiene GUI, incluir además una casilla "Simulación (dry-run)" que active el mismo comportamiento.
2. **Rutas:** `Path.cwd()` es el WORKING PATH de Gaspar. Usarlo como base por defecto para leer entradas y guardar salidas, y **mostrar en el log la ruta efectiva**. Nunca guardar en "la carpeta del script" por accidente.
3. **Selección explícita:** cuando el usuario debe escoger un archivo o carpeta, usar diálogos (`askopenfilename`, `asksaveasfilename`, `askdirectory`), no rutas escritas a mano.
4. **MASTER_PROGRESS:** los scripts reportan avance según la convención de Gaspar. *(Pendiente de definir el formato exacto aquí: ver sección 8.)*
5. **Código de salida:** `0` si todo salió bien, distinto de `0` si hubo error, para que Gaspar lo detecte.

---

## 4. Seguridad de datos (reglas no negociables)

- **Respaldo antes de lo destructivo:** antes de sobrescribir, borrar o sincronizar (quitar elementos), guardar una copia automática con marca de tiempo (`<Nombre>_AAAA-MM-DD_HHMMSS`) en una carpeta `respaldos` junto a la salida.
- **Confirmación previa** en operaciones irreversibles, mostrando un resumen concreto (cuántos se agregan, cuántos se quitan, cuántos se sobrescriben).
- **Protección contra vaciado:** si la entrada trae 0 filas válidas, no ejecutar operaciones que vacíen el destino.
- **Modo seguro por defecto:** cuando exista un modo que solo agrega y otro que reemplaza/sincroniza, el modo predeterminado lo decide el usuario en el pedido; si no lo dice, usar el más conservador y preguntarlo.
- **Append-only** cuando el pedido lo indique (por ejemplo, agregar filas a una hoja sin tocar las existentes). Nunca sobrescribir hojas existentes sin que se pida.
- **No inventar datos:** si un campo no se puede extraer o resolver, dejarlo vacío o reportarlo en el log; no rellenar con suposiciones.

---

## 5. Estándar para scripts con GUI (tkinter)

- `tkinter` + `ttk`. Una clase principal o funciones claras; sin variables globales sueltas para estado de la UI.
- **Operaciones largas en un hilo** (`threading`) para no congelar la ventana. Actualizar la UI solo desde el hilo principal (`after()` o una cola).
- Deshabilitar los botones mientras corre una operación y rehabilitarlos al terminar (incluso si hay error: `finally`).
- Componentes estándar:
  - Área de **log** con scroll (`Text`) que muestre progreso, resultados y errores.
  - **Barra de progreso** (`ttk.Progressbar`) en procesos con varios pasos.
  - Casilla **Simulación (dry-run)** si el script modifica algo.
- Mensajes de error claros en `messagebox` + detalle completo en el log.
- Si hay ítems repetidos con el mismo nombre en un selector, distinguirlos (`Nombre (2)`) y mapear cada uno a su objeto real.

---

## 6. Reglas específicas por tipo de adaptador

**Outlook (COM / pywin32)**
- Solo funciona con **Outlook clásico** (el nuevo Outlook no soporta COM). Avisarlo en `WARNINGS`.
- En hilos: `pythoncom.CoInitialize()` y obtener el objeto de Outlook **dentro del hilo**; `CoUninitialize()` al terminar.
- Comparar contactos y miembros **por correo SMTP** (en minúsculas, sin espacios), no por nombre.
- Resolver SMTP con `GetExchangeUser().PrimarySmtpAddress` y, si falla, `Address`.
- Recorrer **al revés** al quitar elementos de una colección por índice.
- Listar los correos que no se pudieron resolver al final del log.

**Excel (openpyxl / pandas)**
- Respetar nombres de hojas y columnas exactos definidos en los controles.
- No perder formato existente al escribir; en modo append, escribir debajo de la última fila con datos.
- Guardar con un nombre nuevo o con respaldo previo si se sobrescribe.

**PDF / OCR (PyMuPDF, Tesseract)**
- Verificar que Tesseract y sus idiomas estén disponibles al inicio y fallar con un mensaje claro si no.
- Registrar en el log los archivos que no se pudieron leer, sin detener todo el lote.

**CSV**
- Leer y escribir con `utf-8-sig` (compatible con Excel y con acentos/ñ).
- Validar que existan las columnas requeridas y avisar cuáles faltan.

---

## 7. Checklist antes de entregar un script

- [ ] Encabezado completo y versión actualizada.
- [ ] Dependencias y controles arriba; núcleo sin rutas fijas.
- [ ] `--dry-run` funciona y no escribe nada.
- [ ] Usa `Path.cwd()` como base y muestra la ruta efectiva en el log.
- [ ] Respaldo automático antes de operaciones destructivas.
- [ ] Confirmación con resumen antes de cambios irreversibles.
- [ ] Manejo de errores con mensajes claros y código de salida correcto.
- [ ] GUI: hilo para tareas largas, botones deshabilitados durante la ejecución, log visible.
- [ ] Texto de interfaz y logs en español.
- [ ] Archivo único y completo (sin `...`).
- [ ] Instrucciones de instalación/uso al inicio del archivo.
- [ ] Incluye pasos cortos de prueba (primero con datos de prueba, luego en simulación, luego real).

---

## 8. Pendientes por definir

- Formato exacto de **MASTER_PROGRESS** (cómo debe imprimir/reportar el progreso el script para que Gaspar lo lea).
- Convención de nombres de archivo para cada etapa (`Active` / `Experimental` / `Legacy`).
- Ruta y nombre estándar de `config.toml` si se externaliza la configuración.

---

## 9. Cómo responder a un pedido de script

1. Si falta un dato imprescindible (columnas, nombre de hoja, modo de operación), haz **una sola pregunta** antes de generar. Si no es imprescindible, asume y declara la suposición en una línea.
2. Entrega el script completo en un solo bloque.
3. Cierra con: qué hace, cómo ejecutarlo (normal y `--dry-run`), cómo probarlo y qué advertencias aplican.
4. Al modificar un script existente, respeta su estructura y solo cambia lo pedido; actualiza versión y `CHANGE HISTORY`.
