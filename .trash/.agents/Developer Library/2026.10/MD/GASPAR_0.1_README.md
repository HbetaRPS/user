# GASPAR 0.1

Gaspar 0.1 is the foundational architecture release.

## What changed

- Established the common JSON contract.
- Added `config-gaspar-core.json`.
- Added Bridge Registry and Bridge Manager configuration.
- Added Bridge state/event/memory files.
- Added Gaspar/Ponchador state/event/memory files.
- Converted Ponchador's Excel reference from a physical path to `resource_id = ponchador_memory`.
- Added `gaspar_bridge_manager.py`.
- Fixed the Index Updater's log-directory initialization bug.
- Preserved the existing five JSON categories.
- No `common-schema` or `bridge-jsons` folder was introduced.

## Resource rule

Programs identify managed resources with `resource_id`.
Bridge resolves the current physical resource.

Example:

    ponchador_memory
        -> excels/system/Ponchador.xlsx

A program must not hardcode the physical Gaspar path.

## Important

This is architecture version 0.1. It establishes the foundation; existing child programs such as Ponchador may still require their runtime code to be migrated to the Bridge API before they are considered fully 0.1-compatible.

## First validation

From inside:

    Gaspar/py scripts/utility code/master utility code/

run:

    py gaspar_bridge_manager.py status

Expected initial result:

    ponchador_memory: MISSING -> .../Gaspar/excels/system/Ponchador.xlsx

That is intentional if the workbook has not yet been placed/created in `excels/system`.

Do not copy an old external workbook automatically unless its contents have been validated against the declared resource schema.
