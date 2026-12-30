# Gaspar 0.2 changelog

A corrective release over 0.1. Every entry below states the 0.1 behaviour, why it
was wrong, and what 0.2 does instead.

---

## Blocking

### Bridge Manager could not execute any command

`gaspar_bridge_manager.py`

```python
def registry():
    return read_json(REGISTRY_PATH)

def entries():
    return registry["registry"]["entries"]   # subscripts the function
```

`registry` is a function, so this raised
`TypeError: 'function' object is not subscriptable` before any work happened.
`status`, `resolve` and `register` were all unreachable, including the first
validation step the 0.1 README told the user to run.

Now: `registry()["registry"]["entries"]`, with explicit type checks and a clear
error if the registry shape is wrong.

---

## Architecture

### State was written into a configuration document

The JSON Updater's rules targeted `state.last_known_*` inside
`config-gaspar-index-updater.json`. `set_nested` created the missing `state`
block silently, so a configuration file accumulated observed runtime state.

Rule 5 requires config, state, event and memory to stay separate: config answers
"how should this program operate?", state answers "what is the condition right
now?".

Now: those values go to `config-jsons/state-jsons/state-index-updater.json`. The
validator fails the build if any `system` or `other_system` document carries a
`state` block.

### Ownership classes were decorative

`config-gaspar-core.json` declared `IMMUTABLE`, `USER_OWNED`, `SYSTEM_MANAGED`
and `RECONCILIABLE`. No code read them, so rule 16 ("do not automatically
overwrite USER_OWNED or IMMUTABLE fields") was unenforceable.

Now: documents carry an `ownership` map of dotted path to class. The JSON Updater
resolves the longest matching prefix and reports protected fields as `PROTECTED`
rather than writing them. Verified by pointing a rule at an `IMMUTABLE`
`identity.id` and confirming it was refused.

### The system observed its own output

The index inventoried everything under `system logs`, including the JSON
Updater's backup folders. So: refresh changes counts, updater writes state,
backup folder created, counts change again. Every run reported changes forever,
and backups grew without bound.

Now: `index.exclude_paths` excludes `system logs/temp files`. Convergence is a
stated test: the second consecutive `--apply` must report `Changes: 0`.

### MASTER carried a child program's business logic

`config-master.json` declared `commands.ponchador = ["MASTER IN", "MASTER OUT"]`.
Rule 14 says MASTER must control a program without knowing its business logic.

Now: MASTER declares a `subsystems.ponchador` entry pointing at the child config,
with `commands_declared_by` naming where the vocabulary actually lives.

### Ponchador rules were prose

```json
"action": "previous MASTER OUT 1 = second MASTER IN minus 30 minutes"
```

Runtime code would have to duplicate this logic or parse English.

Now: each rule is structured — `when` conditions on slots, a `then` operation
with `from_slot`/`offset_minutes` or `fixed_time`, plus formatting and logging
targets.

### Config keys implied state that was not there

The Bridge Manager config used `state`, `events` and `memory` keys holding only
file paths, so a configuration document looked like it carried state. The
validator flagged it, correctly.

Now: `state_document`, `events_document`, `memory_document`,
`registry_document`.

---

## Safety

| 0.1 behaviour | 0.2 |
|---|---|
| `register` rejected absolute paths only, so `../../../etc/passwd` passed | Traversal rejected; containment re-verified after resolution to catch symlinks |
| `allowed_resource_roots` declared, never checked | Enforced on resolve and register |
| `required_sheets` declared, never checked | Workbooks opened and validated; reports the specific missing sheets |
| `register` wrote immediately, no backup | Dry-run default, registry backup, duplicate re-check under lock |
| Any `resource_id` accepted | IDs encoding a physical path refused, including the rules' own bad examples |
| `state.status` assigned per resource inside the loop | True aggregate plus `resource_count` / `healthy_count` |
| `resolve` printed a path even when missing | Prints `STATUS<tab>path`, non-zero exit when not OK |
| Events appended without limit | `retention.cap` with drop-oldest |
| Plain read/modify/write | Atomic writes and advisory locking; verified with 8 concurrent writers and no lost updates |
| indent 2 in one program, indent 4 in another | One convention, indent 2 |
| Refresh-History workbook never closed | Closed in a `finally`; avoided a Windows lock on the file being saved |
| `wb.save()` straight to the live index | Temp file plus `os.replace` |
| `next(ws.iter_rows())` on an empty sheet | Returns no rows instead of raising `StopIteration` |
| `"open("` counted as evidence of logging | Logging-specific indicators only |
| `stem in source` substring matching | Word-boundary matching |
| `\s` in a docstring | Fixed; imports without `SyntaxWarning` |

---

## Portability

- `_logs_bak\undo_logs` used a Windows separator and an undeclared top-level
  folder. Now `system logs/temp files/undo files`.
- `python_launcher: "py"` is Windows-only while the same file declared itself
  portable. Now `auto`, preferring the running interpreter.
- Configured paths accept either separator and are normalized on load.
- `discovery.scripts.root` was `"."`, which would have discovered every Python
  file anywhere under Gaspar. Now `py scripts`, the declared program root.

Verified by copying the whole tree to `/tmp/portability test/deep nested/Gaspar`
and running every program with no reconfiguration.

---

## Naming

- `system logs/master_index_gaspar.xlsx` renamed to
  `system logs/master index.xlsx`, the name every config and script already
  referenced. The original file was preserved, not discarded.
- `memory-ponchador.json` had `identity.id = "ponchador_memory"`, colliding with
  the Bridge `resource_id` for the Ponchador workbook. Now
  `ponchador_memory_store`. The validator fails on any such collision.

---

## New

- `gaspar_common.py` — root discovery, atomic and locked JSON IO, path-boundary
  validation, capped events, ownership enforcement. Written because 0.1
  duplicated these primitives inconsistently across three programs.
- `gaspar_validate.py` — checks envelopes, folder/type agreement, config/state
  separation, ownership validity, duplicate JSON keys, identity and resource_id
  collisions, absolute or Windows paths, missing declared folders, and missing
  declared entry points.
- `state-index-updater.json` — the state document receiving observed counts.
- The declared-but-absent folders now exist and are recreated on refresh.

A note on the validator: it caught a duplicate `ownership` key in a draft of
`config-gaspar-core.json` during this work. `json.loads` keeps the last
occurrence silently, so one of the two declarations would have been discarded
with no error. That check exists because it immediately found a real defect.

---

## Not done

- `master.py` and `ponchador.py` are still absent. Their configuration is
  complete and marked `"status": "NOT_IMPLEMENTED"`; the programs themselves were
  never in the package and were not invented here.
- `auto_repair` and `auto_register_declared_resources` are now `false`. 0.1 set
  them `true` while implementing neither, which advertised behaviour Bridge did
  not have. They should flip to `true` when repair logic is written.
- The index is documentation-only in intent but the JSON Updater consumes it.
  Rather than pretend otherwise, the dependency is declared as
  `index.consumed_by`.
