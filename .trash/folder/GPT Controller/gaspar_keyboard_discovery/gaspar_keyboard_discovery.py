
# ============================================================================
# GASPAR OS | KEYBOARD DISCOVERY
# ============================================================================
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
# VERSION: 1.2.0
# PYTHON: 3.13+
# ARCHITECTURE: C - HYBRID OBSERVATION
# CAPTURE POLICY: CONTROLLED
#
# PURPOSE:
# Observe and correlate keyboard, window, UI Automation and screen events
# during a manually operated ChatGPT conversation.
#
# SAFETY:
# - No automated typing.
# - No automated message submission.
# - No Enter simulation.
# - No Invoke execution.
# - No DoDefaultAction execution.
# - No clipboard reading.
# - Keyboard events are discarded outside the armed ChatGPT composer.
# - Message content capture is optional and disabled by default.
# - Reports are stored locally.
# ============================================================================

from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import os
import queue
import re
import sys
import threading
import time
import traceback

from collections import deque
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import customtkinter as ctk

from pynput import keyboard
from pywinauto import Desktop

try:
    import mss
except ImportError:
    mss = None


# ============================================================================
# APPLICATION CONFIGURATION
# ============================================================================

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

APP_NAME = "GASPAR OS | KEYBOARD DISCOVERY"
VERSION = "1.2.0"

POLL_INTERVAL_MS = 750
GENERATION_STABLE_SECONDS = 2.5
MAX_EVENTS = 100000
MAX_UIA_TEXT_LENGTH = 200000

BASE_DIR = (
    Path.home()
    / "Documents"
    / "Database"
    / "Workflows"
    / "GPT Controller"
    / "gaspar_keyboard_discovery"
    / "GASPAR_KEYBOARD_DISCOVERY"
)

REPORT_DIR = BASE_DIR / "REPORTS"
SESSION_DIR = BASE_DIR / "SESSIONS"
LOG_DIR = BASE_DIR / "LOGS"

for directory in (REPORT_DIR, SESSION_DIR, LOG_DIR):
    directory.mkdir(parents=True, exist_ok=True)

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

COLOR_PRIMARY = "#245A81"
COLOR_DARK = "#193F5C"
COLOR_SUCCESS = "#23865B"
COLOR_WARNING = "#B7791F"
COLOR_DANGER = "#B33A3A"

FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_SECTION = ("Segoe UI", 12, "bold")
FONT_BODY = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 10)


# ============================================================================
# LOGGING
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "keyboard_discovery.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger("GASPAR.KEYBOARD.DISCOVERY")


# ============================================================================
# WINDOWS API
# ============================================================================

if os.name != "nt":
    raise RuntimeError("GASPAR Keyboard Discovery requires Windows.")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass
class WindowInfo:
    hwnd: int
    pid: int
    title: str
    class_name: str
    visible: bool
    rectangle: dict[str, int]
    foreground: bool

    @property
    def width(self):
        return self.rectangle["width"]

    @property
    def height(self):
        return self.rectangle["height"]


def get_window_text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)

    buffer = ctypes.create_unicode_buffer(length + 2)

    user32.GetWindowTextW(hwnd, buffer, length + 2)

    return buffer.value


def get_window_class(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(512)

    user32.GetClassNameW(hwnd, buffer, 512)

    return buffer.value


def get_window_pid(hwnd: int) -> int:
    pid = ctypes.c_ulong()

    user32.GetWindowThreadProcessId(
        hwnd,
        ctypes.byref(pid)
    )

    return pid.value


def get_window_rectangle(hwnd: int) -> dict[str, int]:
    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = RECT()

    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return {
            "left": 0,
            "top": 0,
            "right": 0,
            "bottom": 0,
            "width": 0,
            "height": 0,
        }

    return {
        "left": rect.left,
        "top": rect.top,
        "right": rect.right,
        "bottom": rect.bottom,
        "width": rect.right - rect.left,
        "height": rect.bottom - rect.top,
    }


def get_foreground_hwnd() -> int:
    return int(user32.GetForegroundWindow())


def enumerate_chatgpt_windows() -> list[WindowInfo]:
    windows = []

    CALLBACK = ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p
    )

    def callback(hwnd, _):
        hwnd = int(hwnd)

        title = get_window_text(hwnd)
        class_name = get_window_class(hwnd)

        if class_name != "Chrome_WidgetWin_1":
            return True

        if "ChatGPT" not in title:
            return True

        rect = get_window_rectangle(hwnd)

        windows.append(
            WindowInfo(
                hwnd=hwnd,
                pid=get_window_pid(hwnd),
                title=title,
                class_name=class_name,
                visible=bool(user32.IsWindowVisible(hwnd)),
                rectangle=rect,
                foreground=hwnd == get_foreground_hwnd(),
            )
        )

        return True

    user32.EnumWindows(
        CALLBACK(callback),
        0
    )

    return sorted(
        windows,
        key=lambda item: (
            not item.foreground,
            not item.visible,
            -item.width * item.height,
        )
    )


