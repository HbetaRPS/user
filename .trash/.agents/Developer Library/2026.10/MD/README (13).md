# EMRPS Email Sender

Windows application for Excel mail merge and individual Outlook Classic messages.

## Development

- Python 3.10+
- Microsoft Excel Desktop and Outlook Classic
- Install dependencies: `py -m pip install -r docs/requirements.txt`
- Run: `scripts/run-dev.bat`
- Automated tests: `py -m unittest discover -s tests -v`

## Personalized attachments

XLSX and XLSM attachments are copied and personalized independently for each recipient through Excel COM. The original files are never modified. Formulas are skipped, XLSM files are saved in their original macro-enabled format, and unresolved attachment mergefields block that recipient's send. PDF, DOCX, and other attachments are passed through unchanged.

## Project files

- `src/emrps/core.py` — workbook merge, attachment personalization, Outlook submission, and logs.
- `src/emrps/app.py` — desktop GUI and send orchestration.
- `src/emrps/__main__.py` — startup and diagnostics.
- `tests/` — automated tests.
- `docs/` — user and installation guides.
