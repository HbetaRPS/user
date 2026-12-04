
# ================================================================
# GASPAR OS | GASPAR WRITE TEXT
# VERSION: 1.0.2
# AUTHOR: Hamilton R. Betancourt
# AGENT: ChatGPT OpenAI
#
# CONTROLLED CHATGPT DESKTOP INTERACTION
# WINDOW DISCOVERY | COMPOSER DISCOVERY | WRITE | SEND | READ
#
# ALL SESSION REPORTS: TXT
# WRITE TEXT NEVER SENDS AUTOMATICALLY.
# ================================================================

from __future__ import annotations

import ctypes
import queue
import sys
import threading
import time
import traceback

from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText


# ================================================================
# DEPENDENCIES
# ================================================================

try:
    import psutil
    import win32clipboard
    import win32con
    import win32gui
    import win32process

    from pywinauto import Desktop
    from pywinauto.keyboard import send_keys

except ImportError as exc:
    raise SystemExit(
        "DEPENDENCIA FALTANTE.\n\n"
        "Ejecuta:\n"
        "py -3.13 -m pip install pywinauto pywin32 psutil\n\n"
        f"Detalle: {exc}"
    )


# ================================================================
# CONFIGURATION
# ================================================================

APP_NAME = "GASPAR WRITE TEXT"
VERSION = "1.0.2"

AUTHOR = "Hamilton R. Betancourt"
AGENT = "ChatGPT OpenAI"

TARGET_PROCESS = "chatgpt.exe"
TARGET_WINDOW_CLASS = "Chrome_WidgetWin_1"

KNOWN_COMPOSER_NAME = "Ask ChatGPT"
KNOWN_COMPOSER_CLASS = "ProseMirror"

DEFAULT_TEXT = (
    "Permiteme escribir el texto que yo quiera, y haz que sea un "
    "inicia y lee como el keyboard discovery para intentar "
    "desarollar una conversacion en un nuevo chat"
)

OUTPUT_ROOT = Path.home() / "Documents" / "GASPAR_WRITE_TEXT"

RESPONSE_TIMEOUT = 120
POLL_INTERVAL = 1.0
STABLE_POLLS = 3

MIN_COMPOSER_SCORE = 4

VERIFIED = "VERIFIED"
PARTIAL = "PARTIALLY VERIFIED"
NOT_VERIFIED = "NOT VERIFIED"
FAILED = "FAILED"


# ================================================================
# WINDOWS FOCUS API
# ================================================================

user32 = ctypes.windll.user32


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("flags", ctypes.c_ulong),
        ("hwndActive", ctypes.c_void_p),
        ("hwndFocus", ctypes.c_void_p),
        ("hwndCapture", ctypes.c_void_p),
        ("hwndMenuOwner", ctypes.c_void_p),
        ("hwndMoveSize", ctypes.c_void_p),
        ("hwndCaret", ctypes.c_void_p),
        ("rcCaret", ctypes.c_long * 4),
    ]


def get_focused_hwnd(thread_id):
    info = GUITHREADINFO()
    info.cbSize = ctypes.sizeof(GUITHREADINFO)

    try:
        result = user32.GetGUIThreadInfo(
            thread_id,
            ctypes.byref(info)
        )

        if result and info.hwndFocus:
            return int(info.hwndFocus)

    except Exception:
        pass

    return None


# ================================================================
# TXT SESSION LOGGER
# ================================================================

