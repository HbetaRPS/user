# ============================================================
# GASPAR OS | COMPOSER DISCOVERY
# ============================================================
# FILE: gaspar_composer_discovery.py
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# PROJECT: GASPAR ChatGPT Desktop Controller
# PHASE: Stage 1 - Discovery
# VERSION: 1.0.0
# PYTHON: 3.13.15
# PLATFORM: Windows 10/11
# SHELL: Windows PowerShell 5.1
#
# PURPOSE:
# Read-only investigation of ChatGPT Desktop Composer
# through Windows UI Automation.
#
# SAFETY:
# - No InvokePattern execution.
# - No DoDefaultAction.
# - No keyboard simulation.
# - No automated typing.
# - No automated message submission.
# - No conversation modification.
# ============================================================

from __future__ import annotations

import ctypes
import datetime as dt
import json
import logging
import os
import sys
import traceback

from ctypes import wintypes
from pathlib import Path
from typing import Any

# ============================================================
# -- METADATA --
# ============================================================

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

PROJECT = "GASPAR ChatGPT Desktop Controller"
SCRIPT_NAME = "gaspar_composer_discovery.py"
VERSION = "1.0.0"

# ============================================================
# -- CONFIGURATION --
# ============================================================

OUTPUT_ROOT = Path.cwd() / "GASPAR_COMPOSER_DISCOVERY"

REPORTS_DIR = OUTPUT_ROOT / "REPORTS"
SNAPSHOTS_DIR = OUTPUT_ROOT / "SNAPSHOTS"
LOGS_DIR = OUTPUT_ROOT / "LOGS"

REPORT_JSON = REPORTS_DIR / "composer_discovery_report.json"
REPORT_TXT = REPORTS_DIR / "composer_discovery_report.txt"
LOG_FILE = LOGS_DIR / "composer_discovery.log"

SNAPSHOT_FILES = {
    "EMPTY": SNAPSHOTS_DIR / "EMPTY.json",
    "TEXT_PRESENT": SNAPSHOTS_DIR / "TEXT_PRESENT.json",
    "POST_SEND": SNAPSHOTS_DIR / "POST_SEND.json",
}

TXT_MAX_CHARS = 30000

MAX_TREE_NODES = 20000
MAX_TREE_DEPTH = 35
MAX_TEXT_LENGTH = 1500

COMPOSER_NAME_HINTS = (
    "ask chatgpt",
    "start writing",
)

SEND_NAME_HINTS = (
    "send",
    "send message",
    "submit",
)

STOP_NAME_HINTS = (
    "stop",
    "stop generating",
    "stop response",
)

GENERATION_NAME_HINTS = (
    "generating",
    "thinking",
    "working",
    "response complete",
)

# UI Automation pattern identifiers.
UIA_PATTERNS = {
    "Invoke": 10000,
    "Selection": 10001,
    "Value": 10002,
    "RangeValue": 10003,
    "Scroll": 10004,
    "ExpandCollapse": 10005,
    "Grid": 10006,
    "GridItem": 10007,
    "MultipleView": 10008,
    "Window": 10009,
    "SelectionItem": 10010,
    "Dock": 10011,
    "Table": 10012,
    "TableItem": 10013,
    "Text": 10014,
    "Toggle": 10015,
    "Transform": 10016,
    "LegacyIAccessible": 10018,
    "ItemContainer": 10019,
    "VirtualizedItem": 10020,
    "ScrollItem": 10017,
}

# ============================================================
# -- WINDOWS VALIDATION --
# ============================================================

if os.name != "nt":
    raise SystemExit(
        "ERROR: This script requires Windows 10/11."
    )

# ============================================================
# -- DEPENDENCY LOADING --
# ============================================================

try:
    import win32con
    import win32gui
    import win32process

    from pywinauto import Desktop

except ImportError as exc:
    print("\nMissing dependency:", exc)
    print(
        "\nInstall with:\n"
        "py -3.13 -m pip install pywinauto pywin32"
    )
    input("\nPress ENTER to close...")
    raise SystemExit(1)


# ============================================================
# -- LOGGING --
# ============================================================

def initialize_logging() -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("GASPAR_COMPOSER_DISCOVERY")
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )

        file_handler = logging.FileHandler(
            LOG_FILE,
            encoding="utf-8"
        )

        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(
            sys.stdout
        )

        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger


LOGGER = initialize_logging()


# ============================================================
# -- GENERAL UTILITIES --
# ============================================================

def timestamp() -> str:
    return dt.datetime.now().astimezone().isoformat(
        timespec="milliseconds"
    )


def safe_call(
    obj: Any,
    method_name: str,
    default: Any = None,
) -> Any:
    try:
        method = getattr(obj, method_name)
        return method()

    except Exception:
        return default


def safe_property(
    obj: Any,
    property_name: str,
    default: Any = None,
) -> Any:
    try:
        value = getattr(obj, property_name)

        if callable(value):
            value = value()

        return value

    except Exception:
        return default


def json_safe(value: Any) -> Any:
    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):
        return {
            str(k): json_safe(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [
            json_safe(v)
            for v in value
        ]

    return str(value)


def normalize_text(value: Any) -> str:
    if value is None:
        return ""

    return " ".join(str(value).lower().split())


def ensure_directories() -> None:
    for directory in (
        REPORTS_DIR,
        SNAPSHOTS_DIR,
        LOGS_DIR,
    ):
        directory.mkdir(
            parents=True,
            exist_ok=True
        )


# ============================================================
# -- PROCESS ENUMERATION --
# ============================================================

TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def enumerate_processes() -> list[dict]:
    kernel32 = ctypes.WinDLL(
        "kernel32",
        use_last_error=True
    )

    kernel32.CreateToolhelp32Snapshot.restype = (
        wintypes.HANDLE
    )

    kernel32.Process32FirstW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32W),
    ]

    kernel32.Process32NextW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32W),
    ]

    kernel32.CloseHandle.argtypes = [
        wintypes.HANDLE
    ]

    snapshot = kernel32.CreateToolhelp32Snapshot(
        TH32CS_SNAPPROCESS,
        0
    )

    if snapshot == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(
            ctypes.get_last_error()
        )

    processes = []

    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)

        success = kernel32.Process32FirstW(
            snapshot,
            ctypes.byref(entry)
        )

        while success:
            processes.append({
                "pid": int(entry.th32ProcessID),
                "ppid": int(entry.th32ParentProcessID),
                "exe": entry.szExeFile,
            })

            success = kernel32.Process32NextW(
                snapshot,
                ctypes.byref(entry)
            )

    finally:
        kernel32.CloseHandle(snapshot)

    return processes


