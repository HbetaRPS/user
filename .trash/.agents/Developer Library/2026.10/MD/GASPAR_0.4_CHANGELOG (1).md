# GASPAR 0.4 — CHANGELOG

Two defects reported after 0.3, both reproduced before being fixed.

---

## Defect 1 — MASTER only saw one folder

**Reported:** "master no detecta los scripts" / the browser showed nothing.

**Reproduced:** MASTER opened *inside* `py scripts/Active Code`. That folder,
`Experimental Code` and `Legacy Code` contain only a `.gaspar-keep` placeholder,
so the browser correctly printed `(empty)` — while all seven real `.py` files
were sitting in `py scripts/` and `py scripts/utility code/master utility code/`,
unreachable because navigation started below them.

**Root cause:** `current_mode` was initialised to `ACTIVE` and `main()` called
`browse_mode(MODES[current_mode])`. The mode folders were treated as the browser
*boundary* instead of as shortcuts, so anything outside the three of them could
not be reached at all.

**Fix:**

- New `SCRIPTS_ROOT`, taken from `discovery.root` (`py scripts`). The browser is
  rooted there and MASTER now opens on the whole tree (`MODE: PY SCRIPTS`).
- `browse_mode()` keeps `SCRIPTS_ROOT` at the bottom of the folder stack, so
  `BACK` out of a mode folder returns to the full tree instead of leaving the
  browser.
- `ACTIVE` / `EXP` / `LEGACY` still work, but only as jumps to a particular
  folder: they rebuild the stack as `[SCRIPTS_ROOT, mode folder]`.
- New `ROOT` / `SCRIPTS` / `PY` / `TREE` — return to the full tree.
- New `ALL` / `TODOS` / `FIND` — list every script beneath the current folder at
  **any** depth, printed as paths relative to `py scripts` so two scripts with
  the same name stay distinguishable. Results are deduplicated by resolved path.
- Directory rows now show how much is inside, e.g. `[DIR] utility code/ (4 scripts)`,
  so an empty folder is visibly empty rather than looking like a failure.
- `__pycache__` and dot-folders are skipped by `_is_excluded_dir()`.
- Both new command sets are documented in the shortcut panel and in `HELP`;
  the mode list now prints the folder each mode points at.
- `main()` no longer aborts when `modes.mode_folders` is empty — it requires the
  scripts root to exist, which is what the browser actually depends on.

**Declared in `config-master.json` → `browser`:**
`root_relative_to_gaspar`, `start_at_scripts_root`, `root_command`,
`recursive_listing_command`, `mode_folders_are_shortcuts_not_boundaries`.

**Verified:** default view lists the four folders; `ALL` lists all four
selectable scripts by relative path; `active` jumps; `back` returns to root;
`root` works; entering `utility code` → `master utility code` shows its scripts.

---

## Defect 2 — "PONCHADOR: MISSING"

**Reported:** MASTER "marca ponchador como missing".

**Root cause:** not a defect in Ponchador — a defect in my wording. Ponchador
was loaded and running. `MISSING` was the status of the **workbook resource**
(`excels/system/Ponchador.xlsx`, which is intentionally not shipped), but the
header printed a bare `PONCHADOR: MISSING`, which reads as "the program is
missing".

**Fix:** Ponchador now owns a single `workbook_status_text()` that names what is
missing and what to do about it, and MASTER, `describe()` and rejected punch
commands all use it:

```
PONCHADOR: activo — libro de ponches no encontrado —
           coloque Ponchador.xlsx en .../excels/system/Ponchador.xlsx
```

`describe()` also separates `PROGRAMA : activo` from `LIBRO : ...`.

---

## Defect 3 (raised in the same message) — cache files inside `py scripts`

**Reported:** `Gaspar\py scripts\__pycache__\ponchador.cpython-313.pyc` should
live under `Gaspar\system logs`.