# ============================================================================
# EVENT MODEL
# ============================================================================

@dataclass
class DiscoveryEvent:
    sequence: int
    timestamp: str
    monotonic: float
    event_type: str
    source: str
    state: str
    details: dict[str, Any]


class EventEngine:

    def __init__(self):
        self.events = deque(maxlen=MAX_EVENTS)
        self.lock = threading.Lock()
        self.sequence = 0
        self.start_monotonic = time.monotonic()

    def record(
        self,
        event_type: str,
        source: str,
        state: str,
        **details
    ):
        with self.lock:

            self.sequence += 1

            event = DiscoveryEvent(
                sequence=self.sequence,
                timestamp=datetime.now().astimezone().isoformat(),
                monotonic=round(time.monotonic(), 6),
                event_type=event_type,
                source=source,
                state=state,
                details=details,
            )

            self.events.append(event)

            return event

    def snapshot(self):
        with self.lock:
            return [
                asdict(event)
                for event in self.events
            ]

    def count(self):
        with self.lock:
            return len(self.events)


# ============================================================================
# SESSION MANAGER
# ============================================================================

class SessionManager:

    def __init__(self):
        self.armed = False
        self.paused = False
        self.capture_content = False

        self.target: WindowInfo | None = None

        self.session_id = None
        self.started_at = None

        self.lock = threading.RLock()

    def start(
        self,
        target: WindowInfo,
        capture_content: bool
    ):
        with self.lock:

            if not user32.IsWindow(target.hwnd):
                raise RuntimeError("Selected window no longer exists.")

            self.target = target

            self.capture_content = capture_content

            self.session_id = datetime.now().strftime(
                "%Y%m%d_%H%M%S"
            )

            self.started_at = datetime.now().astimezone().isoformat()

            self.armed = True
            self.paused = False

    def pause(self):
        with self.lock:
            self.paused = True

    def resume(self):
        with self.lock:
            self.paused = False

    def stop(self):
        with self.lock:
            self.armed = False
            self.paused = False

    def is_active(self):
        with self.lock:
            return (
                self.armed
                and not self.paused
                and self.target is not None
            )

    def snapshot(self):
        with self.lock:
            return {
                "armed": self.armed,
                "paused": self.paused,
                "capture_content": self.capture_content,
                "session_id": self.session_id,
                "started_at": self.started_at,
                "target": (
                    asdict(self.target)
                    if self.target else None
                ),
            }


# ============================================================================
# UI AUTOMATION OBSERVER
# ============================================================================

