"""
GASPAR CHATGPT DESKTOP CONTROLLER - ETAPA 1: DISCOVERY (diagnostico de SOLO LECTURA)
AUTHOR: Hamilton R. Betancourt | PHASE: 01 - DISCOVERY

No envia mensajes, no escribe en campos, no hace clic. Solo lee.
Unica accion opcional: --activate (restaura/trae al frente la ventana).

Requisito unico: pip install pywinauto   (trae comtypes). Todo lo demas es ctypes/stdlib.

Uso:
    python gaspar_chatgpt_discovery.py
    python gaspar_chatgpt_discovery.py --activate --depth 12 --max-nodes 4000
    python gaspar_chatgpt_discovery.py --name-hint ChatGPT

Salida: carpeta gaspar_discovery_out/ con discovery_report.json y discovery_report.txt
AVISO: el inventario puede contener texto de tus conversaciones. Revisalo antes de compartirlo.
"""
import argparse
import ctypes
import json
import os
import sys
import time
from ctypes import wintypes
from datetime import datetime

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x2
SW_RESTORE = 9

# UIA property ids
P_VALUE_AVAIL = 30043
P_TEXT_AVAIL = 30040
P_INVOKE_AVAIL = 30041
P_LEGACY_AVAIL = 30090
P_TOGGLE_AVAIL = 30041 + 0  # placeholder, se consulta aparte
P_TOGGLE_AVAIL = 30042
P_SCROLL_AVAIL = 30052
P_IS_PASSWORD = 30019
P_HELP_TEXT = 30013
P_FRAMEWORK = 30024

KW_INPUT = ["message", "mensaje", "prompt", "ask", "pregunta", "escribe", "type", "chat with"]
KW_SEND = ["send", "enviar", "submit"]
KW_STOP = ["stop", "detener", "parar", "cancel"]
KW_BUSY = ["generating", "thinking", "pensando", "generando", "loading", "cargando"]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
    ]


def list_processes():
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    out = []
    if snap in (-1, 0xFFFFFFFF):
        return out
    pe = PROCESSENTRY32W()
    pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    ok = kernel32.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        out.append({"pid": pe.th32ProcessID, "name": pe.szExeFile, "ppid": pe.th32ParentProcessID})
        ok = kernel32.Process32NextW(snap, ctypes.byref(pe))
    kernel32.CloseHandle(snap)
    return out


def exe_path(pid):
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
        return None
    finally:
        kernel32.CloseHandle(h)


def enum_windows():
    wins = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        n = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            title = buf.value
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        wins.append({
            "hwnd": int(hwnd), "pid": pid.value, "title": title, "class": cls.value,
            "visible": bool(user32.IsWindowVisible(hwnd)),
            "minimized": bool(user32.IsIconic(hwnd)),
            "maximized": bool(user32.IsZoomed(hwnd)),
            "rect": [r.left, r.top, r.right, r.bottom],
            "size": [r.right - r.left, r.bottom - r.top],
        })
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return wins


def find_target(name_hint):
    hint = name_hint.lower()
    procs = list_processes()
    matches = []
    for p in procs:
        if hint in p["name"].lower():
            p["path"] = exe_path(p["pid"])
            matches.append(p)
    pids = {p["pid"] for p in matches}
    wins = [w for w in enum_windows() if w["pid"] in pids]
    return matches, wins


def pick_main_window(wins):
    cands = [w for w in wins if w["title"] and w["size"][0] > 200 and w["size"][1] > 200]
    cands.sort(key=lambda w: (not w["visible"], -(w["size"][0] * w["size"][1])))
    return cands[0] if cands else None


def foreground_hwnd():
    return int(user32.GetForegroundWindow())


def activate(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.3)
    ok = bool(user32.SetForegroundWindow(hwnd))
    time.sleep(0.4)
    return {"set_foreground_returned": ok, "is_foreground_now": foreground_hwnd() == hwnd}


def prop(elem, pid):
    try:
        return elem.GetCurrentPropertyValue(pid)
    except Exception:
        return None