def process_relationships(
    processes: list[dict],
) -> list[dict]:
    by_pid = {
        item["pid"]: item
        for item in processes
    }

    result = []

    for process in processes:
        parent = by_pid.get(process["ppid"])

        if (
            "chatgpt" in process["exe"].lower()
            or (
                parent
                and "chatgpt" in parent["exe"].lower()
            )
        ):
            item = dict(process)

            item["parent_executable"] = (
                parent["exe"]
                if parent
                else None
            )

            result.append(item)

    return result


# ============================================================
# -- WINDOW ENUMERATION --
# ============================================================

def get_window_rectangle(hwnd: int) -> dict:
    try:
        left, top, right, bottom = (
            win32gui.GetWindowRect(hwnd)
        )

        return {
            "left": left,
            "top": top,
            "right": right,
            "bottom": bottom,
            "width": right - left,
            "height": bottom - top,
        }

    except Exception as exc:
        return {
            "error": str(exc)
        }


def get_window_state(hwnd: int) -> dict:
    try:
        placement = win32gui.GetWindowPlacement(
            hwnd
        )

        return {
            "placement": json_safe(placement),
            "maximized": bool(
                win32gui.IsZoomed(hwnd)
            ),
            "minimized": bool(
                win32gui.IsIconic(hwnd)
            ),
            "visible": bool(
                win32gui.IsWindowVisible(hwnd)
            ),
        }

    except Exception as exc:
        return {
            "error": str(exc)
        }


def enumerate_windows() -> list[dict]:
    windows = []

    def callback(hwnd, _):
        try:
            if not win32gui.IsWindow(hwnd):
                return True

            _, pid = win32process.GetWindowThreadProcessId(
                hwnd
            )

            title = win32gui.GetWindowText(hwnd)
            class_name = win32gui.GetClassName(hwnd)

            if not title and not class_name:
                return True

            windows.append({
                "hwnd": int(hwnd),
                "pid": int(pid),
                "title": title,
                "class_name": class_name,
                "visible": bool(
                    win32gui.IsWindowVisible(hwnd)
                ),
                "state": get_window_state(hwnd),
                "rectangle": get_window_rectangle(hwnd),
            })

        except Exception as exc:
            LOGGER.warning(
                "Window enumeration error: %s",
                exc
            )

        return True

    win32gui.EnumWindows(callback, None)

    try:
        foreground = win32gui.GetForegroundWindow()
    except Exception:
        foreground = 0

    for window in windows:
        window["foreground"] = (
            window["hwnd"] == foreground
        )

    return windows


# ============================================================
# -- WINDOW SELECTION --
# ============================================================

def select_target_window(
    processes: list[dict],
    windows: list[dict],
) -> dict | None:

    process_map = {
        item["pid"]: item
        for item in processes
    }

    candidates = []

    for window in windows:
        process = process_map.get(
            window["pid"]
        )

        executable = (
            process["exe"]
            if process
            else ""
        )

        is_chatgpt = (
            "chatgpt" in executable.lower()
        )

        if is_chatgpt:
            candidates.append(window)

    if not candidates:
        print(
            "\nNo top-level ChatGPT.exe windows "
            "were identified."
        )

        return None

    print("\nCHATGPT WINDOW CANDIDATES")
    print("=" * 100)

    for index, window in enumerate(candidates):
        print(
            f"\n[{index}] "
            f"HWND={window['hwnd']} | "
            f"PID={window['pid']} | "
            f"VISIBLE={window['visible']} | "
            f"FOREGROUND={window['foreground']}"
        )

        print(
            f"    TITLE: {window['title']}"
        )

        print(
            f"    CLASS: {window['class_name']}"
        )

        print(
            f"    RECT: {window['rectangle']}"
        )

        print(
            f"    STATE: {window['state']}"
        )

    print("\nOnly visible, non-minimized windows")
    print("should normally be selected.")

    while True:
        answer = input(
            "\nSelect window index (Q to cancel): "
        ).strip()

        if answer.lower() == "q":
            return None

        try:
            index = int(answer)

            if not 0 <= index < len(candidates):
                raise ValueError

            selected = candidates[index]

            if not selected["visible"]:
                print(
                    "WARNING: Selected window is hidden."
                )

                confirm = input(
                    "Continue? (YES/NO): "
                ).strip()

                if confirm != "YES":
                    continue

            if selected["state"].get("minimized"):
                print(
                    "WARNING: Selected window is minimized."
                )

                confirm = input(
                    "Continue? (YES/NO): "
                ).strip()

                if confirm != "YES":
                    continue

            return selected

        except ValueError:
            print("Invalid selection.")


# ============================================================
# -- UIA PROPERTY INSPECTION --
# ============================================================

