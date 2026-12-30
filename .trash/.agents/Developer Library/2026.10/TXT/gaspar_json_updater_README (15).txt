GASPAR JSON UPDATER (0.2)

Purpose:
Read the state documented by:
    Gaspar/system logs/master index.xlsx

and reconcile explicitly managed JSON documents.

This is NOT a controller.

Architecture:
    Index Updater
        observes Gaspar
        -> master index.xlsx

    JSON Updater
        reads master index.xlsx
        -> managed STATE documents

IMPORTANT CHANGE IN 0.2 — WHERE VALUES ARE WRITTEN

Release 0.1 wrote observed counts into:
    config-jsons/system-jsons/config-gaspar-index-updater.json

as a "state" block. That mixed state into a configuration document and broke
the config/state separation the architecture requires. It also meant the file
answering "how should this program operate?" was being rewritten by an
automated process.

0.2 writes those values to a state document instead:
    config-jsons/state-jsons/state-index-updater.json

Configuration documents are no longer modified by this program at all.

Safety:
- Dry-run by default. Use --apply to modify documents.
- Only documents listed in config-gaspar-json-updater.json are managed.
- Ownership classes are enforced. A field declared IMMUTABLE or USER_OWNED is
  never written automatically; it is reported as PROTECTED instead.
- Unknown JSON keys are preserved, and a write that would drop an existing
  top-level key is refused outright.
- A backup is made before each modification.
- Writes are atomic and lock-guarded.
- It never launches or stops a program.
- It never edits arbitrary JSON files.
- A managed path that tries to escape the Gaspar root is refused.

VOLATILE FIELDS

A rule may be marked "volatile": true. A volatile field changes on every index
refresh (the generation timestamp is the example), so it is only written when a
non-volatile field also changed.

Without this, every refresh produced a guaranteed "change", which wrote the
document, which created a backup, on every single run, forever, even when the
system was completely unchanged.

FEEDBACK LOOP

The Index Updater excludes "system logs/temp files" from its inventory. Those
folders hold this program's backups. Counting them meant each run changed the
observed counts, which triggered another write, which created another backup,
which changed the counts again.

Verification: two consecutive "--apply" runs must report Changes: 0 on the
second. If the second run still reports changes, something is being observed
that this program writes.

Recommended location:
Gaspar/py scripts/utility code/master utility code/gaspar_json_updater.py

Own config:
Gaspar/config-jsons/system-jsons/config-gaspar-json-updater.json

Commands:
    py gaspar_json_updater.py
    py gaspar_json_updater.py --apply

Ownership classes:
    IMMUTABLE       never written automatically
    USER_OWNED      never written automatically
    SYSTEM_MANAGED  writable by a reconciler
    RECONCILIABLE   writable by a reconciler

A document declares them in an "ownership" object mapping a dotted field path
to a class. The longest matching prefix wins, so one entry can classify a whole
subtree. Undeclared fields default to SYSTEM_MANAGED.

The implementation uses a whitelist of managed documents and explicit
source->target rules. It does NOT blindly overwrite configuration from whatever
happens to be in Excel.