**Fix:** both entry points (`master.py`, `ponchador.py`) set
`sys.pycache_prefix` and `PYTHONPYCACHEPREFIX` to
`system logs/temp files/python cache` **before the first Gaspar import** — the
redirect is useless if a Gaspar module is imported first, so that ordering is
load-bearing and commented as such. The environment variable is set too, so
child programs launched by MASTER inherit it.

Existing `__pycache__` folders and `.pyc` files were deleted from `py scripts`.

`system logs/temp files` is already in `index.exclude_paths`, so the redirected
cache cannot feed the index observation loop.

**Declared in `config-master.json` → `execution`:**
`pycache_folder_relative_to_gaspar`, `redirect_python_cache`.

**Verified:** after running MASTER, `find "py scripts" -name "*.pyc"` returns
nothing and the cache appears under `system logs/temp files/python cache`.

---

## Regression checks re-run

| Check | Result |
|---|---|
| `gaspar_validate.py` | Errors 0, Warnings 0 (17 JSON documents) |
| `gaspar_index_updater.py refresh` | ok — Python scripts 6, Config JSONs 17 |
| `gaspar_json_updater.py --apply` twice | 6 changes, then **0** — loop still converges |
| `py scripts` free of `.pyc` after a run | yes |

## Still outstanding by design

- `undo.py` was never supplied, so `U` reports honestly instead of guessing.
- `Ponchador.xlsx` is not bundled — it is your data. MASTER now says so clearly.

---

## Defect 4 — infinite redraw loop on closed input (found while testing with a real workbook)

**Found by:** running MASTER with piped input to verify the punch flow. MASTER
never exited; it spun at full CPU redrawing the browser.

**Root cause:** two loops, each correct on its own, forming one that never ends.
`browse_mode()` caught `EOFError` at its prompt and `return`ed; `main()` wrapped
the call in `while True` and immediately re-entered the browser. EOF means there
is no further input, ever, so returning to a caller that reads again can only
loop. `BACK` at the root had the same shape: it left the browser, and `main()`
put the user straight back in it.

**Fix:**

- One `_read_line()` reader used by every prompt in MASTER. EOF raises
  `SystemExit`, so a closed stdin quits once, cleanly, from anywhere — including
  the `Press ENTER to continue` pauses, which previously would have raised an
  uncaught `EOFError` traceback.
- `CTRL+C` at the browser prompt now cancels the line and redraws instead of
  unwinding the browser.
- `BACK` at the root stays at the root: there is nowhere further back.
- `main()` calls `browse_mode()` once. The browser owns the session and is left
  only by `QUIT` or EOF.

**Verified:** `printf 'ponchador\nq\n' | python master.py` and a piped input
that ends without `q` both exit with code 0 instead of hanging.

---

## Connecting the workbook — verified end to end

With `Ponchador.xlsx` placed at `excels/system/Ponchador.xlsx`:

- `gaspar_bridge_manager.py status` → `ponchador_memory: OK`
- `ponchador.py in` / `out` / `today` wrote row `2026-09-21` with both times, and
  appended `OPEN SESSION 1` / `CLOSE SESSION 1` to the event sheet
- MASTER's header changed to `PONCHADOR: running`

Bridge resolves `gaspar_relative` paths only, so the workbook must live inside
the Gaspar tree. That is deliberate: the 0.1 defect was exactly a workbook
addressed by an absolute path on one machine.

---

## Hardening — the launcher no longer hard-codes its own filename

`EXCLUDED_FILES.add("master.py")` hid the launcher from its own program list by
literal name. Renaming the launcher therefore made it appear in its own browser,
selectable and re-launchable. It now excludes itself by `MASTER_FILE.name`, and
the "must live inside Gaspar" startup error prints the real filename.

After this change, renaming the launcher needs only two declarations updated in
`config-master.json` (`master.entry_point` and `master.entry_point_relative_path`),
and `gaspar_validate.py` reports an ERROR if you forget. Verified by actually
renaming the file to `gaspar.py`: the launcher started, did not list itself, the
validator flagged the stale entry_point, and after updating the two keys the
validator returned to Errors 0 with the reconcile loop still converging to 0.
