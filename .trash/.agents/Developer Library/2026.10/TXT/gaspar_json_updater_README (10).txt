GASPAR JSON UPDATER
===================

Program:
    gaspar_json_updater.py

Purpose:
    Read the state documented in Gaspar's master index.xlsx and reconcile
    explicitly managed JSON configuration files so selected JSON state
    reflects the observed Gaspar state.

Role:
    RECONCILER / CONFIGURATION SELF-REPAIR UTILITY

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
          |
          v
    gaspar_json_updater.py
          |
          v
    managed JSON files

The two updater utilities create a feedback loop:

    OBSERVE -> DOCUMENT -> RECONCILE -> OBSERVE AGAIN

The goal is controlled self-healing of configuration state.

CONFIGURATION
-------------

This program has its own configuration JSON:

    Gaspar\config-jsons\system-jsons\config-gaspar-json-updater.json

The PY discovers the Gaspar root dynamically and loads this JSON.

The JSON defines:
    - master index location
    - JSON updater log location
    - backup location
    - explicitly managed JSON files
    - source-to-target reconciliation rules
    - safety settings

MANAGED JSON RULE
-----------------

The JSON Updater must NOT modify arbitrary JSON files.

Only JSON files explicitly listed under:

    managed_jsons

are eligible for modification.

Each managed JSON has explicit rules defining:

    INDEX STATE -> JSON FIELD

Unknown JSON fields are preserved.

SAFETY
------

Default mode is DRY-RUN.

Preview changes:

    py gaspar_json_updater.py

Apply changes:

    py gaspar_json_updater.py --apply

Before a JSON is changed, a backup is created.

The updater must not silently rewrite unrelated configuration.

SELF-HEALING PRINCIPLE
----------------------

The system is intended to be relatively self-correcting, but only within
explicitly declared boundaries.

Example:

    master index says:
        script count = 25

    managed JSON says:
        last_known_script_count = 24

The JSON Updater can reconcile the declared state field to 25.

This does NOT mean every configuration value should be automatically
changed.

Fields representing user decisions or external resources should remain
protected unless explicitly declared auto-repairable.

LOGGING
-------

This program has its own independent log folder:

    Gaspar\system logs\gaspar_json_updater\

Temporary JSON backups belong under:

    Gaspar\system logs\temp files\json updater backups\

The program must not place operational logs directly in the root
system logs folder.

PORTABILITY
-----------

No absolute internal Gaspar paths should be hardcoded.

The updater finds the Gaspar root from its own location.

ARCHITECTURAL ROLE
------------------

    MASTER
       |
       +-- CONTROLLER

    INDEX UPDATER
       |
       +-- SENSOR / DOCUMENTATION

    JSON UPDATER
       |
       +-- RECONCILER / CONTROLLED SELF-REPAIR

The JSON Updater is therefore not the Gaspar controller.

IMPORTANT DESIGN PRINCIPLE
---------------------------

Self-healing must be explicit, reversible, and bounded.

The system should automatically correct known state discrepancies while
protecting configuration that represents deliberate user choices.