def inspect_patterns(wrapper: Any) -> dict:
    """
    Read pattern availability only.

    This function NEVER invokes an action pattern.
    """

    element = getattr(
        wrapper.element_info,
        "element",
        None
    )

    result = {}

    if element is None:
        return {
            "status": "NOT_AVAILABLE",
            "patterns": {}
        }

    availability_properties = {
        "Invoke": "CurrentIsInvokePatternAvailable",
        "Value": "CurrentIsValuePatternAvailable",
        "Text": "CurrentIsTextPatternAvailable",
        "Toggle": "CurrentIsTogglePatternAvailable",
        "Scroll": "CurrentIsScrollPatternAvailable",
        "LegacyIAccessible": (
            "CurrentIsLegacyIAccessiblePatternAvailable"
        ),
        "Selection": (
            "CurrentIsSelectionPatternAvailable"
        ),
        "SelectionItem": (
            "CurrentIsSelectionItemPatternAvailable"
        ),
        "RangeValue": (
            "CurrentIsRangeValuePatternAvailable"
        ),
        "ExpandCollapse": (
            "CurrentIsExpandCollapsePatternAvailable"
        ),
        "Window": (
            "CurrentIsWindowPatternAvailable"
        ),
        "Grid": "CurrentIsGridPatternAvailable",
        "GridItem": "CurrentIsGridItemPatternAvailable",
        "Table": "CurrentIsTablePatternAvailable",
        "Transform": (
            "CurrentIsTransformPatternAvailable"
        ),
    }

    for name, property_name in (
        availability_properties.items()
    ):
        try:
            value = getattr(
                element,
                property_name
            )

            result[name] = bool(value)

        except Exception:
            result[name] = None

    return {
        "status": "READ_ONLY",
        "patterns": result,
    }


def inspect_value_pattern(wrapper: Any) -> dict:
    """
    Reads ValuePattern.CurrentValue only.
    No SetValue operation is permitted.
    """

    result = {
        "available": False,
        "value": None,
        "error": None,
    }

    element = getattr(
        wrapper.element_info,
        "element",
        None
    )

    if element is None:
        return result

    try:
        if not element.CurrentIsValuePatternAvailable:
            return result

        pattern = element.GetCurrentPattern(10002)

        result["available"] = True

        value = pattern.CurrentValue

        result["value"] = str(value)[
            :MAX_TEXT_LENGTH
        ]

    except Exception as exc:
        result["error"] = str(exc)

    return result


def inspect_text_pattern(wrapper: Any) -> dict:
    """
    Reads TextPattern.DocumentRange.GetText.
    It never modifies text.
    """

    result = {
        "available": False,
        "text": None,
        "error": None,
    }

    element = getattr(
        wrapper.element_info,
        "element",
        None
    )

    if element is None:
        return result

    try:
        if not element.CurrentIsTextPatternAvailable:
            return result

        pattern = element.GetCurrentPattern(10014)

        text_range = pattern.DocumentRange

        value = text_range.GetText(
            MAX_TEXT_LENGTH
        )

        result["available"] = True
        result["text"] = str(value)

    except Exception as exc:
        result["error"] = str(exc)

    return result


def inspect_legacy_pattern(wrapper: Any) -> dict:
    """
    Reads LegacyIAccessible properties.
    Does NOT execute DoDefaultAction.
    """

    result = {
        "available": False,
        "name": None,
        "value": None,
        "description": None,
        "role": None,
        "state": None,
        "default_action": None,
        "keyboard_shortcut": None,
        "error": None,
    }

    element = getattr(
        wrapper.element_info,
        "element",
        None
    )

    if element is None:
        return result

    try:
        available = bool(
            element.CurrentIsLegacyIAccessiblePatternAvailable
        )

        if not available:
            return result

        pattern = element.GetCurrentPattern(
            10018
        )

        result["available"] = True

        for key, property_name in (
            ("name", "CurrentName"),
            ("value", "CurrentValue"),
            ("description", "CurrentDescription"),
            ("role", "CurrentRole"),
            ("state", "CurrentState"),
            ("default_action", "CurrentDefaultAction"),
            ("keyboard_shortcut", "CurrentKeyboardShortcut"),
        ):
            try:
                value = getattr(
                    pattern,
                    property_name
                )

                result[key] = str(value)[
                    :MAX_TEXT_LENGTH
                ] if value is not None else None

            except Exception:
                pass

    except Exception as exc:
        result["error"] = str(exc)

    return result


# ============================================================
# -- CONTROL GEOMETRY --
# ============================================================

def inspect_rectangle(wrapper: Any) -> dict:
    try:
        rect = wrapper.rectangle()

        return {
            "left": rect.left,
            "top": rect.top,
            "right": rect.right,
            "bottom": rect.bottom,
            "width": rect.width(),
            "height": rect.height(),
        }

    except Exception as exc:
        return {
            "error": str(exc)
        }


def inspect_control(wrapper: Any) -> dict:
    info = wrapper.element_info

    properties = {}

    for key in (
        "name",
        "control_type",
        "class_name",
        "automation_id",
        "framework_id",
        "process_id",
        "handle",
        "runtime_id",
    ):
        try:
            value = getattr(info, key)

            properties[key] = json_safe(value)

        except Exception:
            properties[key] = None

    result = {
        "properties": properties,
        "rectangle": inspect_rectangle(wrapper),
        "visible": safe_call(
            wrapper,
            "is_visible"
        ),
        "enabled": safe_call(
            wrapper,
            "is_enabled"
        ),
        "focused": safe_call(
            wrapper,
            "has_keyboard_focus"
        ),
        "patterns": inspect_patterns(wrapper),
        "value_pattern": inspect_value_pattern(wrapper),
        "text_pattern": inspect_text_pattern(wrapper),
        "legacy_accessible": inspect_legacy_pattern(wrapper),
    }

    return result


# ============================================================
# -- TREE ENUMERATION --
# ============================================================

