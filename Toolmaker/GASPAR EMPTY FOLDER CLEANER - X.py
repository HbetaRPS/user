# === GASPAR EMPTY FOLDER CLEANER ===
# VERSION: 2.1.3
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PYTHON: 3.13+
# DESCRIPTION: Empty folder cleaner, name limiter, tree collapse,
# folder flatten, recoverable quarantine, restoration and safe purge.

from __future__ import annotations

import os
import sys
import json
import time
import stat
import shutil
import queue
import threading
import traceback

from pathlib import Path
from datetime import datetime
from typing import Any, Callable

APP_NAME = "GASPAR EMPTY FOLDER CLEANER"
APP_VERSION = "2.1.3"

MANIFEST_NAME = "QUARANTINE_MANIFEST.json"
JOURNAL_NAME = "QUARANTINE_JOURNAL.jsonl"
REPORT_NAME = "QUARANTINE_REPORT.txt"
ITEMS_NAME = "ITEMS"

DEFAULT_NAME_LIMIT = 120
MAX_WINDOWS_COMPONENT = 255
SAFE_WINDOWS_PATH = 240
CHECKPOINT_EVENTS = 32

REPARSE_ATTRIBUTE = getattr(
    stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400
)

ProgressCallback = Callable[[str], None]


# === GENERAL UTILITIES ===

def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def emit(callback, message: str) -> None:
    if callback:
        callback(message)


def absolute_path(value: str | Path) -> Path:
    return Path(os.path.abspath(os.fspath(value)))


def path_exists(path: Path) -> bool:
    return os.path.lexists(os.fspath(path))


def check_cancel(cancel: threading.Event | None) -> None:
    if cancel and cancel.is_set():
        raise InterruptedError(
            "OPERATION CANCELLED SAFELY BETWEEN FILESYSTEM OPERATIONS."
        )


def is_reparse_point(path: Path) -> bool:
    try:
        info = os.lstat(path)
        return bool(
            getattr(info, "st_file_attributes", 0)
            & REPARSE_ATTRIBUTE
        )
    except OSError:
        return True


def is_safe_directory(path: Path) -> bool:
    try:
        return (
            not is_reparse_point(path)
            and path.is_dir()
        )
    except OSError:
        return False


def ensure_root(value: str | Path) -> Path:
    root = absolute_path(value)

    if not path_exists(root):
        raise FileNotFoundError(
            f"ROOT DIRECTORY DOES NOT EXIST: {root}"
        )

    if not is_safe_directory(root):
        raise ValueError(
            "SELECTED ROOT IS NOT A REGULAR DIRECTORY "
            "OR IS A REPARSE POINT."
        )

    return root


def relative_path(root: Path, target: Path) -> str:
    return target.relative_to(root).as_posix()


def validate_relative_path(value: str) -> Path:
    candidate = Path(value)

    if candidate.is_absolute():
        raise ValueError("ABSOLUTE MANIFEST PATH IS NOT ALLOWED.")

    if (
        not candidate.parts
        or any(part in ("", ".", "..") for part in candidate.parts)
    ):
        raise ValueError("UNSAFE RELATIVE PATH IN MANIFEST.")

    return candidate


def ensure_no_reparse_components(
    root: Path,
    target: Path
) -> None:
    root = absolute_path(root)
    target = absolute_path(target)

    try:
        relative = target.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            "TARGET ESCAPES THE SELECTED ROOT."
        ) from exc

    if is_reparse_point(root):
        raise ValueError("ROOT IS A REPARSE POINT.")

    current = root

    for part in relative.parts:
        current /= part

        if path_exists(current) and is_reparse_point(current):
            raise ValueError(
                f"REPARSE POINT DETECTED: {current}"
            )


def write_json_atomic(
    path: Path,
    data: dict[str, Any]
) -> None:
    temporary = path.with_name(path.name + ".tmp")

    with temporary.open(
        "w", encoding="utf-8", newline="\n"
    ) as handle:
        json.dump(
            data,
            handle,
            indent=2,
            ensure_ascii=False
        )
        handle.flush()
        os.fsync(handle.fileno())

    os.replace(temporary, path)


def append_text(path: Path, lines: list[str]) -> None:
    with path.open(
        "a", encoding="utf-8", newline="\n"
    ) as handle:
        for line in lines:
            handle.write(line.rstrip() + "\n")


def directory_signature(
    path: Path
) -> tuple[int, int, int, int] | None:
    try:
        info = os.stat(path, follow_symlinks=False)

        return (
            int(getattr(info, "st_dev", 0)),
            int(getattr(info, "st_ino", 0)),
            int(getattr(
                info,
                "st_mtime_ns",
                int(info.st_mtime * 1_000_000_000)
            )),
            int(info.st_mode),
        )

    except OSError:
        return None


def utf16_units(value: str) -> int:
    return len(
        value.encode("utf-16-le", errors="surrogatepass")
    ) // 2


def truncate_utf16(value: str, limit: int) -> str:
    result = []
    used = 0

    for character in value:
        units = utf16_units(character)

        if used + units > limit:
            break

        result.append(character)
        used += units

    return "".join(result)


def path_length_issue(path: Path) -> str | None:
    absolute = os.path.abspath(os.fspath(path))
    name = path.name

    if os.name == "nt":
        if utf16_units(name) > MAX_WINDOWS_COMPONENT:
            return "COMPONENT_TOO_LONG"

        if utf16_units(absolute) >= SAFE_WINDOWS_PATH:
            return "PATH_TOO_LONG"

    else:
        try:
            parent = (
                path.parent
                if path.parent.exists()
                else Path(path.anchor)
            )

            component_limit = os.pathconf(
                parent, "PC_NAME_MAX"
            )

            if utf16_units(name) > component_limit:
                return "COMPONENT_TOO_LONG"

        except (OSError, ValueError):
            pass

    return None


def path_is_within(root: Path, target: Path) -> bool:
    try:
        absolute_path(target).relative_to(
            absolute_path(root)
        )
        return True
    except ValueError:
        return False


# === QUARANTINE LOCATIONS ===

def quarantine_location(root: Path) -> Path:
    return root.parent / (
        f".{root.name}.GASPAR_QUARANTINE"
    )


def manifest_location(root: Path) -> Path:
    return quarantine_location(root) / MANIFEST_NAME


def journal_location(root: Path) -> Path:
    return quarantine_location(root) / JOURNAL_NAME


# === DIRECTORY SNAPSHOT ===

