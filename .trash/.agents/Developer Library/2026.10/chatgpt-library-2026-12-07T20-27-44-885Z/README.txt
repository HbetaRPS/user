GASPAR JSON UPDATER

Purpose:
Read the state documented by:
    Gaspar\system logs\master index.xlsx

and reconcile explicitly managed JSON configuration files.

This is NOT a controller.

Architecture:
    Index Updater
        observes Gaspar
        -> master index.xlsx

    JSON Updater
        reads master index.xlsx
        -> managed JSON state/configuration

Safety:
- Dry-run by default.
- Use --apply to modify JSONs.
- Only JSONs listed in config-gaspar-json-updater.json are managed.
- Unknown JSON keys are preserved.
- A backup is made before each modification.
- It never launches or stops a program.
- It never edits arbitrary JSON files.

Recommended location:
Gaspar\py scripts\utility code\master utility code\gaspar_json_updater.py

Own config:
Gaspar\config-jsons\system-jsons\config-gaspar-json-updater.json

Commands:
    py gaspar_json_updater.py
    py gaspar_json_updater.py --apply

IMPORTANT:
The first implementation deliberately uses a whitelist of managed JSONs and
explicit source->target rules. It does NOT blindly overwrite configuration
from whatever happens to be in Excel.

For true self-healing, future rules can be added for specific state fields,
while operational settings remain protected unless explicitly declared
self-healable.