def inspect_uia_tree(
    window_wrapper: Any,
) -> tuple[list[dict], list[dict]]:

    nodes = []
    errors = []

    def walk(
        wrapper: Any,
        parent_index: int | None,
        depth: int,
    ) -> None:

        if len(nodes) >= MAX_TREE_NODES:
            errors.append({
                "type": "NODE_LIMIT",
                "message": (
                    f"Maximum tree nodes reached: "
                    f"{MAX_TREE_NODES}"
                ),
            })
            return

        if depth > MAX_TREE_DEPTH:
            errors.append({
                "type": "DEPTH_LIMIT",
                "depth": depth,
            })
            return

        index = len(nodes)

        try:
            data = inspect_control(wrapper)

            node = {
                "index": index,
                "parent_index": parent_index,
                "child_indices": [],
                "depth": depth,
                **data,
            }

            nodes.append(node)

            if parent_index is not None:
                nodes[parent_index][
                    "child_indices"
                ].append(index)

        except Exception as exc:
            errors.append({
                "type": "CONTROL_INSPECTION",
                "index": index,
                "error": str(exc),
            })
            return

        try:
            children = wrapper.children()

        except Exception as exc:
            errors.append({
                "type": "CHILD_ENUMERATION",
                "index": index,
                "error": str(exc),
            })
            return

        for child in children:
            if len(nodes) >= MAX_TREE_NODES:
                break

            walk(
                child,
                index,
                depth + 1
            )

    walk(
        window_wrapper,
        None,
        0
    )

    return nodes, errors


# ============================================================
# -- COMPOSER IDENTIFICATION --
# ============================================================

def node_name(node: dict) -> str:
    return normalize_text(
        node["properties"].get("name")
    )


def node_type(node: dict) -> str:
    return normalize_text(
        node["properties"].get("control_type")
    )


def node_class(node: dict) -> str:
    return normalize_text(
        node["properties"].get("class_name")
    )


def identify_composers(
    nodes: list[dict],
) -> list[dict]:

    candidates = []

    for node in nodes:
        name = node_name(node)
        control_type = node_type(node)
        class_name = node_class(node)

        evidence = []
        confidence = 0

        if control_type == "edit":
            evidence.append(
                "Control Type is Edit"
            )
            confidence += 2

        if "prosemirror" in class_name:
            evidence.append(
                "Class Name contains ProseMirror"
            )
            confidence += 4

        for hint in COMPOSER_NAME_HINTS:
            if hint in name:
                evidence.append(
                    f"Name contains '{hint}'"
                )
                confidence += 2

        if not evidence:
            continue

        if (
            "prosemirror" in class_name
            and control_type == "edit"
        ):
            classification = "STRONG_COMPOSER_CANDIDATE"
        else:
            classification = "POSSIBLE_COMPOSER_CANDIDATE"

        candidates.append({
            "node_index": node["index"],
            "classification": classification,
            "confidence_score": confidence,
            "confidence_scale": "HEURISTIC_NOT_PROBABILITY",
            "evidence": evidence,
            "observed_name": (
                node["properties"].get("name")
            ),
            "observed_control_type": (
                node["properties"].get("control_type")
            ),
            "observed_class_name": (
                node["properties"].get("class_name")
            ),
            "value_pattern_available": (
                node["value_pattern"]["available"]
            ),
            "text_pattern_available": (
                node["text_pattern"]["available"]
            ),
        })

    return candidates


# ============================================================
# -- RELATED CONTROLS --
# ============================================================

def get_related_indices(
    nodes: list[dict],
    composer_index: int,
) -> dict:

    by_index = {
        node["index"]: node
        for node in nodes
    }

    composer = by_index[composer_index]

    parents = []
    current_parent = composer["parent_index"]

    while current_parent is not None:
        if current_parent not in by_index:
            break

        parents.append(current_parent)

        current_parent = by_index[
            current_parent
        ]["parent_index"]

        if len(parents) >= 8:
            break

    siblings = []

    if composer["parent_index"] is not None:
        parent = by_index.get(
            composer["parent_index"]
        )

        if parent:
            siblings = [
                index
                for index in parent["child_indices"]
                if index != composer_index
            ]

    descendants = []

    def collect(index):
        node = by_index.get(index)

        if not node:
            return

        for child_index in node["child_indices"]:
            descendants.append(child_index)
            collect(child_index)

    collect(composer_index)

    # Related containers:
    # composer + up to 4 ancestor levels.
    related_containers = [composer_index]
    related_containers.extend(parents[:4])

    related_controls = set()

    for container_index in related_containers:
        container = by_index.get(
            container_index
        )

        if not container:
            continue

        related_controls.add(container_index)

        def collect_all(index):
            current = by_index.get(index)

            if not current:
                return

            for child in current["child_indices"]:
                related_controls.add(child)
                collect_all(child)

        collect_all(container_index)

    return {
        "parent_indices": parents,
        "sibling_indices": siblings,
        "descendant_indices": descendants,
        "related_container_indices": (
            related_containers
        ),
        "related_control_indices": sorted(
            related_controls
        ),
    }


# ============================================================
# -- INTERACTIVE CONTROL CANDIDATES --
# ============================================================

def identify_interactive_candidates(
    nodes: list[dict],
    composer_candidates: list[dict],
    related_data: list[dict],
) -> list[dict]:

    related_indices = set()

    for item in related_data:
        related_indices.update(
            item["related_control_indices"]
        )

    candidates = []

    for node in nodes:
        index = node["index"]

        name = node_name(node)
        control_type = node_type(node)

        automation_id = normalize_text(
            node["properties"].get("automation_id")
        )

        patterns = node["patterns"]["patterns"]

        evidence = []
        score = 0

        in_related_area = (
            index in related_indices
        )

        if in_related_area:
            evidence.append(
                "Located in composer-related hierarchy"
            )
            score += 3

        if control_type == "button":
            evidence.append(
                "Control Type is Button"
            )
            score += 3

        if patterns.get("Invoke") is True:
            evidence.append(
                "InvokePattern available (not executed)"
            )
            score += 2

        if patterns.get("LegacyIAccessible") is True:
            evidence.append(
                "LegacyIAccessible available"
            )
            score += 1

        for hint in SEND_NAME_HINTS:
            if hint in name:
                evidence.append(
                    f"Name contains '{hint}'"
                )
                score += 3

        if automation_id:
            evidence.append(
                "Automation ID is populated"
            )
            score += 1

        if not evidence:
            continue

        is_named_send = any(
            hint in name
            for hint in SEND_NAME_HINTS
        )

        if (
            is_named_send
            and control_type == "button"
            and in_related_area
        ):
            classification = (
                "SEND_BUTTON_CANDIDATE"
            )

        elif is_named_send:
            classification = (
                "SEND_LABEL_OR_CONTROL_CANDIDATE"
            )

        elif control_type == "button" and in_related_area:
            classification = (
                "RELATED_BUTTON_CANDIDATE"
            )

        else:
            classification = (
                "INTERACTIVE_CONTROL_CANDIDATE"
            )

        candidates.append({
            "node_index": index,
            "classification": classification,
            "confidence_score": score,
            "confidence_scale": "HEURISTIC_NOT_PROBABILITY",
            "evidence": evidence,
            "in_composer_related_area": in_related_area,
            "name": node["properties"].get("name"),
            "control_type": node["properties"].get(
                "control_type"
            ),
            "class_name": node["properties"].get(
                "class_name"
            ),
            "automation_id": node["properties"].get(
                "automation_id"
            ),
            "invoke_available": patterns.get(
                "Invoke"
            ),
            "legacy_accessible": (
                node["legacy_accessible"]
            ),
        })

    return candidates


