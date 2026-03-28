# Cinema4D MCP Plugin
# Starts a local HTTP server inside Cinema4D that accepts JSON commands
# and executes them via the Cinema4D Python API.
#
# Installation: Copy this file to your Cinema4D plugins folder:
#   Mac: /Applications/Maxon Cinema 4D 2025/plugins/
# Then run it via Extensions > User Scripts, or register it as a plugin.
#
# The server listens on http://localhost:5100

import c4d
import threading
import queue
import json
import traceback
from http.server import HTTPServer, BaseHTTPRequestHandler

# ── Constants ────────────────────────────────────────────────────────────────

PORT = 5100
PLUGIN_ID = 1064441          # unique ID — register at plugincafe.maxon.net for production
MSG_MCP_PROCESS = PLUGIN_ID  # custom SpecialEventAdd message

# ── Shared state (HTTP thread <-> C4D main thread) ───────────────────────────

_cmd_queue = queue.Queue()
_result_store = {}
_result_events = {}
_store_lock = threading.Lock()
_cmd_counter = [0]

# ── Command execution (runs on C4D main thread) ──────────────────────────────

def _get_object_by_name(doc, name):
    """Walk the scene and return first object matching name."""
    def walk(obj):
        while obj:
            if obj.GetName() == name:
                return obj
            child = walk(obj.GetDown())
            if child:
                return child
            obj = obj.GetNext()
        return None
    return walk(doc.GetFirstObject())


def _object_to_dict(obj):
    if not obj:
        return None
    pos = obj.GetAbsPos()
    rot = obj.GetAbsRot()
    scale = obj.GetAbsScale()
    return {
        "name": obj.GetName(),
        "type": obj.GetType(),
        "type_name": obj.GetTypeName(),
        "position": {"x": pos.x, "y": pos.y, "z": pos.z},
        "rotation": {"x": rot.x, "y": rot.y, "z": rot.z},
        "scale":    {"x": scale.x, "y": scale.y, "z": scale.z},
    }


def _collect_objects(obj, result):
    while obj:
        result.append(_object_to_dict(obj))
        _collect_objects(obj.GetDown(), result)
        obj = obj.GetNext()


# Map of primitive type names to C4D object type IDs
PRIMITIVE_MAP = {
    "cube":       c4d.Ocube,
    "sphere":     c4d.Osphere,
    "cylinder":   c4d.Ocylinder,
    "cone":       c4d.Ocone,
    "plane":      c4d.Oplane,
    "torus":      c4d.Otorus,
    "capsule":    c4d.Ocapsule,
    "pyramid":    c4d.Opyramid,
    "platonic":   c4d.Oplatonic,
    "null":       c4d.Onull,
    "camera":     c4d.Ocamera,
    "light":      c4d.Olight,
}


