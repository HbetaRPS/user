# Gaspar 0.2 — Fix Report

Corrective release over Gaspar 0.1. The 0.1 architecture was kept; the code and
configuration were changed to actually obey it.

Every fix below was verified by running the system, not by inspection alone.

**Headline result:** the Bridge subsystem went from "every command crashes" to
fully working, and the config/state separation the architecture demands is now
enforced by a validator rather than assumed.

---

## Verification summary

| Check | 0.1 | 0.2 |
|---|---|---|
| `gaspar_bridge_manager.py status` | `TypeError` crash | Works, reports `MISSING` as documented |
| `gaspar_bridge_manager.py resolve` | `TypeError` crash | Works, reports status with path |
| `gaspar_bridge_manager.py register` | `TypeError` crash | Works, dry-run by default |
| Architecture validator | did not exist | 0 errors, 2 expected warnings |
| Observe/reconcile convergence | never converged | converges, then 0 changes forever |
| State written into config JSON | yes | no |
| `IMMUTABLE` field protected | no | yes, reported as `PROTECTED` |
| Path traversal in register | accepted | rejected |
| Excel schema validated | no | yes, names the missing sheets |
| 8 concurrent writers, 320 increments | lost updates | 320, no lost updates |
| Event log growth | unbounded | capped, oldest dropped |
| Portability (relocate whole folder) | untested | passes, incl. paths with spaces |
| `SyntaxWarning` on import | yes | none |

---

## 1. Blocking failure fixed

### Bridge Manager was completely non-functional

`gaspar_bridge_manager.py` line 54 subscripted a function object instead of
calling it:

```python
def registry():
    return read_json(REGISTRY_PATH)

def entries():
    return registry["registry"]["entries"]   # 0.1 — crashes
```

Confirmed failure in 0.1 across all three commands:

```
TypeError: 'function' object is not subscriptable
```

Fixed to `registry()["registry"]["entries"]`, with explicit validation that the
registry has the expected shape and a clear error if not.

`status`, `resolve` and `register` now all execute, including the first
validation step the 0.1 README instructed the user to run.

---

## 2. Architecture violations corrected

### 2.1 State was being written into a configuration document

The JSON Updater's rules targeted `state.last_known_*` inside
`config-gaspar-index-updater.json`. Because `set_nested` creates missing
intermediate objects, it silently grew a `state` block inside a config file.

This breaks rule 5: config answers "how should this program operate?", state
answers "what is the condition right now?". Those must not share a document.

Fix: observed counts now go to a new
`config-jsons/state-jsons/state-index-updater.json`. Configuration documents are
no longer modified by the updater at all. The validator now fails if any
`system` or `other_system` document carries a `state` block.

Verified: after `--apply`, `state` in config = `False`, counts present in the
state document.

### 2.2 Ownership classes were declared but unenforced

`IMMUTABLE`, `USER_OWNED`, `SYSTEM_MANAGED` and `RECONCILIABLE` existed in
`config-gaspar-core.json`, but no code read them, so rule 16 could not hold.

Fix: documents carry an `ownership` map of dotted-path to class; the JSON Updater
resolves the longest matching prefix and refuses to write `IMMUTABLE` or
`USER_OWNED` fields, reporting them as `PROTECTED`.

Verified by pointing a rule at an `IMMUTABLE` `identity.id`:

```
PROTECTED config-jsons/state-jsons/state-index-updater.json -> identity.id [IMMUTABLE]
Changes: 0   Protected: 1
identity.id intact: index_updater_state
```

### 2.3 The system observed its own output (feedback loop)

This one was only found by running the cycle repeatedly. The index inventoried
everything under `system logs`, which includes the JSON Updater's own backup
folders. So each run changed the counts, which triggered a write, which created a
backup, which changed the counts again — permanently.

Measured in 0.1 behaviour: backup directories grew on every single cycle
(`before=2 after=4` across two no-op runs).

Fix: `index.exclude_paths` excludes `system logs/temp files`, and timestamp-style
fields are marked `volatile` so they only write alongside a substantive change.

Verified: converges, then holds at `Changes: 0` across repeated cycles with
backup count stable.

### 2.4 MASTER held a child program's business logic

`config-master.json` declared `commands.ponchador = ["MASTER IN", "MASTER OUT"]`,
violating rule 14.

Fix: replaced with a `subsystems.ponchador` block that points at the child config
and records `commands_declared_by`. The command vocabulary lives with Ponchador.

### 2.5 Ponchador rules were English prose

