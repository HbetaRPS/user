Option Explicit

' ============================================================
' NAME: GASPAR EXCEL TEMPLATE RENDERER
' VERSION: 1.0.1
' AUTHOR: Hamilton R. Betancourt
' AGENT: ChatGPT OpenAI
'
' PURPOSE:
' Render selected Excel cells into a separate workbook using
' the Template_Render worksheet as the rendering template.
'
' FEATURES:
' - Exports formula results as displayed text.
' - Captures values through Range.Text.
' - Automatic shared-header detection.
' - Header-based source/destination column mapping.
' - Discontinuous and multi-column selections.
' - Original row relationship preservation.
' - Original row order preservation.
' - Selected cells only; unselected fields remain blank.
' - Visible cells only.
' - Dynamic {input_*} variable processing.
' - One prompt per unique input variable.
' - Preserves template formatting.
' - Independent XLSX export.
' - Safe cancellation and error recovery.
'
' TEXT EXPORT:
' Source values are captured through Range.Text.
' Destination cells are formatted as Text before writing.
' Formula expressions are never transferred to the output.
' ============================================================

Private Const TEMPLATE_SHEET As String = "Template_Render"
Private Const DEFAULT_FILE_NAME As String = "GASPAR_Template_Render"
Private Const DEFAULT_SHEET_NAME As String = "Rendered_Output"

' ============================================================
' MAIN PROCEDURE
' ============================================================

