# MASTER and Ponchador — Adaptation Report (Gaspar 0.3)

Both programs were adapted, not rewritten. Your punch model, MASTER's screen,
the activity bar, the progress protocol and the command words are intact. What
changed is how they find things, how they read their own rules, and how they
behave when something is wrong.

The validator now reports **Errors 0, Warnings 0** — the two 0.2 warnings were
precisely these missing programs.

---

## The one change that matters most

Ponchador contained this:

```python
EXCEL_PATH = Path(
    r"C:\Users\Hamilton Betancourt\_C-ROOT ARCHIVE\_fixed_points\Hamilton\ponches\Ponchador.xlsx"
)
```

A username, a drive letter, and a folder tree outside Gaspar. Move Gaspar, or run
as a different user, and the program stops working. It is exactly what the
resource rule exists to prevent.

Now:

```python
report = bridge.inspect("ponchador_memory")
```

Ponchador asks Bridge and never builds the path itself. Bridge also confirms the
workbook actually contains both required sheets before Ponchador writes to it, so
pointing at the wrong `.xlsx` is caught instead of corrupting it.

MASTER got the equivalent treatment: `_active_code`, `_experimental_code` and
`_legacy_code` relative to the script's grandparent became
`modes.mode_folders` from the config, resolved from the Gaspar anchor.

---

## Defects found while adapting

I confirmed each of these by running the originals, not by reading them.

### MASTER: `U` / `UNDO` could only ever crash

```python
if lower in {"u", "undo"}:
    launch_undo()
```

`launch_undo` is not defined anywhere in the 998-line file. Running the original:

```
master> Traceback (most recent call last):
    launch_undo()
NameError: name 'launch_undo' is not defined
```

The function now exists. `undo.py` itself was never supplied, so rather than
invent undo semantics, the command resolves it from config and, when absent, says
so and lists where it looked.

### MASTER: mode switching silently mislabelled the screen

This is the one I'd most want you to know about, because it is worse than a
crash.

```python
if lower in {"active", "exp", "legacy"}:
    current_mode = {...}[lower]      # no 'global' declaration
```

Without `global`, that assignment creates a local variable. The module-level
`current_mode` never changes — but `print_header` and the `BROWSING:` line both
read the module-level one. Running the original and typing `exp`:

```
MODE: ACTIVE
BROWSING: ACTIVE
CODE PATH:
  /tmp/_experimental_code
```

You are browsing EXPERIMENTAL code while the screen tells you twice that you are
in ACTIVE. You could preload and run an experimental script believing it was the
active one. Nothing warns you.

The same block also called `browse_mode` recursively and then returned, so every
mode change consumed another stack frame and `back` behaved differently depending
on how many times you had switched. It is a loop now.

### Ponchador: a missing workbook took MASTER's startup down

`start()` called `_ensure_workbook()`, which raised:

```
FileNotFoundError: Ponchador.xlsx not found: C:\Users\Hamilton Betancourt\...
```

A missing punch workbook is a normal condition, not a fatal one. Ponchador now
reports `MISSING` or `INVALID`, refuses punches with a clear reason in Spanish,
and lets MASTER run.

### Ponchador: the security monitor parsed the whole workbook every second

`_worker` called `_security_monitor()` on every queue timeout — once per second —
and that method ran `load_workbook`, read four cells, and closed it without
writing anything:

```
_worker calls _security_monitor on every 1s queue timeout: True
_security_monitor opens the workbook: True
_security_monitor writes anything: False
```

A full workbook parse every second for the lifetime of MASTER, discarded every
time, and on Windows keeping the file almost permanently open. It never performed
the previous-day closure its own comment described.

It is now throttled to `security_monitor.interval_seconds` (900) and actually
applies the `PREVIOUS_DAY` rules.

### Ponchador: the automatic rules existed twice

0.2 converted the config's rules from English sentences into structured data. The
original program still had its own Python implementation of the same three rules,
so the config and the behaviour were two independent copies of one policy — free
to drift, with nothing to detect it.

Ponchador now executes the declared rules. Changing an offset or a fixed time in
`config-ponchador.json` changes the behaviour with no code edit.

All three verified firing:

| Rule | Condition | Result |
|---|---|---|
| `second_in_before_first_out` | IN 2 present, OUT 1 missing | OUT 1 = IN 2 − 30 min, red |
| `next_day_second_period` | previous day IN 2 present, OUT 2 missing | OUT 2 = 16:30, red |
| `next_day_without_second_period` | previous day IN 1 only | OUT 1 = 12:00, red |

### Ponchador: punch history could be destroyed or lost

The original did `load_workbook` → mutate → `wb.save(self.excel_path)`.

Two separate problems. An interruption mid-save leaves a truncated workbook and
the entire punch history is gone. And the `threading.RLock` only protected threads
inside one process, so a second Ponchador could overwrite the first's punches.

Every write now holds a cross-process lock and saves to a temp file followed by
`os.replace`. Verified with six simultaneous punch processes against one
workbook: file intact, all seven expected event rows present, nothing lost.