def build_directory_snapshot(
    root: Path,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> tuple[dict[Path, dict[str, Any]], list[str]]:

    root = ensure_root(root)

    nodes: dict[Path, dict[str, Any]] = {}
    errors: list[str] = []

    stack: list[tuple[Path, bool]] = [
        (root, False)
    ]

    directories = 0
    entries_seen = 0

    while stack:
        check_cancel(cancel)

        current, expanded = stack.pop()

        if not expanded:

            if not is_safe_directory(current):
                nodes[current] = {
                    "empty": False,
                    "children": [],
                    "blocked": True,
                }
                continue

            try:
                with os.scandir(current) as iterator:
                    entries = list(iterator)

            except OSError as exc:
                nodes[current] = {
                    "empty": False,
                    "children": [],
                    "blocked": True,
                }
                errors.append(f"{current}: {exc}")
                continue

            children: list[Path] = []
            blocked = False

            for entry in entries:
                entries_seen += 1
                child = Path(entry.path)

                try:
                    if (
                        entry.is_symlink()
                        or is_reparse_point(child)
                    ):
                        blocked = True

                    elif entry.is_dir(
                        follow_symlinks=False
                    ):
                        children.append(child)

                    else:
                        blocked = True

                except OSError as exc:
                    blocked = True
                    errors.append(f"{child}: {exc}")

            nodes[current] = {
                "empty": False,
                "children": children,
                "blocked": blocked,
                "signature": directory_signature(current),
            }

            stack.append((current, True))

            for child in reversed(children):
                stack.append((child, False))

        else:

            directories += 1

            node = nodes.get(current, {})
            children = node.get("children", [])

            empty = not node.get("blocked", True)

            if empty:
                for child in children:
                    if not nodes.get(
                        child, {}
                    ).get("empty", False):
                        empty = False
                        break

            node["empty"] = empty
            nodes[current] = node

            if directories % 100 == 0:
                emit(
                    callback,
                    f"SCANNING: {directories:,} DIRECTORIES "
                    f"| ENTRIES: {entries_seen:,}"
                )

    emit(
        callback,
        f"SCANNING COMPLETE: {directories:,} DIRECTORIES "
        f"| ENTRIES: {entries_seen:,}"
    )

    return nodes, errors


def maximal_empty_candidates(
    root: Path,
    nodes: dict[Path, dict[str, Any]]
) -> list[Path]:

    candidates = []

    for directory, node in nodes.items():

        if directory == root or not node.get("empty"):
            continue

        parent = directory.parent

        if (
            parent == root
            or not nodes.get(parent, {}).get("empty", False)
        ):
            candidates.append(directory)

    return sorted(
        candidates,
        key=lambda p: (len(p.parts), str(p).casefold())
    )


def scan_empty_trees(
    root: Path,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> tuple[list[Path], list[str], dict[Path, dict[str, Any]]]:

    nodes, errors = build_directory_snapshot(
        root, callback, cancel
    )

    candidates = maximal_empty_candidates(root, nodes)

    emit(
        callback,
        f"EMPTY TREE CANDIDATES: {len(candidates):,}"
    )

    return candidates, errors, nodes


# === FOLDER NAME LIMITER ===

def windows_reserved_name(name: str) -> bool:
    base = name.split(".", 1)[0].upper()

    return (
        base in {"CON", "PRN", "AUX", "NUL"}
        or base in {
            f"COM{i}" for i in range(1, 10)
        }
        or base in {
            f"LPT{i}" for i in range(1, 10)
        }
    )


def folder_name_limiter(
    root: Path,
    apply: bool,
    max_length: int = DEFAULT_NAME_LIMIT,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> list[dict[str, str]]:

    root = ensure_root(root)

    if not 1 <= max_length <= MAX_WINDOWS_COMPONENT:
        raise ValueError(
            "MAX NAME LENGTH MUST BE BETWEEN 1 AND 255."
        )

    directories = []
    errors = []

    stack = [root]
    scanned = 0

    emit(
        callback,
        f"FOLDER NAME LIMITER: SCANNING | MAX: {max_length}"
    )

    while stack:
        check_cancel(cancel)

        current = stack.pop()

        try:
            with os.scandir(current) as iterator:
                children = list(iterator)

        except OSError as exc:
            errors.append({
                "source": str(current),
                "destination": "",
                "status": "SCAN_ERROR",
                "message": str(exc),
            })
            continue

        for entry in children:
            child = Path(entry.path)

            try:
                if (
                    entry.is_symlink()
                    or is_reparse_point(child)
                ):
                    continue

                if entry.is_dir(follow_symlinks=False):
                    directories.append((
                        child,
                        directory_signature(child)
                    ))
                    stack.append(child)

            except OSError as exc:
                errors.append({
                    "source": str(child),
                    "destination": "",
                    "status": "SCAN_ERROR",
                    "message": str(exc),
                })

        scanned += 1

        if scanned % 100 == 0:
            emit(
                callback,
                f"LIMITER SCANNED: {scanned:,}"
            )

    candidates = [
        (path, signature)
        for path, signature in directories
        if utf16_units(path.name) > max_length
    ]

    candidates.sort(
        key=lambda item: len(item[0].parts),
        reverse=True
    )

    proposed: dict[tuple[Path, str], list[Path]] = {}

    for path, _ in candidates:
        new_name = truncate_utf16(
            path.name, max_length
        ).rstrip(" .")

        proposed.setdefault(
            (path.parent, new_name.casefold()), []
        ).append(path)

    results = list(errors)
    renamed = skipped = 0

    for index, (source, signature) in enumerate(
        candidates, 1
    ):
        check_cancel(cancel)

        new_name = truncate_utf16(
            source.name, max_length
        ).rstrip(" .")

        destination = source.with_name(new_name)
        reason = ""

        if not new_name:
            reason = "INVALID_TRUNCATED_NAME"

        elif windows_reserved_name(new_name):
            reason = "RESERVED_WINDOWS_NAME"

        elif len(
            proposed[(source.parent, new_name.casefold())]
        ) > 1:
            reason = "NAME_COLLISION_BETWEEN_CANDIDATES"

        elif path_exists(destination):
            reason = "DESTINATION_ALREADY_EXISTS"

        else:
            reason = path_length_issue(destination) or ""

        if not reason and apply:

            try:
                if not is_safe_directory(source):
                    raise RuntimeError(
                        "SOURCE IS NO LONGER A SAFE DIRECTORY."
                    )

                if (
                    signature
                    and directory_signature(source) != signature
                ):
                    raise RuntimeError(
                        "DIRECTORY CHANGED AFTER SCAN."
                    )

                if path_exists(destination):
                    raise FileExistsError(destination)

                os.rename(source, destination)

                renamed += 1
                status = "RENAMED"
                message = "NAME TRUNCATED"

            except Exception as exc:
                skipped += 1
                status = "SKIPPED"
                message = str(exc)

        elif reason:
            skipped += 1
            status = "SKIPPED"
            message = reason

        else:
            status = "PREVIEW"
            message = "WOULD RENAME"

        results.append({
            "source": str(source),
            "destination": str(destination),
            "status": status,
            "message": message,
        })

        emit(
            callback,
            f"LIMITER {index:,}/{len(candidates):,} "
            f"| RENAMED: {renamed:,} | SKIPPED: {skipped:,}"
        )

    emit(
        callback,
        f"LIMITER COMPLETE | SCANNED: {scanned:,} "
        f"| LONG: {len(candidates):,} "
        f"| RENAMED: {renamed:,} | SKIPPED: {skipped:,}"
    )

    return results
# === TREE COLLAPSE ===

def inspect_chain(
    start: Path,
    root: Path
) -> dict[str, Any] | None:

    if start == root or not is_safe_directory(start):
        return None

    chain = []
    current = start

    while True:

        if not is_safe_directory(current):
            return None

        try:
            with os.scandir(current) as iterator:
                entries = list(iterator)

        except OSError:
            return None

        if len(entries) != 1:
            break

        entry = entries[0]
        child = Path(entry.path)

        try:
            if (
                entry.is_symlink()
                or is_reparse_point(child)
                or not entry.is_dir(follow_symlinks=False)
            ):
                break

        except OSError:
            break

        chain.append(current)
        current = child

    if not chain:
        return None

    names = [p.name for p in chain] + [current.name]

    destination = start.parent / " - ".join(names)

    if destination == current:
        return None

    return {
        "start": start,
        "terminal": current,
        "ancestors": chain,
        "destination": destination,
    }


def verify_chain(
    plan: dict[str, Any],
    root: Path
) -> bool:

    if not is_safe_directory(root):
        return False

    expected = plan["start"]

    for ancestor in plan["ancestors"]:

        if (
            ancestor != expected
            or not is_safe_directory(ancestor)
        ):
            return False

        try:
            with os.scandir(ancestor) as iterator:
                entries = list(iterator)

            if len(entries) != 1:
                return False

            entry = entries[0]
            child = Path(entry.path)

            if (
                entry.is_symlink()
                or is_reparse_point(child)
                or not entry.is_dir(follow_symlinks=False)
            ):
                return False

            expected = child

        except OSError:
            return False

    return (
        expected == plan["terminal"]
        and is_safe_directory(expected)
    )


def apply_collapse_plan(
    plan: dict[str, Any],
    root: Path
) -> tuple[bool, str]:

    destination = plan["destination"]
    terminal = plan["terminal"]

    if not verify_chain(plan, root):
        return False, "CHAIN_CHANGED_OR_FAILED_VALIDATION"

    if path_exists(destination):
        return False, "DESTINATION_ALREADY_EXISTS"

    issue = path_length_issue(destination)

    if issue:
        return False, issue

    try:
        ensure_no_reparse_components(root, terminal)

        os.rename(terminal, destination)

        removal_errors = []

        for ancestor in reversed(plan["ancestors"]):
            try:
                os.rmdir(ancestor)
            except OSError as exc:
                removal_errors.append(
                    f"{ancestor}: {exc}"
                )

        if removal_errors:
            return True, (
                "MOVED_BUT_PARENT_REMOVAL_INCOMPLETE: "
                + " | ".join(removal_errors)
            )

        return True, "COLLAPSED"

    except OSError as exc:
        return False, f"RENAME_FAILED: {exc}"


def tree_collapse(
    root: Path,
    apply: bool,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> list[dict[str, str]]:

    root = ensure_root(root)
    results = []

    try:
        with os.scandir(root) as iterator:
            initial = [
                Path(entry.path)
                for entry in iterator
                if (
                    not entry.is_symlink()
                    and not is_reparse_point(Path(entry.path))
                    and entry.is_dir(follow_symlinks=False)
                )
            ]

    except OSError as exc:
        raise OSError(
            f"CANNOT READ SELECTED ROOT: {exc}"
        ) from exc

    stack = list(reversed(initial))
    examined = processed = 0

    while stack:
        check_cancel(cancel)

        current = stack.pop()

        if not is_safe_directory(current):
            continue

        examined += 1

        plan = inspect_chain(current, root)
        active = current

        if plan:

            processed += 1
            destination = plan["destination"]

            if apply:
                success, message = apply_collapse_plan(
                    plan, root
                )

                if success:
                    active = destination

            else:
                issue = path_length_issue(destination)

                success = (
                    not issue
                    and not path_exists(destination)
                )

                message = (
                    issue
                    or (
                        "PREVIEW_ONLY"
                        if success
                        else "DESTINATION_ALREADY_EXISTS"
                    )
                )

            results.append({
                "source": str(plan["start"]),
                "terminal": str(plan["terminal"]),
                "destination": str(destination),
                "status": (
                    "APPLIED" if apply and success
                    else "PREVIEW" if not apply and success
                    else "SKIPPED"
                ),
                "message": message,
            })

            emit(
                callback,
                f"TREE COLLAPSE {processed:,} "
                f"| {message}"
            )

            if not success:
                continue

        try:
            with os.scandir(active) as iterator:
                children = [
                    Path(entry.path)
                    for entry in iterator
                    if (
                        not entry.is_symlink()
                        and not is_reparse_point(Path(entry.path))
                        and entry.is_dir(follow_symlinks=False)
                    )
                ]

            stack.extend(reversed(children))

        except OSError as exc:
            results.append({
                "source": str(active),
                "terminal": "",
                "destination": "",
                "status": "ERROR",
                "message": str(exc),
            })

        if examined % 100 == 0:
            emit(
                callback,
                f"TREE COLLAPSE SCANNED: {examined:,} "
                f"| CHAINS: {processed:,}"
            )

    if apply:
        log_path = root.parent / (
            f"{root.name}.TREE_COLLAPSE_LOG.txt"
        )

        lines = [
            f"{APP_NAME} TREE COLLAPSE LOG",
            f"TIMESTAMP: {timestamp()}",
            f"ROOT: {root}",
            f"RESULTS: {len(results)}",
            "",
        ]

        for item in results:
            lines.append(
                f"[{item['status']}] "
                f"{item['source']} -> "
                f"{item['destination']} | "
                f"{item['message']}"
            )

        append_text(log_path, lines)

        emit(callback, f"TREE COLLAPSE LOG: {log_path}")

    return results


# === FOLDER FLATTEN ===

def collect_flatten_candidates(
    root: Path,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> tuple[list[Path], list[str]]:

    root = ensure_root(root)

    candidates = []
    errors = []

    stack = []

    try:
        with os.scandir(root) as iterator:
            for entry in iterator:

                child = Path(entry.path)

                try:
                    if (
                        not entry.is_symlink()
                        and not is_reparse_point(child)
                        and entry.is_dir(follow_symlinks=False)
                    ):
                        stack.append(child)

                except OSError as exc:
                    errors.append(f"{child}: {exc}")

    except OSError as exc:
        raise OSError(
            f"CANNOT READ ROOT: {exc}"
        ) from exc

    examined = 0

    while stack:
        check_cancel(cancel)

        current = stack.pop()

        if not is_safe_directory(current):
            continue

        examined += 1

        candidates.append(current)

        try:
            with os.scandir(current) as iterator:
                children = list(iterator)

        except OSError as exc:
            errors.append(f"{current}: {exc}")
            continue

        for entry in children:
            child = Path(entry.path)

            try:
                if (
                    not entry.is_symlink()
                    and not is_reparse_point(child)
                    and entry.is_dir(follow_symlinks=False)
                ):
                    stack.append(child)

            except OSError as exc:
                errors.append(f"{child}: {exc}")

        if examined % 100 == 0:
            emit(
                callback,
                f"FOLDER FLATTEN SCANNED: {examined:,} "
                f"| FOLDERS: {len(candidates):,}"
            )

    # Deepest folders first. This preserves the parent path
    # while its descendants are moved out of it.
    candidates.sort(
        key=lambda p: (-len(p.parts), str(p).casefold())
    )

    emit(
        callback,
        f"FOLDER FLATTEN SCAN COMPLETE: "
        f"{len(candidates):,} FOLDERS"
    )

    return candidates, errors


def folder_flatten(
    root: Path,
    apply: bool,
    callback: ProgressCallback | None = None,
    cancel: threading.Event | None = None
) -> list[dict[str, str]]:

    root = ensure_root(root)

    candidates, errors = collect_flatten_candidates(
        root, callback, cancel
    )

    results = []

    # Reserve existing root-level names.
    reserved = set()

    with os.scandir(root) as iterator:
        for entry in iterator:
            reserved.add(entry.name.casefold())

    moved = skipped = 0

    for index, source in enumerate(candidates, 1):

        check_cancel(cancel)

        name = source.name
        destination = root / name
        reason = ""

        if not path_is_within(root, source):
            reason = "SOURCE_ESCAPES_ROOT"

        elif source == root:
            reason = "ROOT_PROTECTED"

        elif not is_safe_directory(source):
            reason = "SOURCE_UNSAFE_OR_CHANGED"

        elif name.casefold() in reserved:
            reason = "ROOT_NAME_COLLISION"

        else:
            reason = path_length_issue(destination) or ""

        if not reason and apply:

            try:
                ensure_no_reparse_components(
                    root, source
                )

                if path_exists(destination):
                    raise FileExistsError(
                        "DESTINATION_ALREADY_EXISTS"
                    )

                # Revalidate source immediately before move.
                if not is_safe_directory(source):
                    raise RuntimeError(
                        "SOURCE CHANGED BEFORE MOVE."
                    )

                os.rename(source, destination)

                if (
                    not is_safe_directory(destination)
                    or path_exists(source)
                ):
                    raise RuntimeError(
                        "MOVE RESULT COULD NOT BE VERIFIED."
                    )

                moved += 1
                reserved.add(name.casefold())

                status = "MOVED"
                message = "MOVED_TO_SELECTED_ROOT"

            except Exception as exc:
                skipped += 1
                status = "SKIPPED"
                message = str(exc)

        elif reason:

            skipped += 1
            status = "SKIPPED"
            message = reason

        else:

            status = "PREVIEW"
            message = "WOULD_MOVE_TO_ROOT"

            # Reserve the planned name so that preview
            # also detects collisions between candidates.
            reserved.add(name.casefold())

        results.append({
            "source": str(source),
            "destination": str(destination),
            "status": status,
            "message": message,
        })

        emit(
            callback,
            f"FOLDER FLATTEN {index:,}/{len(candidates):,} "
            f"| MOVED: {moved:,} | SKIPPED: {skipped:,}"
        )

    if apply:
        log_path = root.parent / (
            f"{root.name}.FOLDER_FLATTEN_LOG.txt"
        )

        lines = [
            f"{APP_NAME} FOLDER FLATTEN LOG",
            f"VERSION: {APP_VERSION}",
            f"TIMESTAMP: {timestamp()}",
            f"ROOT: {root}",
            f"MOVED: {moved}",
            f"SKIPPED: {skipped}",
            "",
        ]

        for item in results:
            lines.append(
                f"[{item['status']}] "
                f"{item['source']} -> "
                f"{item['destination']} | "
                f"{item['message']}"
            )

        lines.extend(["", "SCAN ERRORS:", *errors])

        append_text(log_path, lines)

        emit(callback, f"FLATTEN LOG: {log_path}")

    return results


# === MANIFEST / JOURNAL ===

def new_manifest(root: Path) -> dict[str, Any]:
    return {
        "format_version": 1,
        "application": APP_NAME,
        "application_version": APP_VERSION,
        "created": timestamp(),
        "updated": timestamp(),
        "original_root": str(root),
        "items": [],
    }


def append_journal(
    qroot: Path,
    event: dict[str, Any],
    durable: bool = False
) -> None:

    path = qroot / JOURNAL_NAME

    with path.open(
        "a", encoding="utf-8", newline="\n"
    ) as handle:

        handle.write(
            json.dumps(event, ensure_ascii=False) + "\n"
        )

        handle.flush()

        if durable:
            os.fsync(handle.fileno())


def save_manifest(
    qroot: Path,
    manifest: dict[str, Any]
) -> None:

    manifest["updated"] = timestamp()

    write_json_atomic(
        qroot / MANIFEST_NAME,
        manifest
    )


def checkpoint_manifest(
    qroot: Path,
    manifest: dict[str, Any]
) -> None:

    save_manifest(qroot, manifest)

    journal = qroot / JOURNAL_NAME

    if journal.exists():
        with journal.open(
            "w", encoding="utf-8", newline="\n"
        ) as handle:
            handle.flush()
            os.fsync(handle.fileno())


def record_item_change(
    qroot: Path,
    item: dict[str, Any],
    changes: dict[str, Any],
    durable: bool = False
) -> None:

    item.update(changes)

    append_journal(
        qroot,
        {
            "id": item["id"],
            "changes": changes,
            "time": timestamp(),
        },
        durable=durable
    )


def create_quarantine(root: Path) -> Path:

    qroot = quarantine_location(root)

    if path_exists(qroot):
        raise FileExistsError(
            f"QUARANTINE ALREADY EXISTS: {qroot}"
        )

    qroot.mkdir(parents=False)
    (qroot / ITEMS_NAME).mkdir()

    return qroot


def reconcile_manifest(
    root: Path,
    qroot: Path,
    manifest: dict[str, Any]
) -> None:

    changed = False
    items_root = qroot / ITEMS_NAME

    for item in manifest.get("items", []):

        status = item.get("status")

        if status not in {
            "PLANNED",
            "RESTORE_PLANNED",
            "PURGE_PLANNED",
        }:
            continue

        try:
            rel = validate_relative_path(
                item["relative_path"]
            )

            quarantine_item = items_root / rel
            original_item = root / rel

            if status == "PLANNED":

                if (
                    path_exists(quarantine_item)
                    and not path_exists(original_item)
                ):
                    item["status"] = "MOVED"
                    item["message"] = (
                        "RECOVERED_AFTER_INTERRUPTED_MOVE"
                    )

                elif (
                    path_exists(original_item)
                    and not path_exists(quarantine_item)
                ):
                    item["status"] = "SKIPPED"
                    item["message"] = "MOVE_DID_NOT_OCCUR"

                else:
                    item["status"] = "RECOVERY_REVIEW"
                    item["message"] = (
                        "AMBIGUOUS_MOVE_STATE"
                    )

            elif status == "RESTORE_PLANNED":

                if (
                    path_exists(original_item)
                    and not path_exists(quarantine_item)
                ):
                    item["status"] = "RESTORED"
                    item["message"] = (
                        "RESTORE_RECOVERED_AFTER_INTERRUPTION"
                    )

                else:
                    item["status"] = "MOVED"
                    item["message"] = "RESTORE_NOT_CONFIRMED"

            elif status == "PURGE_PLANNED":

                if not path_exists(quarantine_item):
                    item["status"] = "PERMANENTLY_DELETED"
                    item["message"] = (
                        "PURGE_RECOVERED_AFTER_INTERRUPTION"
                    )

                else:
                    item["status"] = "MOVED"
                    item["message"] = "PURGE_NOT_CONFIRMED"

            changed = True

        except Exception as exc:
            item["status"] = "RECOVERY_REVIEW"
            item["message"] = str(exc)
            changed = True

    if changed:
        checkpoint_manifest(qroot, manifest)


def load_manifest(
    root: Path
) -> tuple[Path, dict[str, Any]]:

    qroot = quarantine_location(root)
    manifest_path = qroot / MANIFEST_NAME

    if not is_safe_directory(qroot):
        raise FileNotFoundError(
            "QUARANTINE DIRECTORY NOT FOUND OR UNSAFE."
        )

    if (
        not manifest_path.is_file()
        or is_reparse_point(manifest_path)
    ):
        raise FileNotFoundError(
            "VALID QUARANTINE MANIFEST NOT FOUND."
        )

    with manifest_path.open(
        "r", encoding="utf-8"
    ) as handle:
        manifest = json.load(handle)

    if absolute_path(
        manifest.get("original_root", "")
    ) != root:
        raise ValueError(
            "MANIFEST ROOT DOES NOT MATCH SELECTED ROOT."
        )

    if manifest.get("format_version") != 1:
        raise ValueError(
            "UNSUPPORTED MANIFEST VERSION."
        )

    by_id = {
        item.get("id"): item
        for item in manifest.get("items", [])
    }

    journal = qroot / JOURNAL_NAME

    if journal.is_file() and not is_reparse_point(journal):

        with journal.open(
            "r", encoding="utf-8"
        ) as handle:

            lines = handle.readlines()

        for line_number, line in enumerate(lines, 1):

            if not line.strip():
                continue

            try:
                event = json.loads(line)

                item_id = event.get("id")
                item_data = event.get("item")

                if (
                    item_id not in by_id
                    and isinstance(item_data, dict)
                ):
                    manifest.setdefault(
                        "items", []
                    ).append(item_data)

                    by_id[item_id] = item_data

                if item_id in by_id:
                    by_id[item_id].update(
                        event.get("changes", {})
                    )

            except (json.JSONDecodeError, TypeError):

                if line_number == len(lines):
                    break

                raise ValueError(
                    f"CORRUPT JOURNAL RECORD: {line_number}"
                )

    reconcile_manifest(root, qroot, manifest)

    return qroot, manifest
# === CANDIDATE VALIDATION ===

def validate_empty_candidate(
    root: Path,
    candidate: Path,
    expected_signature,
    callback=None,
    cancel=None
) -> tuple[bool, str]:

    if (
        not path_is_within(root, candidate)
        or candidate == root
    ):
        return False, "CANDIDATE_ESCAPES_ROOT"

    if not is_safe_directory(candidate):
        return False, "NOT_A_SAFE_DIRECTORY"

    if (
        expected_signature
        and directory_signature(candidate) != expected_signature
    ):
        return False, "CANDIDATE_CHANGED_AFTER_SCAN"

    stack = [candidate]
    checked = 0

    while stack:
        check_cancel(cancel)

        current = stack.pop()

        if not is_safe_directory(current):
            return False, "UNSAFE_DIRECTORY"

        try:
            with os.scandir(current) as iterator:
                entries = list(iterator)

        except OSError as exc:
            return False, f"VALIDATION_ERROR: {exc}"

        checked += 1

        for entry in entries:
            child = Path(entry.path)

            try:
                if (
                    entry.is_symlink()
                    or is_reparse_point(child)
                ):
                    return False, "BLOCKED_REPARSE_POINT"

                if entry.is_dir(follow_symlinks=False):
                    stack.append(child)

                else:
                    return False, "CONTENT_APPEARED"

            except OSError as exc:
                return False, f"VALIDATION_ERROR: {exc}"

        if checked % 25 == 0:
            emit(
                callback,
                f"VALIDATING EMPTY TREE: {checked:,} DIRECTORIES"
            )

    return True, f"VALIDATED_EMPTY_TREE: {checked:,}"


# === QUARANTINE ===

def quarantine_directories(
    root: Path,
    callback=None,
    cancel=None
) -> dict[str, Any]:

    root = ensure_root(root)

    candidates, errors, nodes = scan_empty_trees(
        root, callback, cancel
    )

    if not candidates:
        return {
            "moved": 0,
            "skipped": 0,
            "errors": errors,
            "quarantine": None,
        }

    qroot = create_quarantine(root)
    items_root = qroot / ITEMS_NAME
    manifest = new_manifest(root)

    moved = skipped = 0

    for index, source in enumerate(candidates, 1):

        check_cancel(cancel)

        emit(
            callback,
            f"QUARANTINE {index:,}/{len(candidates):,}: {source}"
        )

        item = None

        try:
            ensure_no_reparse_components(root, source)

            rel = validate_relative_path(
                relative_path(root, source)
            )

            destination = items_root / rel

            issue = path_length_issue(destination)

            if issue:
                raise OSError(
                    f"{issue}: {destination}"
                )

            destination.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            if path_exists(destination):
                raise FileExistsError(
                    "QUARANTINE DESTINATION EXISTS."
                )

            item = {
                "id": index,
                "relative_path": rel.as_posix(),
                "source": str(source),
                "destination": str(destination),
                "status": "PLANNED",
                "created": timestamp(),
                "message": "MOVE_INTENT_DURABLE",
                "signature": list(
                    nodes.get(source, {}).get("signature") or []
                ),
            }

            manifest["items"].append(item)

            # Store the complete item and durable intent
            # before moving anything.
            append_journal(
                qroot,
                {
                    "id": index,
                    "item": item,
                    "changes": {
                        "status": "PLANNED",
                        "message": "MOVE_INTENT_DURABLE",
                    },
                    "time": timestamp(),
                },
                durable=True
            )

            valid, reason = validate_empty_candidate(
                root,
                source,
                nodes.get(source, {}).get("signature"),
                callback,
                cancel
            )

            if not valid:
                record_item_change(
                    qroot,
                    item,
                    {
                        "status": "SKIPPED",
                        "message": reason,
                    }
                )

                skipped += 1
                continue

            if path_exists(destination):
                record_item_change(
                    qroot,
                    item,
                    {
                        "status": "SKIPPED",
                        "message": "DESTINATION_EXISTS",
                    }
                )

                skipped += 1
                continue

            check_cancel(cancel)

            emit(
                callback,
                f"MOVING TO QUARANTINE: {source}"
            )

            os.rename(source, destination)

            if (
                not is_safe_directory(destination)
                or path_exists(source)
            ):
                raise RuntimeError(
                    "MOVE RESULT COULD NOT BE VERIFIED."
                )

            record_item_change(
                qroot,
                item,
                {
                    "status": "MOVED",
                    "message": "MOVED_AND_VERIFIED",
                }
            )

            moved += 1

        except InterruptedError:
            raise

        except Exception as exc:

            errors.append(f"{source}: {exc}")
            skipped += 1

            if item is not None:
                try:
                    record_item_change(
                        qroot,
                        item,
                        {
                            "status": "ERROR",
                            "message": str(exc),
                        }
                    )
                except OSError:
                    pass

        if index % CHECKPOINT_EVENTS == 0:
            checkpoint_manifest(qroot, manifest)

        emit(
            callback,
            f"QUARANTINE {index:,}/{len(candidates):,} "
            f"| MOVED: {moved:,} "
            f"| SKIPPED: {skipped:,}"
        )

    checkpoint_manifest(qroot, manifest)

    report = [
        f"{APP_NAME} - QUARANTINE REPORT",
        f"VERSION: {APP_VERSION}",
        f"TIMESTAMP: {timestamp()}",
        f"ORIGINAL ROOT: {root}",
        f"QUARANTINE: {qroot}",
        f"MOVED: {moved}",
        f"SKIPPED: {skipped}",
        "",
    ]

    for item in manifest["items"]:
        report.append(
            f"[{item['status']}] "
            f"{item['source']} | "
            f"{item['destination']} | "
            f"{item['message']}"
        )

    if errors:
        report.extend(["", "ERRORS:", *errors])

    append_text(qroot / REPORT_NAME, report)

    return {
        "moved": moved,
        "skipped": skipped,
        "errors": errors,
        "quarantine": qroot,
    }


# === RESTORE ===

def ensure_restore_parent(
    root: Path,
    destination: Path
) -> None:

    relative = destination.relative_to(root)
    current = root

    for part in relative.parts[:-1]:

        current /= part

        if path_exists(current):

            if not is_safe_directory(current):
                raise ValueError(
                    f"UNSAFE RESTORE PARENT: {current}"
                )

        else:
            current.mkdir()


def restore_quarantine(
    root: Path,
    callback=None,
    cancel=None
) -> dict[str, Any]:

    root = ensure_root(root)

    qroot, manifest = load_manifest(root)
    items_root = qroot / ITEMS_NAME

    restored = 0
    errors = []

    eligible = [
        item
        for item in manifest.get("items", [])
        if item.get("status") in {
            "MOVED",
            "PLANNED",
            "ERROR",
            "RESTORE_ERROR",
            "RESTORE_CONFLICT",
            "RECOVERY_REVIEW",
        }
    ]

    for index, item in enumerate(eligible, 1):

        check_cancel(cancel)

        rel = validate_relative_path(
            item["relative_path"]
        )

        source = items_root / rel
        destination = root / rel

        emit(
            callback,
            f"RESTORE {index:,}/{len(eligible):,}: {rel}"
        )

        try:
            if not path_is_within(items_root, source):
                raise ValueError(
                    "RESTORE SOURCE ESCAPES QUARANTINE."
                )

            if (
                not path_is_within(root, destination)
                or destination == root
            ):
                raise ValueError(
                    "RESTORE DESTINATION ESCAPES ROOT."
                )

            if path_exists(destination):
                record_item_change(
                    qroot,
                    item,
                    {
                        "status": "RESTORE_CONFLICT",
                        "message": (
                            "ORIGINAL DESTINATION EXISTS"
                        ),
                    }
                )

                errors.append(
                    f"RESTORE CONFLICT: {destination}"
                )

                continue

            if not is_safe_directory(source):
                raise FileNotFoundError(
                    f"QUARANTINE SOURCE MISSING: {source}"
                )

            ensure_restore_parent(root, destination)
            ensure_no_reparse_components(root, destination)

            if path_exists(destination):
                raise FileExistsError(destination)

            record_item_change(
                qroot,
                item,
                {
                    "status": "RESTORE_PLANNED",
                    "message": "RESTORE_INTENT_DURABLE",
                },
                durable=True
            )

            check_cancel(cancel)

            os.rename(source, destination)

            if (
                not is_safe_directory(destination)
                or path_exists(source)
            ):
                raise RuntimeError(
                    "RESTORE RESULT COULD NOT BE VERIFIED."
                )

            record_item_change(
                qroot,
                item,
                {
                    "status": "RESTORED",
                    "restored": timestamp(),
                    "message": "RESTORED_AND_VERIFIED",
                }
            )

            restored += 1

        except InterruptedError:
            raise

        except Exception as exc:

            errors.append(f"{rel}: {exc}")

            try:
                record_item_change(
                    qroot,
                    item,
                    {
                        "status": "RESTORE_ERROR",
                        "message": str(exc),
                    }
                )
            except OSError:
                pass

        if index % CHECKPOINT_EVENTS == 0:
            checkpoint_manifest(qroot, manifest)

    checkpoint_manifest(qroot, manifest)

    return {
        "restored": restored,
        "errors": errors,
        "quarantine": qroot,
    }


# === SAFE PURGE ===

def verify_tree_for_purge(
    path: Path,
    callback=None,
    cancel=None
) -> int:

    if not is_safe_directory(path):
        raise ValueError(
            f"UNSAFE PURGE TARGET: {path}"
        )

    stack = [path]
    checked = 0

    while stack:

        check_cancel(cancel)

        current = stack.pop()

        if not is_safe_directory(current):
            raise ValueError(
                f"UNSAFE DIRECTORY: {current}"
            )

        with os.scandir(current) as iterator:
            entries = list(iterator)

        checked += 1

        for entry in entries:

            child = Path(entry.path)

            if (
                entry.is_symlink()
                or is_reparse_point(child)
            ):
                raise ValueError(
                    f"REPARSE POINT FOUND: {child}"
                )

            if entry.is_dir(follow_symlinks=False):
                stack.append(child)

        if checked % 25 == 0:
            emit(
                callback,
                f"PURGE PREFLIGHT: {checked:,} DIRECTORIES"
            )

    return checked


def purge_quarantine(
    root: Path,
    confirmed: bool,
    callback=None,
    cancel=None
) -> dict[str, Any]:

    if not confirmed:
        raise PermissionError(
            "PERMANENT DELETION REQUIRES EXPLICIT CONFIRMATION."
        )

    root = ensure_root(root)

    qroot, manifest = load_manifest(root)
    items_root = qroot / ITEMS_NAME

    if not is_safe_directory(items_root):
        raise ValueError(
            "QUARANTINE ITEMS DIRECTORY IS MISSING OR UNSAFE."
        )

    deleted = 0
    errors = []

    eligible = [
        item
        for item in manifest.get("items", [])
        if item.get("status") in {
            "MOVED",
            "PLANNED",
            "ERROR",
            "RESTORE_CONFLICT",
            "RESTORE_ERROR",
            "RESTORE_MISSING",
            "RECOVERY_REVIEW",
        }
    ]

    for index, item in enumerate(eligible, 1):

        check_cancel(cancel)

        rel = validate_relative_path(
            item["relative_path"]
        )

        target = items_root / rel

        if not path_exists(target):
            continue

        emit(
            callback,
            f"PERMANENT DELETE {index:,}/{len(eligible):,}: "
            f"{target}"
        )

        try:
            if not path_is_within(items_root, target):
                raise ValueError(
                    "PURGE TARGET ESCAPES QUARANTINE."
                )

            if not is_safe_directory(target):
                raise ValueError(
                    f"UNSAFE PURGE TARGET: {target}"
                )

            checked = verify_tree_for_purge(
                target, callback, cancel
            )

            check_cancel(cancel)

            if not is_safe_directory(target):
                raise ValueError(
                    "PURGE TARGET CHANGED DURING VALIDATION."
                )

            record_item_change(
                qroot,
                item,
                {
                    "status": "PURGE_PLANNED",
                    "message": (
                        f"PURGE_INTENT_DURABLE "
                        f"| DIRECTORIES_CHECKED: {checked}"
                    ),
                },
                durable=True
            )

            check_cancel(cancel)

            shutil.rmtree(target)

            if path_exists(target):
                raise RuntimeError(
                    "PURGE RESULT COULD NOT BE VERIFIED."
                )

            record_item_change(
                qroot,
                item,
                {
                    "status": "PERMANENTLY_DELETED",
                    "deleted": timestamp(),
                    "message": "DELETED_AND_VERIFIED",
                }
            )

            deleted += 1

        except InterruptedError:
            raise

        except Exception as exc:

            errors.append(f"{target}: {exc}")

            try:
                record_item_change(
                    qroot,
                    item,
                    {
                        "status": "PURGE_ERROR",
                        "message": str(exc),
                    }
                )
            except OSError:
                pass

        if index % CHECKPOINT_EVENTS == 0:
            checkpoint_manifest(qroot, manifest)

    checkpoint_manifest(qroot, manifest)

    return {
        "deleted": deleted,
        "errors": errors,
        "quarantine": qroot,
    }


# === PREVIEW ===

def create_preview(
    root: Path,
    limiter_enabled: bool,
    max_length: int,
    collapse_enabled: bool,
    flatten_enabled: bool,
    callback=None,
    cancel=None
) -> dict[str, Any]:

    root = ensure_root(root)

    limiter = (
        folder_name_limiter(
            root, False, max_length, callback, cancel
        )
        if limiter_enabled else []
    )

    collapse = (
        tree_collapse(
            root, False, callback, cancel
        )
        if collapse_enabled else []
    )

    flatten = (
        folder_flatten(
            root, False, callback, cancel
        )
        if flatten_enabled else []
    )

    candidates, errors, _ = scan_empty_trees(
        root, callback, cancel
    )

    return {
        "root": root,
        "limiter": limiter,
        "collapse": collapse,
        "flatten": flatten,
        "empty_candidates": candidates,
        "errors": errors,
    }


def format_preview(
    result: dict[str, Any]
) -> list[str]:

    lines = [
        f"{APP_NAME} - PREVIEW",
        f"VERSION: {APP_VERSION}",
        f"TIMESTAMP: {timestamp()}",
        f"ROOT: {result['root']}",
        "",
    ]

    for section, key in (
        ("FOLDER NAME LIMITER", "limiter"),
        ("TREE COLLAPSE", "collapse"),
        ("FOLDER FLATTEN", "flatten"),
    ):

        lines.append(section)

        if result[key]:

            for item in result[key]:
                lines.append(
                    f"[{item['status']}] "
                    f"{item['source']} -> "
                    f"{item['destination']} | "
                    f"{item['message']}"
                )

        else:
            lines.append("DISABLED OR NO OPERATIONS.")

        lines.append("")

    lines.append(
        f"EMPTY TREE CANDIDATES: "
        f"{len(result['empty_candidates']):,}"
    )

    for candidate in result["empty_candidates"]:
        lines.append(f"[EMPTY TREE] {candidate}")

    if result["errors"]:
        lines.extend([
            "",
            "SCAN ERRORS:",
            *result["errors"],
        ])

    lines.extend([
        "",
        "NOTE: PREVIEW DOES NOT MODIFY THE FILESYSTEM.",
        "RESULTS DESCRIBE THE CURRENT DIRECTORY STRUCTURE.",
    ])

    return lines
# === GUI ===

def launch_gui() -> None:

    try:
        import customtkinter as ctk
        from tkinter import filedialog, messagebox

    except ImportError as exc:
        raise RuntimeError(
            "CUSTOMTKINTER IS REQUIRED.\n"
            "INSTALL WITH:\n"
            "py -3.13 -m pip install customtkinter"
        ) from exc

    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    class GasparApp(ctk.CTk):

        def __init__(self):

            super().__init__()

            self.title(
                f"{APP_NAME} | {APP_VERSION}"
            )

            self.geometry("970x800")
            self.minsize(790, 680)

            self.root_value = ctk.StringVar(value="")
            self.mode_value = ctk.StringVar(
                value="PREVIEW"
            )
            self.name_limit_value = ctk.StringVar(
                value=str(DEFAULT_NAME_LIMIT)
            )

            self.limiter_enabled = True
            self.collapse_enabled = False
            self.flatten_enabled = False

            self.events = queue.Queue()
            self.worker = None
            self.cancel_event = threading.Event()

            self.busy = False
            self.started_at = 0.0
            self.phase_text = "IDLE"

            self._build_ui()

            self.after(100, self._process_events)
            self.after(500, self._update_elapsed)

        # === UI CONSTRUCTION ===

        def _build_ui(self):

            self.grid_columnconfigure(0, weight=1)
            self.grid_rowconfigure(5, weight=1)

            header = ctk.CTkFrame(
                self, corner_radius=8
            )

            header.grid(
                row=0,
                column=0,
                padx=16,
                pady=(16, 8),
                sticky="ew"
            )

            header.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                header,
                text=APP_NAME,
                font=("Segoe UI", 18, "bold"),
                text_color="#245A81"
            ).grid(
                row=0,
                column=0,
                padx=16,
                pady=(12, 2),
                sticky="w"
            )

            ctk.CTkLabel(
                header,
                text=f"VERSION {APP_VERSION}  |  GASPAR OS",
                font=("Segoe UI", 10)
            ).grid(
                row=1,
                column=0,
                padx=16,
                pady=(0, 12),
                sticky="w"
            )

            # ROOT

            root_frame = ctk.CTkFrame(
                self, corner_radius=8
            )

            root_frame.grid(
                row=1,
                column=0,
                padx=16,
                pady=8,
                sticky="ew"
            )

            root_frame.grid_columnconfigure(
                0, weight=1
            )

            ctk.CTkLabel(
                root_frame,
                text="SELECTED ROOT",
                font=("Segoe UI", 12, "bold")
            ).grid(
                row=0,
                column=0,
                padx=12,
                pady=(10, 4),
                sticky="w"
            )

            ctk.CTkEntry(
                root_frame,
                textvariable=self.root_value,
                font=("Segoe UI", 11),
                height=34
            ).grid(
                row=1,
                column=0,
                padx=(12, 6),
                pady=(0, 12),
                sticky="ew"
            )

            ctk.CTkButton(
                root_frame,
                text="BROWSE",
                width=110,
                height=34,
                font=("Segoe UI", 11, "bold"),
                command=self._browse
            ).grid(
                row=1,
                column=1,
                padx=(0, 12),
                pady=(0, 12)
            )

            # OPERATION

            options = ctk.CTkFrame(
                self, corner_radius=8
            )

            options.grid(
                row=2,
                column=0,
                padx=16,
                pady=8,
                sticky="ew"
            )

            options.grid_columnconfigure(
                1, weight=1
            )

            ctk.CTkLabel(
                options,
                text="OPERATION",
                font=("Segoe UI", 12, "bold")
            ).grid(
                row=0,
                column=0,
                padx=12,
                pady=10,
                sticky="w"
            )

            self.mode_menu = ctk.CTkOptionMenu(
                options,
                variable=self.mode_value,
                values=[
                    "PREVIEW",
                    "TREE COLLAPSE",
                    "FOLDER FLATTEN",
                    "QUARANTINE",
                    "RESTORE",
                    "PERMANENT DELETE",
                ],
                width=240,
                height=34,
                font=("Segoe UI", 11, "bold"),
                dropdown_font=("Segoe UI", 10)
            )

            self.mode_menu.grid(
                row=0,
                column=1,
                padx=8,
                pady=10,
                sticky="w"
            )

            # LIMITER

            self.limiter_button = ctk.CTkButton(
                options,
                text="FOLDER NAME LIMITER: TRUE",
                width=245,
                height=34,
                font=("Segoe UI", 11, "bold"),
                fg_color="#245A81",
                hover_color="#193F5C",
                command=self._toggle_limiter
            )

            self.limiter_button.grid(
                row=1,
                column=0,
                padx=12,
                pady=(0, 10),
                sticky="w"
            )

            ctk.CTkLabel(
                options,
                text="MAX NAME LENGTH (N)",
                font=("Segoe UI", 10, "bold")
            ).grid(
                row=1,
                column=1,
                padx=8,
                pady=(0, 10),
                sticky="w"
            )

            self.name_limit_entry = ctk.CTkEntry(
                options,
                textvariable=self.name_limit_value,
                width=90,
                height=32,
                font=("Segoe UI", 11)
            )

            self.name_limit_entry.grid(
                row=1,
                column=1,
                padx=(175, 8),
                pady=(0, 10),
                sticky="w"
            )

            # TREE COLLAPSE

            self.collapse_button = ctk.CTkButton(
                options,
                text="TREE COLLAPSE: FALSE",
                width=245,
                height=34,
                font=("Segoe UI", 11, "bold"),
                fg_color="#193F5C",
                hover_color="#245A81",
                command=self._toggle_collapse
            )

            self.collapse_button.grid(
                row=2,
                column=0,
                padx=12,
                pady=(0, 10),
                sticky="w"
            )

            # FOLDER FLATTEN

            self.flatten_button = ctk.CTkButton(
                options,
                text="FOLDER FLATTEN: FALSE",
                width=245,
                height=34,
                font=("Segoe UI", 11, "bold"),
                fg_color="#193F5C",
                hover_color="#245A81",
                command=self._toggle_flatten
            )

            self.flatten_button.grid(
                row=2,
                column=1,
                padx=8,
                pady=(0, 10),
                sticky="w"
            )

            ctk.CTkLabel(
                options,
                text=(
                    "FLATTEN: MOVE SUBFOLDERS INTO ROOT "
                    "| PRESERVE FOLDER CONTENTS"
                ),
                font=("Segoe UI", 9)
            ).grid(
                row=3,
                column=0,
                columnspan=2,
                padx=12,
                pady=(0, 12),
                sticky="w"
            )

            # ACTIONS

            actions = ctk.CTkFrame(
                self, corner_radius=8
            )

            actions.grid(
                row=3,
                column=0,
                padx=16,
                pady=8,
                sticky="ew"
            )

            actions.grid_columnconfigure(
                0, weight=1
            )

            action_row = ctk.CTkFrame(
                actions,
                fg_color="transparent"
            )

            action_row.grid(
                row=0,
                column=0,
                padx=12,
                pady=10,
                sticky="ew"
            )

            action_row.grid_columnconfigure(
                0, weight=1
            )

            self.run_button = ctk.CTkButton(
                action_row,
                text="RUN OPERATION",
                height=40,
                font=("Segoe UI", 13, "bold"),
                fg_color="#245A81",
                hover_color="#193F5C",
                command=self._start
            )

            self.run_button.grid(
                row=0,
                column=0,
                padx=(0, 8),
                sticky="ew"
            )

            self.stop_button = ctk.CTkButton(
                action_row,
                text="STOP SAFELY",
                width=130,
                height=40,
                font=("Segoe UI", 11, "bold"),
                fg_color="#8A4B32",
                hover_color="#6E3827",
                state="disabled",
                command=self._request_stop
            )

            self.stop_button.grid(
                row=0,
                column=1
            )

            self.progress = ctk.CTkProgressBar(
                actions,
                mode="indeterminate"
            )

            self.progress.grid(
                row=1,
                column=0,
                padx=12,
                pady=(0, 6),
                sticky="ew"
            )

            self.progress.set(0)

            self.status_label = ctk.CTkLabel(
                actions,
                text="IDLE | ELAPSED: 00:00:00",
                font=("Segoe UI", 10)
            )

            self.status_label.grid(
                row=2,
                column=0,
                padx=12,
                pady=(0, 10),
                sticky="w"
            )

            # OUTPUT

            output = ctk.CTkFrame(
                self, corner_radius=8
            )

            output.grid(
                row=5,
                column=0,
                padx=16,
                pady=(8, 16),
                sticky="nsew"
            )

            output.grid_columnconfigure(
                0, weight=1
            )

            output.grid_rowconfigure(
                1, weight=1
            )

            ctk.CTkLabel(
                output,
                text="OPERATION LOG",
                font=("Segoe UI", 12, "bold")
            ).grid(
                row=0,
                column=0,
                padx=12,
                pady=10,
                sticky="w"
            )

            self.log_box = ctk.CTkTextbox(
                output,
                font=("Consolas", 10),
                wrap="word"
            )

            self.log_box.grid(
                row=1,
                column=0,
                padx=12,
                pady=(0, 12),
                sticky="nsew"
            )

            self.log_box.configure(
                state="disabled"
            )

            self._log(
                f"{APP_NAME} {APP_VERSION}\n"
                "SELECT A ROOT DIRECTORY TO BEGIN.\n"
                "PREVIEW DOES NOT MODIFY FILESYSTEM.\n"
                "FOLDER NAME LIMITER: TRUE | N=120\n"
                "TREE COLLAPSE: FALSE\n"
                "FOLDER FLATTEN: FALSE\n"
            )

        # === CONTROLS ===

        def _browse(self):

            selected = filedialog.askdirectory(
                title="SELECT ROOT DIRECTORY",
                mustexist=True
            )

            if selected:
                self.root_value.set(selected)

        def _toggle_limiter(self):

            if self.busy:
                return

            self.limiter_enabled = (
                not self.limiter_enabled
            )

            self.limiter_button.configure(
                text=(
                    "FOLDER NAME LIMITER: "
                    f"{'TRUE' if self.limiter_enabled else 'FALSE'}"
                ),
                fg_color=(
                    "#245A81"
                    if self.limiter_enabled
                    else "#193F5C"
                )
            )

        def _toggle_collapse(self):

            if self.busy:
                return

            self.collapse_enabled = (
                not self.collapse_enabled
            )

            self.collapse_button.configure(
                text=(
                    "TREE COLLAPSE: "
                    f"{'TRUE' if self.collapse_enabled else 'FALSE'}"
                ),
                fg_color=(
                    "#245A81"
                    if self.collapse_enabled
                    else "#193F5C"
                )
            )

        def _toggle_flatten(self):

            if self.busy:
                return

            self.flatten_enabled = (
                not self.flatten_enabled
            )

            self.flatten_button.configure(
                text=(
                    "FOLDER FLATTEN: "
                    f"{'TRUE' if self.flatten_enabled else 'FALSE'}"
                ),
                fg_color=(
                    "#245A81"
                    if self.flatten_enabled
                    else "#193F5C"
                )
            )

        def _log(self, message):

            self.log_box.configure(state="normal")

            self.log_box.insert(
                "end",
                message.rstrip() + "\n"
            )

            self.log_box.see("end")

            self.log_box.configure(
                state="disabled"
            )

        def _progress_message(self, message):

            self.events.put(
                ("progress", message)
            )

        def _set_busy(self, busy):

            self.busy = busy

            self.run_button.configure(
                state="disabled" if busy else "normal",
                text=(
                    "PROCESSING..."
                    if busy
                    else "RUN OPERATION"
                )
            )

            self.stop_button.configure(
                state="normal" if busy else "disabled"
            )

            self.mode_menu.configure(
                state="disabled" if busy else "normal"
            )

            for widget in (
                self.limiter_button,
                self.collapse_button,
                self.flatten_button,
                self.name_limit_entry,
            ):
                widget.configure(
                    state="disabled" if busy else "normal"
                )

        # === START OPERATION ===

        def _start(self):

            if self.busy:
                return

            raw_root = self.root_value.get().strip()

            if not raw_root:
                messagebox.showwarning(
                    APP_NAME,
                    "SELECT A ROOT DIRECTORY FIRST."
                )
                return

            try:
                root = ensure_root(raw_root)

                max_length = int(
                    self.name_limit_value.get().strip()
                )

                if not 1 <= max_length <= 255:
                    raise ValueError(
                        "MAX NAME LENGTH MUST BE BETWEEN 1 AND 255."
                    )

            except Exception as exc:
                messagebox.showerror(
                    APP_NAME, str(exc)
                )
                return

            mode = self.mode_value.get()

            if (
                mode == "TREE COLLAPSE"
                and not self.collapse_enabled
            ):
                messagebox.showwarning(
                    APP_NAME,
                    "ENABLE TREE COLLAPSE FIRST."
                )
                return

            if (
                mode == "FOLDER FLATTEN"
                and not self.flatten_enabled
            ):
                messagebox.showwarning(
                    APP_NAME,
                    "ENABLE FOLDER FLATTEN FIRST."
                )
                return

            if mode == "PERMANENT DELETE":

                approved = messagebox.askyesno(
                    "PERMANENT DELETE",
                    "THIS OPERATION PERMANENTLY DELETES "
                    "QUARANTINED DIRECTORIES.\n\n"
                    "IT CANNOT BE UNDONE.\n\n"
                    "CONTINUE?"
                )

                if not approved:
                    return

            if mode == "TREE COLLAPSE":

                approved = messagebox.askyesno(
                    "TREE COLLAPSE",
                    "THIS OPERATION COMBINES DIRECTORY "
                    "CHAINS AND CHANGES THEIR PATHS.\n\n"
                    "CONTINUE?"
                )

                if not approved:
                    return

            if mode == "FOLDER FLATTEN":

                approved = messagebox.askyesno(
                    "FOLDER FLATTEN",
                    "THIS OPERATION MOVES ALL ACCESSIBLE "
                    "SUBDIRECTORIES INTO THE SELECTED ROOT.\n\n"
                    "FOLDER CONTENTS ARE PRESERVED.\n"
                    "EXISTING NAME COLLISIONS ARE SKIPPED.\n\n"
                    "CONTINUE?"
                )

                if not approved:
                    return

            if mode == "QUARANTINE":

                approved = messagebox.askyesno(
                    "QUARANTINE",
                    "OPERATIONS WILL RUN IN THIS ORDER:\n\n"
                    "1. FOLDER NAME LIMITER\n"
                    "2. TREE COLLAPSE IF ENABLED\n"
                    "3. FOLDER FLATTEN IF ENABLED\n"
                    "4. EMPTY TREE SCAN\n"
                    "5. QUARANTINE\n\n"
                    "CONTINUE?"
                )

                if not approved:
                    return

            self.cancel_event.clear()

            self.started_at = time.monotonic()
            self.phase_text = "STARTING"

            self._set_busy(True)
            self.progress.start()

            self._log("")
            self._log(f"STARTED: {mode}")
            self._log(f"ROOT: {root}")
            self._log(
                f"FOLDER NAME LIMITER: {self.limiter_enabled}"
            )
            self._log(
                f"MAX NAME LENGTH: {max_length}"
            )
            self._log(
                f"TREE COLLAPSE: {self.collapse_enabled}"
            )
            self._log(
                f"FOLDER FLATTEN: {self.flatten_enabled}"
            )

            self.worker = threading.Thread(
                target=self._worker,
                args=(
                    root,
                    mode,
                    self.limiter_enabled,
                    max_length,
                    self.collapse_enabled,
                    self.flatten_enabled,
                ),
                daemon=True
            )

            self.worker.start()

        def _request_stop(self):

            if not self.busy:
                return

            self.cancel_event.set()

            self._log(
                "STOP REQUESTED. "
                "WAITING FOR SAFE CANCELLATION POINT."
            )

        # === WORKER ===

        def _worker(
            self,
            root,
            mode,
            limiter_enabled,
            max_length,
            collapse_enabled,
            flatten_enabled
        ):

            callback = self._progress_message
            cancel = self.cancel_event

            try:

                if mode == "PREVIEW":

                    result = create_preview(
                        root,
                        limiter_enabled,
                        max_length,
                        collapse_enabled,
                        flatten_enabled,
                        callback,
                        cancel
                    )

                    for line in format_preview(result):
                        self.events.put(
                            ("log", line)
                        )

                    self.events.put(
                        ("done", "PREVIEW COMPLETED")
                    )

                elif mode == "TREE COLLAPSE":

                    if limiter_enabled:
                        folder_name_limiter(
                            root,
                            True,
                            max_length,
                            callback,
                            cancel
                        )

                    results = tree_collapse(
                        root,
                        True,
                        callback,
                        cancel
                    )

                    applied = sum(
                        x["status"] == "APPLIED"
                        for x in results
                    )

                    skipped = sum(
                        x["status"] in ("SKIPPED", "ERROR")
                        for x in results
                    )

                    self.events.put((
                        "done",
                        f"TREE COLLAPSE COMPLETED "
                        f"| APPLIED: {applied} "
                        f"| SKIPPED/ERROR: {skipped}"
                    ))

                elif mode == "FOLDER FLATTEN":

                    if limiter_enabled:
                        folder_name_limiter(
                            root,
                            True,
                            max_length,
                            callback,
                            cancel
                        )

                    results = folder_flatten(
                        root,
                        True,
                        callback,
                        cancel
                    )

                    moved = sum(
                        x["status"] == "MOVED"
                        for x in results
                    )

                    skipped = sum(
                        x["status"] == "SKIPPED"
                        for x in results
                    )

                    self.events.put((
                        "done",
                        f"FOLDER FLATTEN COMPLETED "
                        f"| MOVED: {moved} "
                        f"| SKIPPED: {skipped}"
                    ))

                elif mode == "QUARANTINE":

                    if limiter_enabled:
                        folder_name_limiter(
                            root,
                            True,
                            max_length,
                            callback,
                            cancel
                        )

                    if collapse_enabled:
                        callback(
                            "APPLYING TREE COLLAPSE."
                        )

                        tree_collapse(
                            root,
                            True,
                            callback,
                            cancel
                        )

                    if flatten_enabled:
                        callback(
                            "APPLYING FOLDER FLATTEN."
                        )

                        folder_flatten(
                            root,
                            True,
                            callback,
                            cancel
                        )

                    result = quarantine_directories(
                        root,
                        callback,
                        cancel
                    )

                    self.events.put((
                        "done",
                        f"QUARANTINE COMPLETED "
                        f"| MOVED: {result['moved']} "
                        f"| SKIPPED: {result['skipped']} "
                        f"| ERRORS: {len(result['errors'])}"
                    ))

                    if result["quarantine"]:
                        self.events.put((
                            "log",
                            f"QUARANTINE LOCATION: "
                            f"{result['quarantine']}"
                        ))

                    for error in result["errors"]:
                        self.events.put((
                            "log",
                            f"ERROR: {error}"
                        ))

                elif mode == "RESTORE":

                    result = restore_quarantine(
                        root,
                        callback,
                        cancel
                    )

                    self.events.put((
                        "done",
                        f"RESTORE COMPLETED "
                        f"| RESTORED: {result['restored']} "
                        f"| ERRORS: {len(result['errors'])}"
                    ))

                    for error in result["errors"]:
                        self.events.put((
                            "log",
                            f"ERROR: {error}"
                        ))

                elif mode == "PERMANENT DELETE":

                    result = purge_quarantine(
                        root,
                        True,
                        callback,
                        cancel
                    )

                    self.events.put((
                        "done",
                        f"PURGE COMPLETED "
                        f"| DELETED: {result['deleted']} "
                        f"| ERRORS: {len(result['errors'])}"
                    ))

                    for error in result["errors"]:
                        self.events.put((
                            "log",
                            f"ERROR: {error}"
                        ))

                else:
                    raise ValueError(
                        f"UNSUPPORTED OPERATION: {mode}"
                    )

            except InterruptedError as exc:

                self.events.put((
                    "cancelled", str(exc)
                ))

            except Exception as exc:

                self.events.put((
                    "error",
                    f"{type(exc).__name__}: {exc}"
                ))

                self.events.put((
                    "log",
                    traceback.format_exc()
                ))

        # === EVENT PROCESSING ===

        def _process_events(self):

            try:
                while True:

                    event, payload = (
                        self.events.get_nowait()
                    )

                    if event == "log":

                        self._log(payload)

                    elif event == "progress":

                        self.phase_text = payload

                        self.status_label.configure(
                            text=(
                                f"{payload[:105]} "
                                f"| ELAPSED: {self._elapsed_text()}"
                            )
                        )

                        self._log(payload)

                    elif event == "done":

                        self._log(payload)
                        self._finish()

                    elif event == "cancelled":

                        self._log(
                            f"CANCELLED: {payload}"
                        )

                        self._finish()

                    elif event == "error":

                        self._log(
                            f"ERROR: {payload}"
                        )

                        messagebox.showerror(
                            APP_NAME, payload
                        )

                        self._finish()

            except queue.Empty:
                pass

            self.after(
                100,
                self._process_events
            )

        def _elapsed_text(self):

            seconds = int(
                max(
                    0,
                    time.monotonic() - self.started_at
                )
            ) if self.started_at else 0

            hours, remainder = divmod(
                seconds, 3600
            )

            minutes, seconds = divmod(
                remainder, 60
            )

            return (
                f"{hours:02d}:"
                f"{minutes:02d}:"
                f"{seconds:02d}"
            )

        def _update_elapsed(self):

            if self.busy:

                self.status_label.configure(
                    text=(
                        f"{self.phase_text[:100]} "
                        f"| ELAPSED: {self._elapsed_text()}"
                    )
                )

            self.after(
                500,
                self._update_elapsed
            )

        def _finish(self):

            self._set_busy(False)

            self.progress.stop()
            self.progress.set(0)

            self.phase_text = "IDLE"

            self.status_label.configure(
                text=(
                    f"IDLE | LAST ELAPSED: "
                    f"{self._elapsed_text()}"
                )
            )

            self._log("OPERATION FINISHED.")

    app = GasparApp()
    app.mainloop()


# === ENTRY POINT ===

def main() -> int:

    try:
        launch_gui()
        return 0

    except Exception as exc:

        message = (
            f"{APP_NAME} FAILED TO START\n\n"
            f"{type(exc).__name__}: {exc}\n\n"
            f"{traceback.format_exc()}"
        )

        try:
            (
                Path.cwd()
                / "GASPAR_EMPTY_FOLDER_CLEANER_ERROR.txt"
            ).write_text(
                message,
                encoding="utf-8"
            )

        except OSError:
            pass

        print(message, file=sys.stderr)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