```json
"action": "previous MASTER OUT 1 = second MASTER IN minus 30 minutes"
```

Runtime code could only duplicate this logic or parse prose.

Fix: each rule is now structured — `when` conditions on slots, `then` with an
operation and named operands (`from_slot` + `offset_minutes`, or `fixed_time`),
plus formatting and log targets. Prose moved into a `comment` field.

### 2.6 Config keys implied state they did not hold

The Bridge Manager config used `state`, `events`, `memory` keys containing only
file paths, making a config document look like it carried state. My own validator
flagged this during the work, which is exactly what it is for.

Fix: renamed to `state_document`, `events_document`, `memory_document`,
`registry_document`.

---

## 3. Safety and correctness

### Bridge Manager

- **Reads its own config.** 0.1 hardcoded every path and ignored
  `config-gaspar-bridge-manager.json` entirely, so `enabled`, `auto_repair`,
  `ask_user_on_ambiguity`, `allow_create_when_declared` and
  `allowed_resource_roots` had no effect.
- **Path traversal rejected.** 0.1 only blocked absolute paths, so
  `../../../etc/passwd` passed as "relative". Now rejected, and containment is
  re-verified after resolution so symlinks are caught too.
- **`allowed_resource_roots` enforced** on both resolve and register.
- **Excel schema validated** against `required_sheets`, which 0.1 declared and
  never checked. Reports the specific missing sheets.
- **`register` is dry-run by default**, backs up the registry, and re-checks for
  duplicates while holding the lock so two concurrent registrations cannot both
  succeed.
- **Physical-looking `resource_id` values refused**, including the rules' own bad
  examples. This needed two iterations: my first heuristic let
  `C_users_hamilton_Ponchador_xlsx` through, and my second let `D_drive_excel`
  through because `\b` does not match before an underscore. Both now rejected,
  while `case_filing_numbers`, `notification_master` and `case_inventory_output`
  are accepted.
- **Aggregate status.** 0.1 assigned `state.status` inside the per-resource loop,
  so it described only the last resource examined. Now a true aggregate with
  `resource_count` and `healthy_count`.
- **`resolve` reports status** instead of printing a possibly missing path bare,
  and exits non-zero when the resource is not OK.
- **Duplicate `resource_id` is an error**, not a silent first-match win.

### Index Updater

- **Workbook closed.** The read-only workbook opened for Refresh History was
  never closed, which on Windows can hold a lock on the very file the updater
  then saves.
- **Atomic save.** `wb.save()` wrote straight to the live index; an interrupted
  run left a truncated workbook that the JSON Updater depends on. Now temp file
  plus `os.replace`.
- **Log detection narrowed.** `"open("` counted as evidence of logging, which
  matches almost any Python file, creating folders for scripts that never log.
- **Connection detection fixed.** `stem in source` was a raw substring match;
  now word-boundary matching.
- **Duplicated indicator list removed** — the sheet and the folder-creation logic
  had separate copies that could drift.
- **`SyntaxWarning` fixed** — an invalid `\s` escape in a docstring.
- **Refresh History bounded** so the workbook cannot grow forever.
- **Declared folders created** — `excels/`, Active/Experimental/Legacy, dev-note
  areas and temp folders were declared in the rules but never created.

### JSON Updater

- **Empty sheets handled.** `next(ws.iter_rows())` raised an unhandled
  `StopIteration` on an empty sheet. Verified by emptying three sheets: now
  degrades gracefully.
- **Workbook closed** in a `finally`.
- **Key-loss guard** — refuses a write that would drop an existing top-level key.
- **`datetime` normalization** so an Excel date cell does not produce an
  unserializable value or a spurious change.

### Shared (new `gaspar_common.py`)

0.1 duplicated these primitives across three programs, inconsistently.

- **Atomic writes** — temp file, `fsync`, `os.replace`.
- **Advisory locking** across the whole read-modify-write cycle, via an
  `O_CREAT|O_EXCL` sidecar that works on both Windows and POSIX, with stale-lock
  reclamation so a crash cannot deadlock the system.
- **Capped event append** with drop-oldest retention. Verified: 60 events with
  `cap=25` stored 25, oldest kept `n=35`.
- **One formatting convention** (indent 2). 0.1 had Bridge Manager at indent 2
  and JSON Updater at indent 4, reformatting shared files back and forth.

Concurrency verified: 8 threads × 40 increments on one document produced exactly
320, no lost updates.

---

## 4. Portability