# ============================================================
# -- STATE INDICATORS --
# ============================================================

def identify_state_indicators(
    nodes: list[dict],
) -> list[dict]:

    indicators = []

    for node in nodes:
        name = node_name(node)

        if not name:
            continue

        evidence = []

        for hint in STOP_NAME_HINTS:
            if hint in name:
                evidence.append(
                    f"Name matches stop hint: {hint}"
                )

        for hint in GENERATION_NAME_HINTS:
            if hint in name:
                evidence.append(
                    f"Name matches generation hint: {hint}"
                )

        if not evidence:
            continue

        indicators.append({
            "node_index": node["index"],
            "name": node["properties"].get("name"),
            "control_type": node["properties"].get(
                "control_type"
            ),
            "evidence": evidence,
            "status": "NOT_VERIFIED",
            "note": (
                "Name-based observation only. "
                "May be message text or an unrelated control."
            ),
        })

    return indicators


# ============================================================
# -- HIERARCHY ENRICHMENT --
# ============================================================

def enrich_relationships(
    nodes: list[dict],
) -> list[dict]:

    by_index = {
        node["index"]: node
        for node in nodes
    }

    for node in nodes:
        parent_index = node["parent_index"]

        node["parent_name"] = None
        node["sibling_indices"] = []

        if parent_index is not None:
            parent = by_index.get(parent_index)

            if parent:
                node["parent_name"] = (
                    parent["properties"].get("name")
                )

                node["sibling_indices"] = [
                    index
                    for index in parent["child_indices"]
                    if index != node["index"]
                ]

    return nodes


# ============================================================
# -- CAPTURE --
# ============================================================

def capture_mode(
    mode: str,
    selected_window: dict,
    process_data: list[dict],
    window_data: list[dict],
) -> dict:

    LOGGER.info(
        "Starting capture: %s",
        mode
    )

    hwnd = selected_window["hwnd"]

    capture = {
        "metadata": {
            "project": PROJECT,
            "script": SCRIPT_NAME,
            "version": VERSION,
            "author": AUTHOR,
            "agent": AGENT,
            "mode": mode,
            "captured_at": timestamp(),
            "python_version": sys.version,
            "platform": sys.platform,
            "safety_mode": "STRICT_READ_ONLY",
        },
        "target_window": selected_window,
        "processes": process_data,
        "windows": window_data,
        "foreground_window_at_capture": None,
        "uia": {
            "nodes": [],
            "errors": [],
            "node_count": 0,
        },
        "composer_candidates": [],
        "composer_relationships": [],
        "interactive_candidates": [],
        "state_indicators": [],
        "verification": {},
    }

    try:
        foreground = win32gui.GetForegroundWindow()

        capture[
            "foreground_window_at_capture"
        ] = int(foreground)

        if not win32gui.IsWindow(hwnd):
            raise RuntimeError(
                "Selected HWND is no longer valid."
            )

        _, current_pid = (
            win32process.GetWindowThreadProcessId(
                hwnd
            )
        )

        if current_pid != selected_window["pid"]:
            raise RuntimeError(
                "Selected HWND PID changed."
            )

        desktop = Desktop(backend="uia")

        window_wrapper = desktop.window(
            handle=hwnd
        )

        if not window_wrapper.exists(timeout=3):
            raise RuntimeError(
                "UIA window wrapper does not exist."
            )

        nodes, errors = inspect_uia_tree(
            window_wrapper
        )

        nodes = enrich_relationships(nodes)

        composers = identify_composers(
            nodes
        )

        relationships = []

        for composer in composers:
            relationships.append({
                "composer_node_index": (
                    composer["node_index"]
                ),
                **get_related_indices(
                    nodes,
                    composer["node_index"]
                ),
            })

        interactive = identify_interactive_candidates(
            nodes,
            composers,
            relationships
        )

        state_indicators = identify_state_indicators(
            nodes
        )

        capture["uia"]["nodes"] = nodes
        capture["uia"]["errors"] = errors
        capture["uia"]["node_count"] = len(nodes)

        capture["composer_candidates"] = composers
        capture["composer_relationships"] = relationships

        capture["interactive_candidates"] = interactive
        capture["state_indicators"] = state_indicators

        capture["verification"] = {
            "composer_identification": (
                "PARTIALLY VERIFIED"
                if composers
                else "NOT VERIFIED"
            ),
            "send_mechanism": "NOT VERIFIED",
            "enter_submission": "NOT VERIFIED",
            "legacy_default_action_submission": (
                "NOT VERIFIED"
            ),
            "generation_detection": "NOT VERIFIED",
            "reason": (
                "Read-only inspection cannot prove "
                "that an action submits a message."
            ),
        }

        LOGGER.info(
            "Capture %s completed: %s nodes, "
            "%s composer candidates, "
            "%s interactive candidates.",
            mode,
            len(nodes),
            len(composers),
            len(interactive),
        )

    except Exception as exc:
        LOGGER.exception(
            "Capture failed: %s",
            mode
        )

        capture["uia"]["errors"].append({
            "type": "CAPTURE_ERROR",
            "message": str(exc),
            "traceback": traceback.format_exc(),
        })

        capture["verification"] = {
            "status": "ERROR",
            "error": str(exc),
        }

    return capture