Public Sub GASPAR_EXCEL_TEMPLATE_RENDERER()

    Dim wbSource As Workbook
    Dim wbOutput As Workbook

    Dim wsSource As Worksheet
    Dim wsTemplate As Worksheet
    Dim wsOutput As Worksheet

    Dim sourceRange As Range
    Dim visibleRange As Range
    Dim currentCell As Range
    Dim usedRange As Range

    Dim selectedColumns As Object
    Dim selectedRows As Object
    Dim rowCells As Object

    Dim headerNames As Object
    Dim destinationColumns As Object
    Dim candidateHeaders As Object
    Dim candidateColumns As Object

    Dim inputTokens As Object
    Dim inputValues As Object

    Dim rowKey As Variant
    Dim columnKey As Variant

    Dim sourceHeaderRow As Long
    Dim templateHeaderRow As Long
    Dim bestSourceHeaderRow As Long
    Dim bestTemplateHeaderRow As Long

    Dim firstUsedRow As Long
    Dim minimumSelectedRow As Long

    Dim sourceColumn As Long
    Dim destinationColumn As Long

    Dim targetRow As Long
    Dim dataCount As Long
    Dim index As Long

    Dim rowNumbers() As Variant

    Dim FolderPath As String
    Dim FileName As String
    Dim SheetName As String
    Dim SavePath As String

    Dim answer As VbMsgBoxResult
    Dim diagnostic As String

    Dim OldAlerts As Boolean
    Dim OldScreenUpdating As Boolean
    Dim OldEnableEvents As Boolean
    Dim OldStatusBar As Variant

    Dim StateCaptured As Boolean
    Dim SavedSuccessfully As Boolean

    Dim ErrorNumber As Long
    Dim ErrorDescription As String

    Dim headerSeen As Object
    Dim currentHeader As String
    Dim validHeaderRow As Boolean

    On Error GoTo ErrorHandler

    ' --------------------------------------------------------
    ' 1. CAPTURE EXCEL APPLICATION STATE
    ' --------------------------------------------------------

    OldAlerts = Application.DisplayAlerts
    OldScreenUpdating = Application.ScreenUpdating
    OldEnableEvents = Application.EnableEvents
    OldStatusBar = Application.StatusBar

    StateCaptured = True

    Application.ScreenUpdating = False
    Application.EnableEvents = False
    Application.StatusBar = "GASPAR: Initializing renderer..."

    ' --------------------------------------------------------
    ' 2. VALIDATE ACTIVE WORKBOOK AND SELECTION
    ' --------------------------------------------------------

    If TypeName(Selection) <> "Range" Then

        MsgBox "Seleccione primero las celdas que desea exportar.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    Set wbSource = ActiveWorkbook
    Set sourceRange = Selection
    Set wsSource = sourceRange.Worksheet

    If Not wsSource.Parent Is wbSource Then

        MsgBox "La selección no pertenece al workbook activo.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    ' --------------------------------------------------------
    ' 3. LOCATE TEMPLATE_RENDER
    ' --------------------------------------------------------

    On Error Resume Next

    Set wsTemplate = wbSource.Worksheets(TEMPLATE_SHEET)

    On Error GoTo ErrorHandler

    If wsTemplate Is Nothing Then

        MsgBox "No se encontró la hoja '" & TEMPLATE_SHEET & _
               "' en el workbook activo.", _
               vbCritical, "TEMPLATE NOT FOUND"

        GoTo UserCancelled

    End If

    If wsSource Is wsTemplate Then

        MsgBox "No se permite utilizar Template_Render como origen.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    ' --------------------------------------------------------
    ' 4. GET VISIBLE SELECTED CELLS
    ' --------------------------------------------------------

    On Error Resume Next

    Set visibleRange = sourceRange.SpecialCells(xlCellTypeVisible)

    On Error GoTo ErrorHandler

    If visibleRange Is Nothing Then

        MsgBox "No existen celdas visibles para procesar.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    Set selectedColumns = CreateObject("Scripting.Dictionary")
    Set selectedRows = CreateObject("Scripting.Dictionary")

    minimumSelectedRow = wsSource.Rows.Count

    ' --------------------------------------------------------
    ' 5. COLLECT SELECTED CELLS AND ORIGINAL ROW RELATIONSHIPS
    '
    ' IMPORTANT:
    ' Capture Range.Text instead of Range.Value2.
    '
    ' This preserves the displayed representation of:
    ' - Formula results.
    ' - Dates and times.
    ' - Numbers with leading zeros.
    ' - Custom number formats.
    ' - Excel error values.
    ' - Text values.
    '
    ' All captured values are stored as strings.
    ' --------------------------------------------------------

    For Each currentCell In visibleRange.Cells

        sourceColumn = currentCell.Column

        If Not selectedColumns.Exists(CStr(sourceColumn)) Then

            selectedColumns.Add _
                CStr(sourceColumn), sourceColumn

        End If

        If currentCell.Row < minimumSelectedRow Then

            minimumSelectedRow = currentCell.Row

        End If

        If Not selectedRows.Exists(CStr(currentCell.Row)) Then

            Set rowCells = CreateObject("Scripting.Dictionary")

            selectedRows.Add CStr(currentCell.Row), rowCells

        Else

            Set rowCells = selectedRows(CStr(currentCell.Row))

        End If

        ' Store the exact displayed text of the selected cell.
        ' Selected blank cells are also stored.

        rowCells(CStr(sourceColumn)) = GetDisplayedText(currentCell)

    Next currentCell

    If selectedColumns.Count = 0 Or selectedRows.Count = 0 Then

        MsgBox "No existen celdas seleccionadas para procesar.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    ' --------------------------------------------------------
    ' 6. AUTOMATIC SOURCE HEADER DETECTION
    '
    ' Search for a shared header row above the first selected
    ' row. Every selected source column must match a unique
    ' header in Template_Render.
    ' --------------------------------------------------------

    Set usedRange = wsSource.UsedRange

    firstUsedRow = usedRange.Row

    bestSourceHeaderRow = 0
    bestTemplateHeaderRow = 0

    Set headerNames = Nothing
    Set destinationColumns = Nothing

    For sourceHeaderRow = firstUsedRow To minimumSelectedRow - 1

        Set candidateHeaders = _
            CreateObject("Scripting.Dictionary")

        Set candidateColumns = Nothing

        Set headerSeen = CreateObject("Scripting.Dictionary")

        validHeaderRow = True

        ' Read one header for every selected source column.

        For Each columnKey In selectedColumns.Keys

            sourceColumn = CLng(columnKey)

            currentHeader = NormalizeHeader( _
                wsSource.Cells(sourceHeaderRow, sourceColumn).Value2)

            If currentHeader = "" Then

                validHeaderRow = False
                Exit For

            End If

            If headerSeen.Exists(currentHeader) Then

                validHeaderRow = False
                Exit For

            End If

            headerSeen.Add currentHeader, True

            candidateHeaders.Add _
                CStr(sourceColumn), currentHeader

        Next columnKey

        If validHeaderRow Then

            diagnostic = ""

            If FindTemplateHeaderRow( _
                wsTemplate, _
                candidateHeaders, _
                templateHeaderRow, _
                candidateColumns, _
                diagnostic) Then

                ' The closest valid header row above the
                ' first selected record takes precedence.

                If sourceHeaderRow > bestSourceHeaderRow Then

                    bestSourceHeaderRow = sourceHeaderRow

                    bestTemplateHeaderRow = templateHeaderRow

                    Set headerNames = candidateHeaders

                    Set destinationColumns = candidateColumns

                End If

            End If

        End If

    Next sourceHeaderRow

    If bestSourceHeaderRow = 0 Then

        MsgBox _
            "No se pudo identificar una fila de encabezados " & _
            "compartida entre la hoja de origen y Template_Render." & _
            vbCrLf & vbCrLf & _
            "Verifique que:" & vbCrLf & _
            "- Cada columna seleccionada tenga un encabezado." & vbCrLf & _
            "- Los encabezados existan en Template_Render." & vbCrLf & _
            "- Los nombres no sean duplicados o ambiguos.", _
            vbCritical, "HEADER DETECTION FAILED"

        GoTo UserCancelled

    End If

    sourceHeaderRow = bestSourceHeaderRow
    templateHeaderRow = bestTemplateHeaderRow

    ' --------------------------------------------------------
    ' 7. COLLECT DATA ROWS
    ' --------------------------------------------------------

    dataCount = 0

    For Each rowKey In selectedRows.Keys

        If CLng(rowKey) > sourceHeaderRow Then

            dataCount = dataCount + 1

        End If

    Next rowKey

    If dataCount = 0 Then

        MsgBox "No existen registros seleccionados debajo del header.", _
               vbExclamation, "GASPAR TEMPLATE RENDERER"

        GoTo UserCancelled

    End If

    ReDim rowNumbers(0 To dataCount - 1)

    index = 0

    For Each rowKey In selectedRows.Keys

        If CLng(rowKey) > sourceHeaderRow Then

            rowNumbers(index) = CLng(rowKey)

            index = index + 1

        End If

    Next rowKey

    ' --------------------------------------------------------
    ' 8. SORT ORIGINAL ROW NUMBERS
    ' --------------------------------------------------------

    QuickSortLong rowNumbers, LBound(rowNumbers), UBound(rowNumbers)

    ' --------------------------------------------------------
    ' 9. DETECT DYNAMIC INPUT VARIABLES
    ' --------------------------------------------------------

    Set inputTokens = CreateObject("Scripting.Dictionary")

    Set inputValues = CreateObject("Scripting.Dictionary")

    CollectInputTokens wsTemplate, inputTokens

    ' --------------------------------------------------------
    ' 10. REQUEST INPUT VALUES
    ' --------------------------------------------------------

    If inputTokens.Count > 0 Then

        Application.StatusBar = _
            "GASPAR: Requesting template control inputs..."

        If Not PromptForInputValues(inputTokens, inputValues) Then

            GoTo UserCancelled

        End If

    End If

    ' --------------------------------------------------------
    ' 11. CREATE INDEPENDENT WORKBOOK FROM TEMPLATE
    '
    ' Copying the worksheet creates a new workbook.
    ' The original Template_Render remains untouched.
    ' --------------------------------------------------------

    Application.StatusBar = "GASPAR: Creating output workbook..."

    wsTemplate.Copy

    Set wbOutput = ActiveWorkbook

    Set wsOutput = wbOutput.Worksheets(1)

    ' --------------------------------------------------------
    ' 12. RENDER SELECTED VALUES INTO TEMPLATE
    '
    ' Only explicitly selected cells are copied.
    '
    ' Each mapped destination field is cleared first.
    ' Unselected fields remain empty.
    '
    ' Every populated destination cell is formatted as Text.
    ' --------------------------------------------------------

    Application.StatusBar = "GASPAR: Rendering selected records..."

    For index = LBound(rowNumbers) To UBound(rowNumbers)

        targetRow = templateHeaderRow + _
                    (index - LBound(rowNumbers)) + 1

        Set rowCells = selectedRows(CStr(rowNumbers(index)))

        ' Clear mapped destination fields first.
        ' Unselected cells must remain empty.

        For Each columnKey In destinationColumns.Keys

            destinationColumn = _
                CLng(destinationColumns(CStr(columnKey)))

            wsOutput.Cells(targetRow, destinationColumn).ClearContents

        Next columnKey

        ' Copy only explicitly selected cells as displayed text.

        For Each columnKey In rowCells.Keys

            sourceColumn = CLng(columnKey)

            destinationColumn = _
                CLng(destinationColumns(CStr(sourceColumn)))

            With wsOutput.Cells(targetRow, destinationColumn)

                ' Force destination cell to Text format.

                .NumberFormat = "@"

                ' Write the exact displayed text captured
                ' from the original source cell.

                .Value2 = CStr(rowCells(CStr(sourceColumn)))

            End With

        Next columnKey

    Next index

    ' --------------------------------------------------------
    ' 13. REPLACE DYNAMIC INPUT VARIABLES
    ' --------------------------------------------------------

    If inputTokens.Count > 0 Then

        Application.StatusBar = _
            "GASPAR: Rendering dynamic control fields..."

        ApplyInputValues wsOutput, inputTokens, inputValues

    End If

    ' --------------------------------------------------------
    ' 14. SELECT DESTINATION FOLDER
    ' --------------------------------------------------------

    Application.StatusBar = "GASPAR: Selecting export destination..."

    With Application.FileDialog(msoFileDialogFolderPicker)

        .Title = "Seleccione carpeta de destino"

        .AllowMultiSelect = False

        If .Show <> -1 Then

            GoTo UserCancelled

        End If

        FolderPath = .SelectedItems(1)

    End With

    ' --------------------------------------------------------
    ' 15. REQUEST WORKBOOK NAME
    ' --------------------------------------------------------

    FileName = Trim$(InputBox( _
        Prompt:="Introduzca el nombre del nuevo workbook:", _
        Title:="GASPAR - WORKBOOK NAME", _
        Default:=DEFAULT_FILE_NAME))

    If FileName = "" Then

        GoTo UserCancelled

    End If

    If LCase$(Right$(FileName, 5)) = ".xlsx" Then

        FileName = Left$(FileName, Len(FileName) - 5)

    End If

    If Not IsValidFileName(FileName) Then

        MsgBox "El nombre del archivo contiene caracteres inválidos.", _
               vbExclamation, "INVALID FILE NAME"

        GoTo UserCancelled

    End If

    ' --------------------------------------------------------
    ' 16. REQUEST OUTPUT WORKSHEET NAME
    ' --------------------------------------------------------

    SheetName = Trim$(InputBox( _
        Prompt:="Introduzca el nombre de la hoja exportada:", _
        Title:="GASPAR - WORKSHEET NAME", _
        Default:=DEFAULT_SHEET_NAME))

    If SheetName = "" Then

        GoTo UserCancelled

    End If

    If Not IsValidSheetName(SheetName) Then

        MsgBox "El nombre de la hoja no es válido.", _
               vbExclamation, "INVALID WORKSHEET NAME"

        GoTo UserCancelled

    End If

    wsOutput.Name = SheetName

    ' --------------------------------------------------------
    ' 17. SAVE OUTPUT WORKBOOK
    ' --------------------------------------------------------

    SavePath = FolderPath & Application.PathSeparator & _
               FileName & ".xlsx"

    If Len(Dir$(SavePath)) > 0 Then

        answer = MsgBox( _
            "El archivo ya existe:" & vbCrLf & vbCrLf & _
            SavePath & vbCrLf & vbCrLf & _
            "¿Desea reemplazarlo?", _
            vbQuestion + vbYesNo + vbDefaultButton2, _
            "CONFIRM OVERWRITE")

        If answer <> vbYes Then

            GoTo UserCancelled

        End If

    End If

    Application.StatusBar = "GASPAR: Saving rendered workbook..."

    Application.DisplayAlerts = False

    wbOutput.SaveAs _
        Filename:=SavePath, _
        FileFormat:=xlOpenXMLWorkbook

    SavedSuccessfully = True

    ' --------------------------------------------------------
    ' 18. RESTORE EXCEL STATE
    ' --------------------------------------------------------

    RestoreExcelState _
        OldAlerts, _
        OldScreenUpdating, _
        OldEnableEvents, _
        OldStatusBar

    StateCaptured = False

    ' --------------------------------------------------------
    ' 19. COMPLETION REPORT
    ' --------------------------------------------------------

    MsgBox _
        "EXPORTACIÓN COMPLETADA" & vbCrLf & vbCrLf & _
        "Source worksheet: " & wsSource.Name & vbCrLf & _
        "Source header row: " & sourceHeaderRow & vbCrLf & _
        "Template header row: " & templateHeaderRow & vbCrLf & _
        "Exported records: " & dataCount & vbCrLf & _
        "Mapped columns: " & destinationColumns.Count & vbCrLf & _
        "Input variables: " & inputTokens.Count & vbCrLf & _
        "Export format: Displayed text" & vbCrLf & vbCrLf & _
        "File: " & SavePath, _
        vbInformation, "GASPAR TEMPLATE RENDERER"

    Exit Sub