### Ponchador: the error handler could kill the worker silently

```python
except Exception as exc:
    self._log_event(when, "ERROR", str(exc), "NO ACTION", "")
```

`_log_event` opens the workbook. If the workbook was why the punch failed, the
handler raised again — outside the `try` — and the worker thread died. You would
keep typing `MASTER IN`, nothing would be recorded, and nothing would tell you.

Failures now go to a notice queue and to `events-ponchador.json`, and event
logging can never escalate.

### Smaller items fixed

**Ponchador**

- `EXPECTED_MORNING_IN`, `FIRST_PERIOD_OUT`, `BREAK_END` and `SECOND_PERIOD_OUT`
  were declared and never referenced anywhere. Schedule values now come from the
  config's `schedule` block and are used.
- Sheet names, slot names and the `MISSING` marker were module constants
  duplicating the config.
- The singleton was built at import time, so importing did file IO and could fail
  before MASTER drew anything. It is lazy now.
- Missing sheets were created on the fly, which could quietly add empty sheets to
  a workbook that was simply the wrong file.
- Row lookup was duplicated in three places with differing missing-row handling.
- The event queue was unbounded.
- `os` and `time` imported but unused; `_value_time` never called.
- Daemon thread with no `stop()` path, so interpreter exit could kill it mid-save.

**MASTER**

- `import re` ran inside two functions and the patterns were recompiled for every
  output line of every child process.
- `execution.python_launcher` was declared in config and entirely ignored.
- The child was not placed in its own process group, making it harder to stop the
  child tree cleanly.
- A working path that had been deleted was not checked before launching.
- `_ponchador_import_message` was assigned on failure and never read.
- Declared-but-missing mode folders produced a silent empty browser; startup now
  reports them.

---

## What I added

Both programs gained inspection that the originals had no way to offer.

Ponchador is now runnable on its own:

```
py ponchador.py status        # Bridge resolution, rule count, problems
py ponchador.py today         # today's punch record
py ponchador.py in            # register a punch
py ponchador.py in --dry-run  # resolve and validate, write nothing
py ponchador.py monitor       # apply previous-day closure rules once
```

MASTER gained a `PONCHADOR` command showing today's record, and its header shows
the subsystem's live status, so a workbook problem is visible immediately instead
of only when a punch silently fails.

---

## Configuration changes

`config-master.json`

- `master.status`: `NOT_IMPLEMENTED` → `IMPLEMENTED`
- added `master.entry_point_relative_path`
- added `ponchador.py` to `discovery.scripts.exclude_files`, since the subsystem
  is declared `not_selected_through_browser` and must not be selectable

`config-ponchador.json`

- `program.status`: `NOT_IMPLEMENTED` → `IMPLEMENTED`
- added `program.entry_point_relative_path`
- `paths.gaspar_relative.ponchador_program`: `ponchador.py` →
  `py scripts/ponchador.py`
- added `security_monitor.interval_seconds: 900`, with the reason recorded

---

## Verification

| Check | Result |
|---|---|
| `gaspar_validate.py` | Errors 0, **Warnings 0** |
| Normal day: IN, OUT, IN, OUT | All four slots plus break cell `12:00 PM–12:30 PM` |
| `second_in_before_first_out` | OUT 1 = IN 2 − 30 min, red |
| `next_day_second_period` | OUT 2 = 16:30, red |
| `next_day_without_second_period` | OUT 1 = 12:00, red |
| OUT with no IN | `MASTER IN 1 = MISSING`, as the original did |
| Punches beyond two periods | Logged `EXTRA MASTER IN/OUT`, `NO NEW SLOT`, never dropped |
| 6 concurrent punch processes | Workbook intact, no lost events |
| `--dry-run` | Workbook byte-identical |
| Workbook missing a sheet | Refused by Bridge, sheet named, punch rejected |
| MASTER mode switching | Header, `BROWSING` and code path now agree |
| MASTER `U` / `UNDO` | Reports missing program instead of `NameError` |
| MASTER `MASTER IN` | Dispatched to Ponchador, registered |
| Portability | Verified from a clean extract at a different path |

---

## Still outstanding

- **`undo.py` was never supplied.** The command is wired and honest about it. I
  did not invent undo semantics.
- **`auto_repair` stays `false`** until repair logic exists.
- **The punch workbook is not bundled.** `excels/system/Ponchador.xlsx` is your
  data. Bridge reports `MISSING` until you place it there; Ponchador degrades
  cleanly rather than failing.

---

## Getting started

```
py -m pip install openpyxl
```

1. Put your real `Ponchador.xlsx` in `Gaspar/excels/system/`.
2. From `Gaspar/py scripts/utility code/master utility code/`, run
   `py gaspar_bridge_manager.py status` — it should report `OK`, having checked
   both required sheets.
3. From `Gaspar/py scripts/`, run `py ponchador.py today` to confirm it reads
   your data correctly before anything writes to it.
4. Then `py master.py`.

If step 2 reports `INVALID`, it will name the sheet that does not match — the
workbook is not what the config declares, and that is worth resolving before
punches start being recorded.
