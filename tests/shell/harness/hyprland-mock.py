"""Minimal Hyprland IPC double backed by the window list of the headless sway compositor.

Implements the two sockets used by hyprctl and Quickshell. Every dispatch and eval is written to
log/hyprland-lua.log so that lua-check.sh can have the real Hyprland validate the syntax.
"""
import json, os, re, socket, subprocess, sys, threading, time

work = sys.argv[1]
root = os.path.join(os.environ["XDG_RUNTIME_DIR"], "hypr", os.environ["HYPRLAND_INSTANCE_SIGNATURE"])
os.makedirs(root, exist_ok=True)
lua_log = open(os.path.join(work, "log/hyprland-lua.log"), "a", buffering=1)
listeners, lock = [], threading.Lock()
state = {"active": 1, "moves": {}, "options": {}}
assign = {}

BINDS = [(64, "Return", "Terminal", "exec_cmd"), (64, "Space", "Lanceur d'applications", "exec_cmd"), (64, "Q", "Fermer la fenêtre", "killactive"),
         (64, "F", "Plein écran", "fullscreen"), (64, "G", "Fenêtre flottante", "togglefloating"), (64, "L", "Verrouiller", "exec_cmd"),
         (64, "W", "Fonds d'écran", "exec_cmd"), (65, "S", "Capture d'une zone", "exec_cmd"), (68, "Escape", "Couper les communications", "exec_cmd"),
         (64, "Tab", "Vue d'ensemble", "exec_cmd"), (64, "V", "Presse-papiers", "exec_cmd"), (0, "XF86AudioMute", "Couper le son", "exec_cmd")]


def sway(*args):
    return json.loads(subprocess.run(["swaymsg", "-t", *args, "-r"], capture_output=True, text=True).stdout or "{}")


def windows():
    found = []

    def walk(node, floating=False):
        if node.get("pid") and node.get("type") in ("con", "floating_con"):
            found.append((node, node["type"] == "floating_con"))
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            walk(child)
    walk(sway("get_tree"))
    result = []
    for index, (node, floating) in enumerate(found):
        address = f"0x{0x55d0c0000000 + node['id']:x}"
        ws = assign.setdefault(address, min(index + 1, 4) if index < 4 else 1)
        r = node["rect"]
        result.append({"address": address, "mapped": True, "hidden": False, "at": [r["x"], r["y"]], "size": [r["width"], r["height"]],
                       "workspace": {"id": ws, "name": str(ws)}, "floating": floating, "monitor": 0, "class": node.get("app_id") or "", "title": node.get("name") or "",
                       "initialClass": node.get("app_id") or "", "initialTitle": node.get("name") or "", "pid": node["pid"], "xwayland": False, "pinned": False,
                       "fullscreen": 0, "fullscreenClient": 0, "grouped": [], "tags": [], "swallowing": "0x0", "focusHistoryID": 0 if node.get("focused") else index + 1})
    return result


def workspaces():
    used = [w["workspace"]["id"] for w in windows()]
    ids = sorted({*used, state["active"], 1, 2, 3, 4})
    return [{"id": i, "name": str(i), "monitor": "HEADLESS-1", "monitorID": 0, "windows": used.count(i),
             "hasfullscreen": False, "lastwindow": "0x0", "lastwindowtitle": "", "ispersistent": False, "tiledLayout": "dwindle"} for i in ids]


def monitors():
    return [{"id": 0, "name": "HEADLESS-1", "description": "Banc d'essai 24 pouces", "make": "Noctis", "model": "Virtuel", "serial": "", "width": 1920, "height": 1080,
             "refreshRate": 60.0, "x": 0, "y": 0, "activeWorkspace": {"id": state["active"], "name": str(state["active"])}, "specialWorkspace": {"id": 0, "name": ""},
             "reserved": [0, 0, 0, 0], "scale": 1.0, "transform": 0, "focused": True, "dpmsStatus": True, "vrr": False, "disabled": False,
             "availableModes": ["1920x1080@60.00Hz"]}]


