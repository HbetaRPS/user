GASPAR INDEX UPDATER

Purpose
-------
Maintains:
    Gaspar\system logs\master index.xlsx

This is an archival/visual index. It does NOT control Gaspar.

Commands
--------
refresh
    Rebuilds the workbook immediately.

daemon 15
    Refreshes every 15 minutes. The number is configurable.

status
    Shows the discovered Gaspar anchor and important paths.

Important architecture
----------------------
- The updater discovers Gaspar dynamically from its own location.
- It does not use the current working directory as the Gaspar root.
- Internal Gaspar paths are relative to Gaspar.
- It recursively scans Gaspar\py scripts, config-jsons and system logs.
- master.py is excluded from child-script inventory.
- The updater itself should live somewhere under Gaspar\py scripts\utility code.
- The workbook is documentation only; it is not an operational dependency.
- Refresh History records prior refresh counts.

Recommended location
--------------------
Gaspar\py scripts\utility code\master utility code\gaspar_index_updater.py

Recommended future MASTER command
---------------------------------
INDEX / REINDEX / MASTER INDEX

Those commands can call this updater without making the workbook a dependency of MASTER.
