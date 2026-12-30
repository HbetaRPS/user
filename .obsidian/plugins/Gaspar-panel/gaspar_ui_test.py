
# ============================================================
# GASPAR OS — PYTHON LAUNCHER
# Version: 2.0.0
#
# PURPOSE:
#   Browse directories like Windows File Explorer.
#   Filter recursively for Python scripts.
#   Provide an interactive ConPTY-backed terminal.
#   Accept CLI requests to open or run a path.
#   Reuse an existing launcher instance when possible.
#
# REQUIREMENTS:
#   Windows + Python + tkinter
#   Terminal: pywinpty + pyte
#
# INSTALL:
#   py -m pip install pywinpty pyte
#
# CLI:
#   py gaspar_launcher.py
#   py gaspar_launcher.py --open "C:\Scripts\example.py"
#   py gaspar_launcher.py --run "C:\Scripts\example.py"
# ============================================================

import argparse
import json
import os
import queue
import socket
import subprocess
import threading
import tkinter as tk

from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


# ============================================================
# -- CONFIGURATION
# ============================================================

APP_TITLE = "GASPAR OS — Python Launcher"
WINDOW_SIZE = "1150x760"

IPC_HOST = "127.0.0.1"
IPC_PORT = 47653

TERMINAL_COLS = 100
TERMINAL_ROWS = 24


# ============================================================
# -- COMMAND LINE
# ============================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="GASPAR Python Launcher"
    )

    operation = parser.add_mutually_exclusive_group()

    operation.add_argument(
        "--open",
        dest="open_path",
        metavar="PATH",
        help="Open and select a path without running it."
    )

    operation.add_argument(
        "--run",
        dest="run_path",
        metavar="PATH",
        help="Open, select, and run a Python script."
    )

    return parser.parse_args()


# ============================================================
# -- SINGLE INSTANCE IPC
# ============================================================

def send_to_existing_instance(action, path):
    """Send an open/run request to an existing launcher."""

    try:
        with socket.create_connection(
            (IPC_HOST, IPC_PORT),
            timeout=1.0
        ) as connection:

            request = {
                "action": action,
                "path": str(path)
            }

            connection.sendall(
                (json.dumps(request) + "\n").encode("utf-8")
            )

            connection.settimeout(2.0)
            response = connection.recv(256)

            return response.startswith(b"OK")

    except OSError:
        return False


# ============================================================
# -- INTEGRATED TERMINAL
# ============================================================

