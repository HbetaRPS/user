GASPAR INDEX UPDATER
====================

Program:
    gaspar_index_updater.py

Purpose:
    Maintain Gaspar's master index.xlsx as a visual/archive map of the
    current Gaspar system structure.

Role:
    OBSERVER / INDEXER

This program is NOT a controller.
It does not launch, stop, supervise, or coordinate other programs.

SYSTEM RELATIONSHIP
-------------------

    Gaspar system
          |
          v
    gaspar_index_updater.py
          |
          v
    master index.xlsx

The updater observes the current Gaspar structure and documents it in the
master index.

GASPAR STRUCTURE OBSERVED
--------------------------

    Gaspar
    |
    +-- config-jsons
    |
    +-- dev notes
    |   +-- system notes
    |   +-- user notes
    |   +-- agent notes
    |
    +-- py scripts
    |
    +-- system logs

The updater recursively inventories the relevant areas.

PYTHON RULES
------------

Official modes:
    Active Code       -> ACTIVE
    Experimental Code -> EXP
    Legacy Code       -> LEGACY

utility code is NOT an official mode.

master.py is excluded from the child-program inventory.

CONFIGURATION
-------------

This program does not keep its operational configuration in the PY file.

Its configuration JSON is:

    Gaspar\config-jsons\system-jsons\config-gaspar-index-updater.json

The PY discovers the Gaspar root dynamically and loads this JSON.

The JSON controls items such as:
    - Gaspar-relative system paths
    - index location
    - updater log location
    - refresh interval
    - Python mode definitions
    - excluded Python files
    - dev-note areas
    - index structure

LOGGING
-------

If this program produces logs, its own log folder follows the Gaspar rule:

    Gaspar\system logs\gaspar_index_updater\

The updater must not place operational logs directly in the root
system logs folder.

INDEX FILE
----------

The visual/archive index is:

    Gaspar\system logs\master index.xlsx

The index is documentation only.
Gaspar operation must not depend on the Excel file.

COMMANDS
--------

Refresh once:

    py gaspar_index_updater.py refresh

Show status:

    py gaspar_index_updater.py status

Run continuously:

    py gaspar_index_updater.py daemon 15

The daemon interval can be supplied in minutes.

PORTABILITY
-----------

No absolute internal Gaspar paths should be hardcoded.

The updater finds the Gaspar root from its own location so the entire
Gaspar folder can be moved without editing internal paths.

ROLE IN THE GASPAR ARCHITECTURE
--------------------------------

    MASTER
       |
       +-- controls systems

    INDEX UPDATER
       |
       +-- observes/document system state

    JSON UPDATER
       |
       +-- reconciles explicitly managed JSON state

The Index Updater is therefore a SENSOR/DOCUMENTATION utility, not a
controller.