' ============================================================
' USER CANCELLATION
' ============================================================

UserCancelled:

    On Error Resume Next

    If Not wbOutput Is Nothing Then

        If Not SavedSuccessfully Then

            wbOutput.Close SaveChanges:=False

        End If

    End If

    If StateCaptured Then

        RestoreExcelState _
            OldAlerts, _
            OldScreenUpdating, _
            OldEnableEvents, _
            OldStatusBar

    End If

    On Error GoTo 0

    Exit Sub

' ============================================================
' ERROR HANDLING
' ============================================================

ErrorHandler:

    ErrorNumber = Err.Number
    ErrorDescription = Err.Description

    On Error Resume Next

    Application.CutCopyMode = False

    If Not wbOutput Is Nothing Then

        If Not SavedSuccessfully Then

            wbOutput.Close SaveChanges:=False

        End If

    End If

    If StateCaptured Then

        RestoreExcelState _
            OldAlerts, _
            OldScreenUpdating, _
            OldEnableEvents, _
            OldStatusBar

    End If

    On Error GoTo 0

    MsgBox _
        "GASPAR TEMPLATE RENDERER ERROR" & vbCrLf & vbCrLf & _
        "Error: " & ErrorNumber & vbCrLf & _
        "Description: " & ErrorDescription, _
        vbCritical, "EXPORT ERROR"

