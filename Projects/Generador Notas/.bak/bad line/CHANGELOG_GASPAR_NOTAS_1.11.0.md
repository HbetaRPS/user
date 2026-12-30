# GASPAR OS | Generador de Notas — 1.11.0

## Added — LEGACY tab
- Added an independent legacy note-generation workflow based on two Excel workbooks: Casos and Investigaciones.
- Joins records using the `CONTROL` field, excluding blank control keys and preserving inner-join order.
- Includes editable templates for `Caso ID` and `Comentarios`.
- Resolves `{MERGEFIELD}` tokens from either workbook and asks for an explicit source when a header exists in both.
- Preserves the legacy default comment template and `INVESTIGACION DE COOPERATIVA` note type.
- Adds `OUTPUT FILENAME` support using unique values from a selected field, including source selection for fields shared by both workbooks.
- Writes a formatted XLSX with the original five output columns and collision-safe numbered filenames.

## Integration
- The legacy workflow is isolated in its own final tab and does not alter the primary single-Excel generation flow, templates, groups, rules, presets, settings, or history.

## Validation
- `python -m py_compile`: passed.
- AST parse: passed.
- GUI launch and real Excel integration test on Windows: not executed in this environment.