class SessionLogger:

    def __init__(self, save_content=False):

        self.lock = threading.RLock()
        self.save_content = save_content
        self.closed = False

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        self.session_dir = (
            OUTPUT_ROOT / f"SESSION_{timestamp}"
        )

        self.session_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.report_path = (
            self.session_dir / "GASPAR_WRITE_TEXT_REPORT.txt"
        )

        self.events = []

        self._write_header()

        self.record(
            "SESSION_STARTED",
            VERIFIED,
            {
                "version": VERSION,
                "author": AUTHOR,
                "agent": AGENT,
                "report": self.report_path,
            }
        )

    def _write_header(self):

        lines = [
            "=" * 76,
            "GASPAR OS | GASPAR WRITE TEXT",
            "SESSION REPORT",
            "=" * 76,
            f"VERSION: {VERSION}",
            f"AUTHOR: {AUTHOR}",
            f"AGENT: {AGENT}",
            f"GENERATED: {datetime.now().astimezone().isoformat()}",
            "",
            "REPORT FORMAT: TXT",
            "MESSAGE CONTENT: EXCLUDED BY DEFAULT",
            "WRITE TEXT: DOES NOT SUBMIT AUTOMATICALLY",
            "",
            "=" * 76,
            "EVENT LOG",
            "=" * 76,
            "",
        ]

        self.report_path.write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

    def record(self, event, status, details=None):

        details = details or {}

        timestamp = datetime.now().astimezone().isoformat()

        with self.lock:

            if self.closed:
                return

            self.events.append({
                "timestamp": timestamp,
                "event": event,
                "status": status,
                "details": details,
            })

            lines = [
                f"[{timestamp}]",
                f"EVENT: {event}",
                f"STATUS: {status}",
            ]

            for key, value in details.items():

                value = str(value)

                lines.append(
                    f"{key}: {value}"
                )

            lines.extend([
                "-" * 76,
                "",
            ])

            with self.report_path.open(
                "a",
                encoding="utf-8"
            ) as file:

                file.write("\n".join(lines))
                file.flush()

    def export(self):

        with self.lock:

            if self.closed:
                return

            lines = [
                "",
                "=" * 76,
                "SESSION SUMMARY",
                "=" * 76,
                f"TOTAL EVENTS: {len(self.events)}",
                f"REPORT: {self.report_path}",
                f"FINISHED: {datetime.now().astimezone().isoformat()}",
                "",
            ]

            for event in self.events:

                lines.append(
                    f"{event['timestamp']} | "
                    f"{event['event']} | "
                    f"{event['status']}"
                )

            with self.report_path.open(
                "a",
                encoding="utf-8"
            ) as file:

                file.write("\n".join(lines))
                file.flush()

            self.closed = True


# ================================================================
# WINDOW DISCOVERY
# ================================================================

class WindowDiscovery:

    def discover(self):

        desktop = Desktop(backend="uia")
        candidates = []

        for window in desktop.windows():

            try:

                hwnd = window.handle

                if not hwnd or not win32gui.IsWindow(hwnd):
                    continue

                if not win32gui.IsWindowVisible(hwnd):
                    continue

                _, pid = win32process.GetWindowThreadProcessId(
                    hwnd
                )

                process_name = (
                    psutil.Process(pid).name().lower()
                )

                class_name = win32gui.GetClassName(hwnd)
                title = win32gui.GetWindowText(hwnd)

                if process_name != TARGET_PROCESS:
                    continue

                if class_name != TARGET_WINDOW_CLASS:
                    continue

                candidates.append({
                    "wrapper": window,
                    "hwnd": hwnd,
                    "pid": pid,
                    "process": process_name,
                    "class_name": class_name,
                    "title": title,
                })

            except Exception:
                continue

        if not candidates:

            raise RuntimeError(
                "No se encontró ChatGPT Desktop.\n\n"
                "Verifica que ChatGPT esté abierto."
            )

        foreground = win32gui.GetForegroundWindow()

        candidates.sort(
            key=lambda item: item["hwnd"] == foreground,
            reverse=True
        )

        return candidates[0]


# ================================================================
# COMPOSER DISCOVERY
# ================================================================