def execute_command(data):
    """Execute a single command dict. Must be called from the C4D main thread."""
    doc = c4d.documents.GetActiveDocument()
    cmd = data.get("command", "")

    try:
        # ── ping ──────────────────────────────────────────────────────────────
        if cmd == "ping":
            return {"ok": True, "message": "Cinema4D MCP is running"}

        # ── execute_python ────────────────────────────────────────────────────
        elif cmd == "execute_python":
            code = data.get("code", "")
            local_ns = {"c4d": c4d, "doc": doc, "result": None}
            exec(code, local_ns)           # noqa: S102
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "result": str(local_ns.get("result"))}

        # ── get_scene_objects ─────────────────────────────────────────────────
        elif cmd == "get_scene_objects":
            objects = []
            _collect_objects(doc.GetFirstObject(), objects)
            return {"ok": True, "objects": objects}

        # ── get_active_object ─────────────────────────────────────────────────
        elif cmd == "get_active_object":
            obj = doc.GetActiveObject()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── create_object ─────────────────────────────────────────────────────
        elif cmd == "create_object":
            obj_type = data.get("type", "cube").lower()
            name = data.get("name", obj_type.capitalize())
            type_id = PRIMITIVE_MAP.get(obj_type)
            if type_id is None:
                return {"ok": False, "error": f"Unknown object type: {obj_type}"}
            obj = c4d.BaseObject(type_id)
            obj.SetName(name)
            doc.InsertObject(obj)
            doc.SetActiveObject(obj)
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── set_position ──────────────────────────────────────────────────────
        elif cmd == "set_position":
            name = data.get("name")
            obj = _get_object_by_name(doc, name) if name else doc.GetActiveObject()
            if not obj:
                return {"ok": False, "error": "Object not found"}
            pos = data.get("position", {})
            current = obj.GetAbsPos()
            obj.SetAbsPos(c4d.Vector(
                pos.get("x", current.x),
                pos.get("y", current.y),
                pos.get("z", current.z),
            ))
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── set_rotation ──────────────────────────────────────────────────────
        elif cmd == "set_rotation":
            name = data.get("name")
            obj = _get_object_by_name(doc, name) if name else doc.GetActiveObject()
            if not obj:
                return {"ok": False, "error": "Object not found"}
            rot = data.get("rotation", {})
            current = obj.GetAbsRot()
            import math
            def deg(v): return math.radians(v)
            obj.SetAbsRot(c4d.Vector(
                deg(rot.get("x", math.degrees(current.x))),
                deg(rot.get("y", math.degrees(current.y))),
                deg(rot.get("z", math.degrees(current.z))),
            ))
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── set_scale ─────────────────────────────────────────────────────────
        elif cmd == "set_scale":
            name = data.get("name")
            obj = _get_object_by_name(doc, name) if name else doc.GetActiveObject()
            if not obj:
                return {"ok": False, "error": "Object not found"}
            scale = data.get("scale", {})
            current = obj.GetAbsScale()
            obj.SetAbsScale(c4d.Vector(
                scale.get("x", current.x),
                scale.get("y", current.y),
                scale.get("z", current.z),
            ))
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── set_name ──────────────────────────────────────────────────────────
        elif cmd == "set_name":
            old_name = data.get("name")
            new_name = data.get("new_name")
            obj = _get_object_by_name(doc, old_name) if old_name else doc.GetActiveObject()
            if not obj:
                return {"ok": False, "error": "Object not found"}
            obj.SetName(new_name)
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "object": _object_to_dict(obj)}

        # ── delete_object ─────────────────────────────────────────────────────
        elif cmd == "delete_object":
            name = data.get("name")
            obj = _get_object_by_name(doc, name) if name else doc.GetActiveObject()
            if not obj:
                return {"ok": False, "error": "Object not found"}
            obj_name = obj.GetName()
            obj.Remove()
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "deleted": obj_name}

        # ── add_material ──────────────────────────────────────────────────────
        elif cmd == "add_material":
            name = data.get("name", "Material")
            color = data.get("color", {})
            mat = c4d.BaseMaterial(c4d.Mmaterial)
            mat.SetName(name)
            if color:
                r = color.get("r", 1.0)
                g = color.get("g", 1.0)
                b = color.get("b", 1.0)
                mat[c4d.MATERIAL_COLOR_COLOR] = c4d.Vector(r, g, b)
            doc.InsertMaterial(mat)
            # optionally assign to active object
            obj_name = data.get("object")
            if obj_name:
                obj = _get_object_by_name(doc, obj_name) or doc.GetActiveObject()
                if obj:
                    tag = obj.MakeTag(c4d.Ttexture)
                    tag[c4d.TEXTURETAG_MATERIAL] = mat
            doc.SetChanged()
            c4d.EventAdd()
            return {"ok": True, "material": name}

        # ── render_frame ──────────────────────────────────────────────────────
        elif cmd == "render_frame":
            rd = doc.GetActiveRenderData()
            bmp = c4d.bitmaps.BaseBitmap()
            bmp.Init(int(rd[c4d.RDATA_XRES]), int(rd[c4d.RDATA_YRES]))
            c4d.documents.RenderDocument(doc, rd.GetData(), bmp, c4d.RENDERFLAGS_EXTERNAL)
            path = data.get("path", "/tmp/c4d_render.png")
            bmp.Save(path, c4d.FILTER_PNG)
            return {"ok": True, "path": path}

        else:
            return {"ok": False, "error": f"Unknown command: {cmd}"}

    except Exception:
        return {"ok": False, "error": traceback.format_exc()}


