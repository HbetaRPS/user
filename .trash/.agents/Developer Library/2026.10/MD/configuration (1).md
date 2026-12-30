# Configuration Reference

The shared resolver uses one canonical set: `config/pipeline.toml`, `config/classifier.toml`, root `matcher.toml`, root `format.toml`, and `config/<Bitacora stem>/<Bitacora stem>_cleaner.toml`. Relative paths resolve from the project root. Existing nested classifier, matcher, and format files are retained as legacy examples and are not fallback sources.

`config/pipeline.toml` must explicitly set each stage to `enabled` or the string `null`. A null stage is skipped without invoking its worker or touching its workbooks. Missing or malformed configuration is an error, never a null stage.

## Classifier

`config/classifier.toml` contains source/output paths and worksheet-to-filename mappings. Relative data paths resolve from the project root. The shipped Universe path targets the existing Downloader layout.

## Cleaner

`config/<Bitacora stem>/<Bitacora stem>_cleaner.toml` supports `retain_columns`, `exclude_columns`, `hide_columns`, and `[[replace]]`. Empty arrays mean no changes. Replacements require a nonempty literal `find`, literal `with`, explicit exact `columns` scope, and optional `case_sensitive` (default true). Formulas are not changed. A legacy flat config path is accepted only when the nested path is absent; differing copies cause an explicit conflict error.

## Matcher

The project-root `matcher.toml` is the sole Matcher config. `reference.path` is relative to the project root unless absolute. `reference.worksheet` and reference column labels are placeholders until the real schema is confirmed. `search.columns` is global; `mappings` vary by bitacora. The Excel adapter opens references read-only and implements the `ReferenceDatabase` interface for a future SQLite adapter. The distributed pipeline explicitly leaves Matcher null until matching extraction, mappings, and write policy are approved.

## Formatter

The project-root `format.toml` controls presentation. Received Time descending places invalid or blank dates last.