def describe(info, depth):
    e = None
    try:
        e = info.element
    except Exception:
        pass
    d = {"depth": depth}
    for k, fn in (
        ("control_type", lambda: info.control_type),
        ("name", lambda: info.name),
        ("automation_id", lambda: info.automation_id),
        ("class_name", lambda: info.class_name),
        ("framework_id", lambda: info.framework_id),
        ("enabled", lambda: info.enabled),
        ("visible", lambda: info.visible),
    ):
        try:
            d[k] = fn()
        except Exception:
            d[k] = None
    try:
        r = info.rectangle
        d["rect"] = [r.left, r.top, r.right, r.bottom]
    except Exception:
        d["rect"] = None
    if e is not None:
        d["patterns"] = {
            "Value": prop(e, P_VALUE_AVAIL), "Text": prop(e, P_TEXT_AVAIL),
            "Invoke": prop(e, P_INVOKE_AVAIL), "Toggle": prop(e, P_TOGGLE_AVAIL),
            "Scroll": prop(e, P_SCROLL_AVAIL), "LegacyIAccessible": prop(e, P_LEGACY_AVAIL),
        }
        d["help_text"] = prop(e, P_HELP_TEXT)
        d["is_password"] = prop(e, P_IS_PASSWORD)
    return d


def walk(root_info, max_depth, max_nodes):
    nodes = []
    depth_cut = 0
    stack = [(root_info, 0)]
    while stack and len(nodes) < max_nodes:
        info, depth = stack.pop()
        nodes.append(describe(info, depth))
        if depth >= max_depth:
            try:
                if info.children():
                    depth_cut += 1
            except Exception:
                pass
            continue
        try:
            kids = info.children()
        except Exception:
            kids = []
        for k in reversed(kids):
            stack.append((k, depth + 1))
    truncated = bool(stack)
    return nodes, truncated, depth_cut


def has_kw(text, kws):
    t = (text or "").lower()
    return any(k in t for k in kws)


def classify(nodes):
    """Heuristicas: son CANDIDATOS, no confirmaciones."""
    c = {"composer": [], "send_button": [], "stop_button": [], "busy_indicator": [],
         "text_readable": [], "conversation_area": []}
    for i, n in enumerate(nodes):
        ct = (n.get("control_type") or "")
        label = f'{n.get("name") or ""} {n.get("help_text") or ""}'
        pat = n.get("patterns") or {}
        if ct in ("Edit", "Document") and n.get("enabled"):
            if has_kw(label, KW_INPUT) or pat.get("Value") or pat.get("Text"):
                c["composer"].append(i)
        if ct == "Button":
            if has_kw(label, KW_SEND):
                c["send_button"].append(i)
            if has_kw(label, KW_STOP):
                c["stop_button"].append(i)
        if has_kw(label, KW_BUSY):
            c["busy_indicator"].append(i)
        if ct in ("Text", "Document", "Group", "List") and (n.get("name") or "").strip() \
                and len(n.get("name") or "") > 40:
            c["text_readable"].append(i)
        if ct in ("List", "Document", "Pane", "Group") and pat.get("Scroll"):
            c["conversation_area"].append(i)
    return {k: v[:25] for k, v in c.items()}