# ── HTTP handler (runs on background thread) ──────────────────────────────────

class MCPHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        self._respond({"ok": True, "status": "Cinema4D MCP running"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            data = json.loads(body)
        except Exception:
            self._respond({"ok": False, "error": "Invalid JSON"}, 400)
            return

        # Assign a command ID and an Event for synchronisation
        with _store_lock:
            cmd_id = _cmd_counter[0]
            _cmd_counter[0] += 1
            event = threading.Event()
            _result_events[cmd_id] = event

        _cmd_queue.put((cmd_id, data))
        c4d.SpecialEventAdd(MSG_MCP_PROCESS)   # wake up main thread

        timed_out = not event.wait(timeout=30)

        with _store_lock:
            result = _result_store.pop(cmd_id, None)
            _result_events.pop(cmd_id, None)

        if timed_out or result is None:
            result = {"ok": False, "error": "timeout waiting for C4D main thread"}

        self._respond(result)

    def _respond(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass   # silence default logging


# ── MessageData plugin — processes queue on the C4D main thread ───────────────

class MCPMessagePlugin(c4d.plugins.MessageData):

    def CoreMessage(self, msg_id, bc):
        if msg_id == MSG_MCP_PROCESS:
            while True:
                try:
                    cmd_id, data = _cmd_queue.get_nowait()
                except queue.Empty:
                    break
                result = execute_command(data)
                with _store_lock:
                    _result_store[cmd_id] = result
                    ev = _result_events.get(cmd_id)
                    if ev:
                        ev.set()
        return True


# ── Server thread ─────────────────────────────────────────────────────────────

_server = None
_server_thread = None


def start_server():
    global _server, _server_thread
    if _server_thread and _server_thread.is_alive():
        c4d.gui.MessageDialog("Cinema4D MCP server is already running on port %d." % PORT)
        return

    _server = HTTPServer(("127.0.0.1", PORT), MCPHandler)

    def run():
        _server.serve_forever()

    _server_thread = threading.Thread(target=run, daemon=True, name="C4D-MCP")
    _server_thread.start()
    c4d.gui.MessageDialog("Cinema4D MCP server started on http://127.0.0.1:%d" % PORT)


def stop_server():
    global _server
    if _server:
        _server.shutdown()
        _server = None
        c4d.gui.MessageDialog("Cinema4D MCP server stopped.")


# ── CommandData plugin — Start/Stop via Extensions menu ──────────────────────

class MCPStartCommand(c4d.plugins.CommandData):
    def Execute(self, doc):
        start_server()
        return True


class MCPStopCommand(c4d.plugins.CommandData):
    def Execute(self, doc):
        stop_server()
        return True


# ── Registration ──────────────────────────────────────────────────────────────

def PluginMessage(msg_id, data):
    if msg_id == c4d.C4DPL_BUILDMENU:
        pass
    return False


if __name__ == "__main__":
    # Register MessageData (queue processor)
    c4d.plugins.RegisterMessagePlugin(
        id=PLUGIN_ID,
        str="Cinema4D MCP Processor",
        info=0,
        dat=MCPMessagePlugin(),
    )
    # Register Start command
    c4d.plugins.RegisterCommandPlugin(
        id=PLUGIN_ID + 1,
        str="Start MCP Server",
        info=0,
        icon=None,
        help="Start the Cinema4D MCP HTTP server on port 5100",
        dat=MCPStartCommand(),
    )
    # Register Stop command
    c4d.plugins.RegisterCommandPlugin(
        id=PLUGIN_ID + 2,
        str="Stop MCP Server",
        info=0,
        icon=None,
        help="Stop the Cinema4D MCP HTTP server",
        dat=MCPStopCommand(),
    )
