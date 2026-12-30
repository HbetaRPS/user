Lo convertimos en un estándar general: GUI DESIGN STANDARD. Aplicará a todos los programas que desarrollemos, independientemente de su función o proyecto.

El estándar será la referencia principal de diseño; RPS Studio será su implementación visual de referencia.

# GUI DESIGN STANDARD.md

GENERAL STANDARD

VERSION 1.0

## 1. Design philosophy

Todos los programas deben seguir estos principios:

- Clean: interfaz limpia y sin elementos innecesarios.
    
- Modern: apariencia contemporánea y profesional.
    
- Compact: aprovechar el espacio disponible.
    
- Consistent: mantener los mismos patrones visuales.
    
- Functional: priorizar el propósito de cada control.
    
- Intuitive: reducir la curva de aprendizaje.
    
- Responsive: adaptarse al tamaño de pantalla.
    

La interfaz debe sentirse como parte de una misma familia de aplicaciones.

## 2. Visual identity

Color palette

### #245A81

Primary accent

### #193F5C

Hover accent

Typography

- Primary: Segoe UI.
    
- Titles: Segoe UI Bold.
    
- Body: Segoe UI Regular.
    
- Logs: Consolas.  
    Appearance
    
- Light
    
- Dark
    
- System
    

El azul institucional es el color predeterminado. Una aplicación puede utilizar colores adicionales para estados, categorías o información funcional, pero no debe cambiar arbitrariamente la identidad principal.

## 3. Application header

MUST:

- Nombre del programa a la izquierda.
    
- Identificación del producto o módulo debajo del título cuando corresponda.
    
- Selector de apariencia a la derecha.
    
- Encabezado compacto.
    
- Jerarquía tipográfica clara.
    

```
┌──────────────────────────────────────────────────────────┐
│ APPLICATION NAME                            APPEARANCE   │
│ MODULE / DESCRIPTION                         [ System ▼ ] │
└──────────────────────────────────────────────────────────┘
```

## 4. Primary actions

Las acciones principales deben estar cerca de la parte superior.

MUST:

- Ser fáciles de identificar.
    
- Mantener dimensiones consistentes.
    
- Utilizar etiquetas claras.
    
- Tener estados visuales de interacción.
    

SHOULD:

- Organizarse horizontalmente.
    
- Utilizar mayúsculas para las acciones principales.
    
- Mantener una altura aproximada de 42 px.
    

No todas las aplicaciones necesitan tres botones. La cantidad depende de las funciones reales.

## 5. Panels and containers

- Utilizar paneles con esquinas redondeadas.
    
- Separar las funciones por secciones.
    
- Mantener márgenes y espaciado consistentes.
    
- Colocar títulos de sección en la parte superior.
    
- Evitar bordes innecesarios.
    
- No utilizar tarjetas para cada control individual.
    

Referencia: radio de 8–10 px.

## 6. Configuration and file paths

Cuando el programa requiera seleccionar archivos o directorios:

- Mostrar las rutas directamente en la interfaz.
    
- Utilizar campos amplios.
    
- Colocar `BROWSE` a la derecha.
    
- Recordar las últimas ubicaciones.
    
- Evitar pedir repetidamente información que puede persistir.
    

Las rutas deben ser relativas al script cuando sea apropiado y las preferencias deben almacenarse separadas del código.

## 7. Activity / Operation Log

ACTIVITY / OPERATION LOG

SCRIPT: application.py

OPERATION: PROCESS FILES

STATUS: Processing...

SUCCESS: Operation completed.

OUTPUT: Output\report.xlsx

MUST:

- Identificar el script y su versión.
    
- Mostrar las operaciones relevantes.
    
- Comunicar progreso y resultados.
    
- Mostrar errores comprensibles.
    
- Identificar los archivos generados.
    

SHOULD:

- Mantener el log integrado en la ventana principal.
    
- Utilizar fuente monoespaciada.
    
- Desplazarse automáticamente al último mensaje.
    