# ============================================================
# -- SNAPSHOT STORAGE --
# ============================================================

def save_snapshot(
    mode: str,
    capture: dict,
) -> None:

    destination = SNAPSHOT_FILES[mode]

    with destination.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            capture,
            file,
            ensure_ascii=False,
            indent=2
        )

    LOGGER.info(
        "Snapshot saved: %s",
        destination
    )


# ============================================================
# -- COMPARISON --
# ============================================================

def node_signature(node: dict) -> str:
    properties = node["properties"]

    return "|".join([
        str(properties.get("control_type") or ""),
        str(properties.get("name") or ""),
        str(properties.get("class_name") or ""),
        str(properties.get("automation_id") or ""),
        str(properties.get("runtime_id") or ""),
    ])


def compare_captures(
    captures: dict[str, dict],
) -> dict:

    comparison = {
        "generated_at": timestamp(),
        "modes": list(captures.keys()),
        "comparisons": {},
    }

    ordered_modes = list(captures.keys())

    for position in range(1, len(ordered_modes)):
        previous_mode = ordered_modes[position - 1]
        current_mode = ordered_modes[position]

        previous = captures[previous_mode]
        current = captures[current_mode]

        previous_nodes = previous.get(
            "uia", {}
        ).get("nodes", [])

        current_nodes = current.get(
            "uia", {}
        ).get("nodes", [])

        previous_map = {
            node_signature(node): node
            for node in previous_nodes
        }

        current_map = {
            node_signature(node): node
            for node in current_nodes
        }

        previous_keys = set(previous_map)
        current_keys = set(current_map)

        added = [
            current_map[key]
            for key in sorted(
                current_keys - previous_keys
            )
        ]

        removed = [
            previous_map[key]
            for key in sorted(
                previous_keys - current_keys
            )
        ]

        common = (
            previous_keys & current_keys
        )

        changed = []

        for key in common:
            old = previous_map[key]
            new = current_map[key]

            old_state = {
                "visible": old["visible"],
                "enabled": old["enabled"],
                "focused": old["focused"],
                "rectangle": old["rectangle"],
                "patterns": old["patterns"],
                "value": old["value_pattern"]["value"],
                "text": old["text_pattern"]["text"],
                "legacy": old["legacy_accessible"],
            }

            new_state = {
                "visible": new["visible"],
                "enabled": new["enabled"],
                "focused": new["focused"],
                "rectangle": new["rectangle"],
                "patterns": new["patterns"],
                "value": new["value_pattern"]["value"],
                "text": new["text_pattern"]["text"],
                "legacy": new["legacy_accessible"],
            }

            if old_state != new_state:
                changed.append({
                    "signature": key,
                    "before": old_state,
                    "after": new_state,
                })

        comparison["comparisons"][
            f"{previous_mode}_TO_{current_mode}"
        ] = {
            "added_count": len(added),
            "removed_count": len(removed),
            "changed_count": len(changed),
            "added": added,
            "removed": removed,
            "changed": changed,
        }

    return comparison


# ============================================================
# -- AGGREGATED REPORT --
# ============================================================

def build_report(
    captures: dict[str, dict],
    comparison: dict,
    process_data: list[dict],
    window_data: list[dict],
) -> dict:

    report = {
        "metadata": {
            "project": PROJECT,
            "script": SCRIPT_NAME,
            "version": VERSION,
            "author": AUTHOR,
            "agent": AGENT,
            "generated_at": timestamp(),
            "python_version": sys.version,
            "safety_mode": "STRICT_READ_ONLY",
        },
        "processes": process_data,
        "windows": window_data,
        "captures": captures,
        "comparison": comparison,
        "overall_assessment": {
            "composer": "PARTIALLY VERIFIED",
            "send_button": "NOT VERIFIED",
            "send_mechanism": "NOT VERIFIED",
            "enter_behavior": "NOT VERIFIED",
            "legacy_default_action": "NOT VERIFIED",
            "generation_state": "NOT VERIFIED",
            "limitations": [
                "No send action was executed.",
                "No Enter key was simulated.",
                "No LegacyIAccessible default action was executed.",
                "Control names alone do not prove behavior.",
                "Generation indicators require manual verification.",
                "The three snapshots depend on user-controlled states.",
            ],
        },
    }

    if not captures:
        report["overall_assessment"][
            "composer"
        ] = "NOT AVAILABLE"

    return report


def save_report_json(report: dict) -> None:
    with REPORT_JSON.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2
        )

    LOGGER.info(
        "Full JSON report saved: %s",
        REPORT_JSON
    )


# ============================================================
# -- TXT REPORT --
# ============================================================

def format_node(node: dict) -> str:
    properties = node["properties"]

    return (
        f"NODE #{node['index']} | "
        f"PARENT={node['parent_index']} | "
        f"DEPTH={node['depth']}\n"
        f"  NAME: {properties.get('name')}\n"
        f"  TYPE: {properties.get('control_type')}\n"
        f"  CLASS: {properties.get('class_name')}\n"
        f"  AUTOMATION_ID: {properties.get('automation_id')}\n"
        f"  RECT: {node['rectangle']}\n"
        f"  VISIBLE: {node['visible']}\n"
        f"  ENABLED: {node['enabled']}\n"
        f"  FOCUSED: {node['focused']}\n"
        f"  PATTERNS: {node['patterns']['patterns']}\n"
        f"  VALUE: {node['value_pattern']['value']}\n"
        f"  TEXT: {node['text_pattern']['text']}\n"
        f"  LEGACY: {node['legacy_accessible']}\n"
        f"  CHILDREN: {node['child_indices']}\n"
    )


