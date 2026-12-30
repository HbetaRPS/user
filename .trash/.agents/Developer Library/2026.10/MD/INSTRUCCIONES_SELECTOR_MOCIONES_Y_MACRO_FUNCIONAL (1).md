# Sistema de selección de frases para portadas — Word VBA

## Qué hace

El formulario muestra las mociones **51 HG**, **51 OP** y **SSP26**. Al seleccionar una, devuelve solamente la frase correspondiente al macro de corte. El macro de corte no necesita conocer el nombre de la moción.

> **Regla de seguridad:** prueba siempre en una copia del documento. Conserva intacto `Macro_Portadas_Cortar_Paginas_Por_Frase_FUNCIONAL.bas`, que es la referencia funcional. No lo reemplaces por una versión experimental.

## Cómo instalarlo

Todos los componentes deben estar en el mismo proyecto VBA de Word (por ejemplo, `Normal.dotm`) para compartir constantes y variables públicas.

1. En Word, pulsa **Alt+F11**.
2. En el proyecto donde está el macro funcional, abre `PT_02_controller_modelo`.
3. Define allí las frases (usa solo la frase, no el nombre de la moción):

   ```vba
   Option Explicit
   Public Const FRASE_51_HG As String = "satisfechos esos requisitos y en ausencia de alguna circunstancia jurídica que impida la ejecución"
   Public Const FRASE_51_OP As String = "conducente a la representación y cobro de las acreencias"
   Public Const FRASE_SSP26 As String = "otorgado por la junta de gerentes de Midland Funding, LLC, mediante la cual autorizan"
   Public FRASE_SELECCIONADA As String
   ```

4. En el editor VBA, selecciona **File > Import File…** e importa `PT_frmSeleccionMocion.frm`.
5. Importa también `PT_03_ribbon_mocion.bas`.
6. En el procedimiento que realiza el corte, elimina la constante local `FRASE_A_CORTAR` y cambia únicamente la asignación de frase a:

   ```vba
   frase = FRASE_SELECCIONADA
   ```

   Conserva la validación de frase vacía y toda la demás lógica. Haz este cambio en una copia del módulo; conserva intacta la referencia funcional original.

7. En el controlador, confirma que la llamada `CortarPorFraseYPagina` coincide con el nombre exacto del procedimiento de corte.
8. Ve a **Debug > Compile VBAProject** y guarda el proyecto.

## Cómo se usa

1. Abre el documento de Word que quieres procesar.
2. Haz una copia de seguridad antes de cortar.
3. Ejecuta `SeleccionarMocionYProcesar` desde **Alt+F8** o con **F5** desde el editor VBA.
4. En el formulario, pulsa **51 HG**, **51 OP** o **SSP26**.
5. El controlador entrega la frase elegida al macro de corte. **Cancelar** cierra el formulario sin ejecutar el proceso.
6. Revisa el resultado antes de guardar el documento procesado.

### Agregar el comando al Ribbon

Después de comprobar que funciona desde Alt+F8/F5:

1. Ve a **File > Options > Customize Ribbon**.
2. En **Choose commands from**, selecciona **Macros**.
3. Busca `SeleccionarMocionYProcesar`, añádelo al grupo deseado y cambia su nombre/icono si quieres.
4. Prueba el botón en una copia del documento. Si el resultado difiere de F5, confirma que el botón llama al mismo macro y que todos los componentes están en el mismo proyecto VBA.

## Cómo agregar otra moción

Ejemplo: agregar `51 OP2`.

### 1. Añade una constante en `PT_02_controller_modelo`

```vba
Public Const FRASE_51_OP2 As String = "escribe aquí la frase exacta de referencia"
```

No incluyas `51 OP2 -` dentro de la frase: el nombre se muestra en el botón; el macro recibe solo el texto que debe buscar.

### 2. Añade un botón al formulario

Abre `PT_frmSeleccionMocion` en modo diseño. Desde **Toolbox**, agrega un `CommandButton` y configura:
- `(Name)`: `cmd51OP2`
- `Caption`: `51 OP2`

Ajusta el tamaño/posición del formulario si el botón no cabe.

### 3. Añade el evento del botón

Haz doble clic en el botón nuevo y añade:

```vba
Private Sub cmd51OP2_Click()
    Me.SelectedPhrase = FRASE_51_OP2
    Me.Hide
End Sub
```

### 4. Compila y prueba

Ve a **Debug > Compile VBAProject**, guarda, ejecuta `SeleccionarMocionYProcesar` y prueba el nuevo botón en una copia.

## Componentes incluidos

- `Macro_Portadas_Cortar_Paginas_Por_Frase_FUNCIONAL.bas` — copia de referencia del macro funcional.
- `PT_frmSeleccionMocion.frm` — formulario con los botones existentes y Cancelar.
- `PT_03_ribbon_mocion.bas` — macro de entrada para abrir el formulario y ejecutar el corte.
- Este documento — instalación, uso y cómo añadir mociones.

## Nota de compatibilidad

El formulario/controlador es el complemento de selección; no se integra automáticamente al importar. La conexión con la frase seleccionada requiere el cambio mínimo indicado arriba y que el procedimiento de corte esté en el mismo proyecto. El código funcional original se conserva por separado como respaldo.
