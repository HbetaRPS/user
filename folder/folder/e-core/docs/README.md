\# EMRPS Email Sender



Windows application for creating Excel mail merges and sending individual messages through Outlook Classic.



\## Getting started



\- \[Installation Guide](docs/INSTALLATION\_GUIDE.md) — beginner-friendly setup instructions. The installer will be linked here after it has been built and approved.

\- \[User Guide](docs/USER\_GUIDE.md) — create templates, prepare Excel workbooks, preview messages, and send through Outlook.



This source project is for application development. End users should use the official installer when it is available; they do not need Python or PowerShell.



\## Project layout



\- `src/emrps/`: application package and entry point.

\- `tests/`: automated checks.

\- `data/templates/`: saved `.emrps` templates.

\- `data/workbooks/`: merge workbooks.

\- `data/logs/`: run and per-message outbound logs.

\- `assets/`: application branding; add the user-provided `EMRPS.ico` here.

\- `packaging/pyinstaller/` and `packaging/inno/`: executable and installer definitions.

\- `scripts/`: development launcher and release build scripts.

\- `docs/archive/`: preserved legacy material that is not part of the runtime.



User workbooks, templates, preferences, and logs have been moved into `data/`; their contents were preserved. In an installed build, runtime data remains separate under `%LOCALAPPDATA%\\EMRPS`.



\## Development and release packaging



The release version is recorded in `VERSION` and `pyproject.toml`. Developers can install the project with Python 3.10 or newer. PyInstaller builds a one-folder application; Inno Setup packages it as an installer. The build scripts require an `EMRPS.ico` in `assets/` and an explicit approval flag. The executable and installer are not built until the icon is supplied and the user confirms.



\## Application details



An `.emrps` file stores the subject, HTML body, and optional comma-separated Outlook categories. Older templates without categories remain compatible. Mergefields use `{Column Header}` syntax. The app provides a main \*\*Workbook \& template\*\* screen, a \*\*Full-size Template editor\*\* for the same template, and a \*\*Full-size preview\*\* for selecting records and sending. Recipient headers are `TO:`, `CC:`, and `BCC:`; any other worksheet header may supply a mergefield. See the \[User Guide](docs/USER\_GUIDE.md) for details.



