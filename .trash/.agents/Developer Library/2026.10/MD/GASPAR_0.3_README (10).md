# GASPAR 0.3

0.1 established the architecture. 0.2 made the code obey it. 0.3 adds the two
programs the architecture was always describing: MASTER and Ponchador, adapted
from their original standalone versions.

## What is new in 0.3

`py scripts/master.py` and `py scripts/ponchador.py` are implemented. Both were
supplied as working standalone scripts and were adapted rather than rewritten:
the behaviour you already rely on is intact, and what changed is how they find
things and how they fail.

The central change is that Ponchador no longer contains this path:

    C:\Users\Hamilton Betancourt\_C-ROOT ARCHIVE\_fixed_points\Hamilton\ponches\Ponchador.xlsx

It asks Bridge for `resource_id = ponchador_memory` instead. Nothing in either
program hard-codes a physical location now.

MASTER also no longer declares Ponchador's `MASTER IN` / `MASTER OUT` commands.
It asks Ponchador what its vocabulary is, so the launcher holds no child
business logic.

Both programs execute configuration rather than duplicating it: the mode folders,
command words, schedule times, session slots and every automatic rule are read
from the config documents. Ponchador's three automatic rules in particular are
now executed directly from the structured `automatic_rules` block that 0.2
created, so the rule and the behaviour cannot drift apart.

Defects fixed while adapting them are listed in
`dev notes/system notes/GASPAR_0.3_CHANGELOG.md`.

## What changed in 0.2

### Blocking fix

- **Bridge Manager now runs at all.** `entries()` subscripted the `registry`
  function instead of calling it, so `status`, `resolve` and `register` every one
  raised `TypeError: 'function' object is not subscriptable`. The entire Bridge
  subsystem was unreachable, including the first validation step in the 0.1
  README.

### Architecture corrections

- **Config/state separation restored.** The JSON Updater wrote
  `state.last_known_*` fields into `config-gaspar-index-updater.json`, injecting
  observed state into a configuration document. Those values now land in
  `config-jsons/state-jsons/state-index-updater.json`.
- **Ownership classes are enforced.** `IMMUTABLE`, `USER_OWNED`,
  `SYSTEM_MANAGED` and `RECONCILIABLE` were declared in 0.1 but no code read
  them. Documents now carry an `ownership` map and the JSON Updater refuses to
  write `IMMUTABLE` or `USER_OWNED` fields.
- **The observation feedback loop is broken.** The index counted its own backup
  and temp output, so every run changed the counts, which triggered a write,
  which created another backup, which changed the counts again. The inventory now
  excludes `system logs/temp files`.
- **MASTER no longer holds child business logic.** `commands.ponchador` with
  `MASTER IN` / `MASTER OUT` moved out of the MASTER config. MASTER knows a
  subsystem exists and where its config lives; the command vocabulary belongs to
  Ponchador, per rule 14.
- **Ponchador automatic rules are structured data.** They were English sentences
  such as `"previous MASTER OUT 1 = second MASTER IN minus 30 minutes"`, which
  forced runtime code to duplicate the logic or parse prose. Each rule is now a
  machine-executable object.
- **Document pointers renamed.** The Bridge Manager config used `state`,
  `events` and `memory` keys for what were only file pointers, making a config
  document look like it carried state. They are now `state_document`,
  `events_document`, `memory_document` and `registry_document`.

### Safety and correctness

- Path traversal is rejected: a "relative" path such as `../../../etc/passwd`
  can no longer escape the Gaspar root. Containment is verified after
  resolution, so symlinks are caught too.
- Registry paths are validated against `allowed_resource_roots`, which 0.1
  declared and never checked.
- Excel resources are validated against their declared `required_sheets`. 0.1
  only checked that the file existed.
- `register` is dry-run by default, backs up the registry, re-checks for
  duplicates under the lock, and refuses a `resource_id` that encodes a physical
  path (`C_users_hamilton_Ponchador_xlsx`, `D_drive_excel`, `file_12345`).
- Bridge global status is a true aggregate. 0.1 assigned it inside the
  per-resource loop, so it only described the last resource examined.
- `resolve` reports status alongside the path instead of printing a possibly
  missing path bare.
- Event logs are capped (`retention.cap`, oldest dropped). 0.1 appended without
  bound.
- All JSON writes are atomic and lock-guarded, so an interrupted run cannot
  truncate a document and two programs cannot lose each other's updates.
