# Gaspar 0.3 changelog

0.3 implements `master.py` and `ponchador.py`, adapted from the supplied
standalone originals. The 0.2 corrective work is unchanged and documented in
`GASPAR_0.2_CHANGELOG.md`.

Both programs were adapted, not rewritten. The punch model, the MASTER screen
layout, the activity bar, the progress protocol and the command words are all the
originals'. What changed is how they locate things, how they read their own
rules, and how they behave when something is wrong.

---

## Ponchador

### The hard-coded workbook path

The original opened one specific file on one specific machine:

```python
EXCEL_PATH = Path(
    r"C:\Users\Hamilton Betancourt\_C-ROOT ARCHIVE\_fixed_points\Hamilton\ponches\Ponchador.xlsx"
)
```

That embeds a username, a drive letter and a folder structure outside Gaspar. It
is the exact thing the resource rule exists to prevent: move Gaspar, or run it as
a different user, and the program breaks.

Now:

```python
report = bridge.inspect("ponchador_memory")
```

The program asks Bridge and never constructs the path. Bridge also validates that
the file contains both required sheets before Ponchador writes to it.

### A missing workbook took MASTER down

`start()` called `_ensure_workbook()`, which raised `FileNotFoundError`. Verified
against the original:

```
start() raised FileNotFoundError: Ponchador.xlsx not found: C:\Users\Hamilton Betancourt\...
```

A missing punch workbook is a normal condition, not a fatal one. Ponchador now
reports status `MISSING` or `INVALID`, refuses punches with a clear reason, and
lets MASTER run.

### The security monitor read the workbook once per second

`_worker` called `_security_monitor()` on every queue timeout — once a second —
and that method loaded the entire workbook with `load_workbook`, read four cells,
and closed it without writing anything. Verified in the original:

```
_worker calls _security_monitor on every 1s queue timeout: True
_security_monitor opens the workbook: True
_security_monitor writes anything: False
```

So it was a full workbook parse every second, for the lifetime of MASTER,
discarded every time. On Windows it also kept the file almost permanently open.

It is now throttled to `security_monitor.interval_seconds` (default 900) and
actually performs the previous-day closure its own comment described.

### The automatic rules existed twice

0.2 converted the rules in `config-ponchador.json` from English sentences into
structured data. The original program still had its own Python implementation of
the same three rules, so the config and the behaviour were two independent copies
of one policy.

Ponchador now executes the declared rules. Changing a rule's offset or fixed time
in the config changes the behaviour, with no code edit.

Verified, all three rules:

| Rule | Condition | Result |
|---|---|---|
| `second_in_before_first_out` | IN 2 present, OUT 1 missing | OUT 1 = IN 2 − 30 min, red |
| `next_day_second_period` | previous day IN 2 present, OUT 2 missing | OUT 2 = 16:30, red |
| `next_day_without_second_period` | previous day IN 1 only | OUT 1 = 12:00, red |

### Workbook writes were neither atomic nor locked

The original did `load_workbook` → mutate → `wb.save(self.excel_path)`. Two
problems: an interruption mid-save leaves a truncated workbook and the punch
history is gone, and the `threading.RLock` only protected threads inside one
process, so a second Ponchador process could overwrite the first's punches.

Now every write holds a cross-process Gaspar lock and saves to a temp file
followed by `os.replace`.

Verified: six simultaneous `ponchador.py in` processes against one workbook left
the file intact with all seven expected event rows (six punches plus one
rule-application log) and no lost updates.

### The error handler could kill the worker silently

```python
except Exception as exc:
    self._log_event(when, "ERROR", str(exc), "NO ACTION", "")
```

`_log_event` opens the workbook. If the workbook was the reason the punch failed,
the handler raised again, and because that second exception was outside the
`try`, the worker thread died. The user would keep typing `MASTER IN` and nothing
would be recorded, with no message.

Failures are now reported through a notice queue and mirrored to
`events-ponchador.json`, and event logging can never escalate.

### Shutdown

The original started a daemon thread and never called `stop()`. Interpreter exit
could terminate it mid-save. `stop()` is now registered with `atexit` and MASTER
calls it in a `finally`.

### Smaller items

- `EXPECTED_MORNING_IN`, `FIRST_PERIOD_OUT`, `BREAK_END` and `SECOND_PERIOD_OUT`
  were declared and never referenced. Schedule values now come from
  `schedule` in the config and are used.
- Sheet names, slot names and the `MISSING` marker were module constants
  duplicating the config. Read from config now.
- The singleton was built at import time, so importing the module did file IO and
  could fail before MASTER drew anything. It is lazy now.
- Missing sheets were created silently by `_ensure_workbook`, which could add
  empty sheets to a workbook that was simply the wrong file. A sheet mismatch is
  now reported, since Bridge already validates the schema.
- Row lookup was duplicated in `_find_or_create_day`, `_security_monitor` and
  `close_previous_day_from_next_in`, with different missing-row handling. One
  helper now.
- The event queue was unbounded.
- `os` and `time` were imported but unused; `_value_time` was never called.
- Added: `status`, `today`, `in`, `out` and `monitor` subcommands plus
  `--dry-run`, so the program can be inspected and exercised without MASTER and
  without writing.