class UIAutomationObserver:

    GENERATION_INDICATORS = (
        "stop generating",
        "stop response",
        "generating",
        "cancel response",
        "detener",
        "detener respuesta",
        "cancelar respuesta",
    )

    SEND_INDICATORS = (
        "send message",
        "send",
        "enviar",
    )

    def __init__(self, session, engine):
        self.session = session
        self.engine = engine

        self.last_snapshot = None
        self.last_digest = None

        self.last_generation_indicator = False
        self.last_response_change = 0.0

        self.enter_monotonic = None

        self.response_started = False
        self.response_completed = False

        self.last_completion_notification = False

        self.lock = threading.RLock()

    @staticmethod
    def safe_call(obj, method, default=None):
        try:
            value = getattr(obj, method)

            if callable(value):
                return value()

            return value

        except Exception:
            return default

    def inspect(self):

        target = self.session.target

        if target is None:
            return None

        if not user32.IsWindow(target.hwnd):
            return None

        try:
            desktop = Desktop(backend="uia")

            window = desktop.window(
                handle=target.hwnd
            ).wrapper_object()

            descendants = window.descendants()

        except Exception as exc:

            self.engine.record(
                "UIA_ERROR",
                "UI_AUTOMATION",
                "UNAVAILABLE",
                error=str(exc)[:500]
            )

            return None

        controls = []

        focused_composer = False
        composer_text = None

        generation_indicator = False
        send_indicator = False

        visible_text = []

        for control in descendants:

            control_type = self.safe_call(
                control,
                "control_type",
                ""
            ) or ""

            class_name = self.safe_call(
                control,
                "class_name",
                ""
            ) or ""

            name = self.safe_call(
                control,
                "window_text",
                ""
            ) or ""

            name = str(name)[:2000]

            lower_name = name.lower()

            is_focused = bool(
                self.safe_call(
                    control,
                    "has_keyboard_focus",
                    False
                )
            )

            is_composer = (
                control_type == "Edit"
                and "prosemirror" in class_name.lower()
            )

            if is_composer:

                if is_focused:
                    focused_composer = True

                if self.session.capture_content:
                    composer_text = name

            if any(
                indicator in lower_name
                for indicator in self.GENERATION_INDICATORS
            ):
                generation_indicator = True

            if any(
                indicator == lower_name.strip()
                for indicator in self.SEND_INDICATORS
            ):
                send_indicator = True

            if name and control_type in (
                "Text",
                "Document",
                "ListItem",
            ):
                visible_text.append(name)

            controls.append({
                "control_type": control_type,
                "class_name": class_name[:300],
                "name": name,
                "focused": is_focused,
                "composer": is_composer,
            })

        text_snapshot = "\n".join(visible_text)

        text_snapshot = text_snapshot[
            :MAX_UIA_TEXT_LENGTH
        ]

        digest = hashlib.sha256(
            text_snapshot.encode(
                "utf-8",
                errors="replace"
            )
        ).hexdigest()

        snapshot = {
            "timestamp": datetime.now().astimezone().isoformat(),
            "foreground": get_foreground_hwnd() == target.hwnd,
            "focused_composer": focused_composer,
            "generation_indicator": generation_indicator,
            "send_indicator": send_indicator,
            "control_count": len(controls),
            "text_digest": digest,
            "composer_text": composer_text,
            "controls": controls,
        }

        with self.lock:

            if self.last_snapshot is None:

                self.engine.record(
                    "UIA_INITIALIZED",
                    "UI_AUTOMATION",
                    "OBSERVING",
                    controls=len(controls),
                    focused_composer=focused_composer,
                )

            if self.last_snapshot is not None:

                previous_focus = self.last_snapshot[
                    "focused_composer"
                ]

                if previous_focus != focused_composer:

                    self.engine.record(
                        "COMPOSER_FOCUS_CHANGED",
                        "UI_AUTOMATION",
                        (
                            "FOCUSED"
                            if focused_composer
                            else "UNFOCUSED"
                        )
                    )

                previous_generation = self.last_generation_indicator

                if generation_indicator and not previous_generation:

                    self.engine.record(
                        "THINKING_INDICATOR_DETECTED",
                        "UI_AUTOMATION",
                        "GENERATION_INDICATED",
                        confidence="HEURISTIC",
                    )

                if previous_generation and not generation_indicator:

                    self.engine.record(
                        "GENERATION_INDICATOR_DISAPPEARED",
                        "UI_AUTOMATION",
                        "INDICATOR_INACTIVE",
                        confidence="HEURISTIC",
                    )

                if digest != self.last_digest:

                    now = time.monotonic()

                    self.last_response_change = now

                    if self.enter_monotonic is not None:

                        if not self.response_started:

                            self.response_started = True

                            self.engine.record(
                                "RESPONSE_CONTENT_CHANGED",
                                "UI_AUTOMATION",
                                "RESPONSE_ACTIVITY_CANDIDATE",
                                confidence="HEURISTIC",
                            )

                self._check_completion(
                    generation_indicator
                )

            self.last_generation_indicator = generation_indicator
            self.last_digest = digest
            self.last_snapshot = snapshot

        return snapshot

    def notify_enter(self):

        with self.lock:

            self.enter_monotonic = time.monotonic()

            self.response_started = False
            self.response_completed = False

            self.last_response_change = 0.0

            self.last_digest = (
                self.last_snapshot["text_digest"]
                if self.last_snapshot else None
            )

            self.engine.record(
                "ENTER_PRESSED",
                "KEYBOARD",
                "USER_SUBMISSION_CANDIDATE",
                foreground=True,
                composer_focus=True,
                confidence="OBSERVED_KEY_EVENT",
            )

    def _check_completion(self, generation_indicator):

        if not self.response_started:
            return

        if self.response_completed:
            return

        if generation_indicator:
            return

        if self.last_response_change <= 0:
            return

        elapsed = (
            time.monotonic()
            - self.last_response_change
        )

        if elapsed < GENERATION_STABLE_SECONDS:
            return

        self.response_completed = True

        self.engine.record(
            "RESPONSE_STABLE",
            "UI_AUTOMATION",
            "POSSIBLE_COMPLETION",
            stable_seconds=round(elapsed, 2),
            confidence="HEURISTIC_NOT_CONFIRMED",
        )

    def reset(self):

        with self.lock:

            self.last_snapshot = None
            self.last_digest = None

            self.last_generation_indicator = False

            self.enter_monotonic = None

            self.response_started = False
            self.response_completed = False

            self.last_response_change = 0.0


# ============================================================================
# KEYBOARD MONITOR
# ============================================================================