- `_logs_bak\undo_logs` used a Windows separator and an undeclared top-level
  folder. Now `system logs/temp files/undo files`.
- `python_launcher: "py"` is Windows-only in a file declaring itself portable.
  Now `auto`, preferring the running interpreter with documented fallbacks.
- Configured paths accept either separator and are normalized on load.
- `discovery.scripts.root` was `"."`, which would have discovered every Python
  file anywhere under Gaspar. Now `py scripts`, the declared program root.

Verified by copying the whole tree to `/tmp/portability test/deep nested/Gaspar`
and running every program with no reconfiguration — all passed, including a path
containing spaces.

---

## 5. Naming and collisions

- `system logs/master_index_gaspar.xlsx` renamed to `master index.xlsx`, the name
  every config and script already referenced. **The original file was preserved,
  not discarded** — it was carried over under the correct name.
- `memory-ponchador.json` had `identity.id = "ponchador_memory"`, colliding with
  the Bridge `resource_id` for the Ponchador workbook. Now
  `ponchador_memory_store`. The validator fails on any identity/resource_id
  collision.

---

## 6. New components

| Component | Why |
|---|---|
| `gaspar_common.py` | Shared root discovery, atomic/locked JSON IO, path validation, capped events, ownership enforcement |
| `gaspar_validate.py` | Checks the tree against the contract before code runs |
| `state-index-updater.json` | The state document that now receives observed counts |
| `GASPAR_0.2_CHANGELOG.md` | Per-defect record under `dev notes/system notes/` |
| Agent rules addendum 29–34 | Encodes the lessons so the defects are not reintroduced |

The validator checks: envelope presence, folder/type agreement, config/state
separation, ownership validity, **duplicate JSON keys**, identity and
`resource_id` collisions, absolute or Windows paths, missing declared folders,
and missing declared entry points.

The duplicate-key check earned its place immediately: it caught a duplicate
`ownership` key in my own draft of `config-gaspar-core.json`. `json.loads` keeps
the last occurrence silently, so one declaration would have been discarded with
no error at all.

New agent rules added: **29** declared rules must be enforced or marked
unimplemented; **30** observation must not observe its own output; **31**
configuration is not state, including in key names; **32** paths must be
validated, not merely declared relative; **33** shared state requires atomic and
locked writes; **34** business logic belongs in structured data, not prose.

---

## 7. Deliberately not done

I did not invent business logic that was never in the package.

- **`master.py` is still absent.** Referenced throughout the configuration, no
  implementation supplied. Marked `"status": "NOT_IMPLEMENTED"`; the validator
  reports it as a warning.
- **`ponchador.py` is still absent.** Same. Its configuration, resource
  declaration and automatic rules are now complete and machine-readable, so the
  program can be written against them.
- **`auto_repair` and `auto_register_declared_resources` set to `false`.** 0.1
  declared them `true` while implementing neither, advertising behaviour Bridge
  did not have. They should flip to `true` when repair logic is written.
- **The index/JSON-Updater dependency was declared, not removed.** The index is
  documentation-only in intent but the JSON Updater consumes it. Rather than
  pretend otherwise, this is now explicit as `index.consumed_by`.

---

## Recommended next steps

1. Place the real `Ponchador.xlsx` in `excels/system/` and run
   `py gaspar_bridge_manager.py validate` — it will confirm both required sheets
   rather than just that the file exists.
2. Write `ponchador.py` against the now-structured `automatic_rules`, resolving
   its workbook through `resource_id = ponchador_memory` only.
3. Write `master.py` as a pure control surface, reading the subsystem command
   vocabulary from each child config rather than hardcoding it.
4. Add `gaspar_validate.py` to whatever runs before you treat a change as done;
   rule 29 and the rule 26 checklist now depend on it.
5. When repair logic exists, flip `auto_repair` on and implement the
   `ask_user_on_ambiguity` prompt that the config already declares.

---

## How to verify this yourself

From `Gaspar/py scripts/utility code/master utility code/`:

```
py -m pip install openpyxl

py gaspar_validate.py            # expect Errors: 0, 2 warnings
py gaspar_bridge_manager.py info
py gaspar_bridge_manager.py status   # expect ponchador_memory MISSING
py gaspar_index_updater.py refresh
py gaspar_json_updater.py            # dry-run
py gaspar_json_updater.py --apply
py gaspar_index_updater.py refresh
py gaspar_json_updater.py --apply    # expect Changes: 0
```

That final `Changes: 0` is the regression test for the feedback loop. If it ever
reports changes on a repeat run again, something is observing its own output.