class ComposerDiscovery:

    @staticmethod
    def inspect_control(control):

        info = control.element_info

        name = str(info.name or "").strip()
        class_name = str(info.class_name or "").strip()
        automation_id = str(info.automation_id or "").strip()
        control_type = str(info.control_type or "").strip()

        try:
            visible = bool(info.visible)
        except Exception:
            visible = False

        try:
            enabled = bool(info.enabled)
        except Exception:
            enabled = False

        score = 0
        reasons = []

        normalized_name = name.casefold()
        normalized_class = class_name.casefold()
        normalized_id = automation_id.casefold()

        if normalized_class == KNOWN_COMPOSER_CLASS.casefold():

            score += 5
            reasons.append("EXACT_CLASS_PROSEMIRROR")

        elif "prosemirror" in normalized_class:

            score += 5
            reasons.append("PARTIAL_CLASS_PROSEMIRROR")

        elif "composer" in normalized_class:

            score += 3
            reasons.append("CLASS_COMPOSER")

        if normalized_name == KNOWN_COMPOSER_NAME.casefold():

            score += 5
            reasons.append("EXACT_NAME_ASK_CHATGPT")

        elif (
            "ask chatgpt" in normalized_name
            or "ask chat gpt" in normalized_name
        ):

            score += 4
            reasons.append("PARTIAL_NAME_ASK_CHATGPT")

        elif "chatgpt" in normalized_name:

            score += 2
            reasons.append("NAME_CHATGPT")

        elif "chat" in normalized_name:

            score += 1
            reasons.append("NAME_CHAT")

        if "composer" in normalized_id:

            score += 2
            reasons.append("AUTOMATION_ID_COMPOSER")

        if visible:

            score += 1
            reasons.append("VISIBLE")

        if enabled:

            score += 1
            reasons.append("ENABLED")

        try:

            rect = control.rectangle()

            if rect.width() > 200 and rect.height() > 20:

                score += 1
                reasons.append("EDITOR_LIKE_DIMENSIONS")

        except Exception:
            pass

        return {
            "control": control,
            "name": name,
            "class_name": class_name,
            "automation_id": automation_id,
            "control_type": control_type,
            "visible": visible,
            "enabled": enabled,
            "score": score,
            "reasons": reasons,
        }

    def discover(self, window_data):

        root = window_data["wrapper"]

        edits = root.descendants(
            control_type="Edit"
        )

        inspected = []

        for control in edits:

            try:

                inspected.append(
                    self.inspect_control(control)
                )

            except Exception:
                continue

        inspected.sort(
            key=lambda item: (
                item["score"],
                item["visible"],
                item["enabled"],
            ),
            reverse=True
        )

        if not inspected:

            raise RuntimeError(
                "UI Automation no devolvió controles Edit."
            )

        eligible = [
            item for item in inspected
            if item["score"] >= MIN_COMPOSER_SCORE
        ]

        if not eligible:

            diagnostic = self.format_candidates(inspected)

            raise RuntimeError(
                "No se encontró un compositor que cumpla "
                f"el umbral mínimo de {MIN_COMPOSER_SCORE}.\n\n"
                f"{diagnostic}"
            )

        if (
            len(eligible) > 1
            and eligible[0]["score"] == eligible[1]["score"]
        ):

            raise RuntimeError(
                "Hay varios candidatos con la misma puntuación.\n"
                "No se seleccionará uno arbitrariamente.\n\n"
                + self.format_candidates(eligible)
            )

        selected = eligible[0]
        selected["all_candidates"] = inspected

        return selected

    @staticmethod
    def format_candidates(candidates):

        lines = []

        for index, item in enumerate(candidates, 1):

            lines.append(
                f"CANDIDATE {index}\n"
                f"  SCORE: {item['score']}\n"
                f"  TYPE: {item['control_type']}\n"
                f"  NAME: {item['name']!r}\n"
                f"  CLASS: {item['class_name']!r}\n"
                f"  AUTOMATION ID: {item['automation_id']!r}\n"
                f"  VISIBLE: {item['visible']}\n"
                f"  ENABLED: {item['enabled']}\n"
                f"  REASONS: {', '.join(item['reasons'])}"
            )

        return "\n\n".join(lines)


# ================================================================
# TARGET VALIDATION
# ================================================================

class TargetValidator:

    @staticmethod
    def validate_window(window_data):

        hwnd = window_data["hwnd"]

        if not win32gui.IsWindow(hwnd):
            raise RuntimeError("La ventana ChatGPT dejó de existir.")

        if not win32gui.IsWindowVisible(hwnd):
            raise RuntimeError("La ventana ChatGPT dejó de estar visible.")

        _, current_pid = win32process.GetWindowThreadProcessId(
            hwnd
        )

        if current_pid != window_data["pid"]:
            raise RuntimeError("El PID de la ventana cambió.")

        if win32gui.GetClassName(hwnd) != TARGET_WINDOW_CLASS:
            raise RuntimeError("La clase de ventana cambió.")

        return True

    @staticmethod
    def validate_foreground(window_data):

        TargetValidator.validate_window(window_data)

        if (
            win32gui.GetForegroundWindow()
            != window_data["hwnd"]
        ):

            raise RuntimeError(
                "ChatGPT no es la ventana activa. "
                "Operación cancelada."
            )

        return True

    @staticmethod
    def validate_focus(window_data):

        TargetValidator.validate_foreground(
            window_data
        )

        thread_id, _ = win32process.GetWindowThreadProcessId(
            window_data["hwnd"]
        )

        focused = get_focused_hwnd(thread_id)

        if focused:

            root = window_data["hwnd"]

            if (
                focused != root
                and not win32gui.IsChild(root, focused)
            ):

                raise RuntimeError(
                    "El foco de teclado pertenece a otro control."
                )

        return True


# ================================================================
# CLIPBOARD WRITER
# ================================================================