---

## MASTER

### Hard-coded code folders

```python
CODER_ROOT = MASTER_FILE.parent.parent
ACTIVE_CODE_FOLDER = CODER_ROOT / "_active_code"
```

Two assumptions: the folder names, and that the launcher sits exactly one level
below the root. Neither matches Gaspar, whose declared folders are
`py scripts/Active Code`, `py scripts/Experimental Code` and
`py scripts/Legacy Code`.

Folders now come from `modes.mode_folders`, resolved from the Gaspar anchor.
Declared-but-missing folders are reported at startup instead of showing an empty
browser.

### `U` / `UNDO` could only crash

```python
if lower in {"u", "undo"}:
    launch_undo()
```

`launch_undo` was never defined anywhere in the file. Verified against the
original:

```
master> Traceback (most recent call last):
    launch_undo()
NameError: name 'launch_undo' is not defined
```

`launch_undo()` now exists. `undo.py` itself was never supplied, so rather than
invent undo semantics, the command resolves the program from config and, when
absent, says so and lists where it looked.

### Mode switching silently mislabelled the screen

```python
if lower in {"active", "exp", "legacy"}:
    current_mode = {...}[lower]      # no 'global'
    browse_mode(MODES[current_mode])
```

Without `global`, that assignment creates a local. The global `current_mode`
never changed, but `print_header` and the `BROWSING:` line both read the global.

So after typing `exp`, the original showed:

```
MODE: ACTIVE
BROWSING: ACTIVE
CODE PATH:
  /tmp/_experimental_code
```

The user is browsing EXPERIMENTAL code while the screen twice insists they are in
ACTIVE. That is worse than a crash: you could preload and run an experimental
script believing it was the active one. Confirmed by running the original.

The same block also recursed into `browse_mode` and returned, so each mode change
added a stack frame and `back` behaved differently depending on how many switches
had happened. It is a loop now, rebuilding the folder stack in place.

### MASTER held Ponchador's commands

`handle_ponchador_command` hard-coded `{"MASTER IN", "MASTER OUT", "MASTERIN",
"MASTEROUT"}`. 0.2 had already removed these from `config-master.json` under rule
14; the program still contained them.

MASTER now asks Ponchador for its vocabulary and dispatches whatever the child
claims. Renaming a punch command is a change to `config-ponchador.json` only.

MASTER's own command words are likewise read from the declared `commands` block
rather than repeated as literals in the dispatcher.

### Smaller items

- `import re` ran inside `parse_progress` and `is_completion_message`, and the
  patterns were recompiled for every line of output of every child process. They
  are module-level compiled patterns now.
- `execution.python_launcher` was declared in config and ignored; the child was
  always launched with `sys.executable`. The declared settings are honoured, with
  `prefer_current_interpreter` respected.
- The child was not put in its own process group, making it harder to stop the
  child tree without disturbing MASTER. `start_new_session` on POSIX,
  `CREATE_NEW_PROCESS_GROUP` on Windows.
- A working path that no longer exists is checked before launching, instead of
  surfacing as a `Popen` error.
- `FileNotFoundError` from a missing interpreter is reported distinctly from a
  generic launch failure.
- `_ponchador_import_message` was assigned on failure and never read.
- The subsystem import happened at module level in the middle of the file; it is
  now part of startup and reports its own failure in the header.

---

## Configuration changes

`config-master.json`

- `master.status`: `NOT_IMPLEMENTED` → `IMPLEMENTED`
- `master.entry_point_relative_path`: `py scripts/master.py`
- `discovery.scripts.exclude_files`: added `ponchador.py`, since the subsystem is
  declared `not_selected_through_browser` and must not appear as a selectable
  program

`config-ponchador.json`

- `program.status`: `NOT_IMPLEMENTED` → `IMPLEMENTED`
- `program.entry_point_relative_path`: `py scripts/ponchador.py`
- `paths.gaspar_relative.ponchador_program`: `ponchador.py` →
  `py scripts/ponchador.py`
- `security_monitor.interval_seconds`: `900`, with the reason recorded

---

## Verification

- `gaspar_validate.py`: **Errors 0, Warnings 0**. The two 0.2 warnings were
  exactly these missing entry points.
- All three automatic rules fire with correct values and red formatting.
- `OUT` with no `IN` marks `MASTER IN 1 = MISSING`, as the original did.
- Punches beyond two periods are logged as `EXTRA MASTER IN` / `EXTRA MASTER OUT`
  with `NO NEW SLOT`, never dropped.
- Six concurrent punch processes: workbook intact, no lost events.
- `--dry-run` leaves the workbook byte-identical.
- A workbook missing a required sheet is refused, with the sheet named.
- MASTER verified through piped input: mode switching, `U`, `MASTER IN`,
  `PONCHADOR`, `Q`.

---

## Still outstanding

- **`undo.py`** was never supplied. The command is wired and reports honestly.
- **`auto_repair`** remains `false` until repair logic exists.
- **The punch workbook is not bundled.** `excels/system/Ponchador.xlsx` is your
  data; Bridge reports it `MISSING` until you place it there.