def emit(*events):
    with lock:
        for conn in listeners[:]:
            try:
                conn.sendall("".join(e + "\n" for e in events).encode())
            except OSError:
                listeners.remove(conn)


def dispatch(code):
    lua_log.write("dispatch\t" + code + "\n")
    if m := re.search(r"hl\.dsp\.focus\(\{\s*workspace\s*=\s*\"?(\d+)", code):
        state["active"] = int(m[1])
        emit(f"workspace>>{m[1]}", f"workspacev2>>{m[1]},{m[1]}")
    elif m := re.search(r"window\.move\(\{.*?workspace\s*=\s*\"?(\d+).*?address:(0x[0-9a-f]+)", code):
        assign[m[2]] = int(m[1])
        emit(f"movewindow>>{m[2][2:]},{m[1]}", f"movewindowv2>>{m[2][2:]},{m[1]},{m[1]}")
    return "ok"


def answer(request):
    flags, _, body = request.partition("/")
    if not _:
        flags, body = "", request
    name, _, rest = body.strip().partition(" ")
    tables = {"monitors": monitors, "workspaces": workspaces, "clients": windows,
              "activeworkspace": lambda: next(w for w in workspaces() if w["id"] == state["active"]),
              "activewindow": lambda: next((w for w in windows() if w["focusHistoryID"] == 0), {}),
              "binds": lambda: [{"locked": False, "mouse": False, "release": False, "repeat": False, "longPress": False, "non_consuming": False, "has_description": True,
                                 "modmask": m, "submap": "", "key": k, "keycode": 0, "catch_all": False, "description": d, "dispatcher": x, "arg": ""} for m, k, d, x in BINDS],
              "workspacerules": lambda: [{"workspaceString": "3", "layout": "master"}], "layouts": lambda: ["dwindle", "master", "scrolling", "monocle"],
              "version": lambda: {"version": "0.57.2", "tag": "v0.57.2"}, "devices": lambda: {"keyboards": [], "mice": []}}
    if name in tables:
        return json.dumps(tables[name](), ensure_ascii=False)
    if name == "dispatch":
        return dispatch(rest)
    if name == "eval":
        lua_log.write("eval\t" + rest + "\n")
        return "ok"
    if name == "getoption":
        return json.dumps({"option": rest, "int": 1, "set": True})
    return "ok"


def serve(path, handler):
    if os.path.exists(path):
        os.unlink(path)
    server = socket.socket(socket.AF_UNIX)
    server.bind(path)
    server.listen(16)
    while True:
        conn, _ = server.accept()
        handler(conn)


def request_handler(conn):
    # One request at a time, like the compositor: Quickshell relies on "workspaces" being
    # answered before "clients" when it starts.
    with conn:
        data = conn.recv(65536).decode()
        if data:
            parts = data[9:].split(";") if data.startswith("[[BATCH]]") else [data]
            conn.sendall("\n\n".join(answer(p) for p in parts).encode())


def event_handler(conn):
    with lock:
        listeners.append(conn)


def watch_windows():
    known = {}
    while True:
        time.sleep(0.7)
        current = {w["address"]: w for w in windows()}
        for address, w in current.items():
            if address not in known:
                emit(f"openwindow>>{address[2:]},{w['workspace']['name']},{w['class']},{w['title']}")
            elif known[address]["title"] != w["title"]:
                emit(f"windowtitlev2>>{address[2:]},{w['title']}")
        for address in known.keys() - current.keys():
            emit(f"closewindow>>{address[2:]}")
        focused = next((w for w in current.values() if w["focusHistoryID"] == 0), None)
        before = next((w for w in known.values() if w["focusHistoryID"] == 0), None)
        if focused and (not before or before["address"] != focused["address"]):
            emit(f"activewindow>>{focused['class']},{focused['title']}", f"activewindowv2>>{focused['address'][2:]}")
        known = current


threading.Thread(target=serve, args=(root + "/.socket2.sock", event_handler), daemon=True).start()
threading.Thread(target=watch_windows, daemon=True).start()
serve(root + "/.socket.sock", request_handler)
