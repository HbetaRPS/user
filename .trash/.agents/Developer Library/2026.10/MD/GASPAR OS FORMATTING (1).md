# GASPAR OS Visual Identity: formato completo

Antes de la lista: el script solo define explícitamente una parte de los colores. El resto (negros y grises de la ventana, paneles, entries, checkboxes, menú desplegable y scrollbar) viene del tema `"blue"` de CustomTkinter. Por eso en el resumen anterior faltaban los negros. Los incluyo abajo como **IMPLÍCITOS**, con los valores por defecto del tema `blue` de CustomTkinter 5.x. Si tu versión instalada difiere, verifica contra su `blue.json`. Para que la identidad no dependa de la versión, la sección 11 los fija de forma explícita.

Formato de color: `(claro, oscuro)`.

---

## 1. Fuentes (Segoe UI)

|Rol|Tamaño|Peso|Uso|
|---|---|---|---|
|TITLE|11|bold|nombre de la app en el header|
|SECTION|12|bold|títulos de panel (`INPUT GRID`)|
|BODY|11|normal|texto dentro de entries|
|SMALL|10|normal|labels, checkboxes, botones secundarios, estado, versión|
|BUTTON|13|bold|botón primario|
|MENU|9|normal|menú contextual (`tk.Menu`)|

Todo texto visible va en MAYÚSCULAS. Separador: `|` con dos espacios.

---

## 2. Colores explícitos (definidos en el código)

|Elemento|Claro|Oscuro|
|---|---|---|
|Botón primario, fondo|`#245A81`|`#245A81`|
|Botón primario, hover|`#193F5C`|`#193F5C`|
|Botón primario, texto|`#FFFFFF`|`#FFFFFF`|
|Punto de estado ●|`#269B68`|`#269B68`|
|Texto muted (labels, descripciones, versión)|gray45 `#737373`|gray65 `#A6A6A6`|
|Nombre del script (barra de estado)|gray55 `#8C8C8C`|gray55 `#8C8C8C`|
|Contenedor del scroll de la grilla|gray96 `#F5F5F5`|gray14 `#242424`|
|Scrollbar|gray70 `#B3B3B3`|gray35 `#595959`|
|Scrollbar hover|gray55 `#8C8C8C`|gray50 `#7F7F7F`|
|Botón outline, fondo|transparent|transparent|
|Botón outline, texto|gray20 `#333333`|gray85 `#D9D9D9`|
|Botón outline, hover|gray88 `#E0E0E0`|gray25 `#404040`|
|Fila par|`#FFFFFF`|`#202B38`|
|Fila impar|`#F3F6FA`|`#263342`|
|Fila seleccionada|`#DCEBFA`|`#254B70`|
|Texto de fila|`#263746`|`#E6EDF4`|
|Texto muted de fila (número)|`#718292`|`#A5B3C0`|
|Excel: encabezado, fondo|`245A81`||
|Excel: encabezado, texto|`FFFFFF`||

---

## 3. Colores implícitos (tema `blue` de CTk): los negros y grises base

**Ventana y paneles**

|Elemento|Claro|Oscuro|
|---|---|---|
|Fondo de ventana (`CTk`)|gray92 `#EBEBEB`|gray14 `#242424`|
|Panel (`CTkFrame` con `corner_radius=9`)|gray86 `#DBDBDB`|gray17 `#2B2B2B`|
|`main_frame`, header, filas internas, status|transparent|transparent|

**Texto por defecto (CTkLabel y CTkCheckBox sin `text_color`)**

|Elemento|Claro|Oscuro|
|---|---|---|
|Texto normal (TITLE, SECTION, `SEARCH FOLDER`, `ROW`, `FILENAME / KEYWORD / FULL PATH`, checkboxes)|gray10 `#1A1A1A`|`#DCE4EE`|

**Entries (carpeta y grilla)**

|Elemento|Claro|Oscuro|
|---|---|---|
|Fondo|`#F9F9FA`|`#343638`|
|Borde|`#979DA2`|`#565B5E`|
|Texto|gray10 `#1A1A1A`|`#DCE4EE`|
|Placeholder|gray52 `#858585`|gray62 `#9E9E9E`|

**Botón estándar (BROWSE) y base de los outline**