End Sub

' ============================================================
' GET DISPLAYED CELL TEXT
'
' Returns the exact text displayed by Excel for one cell.
'
' This is intentionally different from Value2:
' - Formula cells return their displayed result.
' - Number formats are respected.
' - Dates are returned as displayed.
' - Leading zeros are preserved when displayed.
' - Excel errors are returned as displayed strings.
' ============================================================

Private Function GetDisplayedText( _
    ByVal targetCell As Range) As String

    Dim displayedValue As Variant

    On Error GoTo SafeExit

    displayedValue = targetCell.Text

    If IsNull(displayedValue) Or IsEmpty(displayedValue) Then

        GetDisplayedText = vbNullString

    Else

        GetDisplayedText = CStr(displayedValue)

    End If

    Exit Function

SafeExit:

    GetDisplayedText = vbNullString

End Function

' ============================================================
' HEADER NORMALIZATION
' ============================================================

Private Function NormalizeHeader(ByVal Value As Variant) As String

    Dim s As String

    If IsError(Value) Or IsEmpty(Value) Or IsNull(Value) Then

        NormalizeHeader = ""
        Exit Function

    End If

    s = CStr(Value)

    s = Replace(s, ChrW(160), " ")
    s = Replace(s, vbTab, " ")
    s = Replace(s, vbCr, " ")
    s = Replace(s, vbLf, " ")

    s = Trim$(s)

    Do While InStr(1, s, "  ", vbBinaryCompare) > 0

        s = Replace(s, "  ", " ")

    Loop

    NormalizeHeader = LCase$(s)