class ClipboardWriter:

    @staticmethod
    def read_text():

        try:

            win32clipboard.OpenClipboard()

            if win32clipboard.IsClipboardFormatAvailable(
                win32con.CF_UNICODETEXT
            ):

                return win32clipboard.GetClipboardData(
                    win32con.CF_UNICODETEXT
                )

        except Exception:
            return None

        finally:

            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

        return None

    @staticmethod
    def write_clipboard(text):

        last_error = None

        for _ in range(5):

            opened = False

            try:

                win32clipboard.OpenClipboard()
                opened = True

                win32clipboard.EmptyClipboard()

                win32clipboard.SetClipboardData(
                    win32con.CF_UNICODETEXT,
                    text
                )

                return

            except Exception as exc:

                last_error = exc
                time.sleep(0.15)

            finally:

                if opened:

                    try:
                        win32clipboard.CloseClipboard()
                    except Exception:
                        pass

        raise RuntimeError(
            f"No se pudo escribir en el portapapeles: {last_error}"
        )

    @staticmethod
    def insert(text):

        if not text:
            raise ValueError("El texto está vacío.")

        previous = ClipboardWriter.read_text()

        ClipboardWriter.write_clipboard(text)

        try:

            send_keys("^v", pause=0.05)

        finally:

            if previous is not None:

                try:
                    ClipboardWriter.write_clipboard(previous)
                except Exception:
                    pass


# ================================================================
# COMPOSER READER
# ================================================================

class ComposerReader:

    @staticmethod
    def read(control):

        values = []

        try:

            value = control.get_value()

            if value:
                values.append(str(value))

        except Exception:
            pass

        try:

            value = control.window_text()

            if value:
                values.append(str(value))

        except Exception:
            pass

        try:

            value = control.element_info.name

            if value:
                values.append(str(value))

        except Exception:
            pass

        for value in values:

            if value.strip():
                return value.strip()

        return None


# ================================================================
# RESPONSE READER
# ================================================================

class ResponseReader:

    IGNORE = {
        "Ask ChatGPT",
        "Search",
        "New chat",
        "ChatGPT",
        "Send",
        "Stop generating",
    }

    def __init__(self, window_data):
        self.window_data = window_data

    def snapshot(self):

        TargetValidator.validate_window(
            self.window_data
        )

        root = self.window_data["wrapper"]
        result = set()

        for control in root.descendants():

            try:

                info = control.element_info

                control_type = str(
                    info.control_type or ""
                ).lower()

                if control_type not in {
                    "text",
                    "document",
                    "pane",
                    "custom",
                }:
                    continue

                values = []

                try:

                    if info.name:
                        values.append(str(info.name))

                except Exception:
                    pass

                try:

                    value = control.window_text()

                    if value:
                        values.append(str(value))

                except Exception:
                    pass

                for value in values:

                    value = value.strip()

                    if len(value) < 15:
                        continue

                    if value in self.IGNORE:
                        continue

                    result.add(value)

            except Exception:
                continue

        return result

    def wait_for_response(
        self,
        baseline,
        sent_text,
        callback
    ):

        started = time.monotonic()
        previous = None
        stable = 0

        normalized_sent = " ".join(
            sent_text.casefold().split()
        )

        while (
            time.monotonic() - started
            < RESPONSE_TIMEOUT
        ):

            try:
                current = self.snapshot()

            except Exception as exc:

                callback(
                    "RESPONSE_OBSERVED",
                    NOT_VERIFIED,
                    f"UIA snapshot failed: {exc}"
                )

                return None

            new_items = current - baseline

            candidates = []

            for item in new_items:

                normalized = " ".join(
                    item.casefold().split()
                )

                if normalized == normalized_sent:
                    continue

                if len(normalized) < 15:
                    continue

                candidates.append(item)

            candidates.sort(
                key=len,
                reverse=True
            )

            candidate = (
                candidates[0]
                if candidates
                else None
            )

            if candidate and candidate != previous:

                previous = candidate
                stable = 0

                callback(
                    "RESPONSE_OBSERVED",
                    PARTIAL,
                    "Contenido textual nuevo detectado."
                )

            elif candidate:

                stable += 1

                if stable >= STABLE_POLLS:

                    callback(
                        "RESPONSE_READ",
                        PARTIAL,
                        "Texto nuevo estable recuperado mediante UIA."
                    )

                    return candidate

            time.sleep(POLL_INTERVAL)

        callback(
            "RESPONSE_READ",
            NOT_VERIFIED,
            "No se recuperó una respuesta textual estable."
        )

        return None


# ================================================================
# MAIN APPLICATION
# ================================================================