def build_txt_report(report: dict) -> str:
    lines = []

    def add(value=""):
        lines.append(str(value))

    add("=" * 72)
    add("GASPAR OS - COMPOSER DISCOVERY REPORT")
    add("=" * 72)

    add(f"GENERATED: {report['metadata']['generated_at']}")
    add(f"AUTHOR: {AUTHOR}")
    add(f"AGENT: {AGENT}")
    add(f"VERSION: {VERSION}")
    add("SAFETY: STRICT READ-ONLY")
    add()

    add("[OVERALL ASSESSMENT]")

    for key, value in (
        report["overall_assessment"].items()
    ):
        if key == "limitations":
            continue

        add(f"{key}: {value}")

    add()
    add("[WINDOWS]")

    for window in report["windows"]:
        add(
            f"HWND={window['hwnd']} "
            f"PID={window['pid']} "
            f"TITLE={window['title']} "
            f"CLASS={window['class_name']}"
        )

    for mode, capture in report["captures"].items():
        add()
        add("=" * 72)
        add(f"[CAPTURE: {mode}]")
        add("=" * 72)

        add(
            f"CAPTURED: "
            f"{capture['metadata']['captured_at']}"
        )

        add(
            f"NODE COUNT: "
            f"{capture['uia']['node_count']}"
        )

        add()
        add("[COMPOSER CANDIDATES]")

        for candidate in capture[
            "composer_candidates"
        ]:
            add(json.dumps(
                candidate,
                ensure_ascii=False
            ))

        add()
        add("[INTERACTIVE CANDIDATES]")

        for candidate in capture[
            "interactive_candidates"
        ]:
            add(json.dumps(
                candidate,
                ensure_ascii=False
            ))

        add()
        add("[STATE INDICATORS]")

        for indicator in capture[
            "state_indicators"
        ]:
            add(json.dumps(
                indicator,
                ensure_ascii=False
            ))

        add()
        add("[COMPOSER RELATIONSHIPS]")

        for relationship in capture[
            "composer_relationships"
        ]:
            add(json.dumps(
                relationship,
                ensure_ascii=False
            ))

        add()
        add("[RELEVANT UIA NODES]")

        relevant_indices = set()

        for candidate in capture[
            "composer_candidates"
        ]:
            relevant_indices.add(
                candidate["node_index"]
            )

        for candidate in capture[
            "interactive_candidates"
        ]:
            if candidate[
                "classification"
            ] in (
                "SEND_BUTTON_CANDIDATE",
                "SEND_LABEL_OR_CONTROL_CANDIDATE",
                "RELATED_BUTTON_CANDIDATE",
            ):
                relevant_indices.add(
                    candidate["node_index"]
                )

        # Include composer parents, children and siblings.
        for relationship in capture[
            "composer_relationships"
        ]:
            for key in (
                "parent_indices",
                "sibling_indices",
                "descendant_indices",
                "related_container_indices",
            ):
                relevant_indices.update(
                    relationship.get(key, [])
                )

        for node in capture["uia"]["nodes"]:
            if node["index"] in relevant_indices:
                add(format_node(node))

        add()
        add("[UIA ERRORS]")

        for error in capture["uia"]["errors"]:
            add(json.dumps(
                error,
                ensure_ascii=False
            ))

    add()
    add("=" * 72)
    add("[COMPARISON]")
    add("=" * 72)

    for key, comparison in (
        report["comparison"]["comparisons"].items()
    ):
        add(f"\n{key}")

        add(
            f"ADDED: {comparison['added_count']}"
        )

        add(
            f"REMOVED: {comparison['removed_count']}"
        )

        add(
            f"CHANGED: {comparison['changed_count']}"
        )

        add("[ADDED CONTROLS]")

        for node in comparison["added"]:
            add(
                f"  {node['index']} | "
                f"{node['properties'].get('name')} | "
                f"{node['properties'].get('control_type')}"
            )

        add("[REMOVED CONTROLS]")

        for node in comparison["removed"]:
            add(
                f"  {node['index']} | "
                f"{node['properties'].get('name')} | "
                f"{node['properties'].get('control_type')}"
            )

        add("[CHANGED CONTROLS]")

        for node in comparison["changed"]:
            add(
                f"  {node['signature']}"
            )

    add()
    add("[LIMITATIONS]")

    for limitation in (
        report["overall_assessment"]["limitations"]
    ):
        add(f"- {limitation}")

    full_text = "\n".join(lines)

    if len(full_text) <= TXT_MAX_CHARS:
        return full_text

    # Preserve the beginning and the final limitations.
    # Truncation is explicit and recorded.
    marker = (
        "\n\n"
        + "=" * 72
        + "\nTXT REPORT TRUNCATED"
        + "\n"
        + f"MAXIMUM CHARACTERS: {TXT_MAX_CHARS}"
        + "\n"
        + "The complete information is preserved in JSON."
        + "\n"
        + "=" * 72
        + "\n"
    )

    remaining = TXT_MAX_CHARS - len(marker)

    if remaining <= 0:
        return marker[:TXT_MAX_CHARS]

    return (
        full_text[:remaining]
        + marker
    )[:TXT_MAX_CHARS]


def save_report_txt(report: dict) -> None:
    text = build_txt_report(report)

    with REPORT_TXT.open(
        "w",
        encoding="utf-8"
    ) as file:
        file.write(text)

    LOGGER.info(
        "TXT report saved: %s | Characters: %s",
        REPORT_TXT,
        len(text)
    )


# ============================================================
# -- CAPTURE WORKFLOW --
# ============================================================

