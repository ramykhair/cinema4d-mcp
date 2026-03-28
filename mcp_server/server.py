# Cinema4D MCP Server
# Bridges Claude Code (via MCP protocol) to the Cinema4D HTTP plugin.
#
# Usage:
#   pip install mcp httpx
#   python server.py
#
# Then add to Claude Code:
#   claude mcp add cinema4d -- python /path/to/server.py

import httpx
from mcp.server.fastmcp import FastMCP

C4D_URL = "http://127.0.0.1:5100"
TIMEOUT = 35  # seconds (C4D has 30s internal timeout)

mcp = FastMCP("Cinema4D")


def _call(payload: dict) -> dict:
    try:
        r = httpx.post(C4D_URL, json=payload, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except httpx.ConnectError:
        return {"ok": False, "error": "Cannot connect to Cinema4D. Is the MCP server running inside C4D?"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
def ping() -> dict:
    """Check whether the Cinema4D MCP plugin is running and reachable."""
    return _call({"command": "ping"})


@mcp.tool()
def get_scene_objects() -> dict:
    """Return a list of all objects in the active Cinema4D scene with their
    name, type, position, rotation, and scale."""
    return _call({"command": "get_scene_objects"})


@mcp.tool()
def get_active_object() -> dict:
    """Return the currently selected object in Cinema4D."""
    return _call({"command": "get_active_object"})


@mcp.tool()
def create_object(
    type: str,
    name: str = "",
) -> dict:
    """Create a new object in the Cinema4D scene.

    Args:
        type: Object type. One of: cube, sphere, cylinder, cone, plane, torus,
              capsule, pyramid, platonic, null, camera, light.
        name: Optional name for the object. Defaults to the type name.
    """
    return _call({"command": "create_object", "type": type, "name": name or type.capitalize()})


@mcp.tool()
def set_position(
    x: float = None,
    y: float = None,
    z: float = None,
    name: str = "",
) -> dict:
    """Set the world-space position of an object.

    Args:
        x: X position in Cinema4D units (cm by default).
        y: Y position.
        z: Z position.
        name: Object name. If omitted, applies to the currently selected object.
    """
    pos = {}
    if x is not None: pos["x"] = x
    if y is not None: pos["y"] = y
    if z is not None: pos["z"] = z
    return _call({"command": "set_position", "name": name, "position": pos})


@mcp.tool()
def set_rotation(
    x: float = None,
    y: float = None,
    z: float = None,
    name: str = "",
) -> dict:
    """Set the world-space rotation of an object in degrees (H/P/B).

    Args:
        x: Pitch (P) in degrees.
        y: Heading (H) in degrees.
        z: Bank (B) in degrees.
        name: Object name. If omitted, applies to the currently selected object.
    """
    rot = {}
    if x is not None: rot["x"] = x
    if y is not None: rot["y"] = y
    if z is not None: rot["z"] = z
    return _call({"command": "set_rotation", "name": name, "rotation": rot})


@mcp.tool()
def set_scale(
    x: float = None,
    y: float = None,
    z: float = None,
    name: str = "",
) -> dict:
    """Set the scale of an object.

    Args:
        x: X scale factor.
        y: Y scale factor.
        z: Z scale factor.
        name: Object name. If omitted, applies to the currently selected object.
    """
    scale = {}
    if x is not None: scale["x"] = x
    if y is not None: scale["y"] = y
    if z is not None: scale["z"] = z
    return _call({"command": "set_scale", "name": name, "scale": scale})


@mcp.tool()
def set_name(name: str, new_name: str) -> dict:
    """Rename an object in the scene.

    Args:
        name: Current name of the object.
        new_name: New name to assign.
    """
    return _call({"command": "set_name", "name": name, "new_name": new_name})


@mcp.tool()
def delete_object(name: str = "") -> dict:
    """Delete an object from the scene.

    Args:
        name: Object name. If omitted, deletes the currently selected object.
    """
    return _call({"command": "delete_object", "name": name})


@mcp.tool()
def add_material(
    name: str = "Material",
    r: float = 1.0,
    g: float = 1.0,
    b: float = 1.0,
    object: str = "",
) -> dict:
    """Create a new material and optionally assign it to an object.

    Args:
        name: Material name.
        r: Red channel (0.0–1.0).
        g: Green channel (0.0–1.0).
        b: Blue channel (0.0–1.0).
        object: Object name to assign the material to. Optional.
    """
    return _call({
        "command": "add_material",
        "name": name,
        "color": {"r": r, "g": g, "b": b},
        "object": object,
    })


@mcp.tool()
def render_frame(path: str = "/tmp/c4d_render.png") -> dict:
    """Render the current frame using the active render settings and save to disk.

    Args:
        path: Absolute file path to save the rendered PNG.
    """
    return _call({"command": "render_frame", "path": path})


@mcp.tool()
def execute_python(code: str) -> dict:
    """Execute arbitrary Python code inside Cinema4D's runtime.

    The variables `c4d` and `doc` (active document) are pre-injected.
    Set the variable `result` in your code to return a value.

    Example:
        code = \"result = doc.GetFirstObject().GetName()\"

    Args:
        code: Python source code to execute inside Cinema4D.
    """
    return _call({"command": "execute_python", "code": code})


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