End Function

' ============================================================
' TEMPLATE HEADER DETECTION
'
' Finds exactly one template row containing every source
' header exactly once.
'
' destinationColumns:
' Source column number -> Template column number.
' ============================================================

Private Function FindTemplateHeaderRow( _
    ByVal ws As Worksheet, _
    ByVal headers As Object, _
    ByRef foundRow As Long, _
    ByRef destinationColumns As Object, _
    ByRef diagnostic As String) As Boolean

    Dim used As Range

    Dim firstRow As Long
    Dim lastRow As Long

    Dim firstCol As Long
    Dim lastCol As Long

    Dim r As Long
    Dim c As Long

    Dim sourceColKey As Variant
    Dim headerName As String

    Dim matchCount As Long
    Dim matchColumn As Long

    Dim validRow As Boolean
    Dim validRows As Long

    Dim candidateColumns As Object
    Dim finalColumns As Object

    Set used = ws.UsedRange

    firstRow = used.Row
    lastRow = used.Row + used.Rows.Count - 1

    firstCol = used.Column
    lastCol = used.Column + used.Columns.Count - 1

    foundRow = 0
    validRows = 0
    diagnostic = ""

    For r = firstRow To lastRow

        Set candidateColumns = _
            CreateObject("Scripting.Dictionary")

        validRow = True

        For Each sourceColKey In headers.Keys

            headerName = CStr(headers(sourceColKey))

            matchCount = 0
            matchColumn = 0

            For c = firstCol To lastCol

                If NormalizeHeader(ws.Cells(r, c).Value2) = _
                   headerName Then

                    matchCount = matchCount + 1
                    matchColumn = c

                End If

            Next c

            If matchCount <> 1 Then

                validRow = False
                Exit For

            End If

            candidateColumns.Add _
                CStr(sourceColKey), matchColumn

        Next sourceColKey

        If validRow Then

            validRows = validRows + 1

            foundRow = r

            Set finalColumns = candidateColumns

        End If

    Next r

    If validRows = 0 Then

        diagnostic = "No matching template header row."

        FindTemplateHeaderRow = False

        Exit Function

    End If

    If validRows > 1 Then

        diagnostic = _
            "Multiple template rows contain the same header set."

        foundRow = 0

        FindTemplateHeaderRow = False

        Exit Function

    End If

    Set destinationColumns = finalColumns

    FindTemplateHeaderRow = True