def wait_for_user_capture(
    mode: str,
) -> bool:

    instructions = {
        "EMPTY": (
            "Ensure the ChatGPT composer is EMPTY.\n"
            "Do not type anything for this capture."
        ),
        "TEXT_PRESENT": (
            "Manually type a test message in ChatGPT.\n"
            "Do NOT send it.\n"
            "Return here after the text is visible."
        ),
        "POST_SEND": (
            "Manually send your test message in ChatGPT.\n"
            "Wait until the state you want to inspect appears.\n"
            "Return here when ready."
        ),
    }

    print("\n" + "=" * 72)
    print(f"PREPARE CAPTURE: {mode}")
    print("=" * 72)
    print(instructions[mode])

    answer = input(
        "\nPress ENTER to capture, or Q to skip: "
    ).strip()

    return answer.lower() != "q"


def run_capture_workflow(
    selected_window: dict,
    process_data: list[dict],
    window_data: list[dict],
) -> dict:

    captures = {}

    modes = (
        "EMPTY",
        "TEXT_PRESENT",
        "POST_SEND",
    )

    for mode in modes:
        if not wait_for_user_capture(mode):
            LOGGER.info(
                "Capture skipped: %s",
                mode
            )
            continue

        # Refresh the process and window inventory.
        # The target HWND remains explicitly selected.
        try:
            current_processes = enumerate_processes()
            current_windows = enumerate_windows()

            current_window = next(
                (
                    item
                    for item in current_windows
                    if item["hwnd"] == selected_window["hwnd"]
                ),
                None
            )

            if current_window is None:
                raise RuntimeError(
                    "Selected window disappeared."
                )

            if current_window["pid"] != selected_window["pid"]:
                raise RuntimeError(
                    "Selected window PID changed."
                )

        except Exception as exc:
            LOGGER.exception(
                "Pre-capture validation failed."
            )

            print(
                "\nWindow validation error:",
                exc
            )

            continue

        capture = capture_mode(
            mode,
            selected_window,
            process_relationships(current_processes),
            current_windows,
        )

        captures[mode] = capture

        save_snapshot(
            mode,
            capture
        )

        # Save an updated aggregate report after each capture.
        comparison = compare_captures(captures)

        report = build_report(
            captures,
            comparison,
            process_relationships(current_processes),
            current_windows,
        )

        save_report_json(report)
        save_report_txt(report)

        print(
            f"\nCapture {mode} completed."
        )

        print(
            f"Nodes: {capture['uia']['node_count']}"
        )

        print(
            f"Composer candidates: "
            f"{len(capture['composer_candidates'])}"
        )

        print(
            f"Interactive candidates: "
            f"{len(capture['interactive_candidates'])}"
        )

        print(
            f"Snapshot: {SNAPSHOT_FILES[mode]}"
        )

    return captures


# ============================================================
# -- MAIN --
# ============================================================

def main() -> int:
    ensure_directories()

    print("=" * 72)
    print("GASPAR OS | COMPOSER DISCOVERY")
    print("=" * 72)

    print(f"AUTHOR: {AUTHOR}")
    print(f"AGENT: {AGENT}")
    print(f"VERSION: {VERSION}")
    print(f"PYTHON: {sys.version.split()[0]}")
    print("MODE: STRICT READ-ONLY")
    print()

    print("SAFETY RESTRICTIONS")
    print("- No automated typing.")
    print("- No message submission.")
    print("- No Enter simulation.")
    print("- No Invoke execution.")
    print("- No DoDefaultAction execution.")
    print()

    print("OUTPUT:")
    print(OUTPUT_ROOT.resolve())

    LOGGER.info(
        "GASPAR Composer Discovery started."
    )

    try:
        processes = enumerate_processes()

        process_data = process_relationships(
            processes
        )

        windows = enumerate_windows()

        print("\nCHATGPT PROCESS RELATIONSHIPS")
        print("=" * 72)

        for process in process_data:
            print(
                f"PID={process['pid']} | "
                f"PPID={process['ppid']} | "
                f"EXE={process['exe']} | "
                f"PARENT={process['parent_executable']}"
            )

        selected_window = select_target_window(
            processes,
            windows
        )

        if selected_window is None:
            print("\nNo window selected. Exiting.")

            LOGGER.info(
                "No target window selected."
            )

            return 0

        print("\nSELECTED WINDOW")
        print("=" * 72)
        print(json.dumps(
            selected_window,
            indent=2,
            ensure_ascii=False
        ))

        confirm = input(
            "\nConfirm this is the intended ChatGPT "
            "window? (YES/NO): "
        ).strip()

        if confirm != "YES":
            print("Selection cancelled.")
            return 0

        captures = run_capture_workflow(
            selected_window,
            process_data,
            windows,
        )

        if captures:
            comparison = compare_captures(
                captures
            )

            report = build_report(
                captures,
                comparison,
                process_data,
                windows,
            )

            save_report_json(report)
            save_report_txt(report)

        print("\n" + "=" * 72)
        print("DISCOVERY SESSION FINISHED")
        print("=" * 72)

        print(
            f"Captures completed: {len(captures)}"
        )

        print(
            f"JSON report: {REPORT_JSON}"
        )

        print(
            f"TXT report: {REPORT_TXT}"
        )

        print(
            f"Logs: {LOG_FILE}"
        )

        LOGGER.info(
            "Discovery session finished."
        )

        return 0

    except KeyboardInterrupt:
        LOGGER.warning(
            "Execution interrupted by user."
        )

        print("\nExecution interrupted.")
        return 130

    except Exception as exc:
        LOGGER.exception(
            "Fatal execution error."
        )

        print("\nFATAL ERROR")
        print(str(exc))
        print(traceback.format_exc())

        return 1


# ============================================================
# -- ENTRY POINT --
# ============================================================

if __name__ == "__main__":
    try:
        exit_code = main()

    except Exception:
        LOGGER.exception(
            "Unhandled entry-point exception."
        )

        print(traceback.format_exc())
        exit_code = 1

    finally:
        print("\nGASPAR COMPOSER DISCOVERY")
        print("Execution finished.")

        try:
            input("Press ENTER to close...")
        except EOFError:
            pass

    raise SystemExit(exit_code)