class KeyboardMonitor:

    def __init__(self, session, observer, engine, event_queue):

        self.session = session
        self.observer = observer
        self.engine = engine

        self.event_queue = event_queue

        self.listener = None

        self.pressed = set()

        self.lock = threading.RLock()

        self.characters = []

        self.max_message_buffer = 100000

    @staticmethod
    def key_name(key):

        try:
            if key == keyboard.Key.enter:
                return "ENTER"

            if key == keyboard.Key.space:
                return "SPACE"

            if key == keyboard.Key.tab:
                return "TAB"

            if key == keyboard.Key.backspace:
                return "BACKSPACE"

            if key == keyboard.Key.delete:
                return "DELETE"

            if key == keyboard.Key.esc:
                return "ESC"

            if isinstance(key, keyboard.Key):
                return str(key).replace("Key.", "").upper()

            if key.char is not None:
                return key.char

        except Exception:
            pass

        return "UNKNOWN"

    def composer_is_focused(self):

        target = self.session.target

        if target is None:
            return False

        if get_foreground_hwnd() != target.hwnd:
            return False

        snapshot = self.observer.last_snapshot

        if snapshot is None:
            return False

        if not snapshot["foreground"]:
            return False

        return snapshot["focused_composer"]

    def on_press(self, key):

        if not self.session.is_active():
            return

        if not self.composer_is_focused():
            return

        name = self.key_name(key)

        with self.lock:

            self.pressed.add(name)

            modifiers = [
                item for item in self.pressed
                if item in (
                    "CTRL",
                    "ALT",
                    "SHIFT",
                    "CMD",
                )
            ]

            if name == "ENTER":

                self.observer.notify_enter()

                self.event_queue.put(
                    ("ENTER", None)
                )

                return

            self.engine.record(
                "KEY_PRESSED",
                "KEYBOARD",
                "OBSERVED",
                key=name if len(name) > 1 else "CHARACTER",
                modifiers=modifiers,
            )

            if self.session.capture_content:

                if name == "SPACE":
                    self.characters.append(" ")

                elif name == "BACKSPACE":

                    if self.characters:
                        self.characters.pop()

                elif name == "TAB":
                    self.characters.append("\t")

                elif name == "DELETE":
                    self.characters.clear()

                elif (
                    len(name) == 1
                    and not modifiers
                ):
                    self.characters.append(name)

                if len(self.characters) > self.max_message_buffer:
                    self.characters = self.characters[
                        -self.max_message_buffer:
                    ]

    def on_release(self, key):

        name = self.key_name(key)

        with self.lock:
            self.pressed.discard(name)

    def start(self):

        if self.listener is not None:
            return

        self.listener = keyboard.Listener(
            on_press=self.on_press,
            on_release=self.on_release,
        )

        self.listener.start()

        self.engine.record(
            "KEYBOARD_LISTENER_STARTED",
            "KEYBOARD",
            "READY",
        )

    def stop(self):

        if self.listener:

            self.listener.stop()

            self.listener = None

        with self.lock:
            self.pressed.clear()

    def get_message_buffer(self):

        with self.lock:
            return "".join(self.characters)


# ============================================================================
# SCREEN OBSERVER
# ============================================================================

class ScreenObserver:

    def __init__(self, session, engine):

        self.session = session
        self.engine = engine

        self.enabled = False
        self.last_digest = None

        self.sct = None

    def start(self):

        if mss is None:
            return False

        try:
            self.sct = mss.mss()
            self.enabled = True

            return True

        except Exception as exc:

            logger.warning(
                "Screen observer unavailable: %s",
                exc
            )

            return False

    def inspect(self):

        if not self.enabled:
            return None

        target = self.session.target

        if target is None:
            return None

        if get_foreground_hwnd() != target.hwnd:
            return None

        try:

            rect = target.rectangle

            monitors = self.sct.monitors

            virtual = monitors[0]

            left = max(rect["left"], virtual["left"])
            top = max(rect["top"], virtual["top"])

            right = min(
                rect["right"],
                virtual["left"] + virtual["width"]
            )

            bottom = min(
                rect["bottom"],
                virtual["top"] + virtual["height"]
            )

            if right <= left or bottom <= top:
                return None

            shot = self.sct.grab({
                "left": left,
                "top": top,
                "width": right - left,
                "height": bottom - top,
            })

            digest = hashlib.sha256(
                shot.raw
            ).hexdigest()

            changed = (
                self.last_digest is not None
                and digest != self.last_digest
            )

            self.last_digest = digest

            if changed:

                self.engine.record(
                    "SCREEN_CHANGED",
                    "SCREEN_OBSERVER",
                    "VISUAL_CHANGE",
                    confidence="VISUAL_HEURISTIC",
                )

            return {
                "digest": digest,
                "changed": changed,
            }

        except Exception as exc:

            self.engine.record(
                "SCREEN_OBSERVER_ERROR",
                "SCREEN_OBSERVER",
                "UNAVAILABLE",
                error=str(exc)[:300],
            )

            self.enabled = False

            return None

    def stop(self):

        self.enabled = False

        if self.sct:

            try:
                self.sct.close()
            except Exception:
                pass

            self.sct = None


# ============================================================================
# REPORT GENERATOR
# ============================================================================