- One JSON formatting convention (indent 2). 0.1 had Bridge Manager writing
  indent 2 and JSON Updater writing indent 4, reformatting shared files back and
  forth.
- The read-only workbook opened for Refresh History is now closed, which on
  Windows could hold a lock on the file the updater then tried to save.
- The index workbook is saved atomically and its Refresh History is bounded.
- An empty index sheet no longer raises `StopIteration`.
- Log-folder detection no longer treats the bare token `open(` as evidence of
  logging, which had created folders for scripts that never log.
- Script-connection detection matches on word boundaries instead of raw
  substrings, removing a large class of false positives.
- The invalid `\s` escape in a docstring is gone, so the updater imports without
  a `SyntaxWarning`.

### Portability

- `_logs_bak\undo_logs` (Windows-only separator, undeclared top-level folder)
  became `system logs/temp files/undo files`.
- `python_launcher` is no longer the Windows-only `py`; MASTER prefers the
  running interpreter and falls back through candidates.
- Configured paths accept either separator and are normalized, so
  Windows-authored configuration resolves correctly elsewhere.

### New components

- `py scripts/utility code/master utility code/gaspar_common.py`
  Shared root discovery, atomic and locked JSON IO, path-boundary validation,
  capped event append, ownership enforcement.
- `py scripts/utility code/master utility code/gaspar_validate.py`
  Checks the tree against the contract: envelopes, folder/type agreement,
  config/state separation, ownership validity, duplicate JSON keys, identity and
  `resource_id` collisions, absolute or Windows paths, missing declared folders.
- `config-jsons/state-jsons/state-index-updater.json`
  The state document that now receives observed counts.
- The declared-but-absent folders (`excels/`, the Active/Experimental/Legacy
  code folders, `dev notes` areas, temp-file folders) now exist and are recreated
  automatically on refresh.

## Resource rule

Programs identify managed resources with `resource_id`.
Bridge resolves the current physical resource.

    ponchador_memory
        -> excels/system/Ponchador.xlsx

A program must not hardcode the physical Gaspar path.

## Validation

From inside:

    Gaspar/py scripts/utility code/master utility code/

Check the architecture contract first:

    py gaspar_validate.py

Expected: `Errors : 0`, `Warnings: 0`.

Then Bridge:

    py gaspar_bridge_manager.py status

Expected initial result:

    ponchador_memory: MISSING -> .../Gaspar/excels/system/Ponchador.xlsx

That is intentional if the workbook has not yet been placed in `excels/system`.
Once you place it, `status` also verifies it contains both required sheets and
reports `INVALID` with the specific missing sheet names if it does not.

Do not copy an old external workbook automatically unless its contents have been
validated against the declared resource schema.

Then the documentation index and reconciliation:

    py gaspar_index_updater.py refresh
    py gaspar_json_updater.py            (dry-run)
    py gaspar_json_updater.py --apply

Then the two programs. Ponchador can be checked without writing anything:

    py "../../ponchador.py" status
    py "../../ponchador.py" today
    py "../../ponchador.py" in --dry-run

MASTER is interactive; start it from `py scripts`:

    py master.py

Inside MASTER, `PONCHADOR` shows today's punch record, and `MASTER IN` /
`MASTER OUT` register punches.

The second consecutive `--apply` should report `Changes : 0`. If it keeps
reporting changes, the feedback loop has regressed.

## Still outstanding

- **`undo.py` is absent.** `config-master.json` declares UNDO as enabled and the
  `U` command exists, but no undo program was ever supplied. In the original
  master.py this command called an undefined `launch_undo()` and raised
  `NameError`; it now reports clearly that the program is missing and where it
  was looked for. The undo behaviour itself is not invented here.
- **`auto_repair` and `auto_register_declared_resources` are `false`.** 0.1
  declared them `true` while implementing neither. They stay off until repair
  logic exists rather than advertising behaviour Bridge does not have.
- **The punch workbook is not bundled.** `excels/system/Ponchador.xlsx` is your
  data. Bridge reports it `MISSING` until you place it there, and Ponchador
  degrades cleanly rather than failing.
- The index remains documentation-only in intent, but the JSON Updater does
  consume it. That dependency is now declared explicitly as
  `index.consumed_by` rather than left implicit.

## Requirements

    py -m pip install openpyxl

Python 3.9 or newer.