- Diferenciar visualmente información, advertencias, errores y éxitos.
    

## 8. Typography

|Elemento|Especificación|
|---|---|
|Main title|Segoe UI 16 Bold|
|Section title|Segoe UI 12 Bold|
|Body|Segoe UI 11|
|Secondary|Segoe UI 10|
|Buttons|Segoe UI 12 Bold|
|Logs|Consolas 10|

Los tamaños pueden adaptarse a pantallas y frameworks diferentes, conservando la jerarquía.

## 9. Window and responsive layout

Para aplicaciones de escritorio:

- Ventana centrada.
    
- Dimensiones adaptables a la pantalla.
    
- Aproximadamente 94% del ancho disponible.
    
- Altura aproximada de 90%, cuando sea apropiado.
    
- Tamaño mínimo recomendado de 800 × 620 px.
    
- Márgenes principales cercanos a 18 px.
    
- Espaciado consistente entre secciones.
    

Para aplicaciones web, estos principios se traducen en contenedores fluidos, breakpoints y jerarquía responsive.

## 10. Appearance and persistence

MUST, cuando el framework lo permita:

- Soportar Light / Dark / System.
    
- Guardar preferencias entre sesiones.
    
- Evitar que cambiar de apariencia reinicie el trabajo.
    
- Conservar las rutas y opciones relevantes.
    

Las preferencias deben almacenarse en JSON para aplicaciones Python sencillas, o en el mecanismo de configuración apropiado para el framework utilizado.

## 11. Interaction and feedback

Todos los controles interactivos deben comunicar su estado.

- Botones: normal, hover, disabled y loading.
    
- Procesos: progreso visible cuando sea posible.
    
- Errores: explicar qué ocurrió y cómo proceder.
    
- Confirmaciones: reservarlas para operaciones destructivas o importantes.
    
- Formularios: validar antes de ejecutar.
    
- Operaciones largas: evitar bloquear la interfaz.
    

## 12. Framework implementation

|Tipo de programa|Tecnología predeterminada|
|---|---|
|Python desktop GUI|CustomTkinter|
|Python utilities|Tkinter / CustomTkinter|
|Web applications|Framework web apropiado|
|Excel automation|GUI estándar + Excel COM|
|Internal tools|Tecnología más sencilla compatible|

CustomTkinter es el punto de partida preferido para programas Python de escritorio. No es una obligación cuando otra tecnología proporciona un resultado funcionalmente superior.

## 13. Design exceptions

Una excepción está permitida cuando:

- La función exige una estructura diferente.
    
- Existe una limitación técnica.
    
- Una interfaz especializada mejora la productividad.
    
- La adaptación es necesaria para accesibilidad.
    
- El espacio disponible no permite el diseño estándar.
    

La excepción debe conservar, siempre que sea posible, la paleta, tipografía, jerarquía y consistencia general.

## 14. Mandatory design checklist

Antes de entregar cualquier programa, verificar:

- Identidad visual consistente.
    
- Encabezado compacto.
    
- Acciones principales visibles.
    
- Paneles organizados.
    
- Espaciado consistente.
    
- Tipografía uniforme.
    
- Light / Dark / System, cuando corresponda.
    
- Preferencias persistentes.
    
- Rutas visibles y configurables, cuando corresponda.
    
- Activity / Operation Log, cuando corresponda.
    
- Estados de interacción.
    
- Mensajes de error claros.
    
- Diseño adaptable.
    
- Sin elementos decorativos innecesarios.
    

## 15. Golden rule

Preserve the design. Adapt the functionality.

Cada programa puede tener una estructura funcional diferente, pero todos deben conservar la misma filosofía visual.

El diseño no se reinventa en cada proyecto: se reutiliza, se mejora y evoluciona como un sistema común.

Nombre oficial: `GUI_DESIGN_STANDARD.md`

Aplicación: todos los programas presentes y futuros, sin limitarse a RPS Studio o GASPAR OS.