class ReportGenerator:

    def __init__(self, engine, session, observer, keyboard_monitor):

        self.engine = engine
        self.session = session

        self.observer = observer
        self.keyboard_monitor = keyboard_monitor

    def generate(self):

        session_data = self.session.snapshot()

        if not session_data["session_id"]:
            return None

        session_id = session_data["session_id"]

        output = SESSION_DIR / session_id

        output.mkdir(
            parents=True,
            exist_ok=True
        )

        events = self.engine.snapshot()

        message = None

        if session_data["capture_content"]:
            message = self.keyboard_monitor.get_message_buffer()

        report = {
            "metadata": {
                "application": APP_NAME,
                "version": VERSION,
                "author": AUTHOR,
                "agent": AGENT,
                "generated": datetime.now().astimezone().isoformat(),
                "python": sys.version,
                "mode": "CONTROLLED",
                "safety": {
                    "automated_typing": False,
                    "automated_submission": False,
                    "enter_simulation": False,
                    "invoke_execution": False,
                    "default_action_execution": False,
                    "clipboard_access": False,
                },
            },

            "session": session_data,

            "assessment": {
                "enter_observed": any(
                    event["event_type"] == "ENTER_PRESSED"
                    for event in events
                ),

                "thinking_state": "HEURISTIC_ONLY",

                "response_start": "HEURISTIC_ONLY",

                "response_completion": "HEURISTIC_ONLY",

                "native_generation_state": "NOT_VERIFIED",
            },

            "message_capture": {
                "enabled": session_data["capture_content"],
                "content": message,
                "limitations": [
                    "Pasted text is not captured by keyboard character events.",
                    "Keyboard events outside the focused composer are discarded.",
                    "Text capture does not reconstruct every editing operation.",
                ],
            },

            "final_observation": (
                self.observer.last_snapshot
            ),

            "events": events,
        }

        json_path = output / "discovery_report.json"
        txt_path = output / "discovery_report.txt"
        jsonl_path = output / "events.jsonl"

        json_path.write_text(
            json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
                default=str,
            ),
            encoding="utf-8",
        )

        with txt_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                "GASPAR OS | KEYBOARD DISCOVERY REPORT\n"
            )

            file.write("=" * 72 + "\n")

            file.write(
                f"VERSION: {VERSION}\n"
            )

            file.write(
                f"SESSION: {session_id}\n"
            )

            file.write(
                f"EVENTS: {len(events)}\n"
            )

            file.write(
                f"CONTENT CAPTURE: "
                f"{session_data['capture_content']}\n"
            )

            file.write("\nASSESSMENT\n")

            file.write(
                json.dumps(
                    report["assessment"],
                    indent=2,
                    ensure_ascii=False,
                )
            )

            file.write("\n\nEVENT TIMELINE\n")

            file.write("=" * 72 + "\n")

            for event in events:

                file.write(
                    f"{event['sequence']:06d} | "
                    f"{event['timestamp']} | "
                    f"{event['event_type']} | "
                    f"{event['source']} | "
                    f"{event['state']}\n"
                )

                if event["details"]:

                    file.write(
                        json.dumps(
                            event["details"],
                            ensure_ascii=False,
                            default=str,
                        )
                        + "\n"
                    )

        with jsonl_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            for event in events:

                file.write(
                    json.dumps(
                        event,
                        ensure_ascii=False,
                        default=str,
                    )
                    + "\n"
                )

        logger.info(
            "Reports generated: %s",
            output
        )

        return output


# ============================================================================
# APPLICATION
# ============================================================================