class GasparWriteText:

    def __init__(self, root):

        self.root = root

        self.root.title(
            f"{APP_NAME} | {VERSION}"
        )

        self.root.geometry("940x780")
        self.root.minsize(760, 640)
        self.root.configure(bg="#F2F4F7")

        self.events = queue.Queue()
        self.worker_running = False
        self.closing = False

        self.window_data = None
        self.composer_data = None

        self.text_inserted = False
        self.inserted_text = None
        self.last_response = None

        self.save_content_var = tk.BooleanVar(
            value=False
        )

        # Create the report immediately.
        # It exists even if discovery or writing subsequently fails.
        self.logger = SessionLogger(
            save_content=False
        )

        self._configure_style()
        self._build_interface()

        self.report_label.config(
            text=f"REPORT: {self.logger.report_path}"
        )

        self.root.after(
            150,
            self._process_events
        )

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close
        )

    # ------------------------------------------------------------
    # STYLE
    # ------------------------------------------------------------

    def _configure_style(self):

        style = ttk.Style()

        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 8)
        )

        style.configure(
            "Primary.TButton",
            background="#245A81",
            foreground="white"
        )

        style.map(
            "Primary.TButton",
            background=[("active", "#193F5C")]
        )

        style.configure(
            "TLabel",
            font=("Segoe UI", 10),
            background="#F2F4F7",
            foreground="#263746"
        )

        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 17, "bold"),
            foreground="#193F5C"
        )

        style.configure(
            "Section.TLabel",
            font=("Segoe UI", 11, "bold"),
            foreground="#245A81"
        )

    # ------------------------------------------------------------
    # INTERFACE
    # ------------------------------------------------------------

    def _build_interface(self):

        container = ttk.Frame(
            self.root,
            padding=16
        )

        container.pack(
            fill="both",
            expand=True
        )

        ttk.Label(
            container,
            text="GASPAR WRITE TEXT",
            style="Title.TLabel"
        ).pack(anchor="w")

        ttk.Label(
            container,
            text="CONTROLLED CHATGPT INTERACTION"
        ).pack(
            anchor="w",
            pady=(3, 10)
        )

        # TARGET

        target_frame = ttk.LabelFrame(
            container,
            text=" CHATGPT TARGET ",
            padding=9
        )

        target_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        self.target_label = ttk.Label(
            target_frame,
            text="WINDOW: NOT DETECTED | COMPOSER: NOT DETECTED"
        )

        self.target_label.pack(anchor="w")

        target_buttons = ttk.Frame(target_frame)
        target_buttons.pack(
            fill="x",
            pady=(7, 0)
        )

        self.discover_button = ttk.Button(
            target_buttons,
            text="DISCOVER CHATGPT",
            command=self.discover_target
        )

        self.discover_button.pack(side="left")

        self.validate_button = ttk.Button(
            target_buttons,
            text="VALIDATE COMPOSER",
            command=self.validate_composer,
            state="disabled"
        )

        self.validate_button.pack(
            side="left",
            padx=8
        )

        # MESSAGE

        ttk.Label(
            container,
            text="MESSAGE COMPOSER",
            style="Section.TLabel"
        ).pack(
            anchor="w",
            pady=(0, 5)
        )

        self.message_text = ScrolledText(
            container,
            height=9,
            wrap="word",
            font=("Segoe UI", 11),
            padx=10,
            pady=10
        )

        self.message_text.pack(
            fill="both",
            expand=True
        )

        self.message_text.insert(
            "1.0",
            DEFAULT_TEXT
        )

        # ACTION BUTTONS
        # Kept in a dedicated row so ENTER remains visible.

        actions = ttk.Frame(container)

        actions.pack(
            fill="x",
            pady=10
        )

        self.write_button = ttk.Button(
            actions,
            text="WRITE TEXT",
            style="Primary.TButton",
            command=self.write_text,
            state="disabled"
        )

        self.write_button.pack(side="left")

        self.send_button = ttk.Button(
            actions,
            text="SEND MESSAGE | ENTER",
            command=self.send_message,
            state="disabled"
        )

        self.send_button.pack(
            side="left",
            padx=8
        )

        ttk.Button(
            actions,
            text="CLEAR",
            command=self.clear_text
        ).pack(side="right")

        # PRIVACY

        ttk.Checkbutton(
            container,
            text=(
                "Guardar contenido del mensaje y respuesta "
                "en el reporte TXT"
            ),
            variable=self.save_content_var,
            command=self.update_privacy_setting
        ).pack(anchor="w")

        ttk.Label(
            container,
            text=(
                "Desactivado por defecto. Los eventos se registran "
                "sin guardar el contenido."
            )
        ).pack(
            anchor="w",
            padx=22
        )

        # RESPONSE

        ttk.Label(
            container,
            text="CHATGPT RESPONSE",
            style="Section.TLabel"
        ).pack(
            anchor="w",
            pady=(9, 5)
        )

        self.response_text = ScrolledText(
            container,
            height=7,
            wrap="word",
            font=("Segoe UI", 10),
            padx=10,
            pady=10,
            state="disabled"
        )

        self.response_text.pack(
            fill="both",
            expand=True
        )

        # FOOTER

        footer = ttk.Frame(container)

        footer.pack(
            fill="x",
            pady=(9, 0)
        )

        self.status_label = ttk.Label(
            footer,
            text="STATUS: READY"
        )

        self.status_label.pack(side="left")

        self.report_label = ttk.Label(
            footer,
            text="REPORT: CREATED",
            wraplength=420
        )

        self.report_label.pack(side="right")

    # ------------------------------------------------------------
    # UI HELPERS
    # ------------------------------------------------------------

    def set_status(self, value):

        self.status_label.config(
            text=f"STATUS: {value}"
        )

    def clear_text(self):

        if self.worker_running:
            return

        self.message_text.delete(
            "1.0",
            "end"
        )

        self.text_inserted = False
        self.inserted_text = None

        self._set_controls(True)

        self.log(
            "MESSAGE_EDITOR_CLEARED",
            VERIFIED
        )

    def get_message(self):

        return self.message_text.get(
            "1.0",
            "end-1c"
        )

    def set_response(self, value):

        self.response_text.config(
            state="normal"
        )

        self.response_text.delete(
            "1.0",
            "end"
        )

        self.response_text.insert(
            "1.0",
            value
        )

        self.response_text.config(
            state="disabled"
        )

    def update_privacy_setting(self):

        self.logger.save_content = (
            self.save_content_var.get()
        )

        self.log(
            "PRIVACY_SETTING_CHANGED",
            VERIFIED,
            {
                "save_content": self.logger.save_content
            }
        )

    def log(self, event, status, details=None):

        self.logger.record(
            event,
            status,
            details
        )

    # ------------------------------------------------------------
    # WORKER MANAGEMENT
    # ------------------------------------------------------------

    def start_worker(self, function):

        if self.worker_running:

            messagebox.showwarning(
                APP_NAME,
                "Hay una operación en curso."
            )

            return

        self.worker_running = True
        self._set_controls(False)

        def runner():

            try:

                function()

            except Exception as exc:

                self.log(
                    "OPERATION_FAILED",
                    FAILED,
                    {
                        "error": str(exc),
                        "traceback": traceback.format_exc(),
                    }
                )

                self.events.put((
                    "ERROR",
                    FAILED,
                    f"{exc}\n\n{traceback.format_exc()}"
                ))

            finally:

                self.events.put((
                    "WORKER_DONE",
                    VERIFIED,
                    ""
                ))

        threading.Thread(
            target=runner,
            daemon=True,
            name="GASPAR-WORKER"
        ).start()

    def _set_controls(self, enabled):

        state = "normal" if enabled else "disabled"

        self.discover_button.config(
            state=state
        )

        self.message_text.config(
            state=state
        )

        if enabled:

            self.validate_button.config(
                state=(
                    "normal"
                    if self.window_data
                    else "disabled"
                )
            )

            self.write_button.config(
                state=(
                    "normal"
                    if self.composer_data
                    else "disabled"
                )
            )

            self.send_button.config(
                state=(
                    "normal"
                    if (
                        self.composer_data
                        and self.text_inserted
                    )
                    else "disabled"
                )
            )

        else:

            self.validate_button.config(
                state="disabled"
            )

            self.write_button.config(
                state="disabled"
            )

            self.send_button.config(
                state="disabled"
            )

    def _process_events(self):

        try:

            while True:

                event, status, details = (
                    self.events.get_nowait()
                )

                if event == "WORKER_DONE":

                    self.worker_running = False
                    self._set_controls(True)

                    continue

                if event == "ERROR":

                    self.set_status("ERROR")

                    messagebox.showerror(
                        APP_NAME,
                        str(details)[:3500]
                    )

                    continue

                if event == "STATUS":

                    self.set_status(details)
                    continue

                if event == "TARGET":

                    self.target_label.config(
                        text=details
                    )

                    continue

                if event == "REPORT":

                    self.report_label.config(
                        text=f"REPORT: {details}"
                    )

                    continue

                if event == "RESPONSE_TEXT":

                    self.last_response = details
                    self.set_response(details)

                    continue

        except queue.Empty:
            pass

        if not self.closing:

            self.root.after(
                150,
                self._process_events
            )

    # ------------------------------------------------------------
    # DISCOVERY
    # ------------------------------------------------------------

    def discover_target(self):

        def operation():

            self.events.put((
                "STATUS",
                VERIFIED,
                "DISCOVERING CHATGPT"
            ))

            window = WindowDiscovery().discover()

            self.window_data = window

            self.log(
                "WINDOW_DISCOVERED",
                VERIFIED,
                {
                    "hwnd": window["hwnd"],
                    "pid": window["pid"],
                    "process": window["process"],
                    "class": window["class_name"],
                    "title": window["title"],
                }
            )

            try:

                composer = ComposerDiscovery().discover(
                    window
                )

                self.composer_data = composer

                self._log_composer_diagnostics(
                    composer
                )

                self.events.put((
                    "TARGET",
                    VERIFIED,
                    (
                        f"WINDOW: FOUND | PID: {window['pid']} | "
                        f"COMPOSER: {composer['name']} | "
                        f"CLASS: {composer['class_name']} | "
                        f"SCORE: {composer['score']}"
                    )
                ))

                self.events.put((
                    "STATUS",
                    VERIFIED,
                    "TARGET AND COMPOSER DISCOVERED"
                ))

            except Exception as exc:

                self.composer_data = None

                self.log(
                    "COMPOSER_DISCOVERY_FAILED",
                    NOT_VERIFIED,
                    {
                        "error": str(exc),
                        "diagnostic": str(exc),
                    }
                )

                raise

        self.start_worker(operation)

    def _log_composer_diagnostics(self, composer):

        candidates = composer.get(
            "all_candidates",
            []
        )

        self.log(
            "COMPOSER_CANDIDATES",
            VERIFIED,
            {
                "candidates": (
                    ComposerDiscovery.format_candidates(
                        candidates
                    )
                )
            }
        )

        self.log(
            "COMPOSER_SELECTED",
            VERIFIED,
            {
                "name": composer["name"],
                "class": composer["class_name"],
                "automation_id": composer["automation_id"],
                "score": composer["score"],
                "reasons": ", ".join(composer["reasons"]),
            }
        )

    def validate_composer(self):

        if not self.window_data:
            return

        def operation():

            TargetValidator.validate_window(
                self.window_data
            )

            composer = ComposerDiscovery().discover(
                self.window_data
            )

            self.composer_data = composer

            self._log_composer_diagnostics(
                composer
            )

            self.events.put((
                "STATUS",
                VERIFIED,
                "COMPOSER VALIDATED"
            ))

        self.start_worker(operation)

    # ------------------------------------------------------------
    # PREPARE COMPOSER
    # ------------------------------------------------------------

    def prepare_composer(self):

        if not self.window_data or not self.composer_data:

            raise RuntimeError(
                "Primero debes descubrir y validar el compositor."
            )

        TargetValidator.validate_window(
            self.window_data
        )

        refreshed = ComposerDiscovery().discover(
            self.window_data
        )

        self.composer_data = refreshed

        control = refreshed["control"]

        control.set_focus()

        time.sleep(0.25)

        TargetValidator.validate_focus(
            self.window_data
        )

        return control

    # ------------------------------------------------------------
    # WRITE TEXT
    # PRESERVED: CLIPBOARD + CTRL+V
    # ------------------------------------------------------------

    def write_text(self):

        text = self.get_message()

        if not text.strip():

            messagebox.showwarning(
                APP_NAME,
                "Escribe un texto antes de continuar."
            )

            return

        if not messagebox.askyesno(
            APP_NAME,
            "GASPAR escribirá el texto en ChatGPT.\n\n"
            "NO se enviará automáticamente.\n\n"
            "¿Continuar?"
        ):
            return

        save_content = self.save_content_var.get()

        def operation():

            self.events.put((
                "STATUS",
                VERIFIED,
                "PREPARING TEXT INSERTION"
            ))

            control = self.prepare_composer()

            TargetValidator.validate_focus(
                self.window_data
            )

            # Original insertion method intentionally preserved.
            ClipboardWriter.insert(text)

            self.text_inserted = True
            self.inserted_text = text

            details = {
                "characters": len(text),
                "method": "Clipboard + Ctrl+V",
                "content_saved": save_content,
            }

            if save_content:
                details["text"] = text

            self.log(
                "TEXT_INSERTED",
                PARTIAL,
                details
            )

            self.events.put((
                "STATUS",
                PARTIAL,
                "TEXT INSERTED - NOT SENT"
            ))

        self.start_worker(operation)

    # ------------------------------------------------------------
    # SEND MESSAGE | ENTER
    # ------------------------------------------------------------

    def send_message(self):

        if not self.text_inserted:

            messagebox.showwarning(
                APP_NAME,
                "Primero debes utilizar WRITE TEXT."
            )

            return

        if not self.window_data or not self.composer_data:
            return

        current_text = self.get_message()

        if current_text != self.inserted_text:

            messagebox.showwarning(
                APP_NAME,
                "El texto del editor cambió después de WRITE TEXT.\n\n"
                "Vuelve a utilizar WRITE TEXT antes de enviar."
            )

            self.text_inserted = False
            self.inserted_text = None

            self._set_controls(True)

            return

        if not messagebox.askyesno(
            APP_NAME,
            "CONFIRM MESSAGE SUBMISSION\n\n"
            "GASPAR verificará el compositor y enviará ENTER.\n\n"
            "ESTA ACCIÓN ENVIARÁ EL MENSAJE.\n\n"
            "¿Continuar?"
        ):
            return

        sent_text = self.inserted_text
        save_content = self.save_content_var.get()

        def operation():

            control = self.prepare_composer()

            TargetValidator.validate_focus(
                self.window_data
            )

            reader = ResponseReader(
                self.window_data
            )

            baseline = reader.snapshot()

            before_text = ComposerReader.read(
                control
            )

            self.log(
                "PRE_SUBMISSION_CHECK",
                PARTIAL,
                {
                    "composer_text_readable": bool(before_text),
                    "baseline_elements": len(baseline),
                    "characters": len(sent_text),
                }
            )

            # Final target and focus validation.
            TargetValidator.validate_focus(
                self.window_data
            )

            # ENTER is sent ONLY from this explicit button action.
            send_keys(
                "{ENTER}",
                pause=0.05
            )

            self.text_inserted = False

            self.log(
                "ENTER_SENT",
                VERIFIED,
                {
                    "method": "pywinauto Enter",
                    "characters": len(sent_text),
                }
            )

            self.events.put((
                "STATUS",
                VERIFIED,
                "ENTER SENT - OBSERVING"
            ))

            time.sleep(1.0)

            submission_status = NOT_VERIFIED
            after_text = None

            try:

                refreshed = ComposerDiscovery().discover(
                    self.window_data
                )

                after_text = ComposerReader.read(
                    refreshed["control"]
                )

                if before_text and not after_text:

                    submission_status = PARTIAL

                elif (
                    before_text
                    and after_text != before_text
                ):

                    submission_status = PARTIAL

            except Exception:
                pass

            self.log(
                "MESSAGE_SUBMITTED",
                submission_status,
                {
                    "composer_before_readable": bool(before_text),
                    "composer_after_readable": bool(after_text),
                }
            )

            self.events.put((
                "STATUS",
                PARTIAL,
                "WAITING FOR RESPONSE"
            ))

            response = reader.wait_for_response(
                baseline,
                sent_text,
                self._response_callback
            )

            if response:

                details = {
                    "characters": len(response),
                    "content_saved": save_content,
                }

                if save_content:
                    details["response"] = response

                self.log(
                    "RESPONSE_READ",
                    PARTIAL,
                    details
                )

                self.events.put((
                    "RESPONSE_TEXT",
                    VERIFIED,
                    response
                ))

            else:

                self.log(
                    "RESPONSE_READ",
                    NOT_VERIFIED,
                    {
                        "reason": (
                            "No se recuperó una respuesta "
                            "textual estable mediante UIA."
                        )
                    }
                )

            self.events.put((
                "STATUS",
                PARTIAL,
                "OBSERVATION FINISHED"
            ))

        self.start_worker(operation)

    def _response_callback(
        self,
        event,
        status,
        message
    ):

        self.log(
            event,
            status,
            {
                "observation": message
            }
        )

    # ------------------------------------------------------------
    # CLOSE
    # ------------------------------------------------------------

    def close(self):

        if self.worker_running:

            messagebox.showwarning(
                APP_NAME,
                "Espera a que termine la operación actual."
            )

            return

        self.closing = True

        try:

            self.log(
                "SESSION_STOPPED",
                VERIFIED
            )

            self.logger.export()

        except Exception as exc:

            messagebox.showerror(
                APP_NAME,
                f"No se pudo finalizar el reporte TXT:\n{exc}"
            )

        self.root.destroy()


# ================================================================
# ENTRY POINT
# ================================================================

def main():

    if sys.platform != "win32":

        raise SystemExit(
            "GASPAR WRITE TEXT requiere Windows."
        )

    root = tk.Tk()

    GasparWriteText(root)

    root.mainloop()


if __name__ == "__main__":

    try:

        main()

    except Exception:

        error = traceback.format_exc()

        try:

            root = tk.Tk()
            root.withdraw()

            messagebox.showerror(
                APP_NAME,
                error[:4000]
            )

            root.destroy()

        except Exception:

            print(error)

        input("\nPresiona ENTER para cerrar...")
