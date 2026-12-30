# RPS STUDIO — GUI DESIGN STANDARD

DESIGN STANDARD v1.0

CustomTkinter

Propósito: establecer una identidad visual consistente para todas las aplicaciones de RPS Studio / GASPAR OS. Los programas deben sentirse como partes de un mismo sistema operativo, aunque tengan funciones diferentes.

## 1. Filosofía de diseño

- Moderno, limpio y profesional.
    
- Diseño compacto, sin espacios desperdiciados.
    
- Funcionalidad antes que decoración.
    
- Jerarquía visual clara.
    
- Controles fáciles de identificar.
    
- Información importante visible sin navegar por múltiples ventanas.
    
- Consistencia entre aplicaciones.
    

## 2. Identidad visual

RPS STUDIO

GASPAR OS

# PROJECT MANAGER

VISUAL IDENTITY · COLOR PALETTE

## #245A81

Primary / Accent

## #193F5C

Hover

## Light

Light appearance

## Dark

Dark appearance

## 3. Header — encabezado

- Marca y nombre del programa alineados a la izquierda.
    
- Selector `APPEARANCE` alineado a la derecha.
    
- Encabezado compacto, sin ocupar demasiado espacio vertical.
    
- Nombre del programa en Segoe UI Bold.
    
- Subtítulo pequeño para identificar el módulo.
    

Distribución:

```
┌──────────────────────────────────────────────────────────┐
│ RPS STUDIO                                  APPEARANCE    │
│ PROJECT MANAGER                              [ System  ▼ ]│
└──────────────────────────────────────────────────────────┘
```

## 4. Main Actions — acciones principales

- Los botones principales siempre aparecen en la parte superior.
    
- Distribución horizontal cuando el espacio lo permita.
    
- Ancho equilibrado entre botones.
    
- Altura aproximada: 42 px.
    
- Bordes redondeados: 8 px.
    
- Texto en mayúsculas, Segoe UI Bold.
    
- Color azul institucional.
    
- Hover azul oscuro.
    
- Acciones secundarias nunca deben competir visualmente con las principales.
    

```
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│   CREATE PROJECT │ │   IMPORT CASES   │ │    OPEN EXCEL    │
└──────────────────┘ └──────────────────┘ └──────────────────┘
```

## 5. Panels — paneles de contenido

- Usar `CTkFrame`.
    
- Esquinas redondeadas: 9 px.
    
- Separación interna consistente.
    
- Título de sección arriba a la izquierda.
    
- Controles alineados y organizados en filas.
    
- Evitar bordes excesivos y elementos decorativos innecesarios.
    

## 6. Configuration — configuración

- Rutas visibles directamente en la interfaz.
    
- Campos de texto suficientemente amplios.
    
- Botones `BROWSE` alineados a la derecha.
    
- Etiquetas a la izquierda.
    
- Guardar preferencias automáticamente.
    

Ejemplo:

```
PROJECT FOLDER       [ C:\...\Project Folder       ] [BROWSE]
PROJECT DESTINATION  [ D:\...\Projects             ] [BROWSE]
```

## 7. Activity Log — registro de operaciones

ACTIVITY / OPERATION LOG

SCRIPT: rps-studio-project-manager.py

OPERATION: CREATE PROJECT

STATUS: Processing...

SUCCESS: 125 cases imported.

REPORT: Reporte\CREATE_PROJECT.log

Ejemplo conceptual de la consola integrada.

- Consola integrada en la ventana principal.
    
- Fuente monoespaciada, preferiblemente Consolas.
    
- Mostrar nombre del script y versión.
    
- Mostrar operación, progreso, resultados y errores.
    
- Desplazamiento automático al último mensaje.
    
- No depender exclusivamente de ventanas emergentes.
    

## 8. Typography — tipografía

|Elemento|Fuente|
|---|---|
|Títulos|Segoe UI 16 Bold|
|Secciones|Segoe UI 12 Bold|
|Texto general|Segoe UI 11|
|Texto secundario|Segoe UI 10|
|Botones|Segoe UI 12 Bold|
|Activity Log|Consolas 10|

## 9. Window & Layout — ventana

- Adaptar dimensiones a la pantalla.
    
- Utilizar aproximadamente el 94% del ancho disponible.
    
- Altura inicial aproximada: 90% de la pantalla, respetando un máximo razonable.
    
- Centrar la ventana.
    
- Tamaño mínimo recomendado: 800 × 620 px.
    
- Márgenes principales: 18 px.
    
- Espaciado entre secciones: 8–14 px.
    
- Evitar ventanas innecesariamente grandes.
    

## 10. Appearance & Persistence

Todo programa debe ofrecer:

- `Light`
    
- `Dark`
    
- `System`
    

La selección debe guardarse en un archivo JSON junto al script.

También deben persistir, cuando corresponda:

- Últimas rutas utilizadas.
    
- Carpetas de trabajo.
    
- Preferencias de la aplicación.
    
- Opciones de visualización.
    

## 11. Technical Standard

|Elemento|Estándar|
|---|---|
|GUI framework|CustomTkinter|
|Theme|Blue|
|Primary color|#245A81|
|Hover|#193F5C|
|Appearance|Light / Dark / System|
|Preferences|JSON|
|Paths|Relative to script when applicable|
|Font|Segoe UI|
|Layout|Responsive|
|Panels|Rounded CTkFrame|

## 12. Reglas de consistencia

1. No reinventar la interfaz en cada programa.
    
2. No cambiar la paleta sin una razón funcional.
    
3. No mover las acciones principales a lugares diferentes.
    
4. No esconder configuraciones esenciales en ventanas secundarias.
    
5. No saturar la pantalla con botones, bordes o colores.
    
6. Mantener el Activity Log como elemento común.
    
7. Adaptar el contenido, no la identidad visual.
    
8. Priorizar una interfaz funcional, elegante y compacta.
    

## Estructura visual de referencia

RPS STUDIO

PROJECT MANAGER

APPEARANCE

System

CREATE

IMPORT

OPEN

PROJECT CONFIGURATION

PROJECT FOLDER

C:\...\Project Folder

PROJECT DESTINATION

D:\...\Projects

ACTIVITY / OPERATION LOG

✓ Operation completed successfully.

SCRIPT: rps-studio-project-manager.py

Nombre oficial de esta referencia: `RPS STUDIO GUI DESIGN STANDARD.md`

Esta será la especificación visual de referencia para los próximos programas, salvo que una aplicación requiera una excepción funcional justificada.