class GASPARKeyboardDiscovery(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title(
            f"{APP_NAME} | v{VERSION}"
        )

        self.geometry("1020x760")
        self.minsize(820, 620)

        self.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )

        self.engine = EventEngine()

        self.session = SessionManager()

        self.observer = UIAutomationObserver(
            self.session,
            self.engine
        )

        self.event_queue = queue.Queue()

        self.keyboard_monitor = KeyboardMonitor(
            self.session,
            self.observer,
            self.engine,
            self.event_queue
        )

        self.screen_observer = ScreenObserver(
            self.session,
            self.engine
        )

        self.report_generator = ReportGenerator(
            self.engine,
            self.session,
            self.observer,
            self.keyboard_monitor
        )

        self.windows = []

        self.running = False
        self.closing = False

        self.last_snapshot_time = 0

        self.build_ui()

        self.refresh_windows()

        self.after(
            POLL_INTERVAL_MS,
            self.monitor_tick
        )

        self.after(
            150,
            self.process_queue
        )

        logger.info(
            "%s %s initialized.",
            APP_NAME,
            VERSION
        )

    # ------------------------------------------------------------------------
    # USER INTERFACE
    # ------------------------------------------------------------------------

    def build_ui(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(
            self,
            corner_radius=12
        )

        header.grid(
            row=0,
            column=0,
            padx=18,
            pady=(18, 10),
            sticky="ew"
        )

        ctk.CTkLabel(
            header,
            text="GASPAR OS",
            font=FONT_TITLE,
            text_color=COLOR_PRIMARY,
        ).pack(
            anchor="w",
            padx=18,
            pady=(12, 0)
        )

        ctk.CTkLabel(
            header,
            text="KEYBOARD DISCOVERY  |  VERSION 1.2.0",
            font=FONT_SECTION,
        ).pack(
            anchor="w",
            padx=18,
            pady=(2, 12)
        )

        # TARGET WINDOW

        target_frame = ctk.CTkFrame(
            self,
            corner_radius=12
        )

        target_frame.grid(
            row=1,
            column=0,
            padx=18,
            pady=8,
            sticky="ew"
        )

        target_frame.grid_columnconfigure(
            0,
            weight=1
        )

        ctk.CTkLabel(
            target_frame,
            text="TARGET WINDOW",
            font=FONT_SECTION,
        ).grid(
            row=0,
            column=0,
            padx=14,
            pady=(12, 5),
            sticky="w"
        )

        self.window_var = ctk.StringVar(
            value="Select ChatGPT window"
        )

        self.window_menu = ctk.CTkOptionMenu(
            target_frame,
            variable=self.window_var,
            values=["Select ChatGPT window"],
            width=600,
            command=self.select_window,
        )

        self.window_menu.grid(
            row=1,
            column=0,
            padx=14,
            pady=(4, 8),
            sticky="ew"
        )

        ctk.CTkButton(
            target_frame,
            text="REFRESH WINDOWS",
            width=160,
            command=self.refresh_windows,
        ).grid(
            row=1,
            column=1,
            padx=14,
            pady=8
        )

        self.window_info = ctk.CTkLabel(
            target_frame,
            text="No window selected.",
            font=FONT_SMALL,
            text_color="gray",
        )

        self.window_info.grid(
            row=2,
            column=0,
            columnspan=2,
            padx=14,
            pady=(0, 12),
            sticky="w"
        )

        # OBSERVATION CONFIGURATION

        settings = ctk.CTkFrame(
            self,
            corner_radius=12
        )

        settings.grid(
            row=2,
            column=0,
            padx=18,
            pady=8,
            sticky="ew"
        )

        self.content_var = ctk.BooleanVar(
            value=False
        )

        self.screen_var = ctk.BooleanVar(
            value=False
        )

        self.content_checkbox = ctk.CTkCheckBox(
            settings,
            text="CAPTURE MESSAGE CONTENT (OPT-IN)",
            variable=self.content_var,
            font=FONT_BODY,
        )

        self.content_checkbox.pack(
            anchor="w",
            padx=14,
            pady=(12, 6)
        )

        self.screen_checkbox = ctk.CTkCheckBox(
            settings,
            text="ENABLE SCREEN CHANGE OBSERVER",
            variable=self.screen_var,
            font=FONT_BODY,
        )

        self.screen_checkbox.pack(
            anchor="w",
            padx=14,
            pady=(4, 12)
        )

        # MAIN MONITORING AREA

        main = ctk.CTkFrame(
            self,
            corner_radius=12
        )

        main.grid(
            row=3,
            column=0,
            padx=18,
            pady=8,
            sticky="nsew"
        )

        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        status_frame = ctk.CTkFrame(
            main,
            fg_color="transparent"
        )

        status_frame.grid(
            row=0,
            column=0,
            padx=12,
            pady=10,
            sticky="ew"
        )

        status_frame.grid_columnconfigure(
            0,
            weight=1
        )

        self.status_label = ctk.CTkLabel(
            status_frame,
            text="STANDBY",
            font=FONT_SECTION,
            text_color=COLOR_WARNING,
        )

        self.status_label.grid(
            row=0,
            column=0,
            sticky="w"
        )

        self.event_counter = ctk.CTkLabel(
            status_frame,
            text="EVENTS: 0",
            font=FONT_SMALL,
        )

        self.event_counter.grid(
            row=0,
            column=1,
            sticky="e"
        )

        self.log_box = ctk.CTkTextbox(
            main,
            font=("Consolas", 10),
            wrap="word",
        )

        self.log_box.grid(
            row=1,
            column=0,
            padx=12,
            pady=(4, 12),
            sticky="nsew"
        )

        # BUTTONS

        controls = ctk.CTkFrame(
            self,
            corner_radius=12
        )

        controls.grid(
            row=4,
            column=0,
            padx=18,
            pady=(8, 18),
            sticky="ew"
        )

        for index in range(4):
            controls.grid_columnconfigure(
                index,
                weight=1
            )

        self.start_button = ctk.CTkButton(
            controls,
            text="START",
            fg_color=COLOR_SUCCESS,
            command=self.start_monitoring,
        )

        self.start_button.grid(
            row=0,
            column=0,
            padx=8,
            pady=12,
            sticky="ew"
        )

        self.pause_button = ctk.CTkButton(
            controls,
            text="PAUSE",
            command=self.pause_monitoring,
            state="disabled",
        )

        self.pause_button.grid(
            row=0,
            column=1,
            padx=8,
            pady=12,
            sticky="ew"
        )

        self.resume_button = ctk.CTkButton(
            controls,
            text="RESUME",
            command=self.resume_monitoring,
            state="disabled",
        )

        self.resume_button.grid(
            row=0,
            column=2,
            padx=8,
            pady=12,
            sticky="ew"
        )

        self.stop_button = ctk.CTkButton(
            controls,
            text="STOP",
            fg_color=COLOR_DANGER,
            command=self.stop_monitoring,
            state="disabled",
        )

        self.stop_button.grid(
            row=0,
            column=3,
            padx=8,
            pady=12,
            sticky="ew"
        )

        self.append_log(
            "GASPAR Keyboard Discovery initialized."
        )

        self.append_log(
            "Capture policy: CONTROLLED."
        )

        self.append_log(
            "Keyboard capture is inactive until START."
        )

    # ------------------------------------------------------------------------
    # LOGGING
    # ------------------------------------------------------------------------

    def append_log(self, message):

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        self.log_box.insert(
            "end",
            f"{timestamp} | {message}\n"
        )

        self.log_box.see("end")

    # ------------------------------------------------------------------------
    # WINDOW DISCOVERY
    # ------------------------------------------------------------------------

    def refresh_windows(self):

        self.windows = enumerate_chatgpt_windows()

        values = []

        for index, window in enumerate(self.windows):

            label = (
                f"[{index}] "
                f"HWND={window.hwnd} | "
                f"PID={window.pid} | "
                f"{window.width}x{window.height} | "
                f"{'VISIBLE' if window.visible else 'HIDDEN'} | "
                f"{window.title}"
            )

            values.append(label)

        if not values:
            values = ["No ChatGPT windows found"]

        self.window_menu.configure(
            values=values
        )

        if self.windows:

            self.window_var.set(values[0])

            self.select_window(values[0])

        else:

            self.window_var.set(values[0])

            self.window_info.configure(
                text="No ChatGPT window detected."
            )

        self.append_log(
            f"Window discovery completed: {len(self.windows)} candidates."
        )

    def select_window(self, selection):

        if self.running:
            return

        match = re.match(
            r"\[(\d+)\]",
            selection
        )

        if not match:
            return

        index = int(match.group(1))

        if index >= len(self.windows):
            return

        target = self.windows[index]

        if not target.visible:
            self.window_info.configure(
                text="WARNING: Selected window is hidden."
            )

            return

        self.session.target = target

        self.window_info.configure(
            text=(
                f"HWND={target.hwnd} | "
                f"PID={target.pid} | "
                f"RECT={target.rectangle}"
            )
        )

        self.append_log(
            f"Target selected: HWND={target.hwnd}."
        )

    # ------------------------------------------------------------------------
    # MONITORING CONTROLS
    # ------------------------------------------------------------------------

    def start_monitoring(self):

        if self.running:
            return

        target = self.session.target

        if target is None:
            self.append_log(
                "ERROR: Select a ChatGPT window first."
            )

            return

        if not user32.IsWindow(target.hwnd):
            self.append_log(
                "ERROR: Selected window no longer exists."
            )

            return

        if not user32.IsWindowVisible(target.hwnd):
            self.append_log(
                "ERROR: Selected window is not visible."
            )

            return

        try:

            self.session.start(
                target,
                self.content_var.get()
            )

            self.observer.reset()

            if self.screen_var.get():

                result = self.screen_observer.start()

                self.append_log(
                    "Screen observer: "
                    + ("ENABLED" if result else "UNAVAILABLE")
                )

            self.keyboard_monitor.start()

            self.running = True

            self.status_label.configure(
                text="ARMED | CONTROLLED CAPTURE",
                text_color=COLOR_SUCCESS,
            )

            self.start_button.configure(
                state="disabled"
            )

            self.pause_button.configure(
                state="normal"
            )

            self.stop_button.configure(
                state="normal"
            )

            self.window_menu.configure(
                state="disabled"
            )

            self.content_checkbox.configure(
                state="disabled"
            )

            self.screen_checkbox.configure(
                state="disabled"
            )

            self.engine.record(
                "SESSION_STARTED",
                "SESSION_MANAGER",
                "ARMED",
                hwnd=target.hwnd,
                content_capture=self.content_var.get(),
            )

            self.append_log(
                "SESSION STARTED. Monitoring is armed."
            )

            self.append_log(
                "Only events inside the focused composer are recorded."
            )

            self.append_log(
                "Bring ChatGPT to the foreground and focus its composer."
            )

        except Exception as exc:

            self.session.stop()

            self.running = False

            self.append_log(
                f"START ERROR: {exc}"
            )

            logger.exception(
                "Unable to start monitoring."
            )

    def pause_monitoring(self):

        if not self.running:
            return

        self.session.pause()

        self.status_label.configure(
            text="PAUSED",
            text_color=COLOR_WARNING,
        )

        self.pause_button.configure(
            state="disabled"
        )

        self.resume_button.configure(
            state="normal"
        )

        self.engine.record(
            "SESSION_PAUSED",
            "SESSION_MANAGER",
            "PAUSED",
        )

        self.append_log(
            "Session paused. Keyboard events are discarded."
        )

    def resume_monitoring(self):

        if not self.running:
            return

        self.session.resume()

        self.status_label.configure(
            text="ARMED | CONTROLLED CAPTURE",
            text_color=COLOR_SUCCESS,
        )

        self.pause_button.configure(
            state="normal"
        )

        self.resume_button.configure(
            state="disabled"
        )

        self.engine.record(
            "SESSION_RESUMED",
            "SESSION_MANAGER",
            "ARMED",
        )

        self.append_log(
            "Session resumed."
        )

    def stop_monitoring(self):

        if not self.running:
            return

        self.session.stop()

        self.keyboard_monitor.stop()

        self.screen_observer.stop()

        self.running = False

        self.status_label.configure(
            text="STOPPED",
            text_color=COLOR_DANGER,
        )

        self.start_button.configure(
            state="normal"
        )

        self.pause_button.configure(
            state="disabled"
        )

        self.resume_button.configure(
            state="disabled"
        )

        self.stop_button.configure(
            state="disabled"
        )

        self.window_menu.configure(
            state="normal"
        )

        self.content_checkbox.configure(
            state="normal"
        )

        self.screen_checkbox.configure(
            state="normal"
        )

        self.engine.record(
            "SESSION_STOPPED",
            "SESSION_MANAGER",
            "STOPPED",
        )

        self.append_log(
            "Session stopped."
        )

        self.save_reports()

    # ------------------------------------------------------------------------
    # MONITORING ENGINE
    # ------------------------------------------------------------------------

    def monitor_tick(self):

        if self.closing:
            return

        try:

            if self.running and self.session.is_active():

                now = time.monotonic()

                snapshot = self.observer.inspect()

                if snapshot:

                    self.last_snapshot_time = now

                    if (
                        snapshot["focused_composer"]
                        and snapshot["foreground"]
                    ):

                        pass

                if self.screen_observer.enabled:
                    self.screen_observer.inspect()

                if snapshot:

                    if (
                        self.observer.response_completed
                        and not getattr(
                            self,
                            "_completion_notified",
                            False
                        )
                    ):

                        self._completion_notified = True

                        self.bell()

                        self.append_log(
                            "Possible response completion detected."
                        )

                self.event_counter.configure(
                    text=f"EVENTS: {self.engine.count()}"
                )

        except Exception as exc:

            logger.exception(
                "Monitor tick failed."
            )

            self.append_log(
                f"MONITOR ERROR: {exc}"
            )

        finally:

            self.after(
                POLL_INTERVAL_MS,
                self.monitor_tick
            )

    # ------------------------------------------------------------------------
    # QUEUE
    # ------------------------------------------------------------------------

    def process_queue(self):

        if self.closing:
            return

        try:

            while True:

                event_type, payload = (
                    self.event_queue.get_nowait()
                )

                if event_type == "ENTER":

                    self._completion_notified = False

                    self.append_log(
                        "ENTER OBSERVED in focused ChatGPT composer."
                    )

        except queue.Empty:
            pass

        self.after(
            150,
            self.process_queue
        )

    # ------------------------------------------------------------------------
    # REPORTS
    # ------------------------------------------------------------------------

    def save_reports(self):

        try:

            output = self.report_generator.generate()

            if output:

                self.append_log(
                    f"REPORTS SAVED: {output}"
                )

                logger.info(
                    "Session reports saved successfully."
                )

        except Exception as exc:

            logger.exception(
                "Report generation failed."
            )

            self.append_log(
                f"REPORT ERROR: {exc}"
            )

    # ------------------------------------------------------------------------
    # SHUTDOWN
    # ------------------------------------------------------------------------

    def on_close(self):

        if self.closing:
            return

        self.closing = True

        try:

            if self.running:

                self.session.stop()

                self.keyboard_monitor.stop()

                self.screen_observer.stop()

                self.running = False

                self.engine.record(
                    "SESSION_STOPPED",
                    "SESSION_MANAGER",
                    "APPLICATION_CLOSED",
                )

                self.save_reports()

        except Exception:

            logger.exception(
                "Shutdown error."
            )

        finally:

            self.keyboard_monitor.stop()

            self.screen_observer.stop()

            self.destroy()


# ============================================================================
# APPLICATION ENTRY POINT
# ============================================================================

def main():

    application = None

    try:

        logger.info(
            "=" * 72
        )

        logger.info(
            "%s VERSION %s",
            APP_NAME,
            VERSION
        )

        logger.info(
            "AUTHOR: %s",
            AUTHOR
        )

        logger.info(
            "AGENT: %s",
            AGENT
        )

        logger.info(
            "MODE: CONTROLLED CAPTURE"
        )

        logger.info(
            "OUTPUT: %s",
            BASE_DIR
        )

        logger.info(
            "=" * 72
        )

        application = GASPARKeyboardDiscovery()

        application.mainloop()

    except KeyboardInterrupt:

        logger.warning(
            "Application interrupted by user."
        )

    except Exception as exc:

        logger.critical(
            "FATAL ERROR: %s",
            exc
        )

        logger.critical(
            traceback.format_exc()
        )

        try:

            if application:
                application.destroy()

        except Exception:
            pass

        print("\nGASPAR KEYBOARD DISCOVERY ERROR")
        print("=" * 72)
        print(str(exc))
        print(traceback.format_exc())

        input(
            "\nPress ENTER to close..."
        )

    finally:

        logger.info(
            "Application terminated."
        )


if __name__ == "__main__":
    main()