End Function

' ============================================================
' COLLECT DYNAMIC INPUT VARIABLES
'
' Pattern: {input_variable}
' Case-insensitive.
'
' Formula cells are excluded to avoid replacing formula
' expressions in the template.
' ============================================================

Private Sub CollectInputTokens( _
    ByVal ws As Worksheet, _
    ByRef tokens As Object)

    Dim used As Range
    Dim currentCell As Range

    Dim regex As Object
    Dim matches As Object
    Dim match As Object

    Dim Value As Variant
    Dim token As String
    Dim tokenKey As String

    Set used = ws.UsedRange

    Set regex = CreateObject("VBScript.RegExp")

    regex.Pattern = "\{input_[A-Za-z0-9_]+\}"

    regex.Global = True
    regex.IgnoreCase = True

    For Each currentCell In used.Cells

        If Not currentCell.HasFormula Then

            Value = currentCell.Value2

            If VarType(Value) = vbString Then

                If InStr(1, Value, "{input_", vbTextCompare) > 0 Then

                    Set matches = regex.Execute(CStr(Value))

                    For Each match In matches

                        token = CStr(match.Value)

                        tokenKey = LCase$(token)

                        If Not tokens.Exists(tokenKey) Then

                            tokens.Add tokenKey, token

                        End If

                    Next match

                End If

            End If

        End If

    Next currentCell

End Sub

' ============================================================
' REQUEST INPUT VALUES
'
' Returns False if the user cancels any input.
' ============================================================

Private Function PromptForInputValues( _
    ByVal tokens As Object, _
    ByRef inputValues As Object) As Boolean

    Dim tokenKey As Variant

    Dim answer As Variant
    Dim token As String

    Set inputValues = _
        CreateObject("Scripting.Dictionary")

    For Each tokenKey In tokens.Keys

        token = CStr(tokens(tokenKey))

        answer = Application.InputBox( _
            Prompt:="Input Text for Control Field" & _
                    vbCrLf & vbCrLf & _
                    "Variable: " & token, _
            Title:="GASPAR - CONTROL INPUT", _
            Type:=2)

        ' Application.InputBox returns Boolean False on Cancel.

        If VarType(answer) = vbBoolean Then

            If answer = False Then

                PromptForInputValues = False

                Exit Function

            End If

        End If

        inputValues.Add CStr(tokenKey), CStr(answer)

    Next tokenKey

    PromptForInputValues = True

End Function

' ============================================================
' APPLY INPUT VALUES
'
' Replaces only the variable token.
' All surrounding text remains unchanged.
'
' Temporary sentinels prevent text entered by the user
' from being processed as another input variable.
' ============================================================