class IntegratedTerminal(ttk.Frame):
    """
    Interactive terminal backed by Windows ConPTY through pywinpty.

    pyte interprets terminal escape sequences and maintains a virtual
    screen. Tkinter displays that screen and forwards keyboard input.
    """

    def __init__(self, master):
        super().__init__(master)

        self.process = None
        self.reader_thread = None
        self.output_queue = queue.Queue()
        self.closed = False

        self.screen = None
        self.stream = None
        self._last_render = None
        self._render_pending = False

        self.pyte = None
        self.PtyProcess = None

        self._build_ui()
        self._load_dependencies()

        self.after(50, self._poll_output)

    # --------------------------------------------------------
    # -- UI
    # --------------------------------------------------------

    def _build_ui(self):

        toolbar = ttk.Frame(self, padding=4)
        toolbar.pack(fill="x")

        ttk.Button(
            toolbar,
            text="New Terminal",
            command=self.start_shell
        ).pack(side="left")

        ttk.Button(
            toolbar,
            text="Clear View",
            command=self.clear_view
        ).pack(side="left", padx=4)

        ttk.Button(
            toolbar,
            text="Stop Session",
            command=self.stop_shell
        ).pack(side="left")

        self.status = tk.StringVar(value="Initializing terminal")

        ttk.Label(
            toolbar,
            textvariable=self.status
        ).pack(side="left", padx=10)

        self.output = tk.Text(
            self,
            wrap="none",
            font=("Consolas", 10),
            background="#111111",
            foreground="#E6E6E6",
            insertbackground="#FFFFFF",
            padx=8,
            pady=6,
            undo=False
        )

        self.output.pack(fill="both", expand=True)

        self.output.bind("<KeyPress>", self._on_keypress)
        self.output.bind("<Control-v>", self._paste)
        self.output.bind("<Control-V>", self._paste)

    # --------------------------------------------------------
    # -- DEPENDENCIES
    # --------------------------------------------------------

    def _load_dependencies(self):

        try:
            import pyte
            from winpty import PtyProcess

            self.pyte = pyte
            self.PtyProcess = PtyProcess

            self.screen = pyte.Screen(
                TERMINAL_COLS,
                TERMINAL_ROWS
            )

            self.stream = pyte.Stream(self.screen)

            self.start_shell()

        except ImportError as exc:

            self.status.set("Terminal dependencies missing")

            self._write_notice(
                "GASPAR terminal dependencies are missing.\n\n"
                "Install them in PowerShell:\n"
                "  py -m pip install pywinpty pyte\n\n"
                f"Details: {exc}\n"
            )

    def _write_notice(self, text):

        self.output.insert("end", text)
        self.output.see("end")

    # --------------------------------------------------------
    # -- START SHELL
    # --------------------------------------------------------

    def start_shell(self):

        if self.PtyProcess is None:
            messagebox.showwarning(
                "Terminal Unavailable",
                "Install dependencies first:\n\n"
                "py -m pip install pywinpty pyte"
            )
            return

        if self.process is not None:
            try:
                if self.process.isalive():
                    self.status.set("Terminal is already running")
                    return
            except Exception:
                pass

        try:
            shell = os.path.join(
                os.environ.get("SystemRoot", r"C:\Windows"),
                "System32",
                "WindowsPowerShell",
                "v1.0",
                "powershell.exe"
            )

            if not os.path.isfile(shell):
                shell = "powershell.exe"

            self.process = self.PtyProcess.spawn(
                shell,
                cwd=os.getcwd(),
                dimensions=(TERMINAL_ROWS, TERMINAL_COLS)
            )

            self.status.set("PowerShell connected")

            self.reader_thread = threading.Thread(
                target=self._reader_loop,
                args=(self.process,),
                daemon=True
            )

            self.reader_thread.start()
            self.output.focus_set()

        except Exception as exc:
            self.process = None
            self.status.set(f"Terminal start failed: {exc}")
            self._write_notice(f"\n[Terminal error: {exc}]\n")

    # --------------------------------------------------------
    # -- READ OUTPUT
    # --------------------------------------------------------

    def _reader_loop(self, process):

        while not self.closed:

            try:
                if not process.isalive():
                    break

                try:
                    chunk = process.read(4096, timeout=0.1)
                except TypeError:
                    chunk = process.read(4096)

                if chunk:
                    if isinstance(chunk, bytes):
                        chunk = chunk.decode(
                            "utf-8",
                            errors="replace"
                        )

                    self.output_queue.put(chunk)

            except Exception as exc:
                self.output_queue.put(
                    f"\r\n[Terminal read error: {exc}]\r\n"
                )
                break

        self.output_queue.put(None)

    def _poll_output(self):

        if self.closed:
            return

        changed = False

        while True:
            try:
                chunk = self.output_queue.get_nowait()
            except queue.Empty:
                break

            if chunk is None:
                self.status.set("Shell session ended")
                continue

            try:
                self.stream.feed(chunk)
                changed = True
            except Exception as exc:
                self.status.set(f"Terminal parsing error: {exc}")

        if changed:
            self._render_screen()

        self.after(50, self._poll_output)

    # --------------------------------------------------------
    # -- RENDER TERMINAL SCREEN
    # --------------------------------------------------------

    def _render_screen(self):

        if self.screen is None or self.closed:
            return

        lines = [
            self.screen.display[row]
            for row in range(TERMINAL_ROWS)
        ]

        rendered = "\n".join(lines)

        if rendered == self._last_render:
            return

        try:
            self.output.delete("1.0", "end")
            self.output.insert("1.0", rendered)
            self.output.mark_set("insert", "end-1c")
            self.output.see("end")

            self._last_render = rendered

        except tk.TclError:
            pass

    # --------------------------------------------------------
    # -- KEYBOARD INPUT
    # --------------------------------------------------------

    def _send(self, text):

        if self.process is None:
            self.status.set("No active terminal")
            return

        try:
            if self.process.isalive():
                self.process.write(text)
            else:
                self.status.set("Shell session ended")

        except Exception as exc:
            self.status.set(f"Input failed: {exc}")

    def _paste(self, _event=None):

        try:
            text = self.clipboard_get()
            self._send(text)
        except tk.TclError:
            pass

        return "break"

    def _on_keypress(self, event):

        # Ctrl+C interrupts the foreground process.
        if event.keysym.lower() == "c" and event.state & 0x4:
            self._send("\x03")
            return "break"

        # Ctrl+D sends EOF.
        if event.keysym.lower() == "d" and event.state & 0x4:
            self._send("\x04")
            return "break"

        special_keys = {
            "Return": "\r",
            "BackSpace": "\x7f",
            "Tab": "\t",
            "Escape": "\x1b",
            "Up": "\x1b[A",
            "Down": "\x1b[B",
            "Right": "\x1b[C",
            "Left": "\x1b[D",
            "Home": "\x1b[H",
            "End": "\x1b[F",
            "Delete": "\x1b[3~",
            "Prior": "\x1b[5~",
            "Next": "\x1b[6~",
        }

        if event.keysym in special_keys:
            self._send(special_keys[event.keysym])
            return "break"

        if event.char and event.char.isprintable():
            self._send(event.char)
            return "break"

        return "break"

    # --------------------------------------------------------
    # -- RUN PYTHON SCRIPT
    # --------------------------------------------------------

    def run_script(self, script_path):

        script_path = Path(script_path).resolve()

        if (
            not script_path.is_file()
            or script_path.suffix.lower() != ".py"
        ):
            raise ValueError("Select an existing .py file.")

        if self.process is None:
            self.start_shell()

        if self.process is None or not self.process.isalive():
            raise RuntimeError("The integrated terminal is unavailable.")

        # PowerShell single-quoted strings escape apostrophes by doubling.
        escaped_path = str(script_path).replace("'", "''")

        command = f"& py -u '{escaped_path}'"

        self._send(command + "\r")
        self.status.set(f"Running: {script_path.name}")

    # --------------------------------------------------------
    # -- TERMINAL ACTIONS
    # --------------------------------------------------------

    def clear_view(self):

        if self.screen is not None:
            self.screen.reset()
            self._last_render = None
            self._render_screen()
        else:
            self.output.delete("1.0", "end")

    def stop_shell(self):

        process = self.process
        self.process = None

        if process is not None:
            try:
                if process.isalive():
                    process.terminate(force=True)
            except Exception:
                pass

        self.status.set("Terminal stopped")

    def shutdown(self):

        self.closed = True
        self.stop_shell()