|Elemento|Claro|Oscuro|
|---|---|---|
|Fondo|`#3B8ED0`|`#1F6AA5`|
|Hover|`#36719F`|`#144870`|
|Texto|`#DCE4EE`|`#DCE4EE`|
|Borde (usado por los outline)|`#3E454A`|`#949A9F`|
|Texto deshabilitado|gray74 `#BDBDBD`|gray60 `#999999`|

**Checkbox**

|Elemento|Claro|Oscuro|
|---|---|---|
|Relleno (marcado)|`#3B8ED0`|`#1F6AA5`|
|Hover|`#36719F`|`#144870`|
|Borde|`#3E454A`|`#949A9F`|
|Checkmark|`#DCE4EE`|gray90 `#E5E5E5`|

**OptionMenu (selector de apariencia)**

|Elemento|Claro|Oscuro|
|---|---|---|
|Fondo|`#3B8ED0`|`#1F6AA5`|
|Botón de flecha|`#36719F`|`#144870`|
|Flecha hover|`#27577D`|`#203A4F`|
|Texto|`#DCE4EE`|`#DCE4EE`|
|Dropdown, fondo|gray90 `#E5E5E5`|gray20 `#333333`|
|Dropdown, hover|gray75 `#BFBFBF`|gray28 `#474747`|
|Dropdown, texto|gray10 `#1A1A1A`|gray90 `#E5E5E5`|

**No estilizados (colores nativos del sistema)**: `tk.Menu` contextual y los `messagebox`.

---

## 4. Geometría de widgets

|Widget|Ancho|Alto|corner_radius|border_width|Fuente|
|---|---|---|---|---|---|
|Botón primario|100%|43|8|0|BUTTON|
|Botón BROWSE|95|31|6 (def.)|0|SMALL|
|Botón outline (`COPY ALL`)|82|25|6 (def.)|1|SMALL|
|Botón outline (`CLEAR GRID`)|90|25|6 (def.)|1|SMALL|
|Entry de carpeta|expand|31|6 (def.)|2 (def.)|BODY|
|Entry de grilla|expand|25|4|1|BODY|
|Checkbox|auto|auto|6 (def.)|3 (def.)|SMALL, caja 17×17|
|OptionMenu|105|25|6 (def.)|0|SMALL|
|Panel|100%|auto|9|0|n/a|
|Scroll frame|100%|expand|6|0|n/a|
|Fila de grilla|100%|auto|4|0|n/a|
|Label de número de fila|43|auto|0|0|SMALL|
|Label `SEARCH FOLDER`|105|auto|0|0|SMALL|

---

## 5. Espaciados (padding)

|Contenedor|Valor|
|---|---|
|`main_frame`|padx 14, pady 9|
|Header|alto 22, pady (0,6); versión padx (8,12)|
|Entre paneles|pady (0,7)|
|Contenido del panel de carpeta|padx 10, pady 8|
|Label `SEARCH FOLDER`|padx (0,7)|
|Entry de carpeta|padx (0,7)|
|Contenido del panel de modos|padx 11, pady 7|
|Entre checkboxes|padx (0,18)|
|Header de la grilla|padx 11, pady (8,5)|
|Scroll frame|padx 10, pady (0,7)|
|Footer de la grilla|padx 10, pady (0,8)|
|Botones del footer|padx (0,5) entre ellos|
|Encabezado de columnas|pady (1,4), padx (3,6)|
|Fila de grilla|padx 1, pady 1|
|Número de fila|padx (3,6), pady 1|
|Entry de fila|padx (0,5), pady 1|
|Botón primario|pady (0,5)|
|Barra de estado|alto 18; punto padx (2,5)|

---

## 6. Ventana

- Título: `GASPAR OS | NOMBRE DE LA APP | vX.X.X`.
- Tamaño: `min(1040, 94% ancho) × min(960, 94% alto)`; `minsize(800, 650)`.
- Tema base: `set_default_color_theme("blue")`.
- Apariencia: `System / Light / Dark`, guardada en `NOMBRE.preferences.json`.
- Un solo panel se expande (`weight=1`, el de la grilla o contenido principal).
- Orden vertical fijo: header, paneles, botón primario, barra de estado.

---

## 7. Comportamiento visual