Private Sub ApplyInputValues( _
    ByVal ws As Worksheet, _
    ByVal tokens As Object, _
    ByVal inputValues As Object)

    Dim used As Range
    Dim currentCell As Range

    Dim tokenKey As Variant
    Dim sentinelKey As Variant

    Dim replacements As Object

    Dim originalText As String
    Dim renderedText As String

    Dim token As String
    Dim sentinel As String

    Dim counter As Long

    Set used = ws.UsedRange

    counter = 0

    For Each currentCell In used.Cells

        If Not currentCell.HasFormula Then

            If VarType(currentCell.Value2) = vbString Then

                originalText = CStr(currentCell.Value2)

                renderedText = originalText

                Set replacements = _
                    CreateObject("Scripting.Dictionary")

                For Each tokenKey In tokens.Keys

                    token = CStr(tokens(tokenKey))

                    If InStr(1, renderedText, token, _
                             vbTextCompare) > 0 Then

                        counter = counter + 1

                        sentinel = ChrW(1) & _
                                   "GASPAR_INPUT_" & _
                                   CStr(counter) & _
                                   ChrW(2)

                        renderedText = Replace( _
                            renderedText, _
                            token, _
                            sentinel, _
                            1, _
                            -1, _
                            vbTextCompare)

                        replacements.Add _
                            sentinel, inputValues(CStr(tokenKey))

                    End If

                Next tokenKey

                For Each sentinelKey In replacements.Keys

                    renderedText = Replace( _
                        renderedText, _
                        CStr(sentinelKey), _
                        CStr(replacements(CStr(sentinelKey))), _
                        1, _
                        -1, _
                        vbBinaryCompare)

                Next sentinelKey

                If renderedText <> originalText Then

                    currentCell.Value2 = renderedText

                End If

            End If

        End If

    Next currentCell

End Sub

' ============================================================
' QUICK SORT
'
' Sorts selected source row numbers in ascending order.
' ============================================================

Private Sub QuickSortLong( _
    ByRef values As Variant, _
    ByVal first As Long, _
    ByVal last As Long)

    Dim low As Long
    Dim high As Long

    Dim pivot As Long
    Dim temp As Variant

    low = first
    high = last

    pivot = CLng(values((first + last) \ 2))

    Do While low <= high

        Do While CLng(values(low)) < pivot

            low = low + 1

        Loop

        Do While CLng(values(high)) > pivot

            high = high - 1

        Loop

        If low <= high Then

            temp = values(low)

            values(low) = values(high)

            values(high) = temp

            low = low + 1
            high = high - 1

        End If

    Loop

    If first < high Then

        QuickSortLong values, first, high

    End If

    If low < last Then

        QuickSortLong values, low, last

    End If

End Sub

' ============================================================
' FILE NAME VALIDATION
' ============================================================

Private Function IsValidFileName( _
    ByVal FileName As String) As Boolean

    Dim invalidChars As Variant
    Dim character As Variant

    invalidChars = Array( _
        "\", "/", ":", "*", "?", """", "<", ">", "|")

    If Len(Trim$(FileName)) = 0 Then

        Exit Function

    End If

    If Right$(FileName, 1) = "." Or _
       Right$(FileName, 1) = " " Then

        Exit Function

    End If

    For Each character In invalidChars

        If InStr(1, FileName, CStr(character), _
                 vbBinaryCompare) > 0 Then

            Exit Function

        End If

    Next character

    IsValidFileName = True

End Function

' ============================================================
' WORKSHEET NAME VALIDATION
' ============================================================

Private Function IsValidSheetName( _
    ByVal SheetName As String) As Boolean

    Dim invalidChars As Variant
    Dim character As Variant

    invalidChars = Array( _
        ":", "\", "/", "?", "*", "[", "]")

    If Len(SheetName) = 0 Or Len(SheetName) > 31 Then

        Exit Function

    End If

    If Left$(SheetName, 1) = "'" Or _
       Right$(SheetName, 1) = "'" Then

        Exit Function

    End If

    For Each character In invalidChars

        If InStr(1, SheetName, CStr(character), _
                 vbBinaryCompare) > 0 Then

            Exit Function

        End If

    Next character

    IsValidSheetName = True

End Function

' ============================================================
' RESTORE EXCEL APPLICATION STATE
' ============================================================

Private Sub RestoreExcelState( _
    ByVal OldAlerts As Boolean, _
    ByVal OldScreenUpdating As Boolean, _
    ByVal OldEnableEvents As Boolean, _
    ByVal OldStatusBar As Variant)

    On Error Resume Next

    Application.CutCopyMode = False

    Application.DisplayAlerts = OldAlerts

    Application.ScreenUpdating = OldScreenUpdating

    Application.EnableEvents = OldEnableEvents

    Application.StatusBar = OldStatusBar

    On Error GoTo 0

End Sub