# ============================================================
# -- MAIN APPLICATION
# ============================================================

class PythonLauncher:

    def __init__(self, root, initial_action=None, initial_path=None):

        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(850, 550)

        self.current_dir = Path.home()

        self.python_only = tk.BooleanVar(value=False)
        self.path_text = tk.StringVar(value=str(self.current_dir))
        self.status_text = tk.StringVar(value="Ready")

        self.request_queue = queue.Queue()
        self.ipc_server = None
        self.shutting_down = False

        self.build_ui()
        self.show_directory(self.current_dir)

        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.start_ipc_server()

        self.root.after(100, self.process_requests)

        if initial_action and initial_path:
            self.root.after(
                250,
                lambda: self.handle_request(
                    initial_action,
                    initial_path
                )
            )

    # ========================================================
    # -- USER INTERFACE
    # ========================================================

    def build_ui(self):

        toolbar = ttk.Frame(self.root, padding=8)
        toolbar.pack(fill="x")

        ttk.Button(
            toolbar,
            text="Select Directory",
            command=self.choose_directory
        ).pack(side="left")

        ttk.Button(
            toolbar,
            text="Up",
            command=self.go_up
        ).pack(side="left", padx=4)

        ttk.Button(
            toolbar,
            text="Refresh",
            command=self.refresh
        ).pack(side="left")

        ttk.Checkbutton(
            toolbar,
            text="Python View (.py only, recursive)",
            variable=self.python_only,
            command=self.refresh
        ).pack(side="right")

        path_frame = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        path_frame.pack(fill="x")

        ttk.Label(
            path_frame,
            text="Directory:"
        ).pack(side="left")

        self.path_entry = ttk.Entry(
            path_frame,
            textvariable=self.path_text
        )

        self.path_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(8, 0)
        )

        self.path_entry.bind(
            "<Return>",
            self.open_typed_path
        )

        main_pane = ttk.Panedwindow(
            self.root,
            orient="vertical"
        )
        main_pane.pack(
            fill="both",
            expand=True,
            padx=8,
            pady=(0, 4)
        )

        listing = ttk.Frame(main_pane)

        columns = (
            "name",
            "type",
            "size",
            "modified",
            "path"
        )

        self.tree = ttk.Treeview(
            listing,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        for column, label in (
            ("name", "Name"),
            ("type", "Type"),
            ("size", "Size"),
            ("modified", "Modified"),
            ("path", "Full Path")
        ):
            self.tree.heading(column, text=label)

        self.tree.column("name", width=230, minwidth=120)
        self.tree.column("type", width=100, minwidth=70)
        self.tree.column("size", width=95, minwidth=65, anchor="e")
        self.tree.column("modified", width=145, minwidth=110)
        self.tree.column("path", width=420, minwidth=180)

        vertical_scroll = ttk.Scrollbar(
            listing,
            orient="vertical",
            command=self.tree.yview
        )

        horizontal_scroll = ttk.Scrollbar(
            listing,
            orient="horizontal",
            command=self.tree.xview
        )

        self.tree.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set
        )

        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical_scroll.grid(row=0, column=1, sticky="ns")
        horizontal_scroll.grid(row=1, column=0, sticky="ew")

        listing.rowconfigure(0, weight=1)
        listing.columnconfigure(0, weight=1)

        self.tree.bind("<Double-1>", self.open_selected)
        self.tree.bind("<Return>", self.open_selected)
        self.tree.bind("<Button-3>", self.show_context_menu)

        main_pane.add(listing, weight=3)

        terminal_frame = ttk.LabelFrame(
            main_pane,
            text="Integrated Terminal",
            padding=4
        )

        self.terminal = IntegratedTerminal(terminal_frame)
        self.terminal.pack(fill="both", expand=True)

        main_pane.add(terminal_frame, weight=2)

        bottom = ttk.Frame(self.root, padding=8)
        bottom.pack(fill="x")

        ttk.Button(
            bottom,
            text="Open Selected",
            command=self.open_selected
        ).pack(side="left")

        ttk.Button(
            bottom,
            text="Run Selected",
            command=self.run_selected
        ).pack(side="left", padx=5)

        ttk.Label(
            bottom,
            textvariable=self.status_text
        ).pack(side="left", padx=10, fill="x", expand=True)

    # ========================================================
    # -- DIRECTORY NAVIGATION
    # ========================================================

    def choose_directory(self):

        selected = filedialog.askdirectory(
            title="Choose Directory",
            initialdir=str(self.current_dir),
            mustexist=True
        )

        if selected:
            self.show_directory(Path(selected))

    def open_typed_path(self, _event=None):

        raw_path = os.path.expandvars(
            os.path.expanduser(self.path_text.get().strip())
        )

        path = Path(raw_path)

        if path.is_dir():
            self.show_directory(path)
        else:
            messagebox.showerror(
                "Invalid Directory",
                f"Directory not found:\n{path}"
            )

    def show_directory(self, directory):

        try:
            directory = Path(directory).resolve()

            if not directory.is_dir():
                raise NotADirectoryError(str(directory))

            self.current_dir = directory
            self.path_text.set(str(directory))
            self.refresh()

        except Exception as exc:
            messagebox.showerror(
                "Cannot Open Directory",
                str(exc)
            )

    def go_up(self):

        parent = self.current_dir.parent

        if parent != self.current_dir:
            self.show_directory(parent)

    # ========================================================
    # -- DIRECTORY LISTING
    # ========================================================

    def refresh(self):

        self.tree.delete(*self.tree.get_children())

        try:
            if self.python_only.get():

                paths = (
                    path
                    for path in self.current_dir.rglob("*")
                    if path.is_file()
                    and path.suffix.lower() == ".py"
                )

            else:
                paths = iter(self.current_dir.iterdir())

            items = []

            for path in paths:
                try:
                    items.append(path)
                except OSError:
                    continue

            items.sort(
                key=lambda path: (
                    not path.is_dir(),
                    path.name.casefold()
                )
            )

            for path in items:

                try:
                    if path.is_dir():
                        file_type = "Folder"
                        file_size = ""
                    else:
                        file_type = (
                            path.suffix.lower() + " file"
                            if path.suffix
                            else "File"
                        )

                        file_size = self.format_size(
                            path.stat().st_size
                        )

                    modified = datetime.fromtimestamp(
                        path.stat().st_mtime
                    ).strftime("%Y-%m-%d %H:%M")

                except OSError:
                    file_type = "Unavailable"
                    file_size = ""
                    modified = ""

                self.tree.insert(
                    "",
                    "end",
                    iid=str(path),
                    values=(
                        path.name,
                        file_type,
                        file_size,
                        modified,
                        str(path)
                    )
                )

            mode = (
                "Python View"
                if self.python_only.get()
                else "Explorer"
            )

            self.status_text.set(
                f"{mode} | {len(items)} item(s)"
            )

        except Exception as exc:
            self.status_text.set(f"Directory error: {exc}")

    @staticmethod
    def format_size(size):

        units = ("B", "KB", "MB", "GB", "TB")
        value = float(size)

        for unit in units:
            if value < 1024 or unit == units[-1]:
                if unit == "B":
                    return f"{value:.0f} {unit}"
                return f"{value:.1f} {unit}"

            value /= 1024

        return str(size)

    # ========================================================
    # -- OPEN / SELECT FILES
    # ========================================================

    def selected_path(self):

        selection = self.tree.selection()

        if not selection:
            return None

        return Path(selection[0])

    def open_selected(self, _event=None):

        path = self.selected_path()

        if path is None:
            return

        if path.is_dir():
            self.show_directory(path)

        else:
            try:
                os.startfile(str(path))
            except Exception as exc:
                messagebox.showerror(
                    "Cannot Open File",
                    str(exc)
                )

    def select_path(self, path):

        path = Path(
            os.path.expandvars(
                os.path.expanduser(str(path))
            )
        ).resolve()

        if not path.exists():
            raise FileNotFoundError(
                f"Path not found:\n{path}"
            )

        if path.is_dir():
            self.python_only.set(False)
            self.show_directory(path)
            return path

        self.python_only.set(False)
        self.show_directory(path.parent)

        item_id = str(path)

        if not self.tree.exists(item_id):
            raise FileNotFoundError(
                f"Could not display file:\n{path}"
            )

        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self.tree.see(item_id)

        self.status_text.set(f"Selected: {path.name}")

        return path

    # ========================================================
    # -- RUN PYTHON SCRIPTS
    # ========================================================

    def run_selected(self):

        path = self.selected_path()

        if path is None:
            messagebox.showinfo(
                "Select a Script",
                "Select a .py file first."
            )
            return

        try:
            self.run_script(path)
        except Exception as exc:
            messagebox.showerror(
                "Cannot Run Script",
                str(exc)
            )

    def run_script(self, script_path):

        script_path = Path(script_path).resolve()

        if (
            not script_path.is_file()
            or script_path.suffix.lower() != ".py"
        ):
            raise ValueError(
                "Select an existing .py file."
            )

        self.select_path(script_path)

        self.terminal.run_script(script_path)

        self.status_text.set(
            f"Running in integrated terminal: {script_path.name}"
        )

    # ========================================================
    # -- CONTEXT MENU
    # ========================================================

    def show_context_menu(self, event):

        row = self.tree.identify_row(event.y)

        if not row:
            return

        self.tree.selection_set(row)
        path = Path(row)

        menu = tk.Menu(self.root, tearoff=False)

        menu.add_command(
            label="Open",
            command=self.open_selected
        )

        if path.is_file() and path.suffix.lower() == ".py":
            menu.add_command(
                label="Run Python Script",
                command=self.run_selected
            )

        menu.add_separator()

        menu.add_command(
            label="Copy Full Path",
            command=lambda: self.copy_path(path)
        )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def copy_path(self, path):

        self.root.clipboard_clear()
        self.root.clipboard_append(str(path))

        self.status_text.set("Path copied to clipboard")

    # ========================================================
    # -- SINGLE INSTANCE IPC SERVER
    # ========================================================

    def start_ipc_server(self):

        def server_loop():

            server = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            )

            try:
                server.setsockopt(
                    socket.SOL_SOCKET,
                    socket.SO_REUSEADDR,
                    1
                )

                server.bind((IPC_HOST, IPC_PORT))
                server.listen(8)
                server.settimeout(0.5)

                self.ipc_server = server

                while not self.shutting_down:

                    try:
                        connection, _address = server.accept()
                    except socket.timeout:
                        continue
                    except OSError:
                        break

                    with connection:
                        try:
                            connection.settimeout(1.0)
                            data = b""

                            while b"\n" not in data and len(data) < 16384:
                                chunk = connection.recv(4096)

                                if not chunk:
                                    break

                                data += chunk

                            line = data.split(b"\n", 1)[0]

                            request = json.loads(
                                line.decode("utf-8")
                            )

                            action = request.get("action")
                            path = request.get("path")

                            if (
                                action not in ("open", "run")
                                or not isinstance(path, str)
                            ):
                                connection.sendall(
                                    b"ERROR invalid request\n"
                                )
                                continue

                            self.request_queue.put((action, path))
                            connection.sendall(b"OK\n")

                        except Exception:
                            try:
                                connection.sendall(
                                    b"ERROR invalid request\n"
                                )
                            except OSError:
                                pass

            except OSError:
                pass

            finally:
                try:
                    server.close()
                except Exception:
                    pass

        threading.Thread(
            target=server_loop,
            daemon=True,
            name="GASPAR-IPC"
        ).start()

    def process_requests(self):

        if self.shutting_down:
            return

        while True:
            try:
                action, path = self.request_queue.get_nowait()
            except queue.Empty:
                break

            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

            self.handle_request(action, path)

        self.root.after(100, self.process_requests)

    def handle_request(self, action, path):

        try:
            selected = self.select_path(path)

            if action == "run":
                if (
                    selected.is_dir()
                    or selected.suffix.lower() != ".py"
                ):
                    raise ValueError(
                        "--run requires an existing .py file."
                    )

                self.run_script(selected)

            self.status_text.set(
                f"CLI request: {action} | {selected}"
            )

        except Exception as exc:
            self.status_text.set(f"Request failed: {exc}")

            messagebox.showerror(
                "GASPAR Request Failed",
                str(exc)
            )

    # ========================================================
    # -- SHUTDOWN
    # ========================================================

    def close(self):

        self.shutting_down = True

        try:
            if self.ipc_server:
                self.ipc_server.close()
        except Exception:
            pass

        self.terminal.shutdown()
        self.root.destroy()


# ============================================================
# -- ENTRY POINT
# ============================================================

def main():

    args = parse_args()

    action = None
    path = None

    if args.open_path is not None:
        action = "open"
        path = args.open_path

    elif args.run_path is not None:
        action = "run"
        path = args.run_path

    if action and send_to_existing_instance(action, path):
        return

    root = tk.Tk()

    PythonLauncher(
        root,
        initial_action=action,
        initial_path=path
    )

    root.mainloop()


if __name__ == "__main__":
    main()