def build_matrix(proc_found, win, act, nodes, cand):
    def st(cond, partial=False):
        return "PARTIALLY VERIFIED" if partial else ("VERIFIED" if cond else "NOT VERIFIED")
    tree_ok = len(nodes) > 5
    return [
        ("Detectar aplicacion", st(bool(proc_found)), "Toolhelp32 + EnumWindows (ctypes)", "Depende del nombre de proceso (--name-hint)."),
        ("Activar ventana", st(bool(act and act.get("is_foreground_now")), partial=bool(act)) if act else "NOT VERIFIED (use --activate)", "ShowWindow(SW_RESTORE)+SetForegroundWindow", "Windows puede bloquear robo de foco."),
        ("Escribir mensaje", "NOT VERIFIED (diagnostico es de solo lectura)", "Candidato: ValuePattern / clipboard+Ctrl+V", f"Candidatos composer: {len(cand['composer'])}. Probar en Etapa 2."),
        ("Enviar mensaje", "NOT VERIFIED (solo lectura)", "Candidato: InvokePattern en boton / Enter", f"Candidatos boton enviar: {len(cand['send_button'])}."),
        ("Detectar generacion", st(bool(cand['stop_button'] or cand['busy_indicator']), partial=tree_ok) if tree_ok else "NOT VERIFIED", "Aparicion de boton Stop / indicador", "Solo visible mientras genera; correr con una generacion activa."),
        ("Leer respuesta", st(bool(cand['text_readable']), partial=tree_ok) if tree_ok else "NOT VERIFIED", "Name / TextPattern en arbol UIA", "Chromium puede exponer el arbol solo parcialmente."),
        ("Identificar conversacion", st(bool(win and win.get('title')), partial=True) if win else "NOT VERIFIED", "Titulo de ventana / item activo en lista lateral", "El titulo puede ser generico; ID unica no garantizada."),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name-hint", default="chatgpt", help="subcadena del nombre del proceso")
    ap.add_argument("--activate", action="store_true", help="restaurar/traer al frente la ventana")
    ap.add_argument("--depth", type=int, default=30)
    ap.add_argument("--max-nodes", type=int, default=8000)
    ap.add_argument("--out", default="gaspar_discovery_out")
    a = ap.parse_args()

    if sys.platform != "win32":
        sys.exit("Este diagnostico solo corre en Windows.")
    os.makedirs(a.out, exist_ok=True)
    report = {"generated": datetime.now().isoformat(), "python": sys.version, "args": vars(a)}

    procs, wins = find_target(a.name_hint)
    report["processes"] = procs
    report["windows"] = wins
    main_win = pick_main_window(wins)
    report["main_window"] = main_win
    report["foreground_hwnd_before"] = foreground_hwnd()

    act = None
    if main_win and a.activate:
        act = activate(main_win["hwnd"])
    report["activation"] = act

    nodes, truncated, uia_error, depth_cut = [], False, None, 0
    if main_win:
        try:
            from pywinauto.uia_element_info import UIAElementInfo
            root = UIAElementInfo(handle_or_elem=main_win["hwnd"])
            nodes, truncated, depth_cut = walk(root, a.depth, a.max_nodes)
        except ImportError:
            uia_error = "pywinauto no instalado: pip install pywinauto"
        except Exception as ex:
            uia_error = f"{type(ex).__name__}: {ex}"
    report["uia_error"] = uia_error
    report["uia_truncated"] = truncated
    report["uia_nodes_with_hidden_children_at_depth_limit"] = depth_cut
    report["uia_node_count"] = len(nodes)
    report["uia_nodes"] = nodes
    cand = classify(nodes)
    report["candidates"] = cand
    matrix = build_matrix(procs, main_win, act, nodes, cand)
    report["capability_matrix"] = [dict(zip(("capability", "status", "method", "limitations"), m)) for m in matrix]

    with open(os.path.join(a.out, "discovery_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=str)

    L = [f"GASPAR DISCOVERY {report['generated']}", ""]
    L.append(f"Procesos coincidentes ({a.name_hint}): {len(procs)}")
    for p in procs:
        L.append(f"  PID {p['pid']} {p['name']} (ppid {p['ppid']}) {p.get('path')}")
    L.append(f"Ventanas: {len(wins)}")
    for w in wins:
        L.append(f"  hwnd={w['hwnd']} pid={w['pid']} vis={w['visible']} min={w['minimized']} max={w['maximized']} size={w['size']} class={w['class']} title={w['title']!r}")
    L.append(f"Ventana principal: {main_win['hwnd'] if main_win else None}")
    L.append(f"Activacion: {act}")
    L.append(f"UIA nodos: {len(nodes)} truncado_por_max_nodes={truncated} nodos_cortados_por_profundidad={depth_cut} error={uia_error}")
    L.append("")
    L.append("Candidatos (indices en uia_nodes del JSON):")
    for k, v in cand.items():
        L.append(f"  {k}: {v}")
    L.append("")
    L.append("INVENTARIO (depth | tipo | name | automation_id | class | patrones activos)")
    for n in nodes:
        pats = ",".join(k for k, v in (n.get("patterns") or {}).items() if v)
        nm = (n.get("name") or "").replace("\n", " ")[:80]
        L.append(f"{'  ' * n['depth']}{n['control_type']} | {nm} | {n['automation_id']} | {n['class_name']} | {pats}")
    L.append("")
    L.append("MATRIZ DE CAPACIDADES")
    for m in matrix:
        L.append(f"  {m[0]}: {m[1]} | {m[2]} | {m[3]}")
    with open(os.path.join(a.out, "discovery_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("\n".join(L[:40]))
    print(f"\nReportes en: {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