- Cambiar apariencia recolorea las filas en vivo (`refresh_grid_appearance`).
- Selección de filas: color `selected`; se anuncia en estado (`Selected rows 03 - 07`).
- Procesando: botón primario y BROWSE en `state="disabled"` (texto gray74/gray60); se reactivan en `finally`.
- Barra de estado, 3 elementos: `●` verde, mensaje SMALL muted (izquierda), nombre del script gray55 (derecha).
- Mensajes de estado cortos: `Ready.`, `Indexing PDF files...`, `Completed | 12 PDFs merged.`

---

## 8. Diálogos

- Siempre `parent=root`.
- Cuerpo empieza con `NOMBRE_SCRIPT | VERSION` + línea en blanco.
- Resumen: `Etiqueta: valor` por línea; rutas en bloque bajo encabezado en mayúsculas (`OUTPUT FOLDER:`).
- `showwarning` para validación, `showerror` para fallos, `showinfo` para el resumen.

---

## 9. Excel

- Metadatos arriba (pares etiqueta/valor), fila vacía, encabezados.
- Encabezado: negrita, texto `FFFFFF`, fondo `245A81`, centrado.
- Datos: sin estilo propio, fuente por defecto de Excel.
- Anchos fijos por columna, `freeze_panes` bajo el encabezado, autofiltro.
- Estados en mayúsculas.

---

## 10. Nombres de salida

Prefijo en mayúsculas + timestamp: `PDF_MASTER_YYYYMMDD_HHMMSS`, `MASTER_COMBINED.pdf`, `nombre-report.xlsx`.

---

## 11. Bloque de constantes (para fijar todo explícitamente)

```python
FONT_FAMILY = "Segoe UI"

# Ventana / paneles
WINDOW_BG      = ("#EBEBEB", "#242424")
PANEL_BG       = ("#DBDBDB", "#2B2B2B")
GRID_CONTAINER = ("#F5F5F5", "#242424")

# Texto
TEXT           = ("#1A1A1A", "#DCE4EE")
TEXT_MUTED     = ("#737373", "#A6A6A6")
TEXT_FOOTER    = ("#8C8C8C", "#8C8C8C")

# Marca
BRAND          = "#245A81"
BRAND_HOVER    = "#193F5C"
BRAND_TEXT     = "#FFFFFF"
STATUS_OK      = "#269B68"

# Botón estándar (tema blue)
BTN            = ("#3B8ED0", "#1F6AA5")
BTN_HOVER      = ("#36719F", "#144870")
BTN_TEXT       = ("#DCE4EE", "#DCE4EE")
BTN_BORDER     = ("#3E454A", "#949A9F")
BTN_TEXT_DIS   = ("#BDBDBD", "#999999")

# Outline
OUTLINE_TEXT   = ("#333333", "#D9D9D9")
OUTLINE_HOVER  = ("#E0E0E0", "#404040")

# Entry
ENTRY_BG       = ("#F9F9FA", "#343638")
ENTRY_BORDER   = ("#979DA2", "#565B5E")
ENTRY_PLACEHOLDER = ("#858585", "#9E9E9E")

# Checkbox
CHECK_MARK     = ("#DCE4EE", "#E5E5E5")

# OptionMenu
MENU_BTN       = ("#36719F", "#144870")
MENU_BTN_HOVER = ("#27577D", "#203A4F")
MENU_DROP_BG   = ("#E5E5E5", "#333333")
MENU_DROP_HOVER= ("#BFBFBF", "#474747")
MENU_DROP_TEXT = ("#1A1A1A", "#E5E5E5")

# Scrollbar
SCROLL_BTN     = ("#B3B3B3", "#595959")
SCROLL_HOVER   = ("#8C8C8C", "#7F7F7F")

# Filas de grilla
ROW = {
    "Light": {"even": "#FFFFFF", "odd": "#F3F6FA", "selected": "#DCEBFA",
              "text": "#263746", "muted": "#718292"},
    "Dark":  {"even": "#202B38", "odd": "#263342", "selected": "#254B70",
              "text": "#E6EDF4", "muted": "#A5B3C0"},
}

# Excel
XL_HEADER_BG   = "245A81"
XL_HEADER_FG   = "FFFFFF"
```

Si quieres, lo convierto en `gaspar_theme.py` con funciones `make_primary_button()`, `make_outline_button()`, `make_panel()`, `make_status_bar()`, etc., usando estas constantes, o en un `.md`.