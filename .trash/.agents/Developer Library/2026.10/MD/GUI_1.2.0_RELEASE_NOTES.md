# EMRPS 1.2.0 — GUI Update

## GUI shell
- The application window now uses CustomTkinter (`CTk`) as its root.
- Added a branded EMRPS header, version display, and appearance selector.
- Added persistent System / Light / Dark appearance preferences.
- Restyled the existing tabs, form controls, and recipient review table to match the GASPAR OS blue/steel palette.
- Increased the default working area to 1280 × 920 for the template editor and preview.

## Compatibility
The rich HTML editor, notebook tab behavior, list selection, and recipient review table continue to use native Tk / ttk controls where their existing event and text-tag APIs are relied upon. They are visually themed to match the CustomTkinter shell. This is a compatibility-preserving hybrid migration, not yet a replacement of every individual ttk widget with a CustomTkinter equivalent.

## Existing mail-merge engine
The recipient-specific XLSX/XLSM attachment engine remains integrated:
- Separate temporary attachment copies per recipient.
- Excel COM processing.
- Formula cells are skipped.
- Original attachment files remain unchanged.
- Unresolved attachment mergefields block that recipient's message.
- Non-Excel attachments pass through unchanged.

## Build
CustomTkinter was added to the runtime dependencies. The PyInstaller specification now includes CustomTkinter theme assets.
