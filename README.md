# cinema4d-mcp

Control Cinema4D from Claude Code via the Model Context Protocol (MCP).

Two components work together:
- **C4D Plugin** — runs an HTTP server inside Cinema4D on `localhost:5100`
- **MCP Server** — bridges Claude Code to that HTTP server using the MCP protocol

```
Claude Code  ──MCP──►  mcp_server/server.py  ──HTTP──►  C4D Plugin  ──C4D API──►  Cinema4D
```

---

## Requirements

- Cinema4D 2024+ (Python 3.x runtime)
- Python 3.9+ (for the MCP server, outside C4D)
- Claude Code CLI

---

## Installation

### 1. Install the C4D Plugin

Copy `c4d_plugin/cinema4d_mcp.py` to your Cinema4D plugins folder:

**macOS:**
```
/Applications/Maxon Cinema 4D 2025/plugins/
```

**Windows:**
```
C:\Program Files\Maxon Cinema 4D 2025\plugins\
```

Restart Cinema4D. You'll find two new entries in the **Extensions** menu:
- **Start MCP Server**
- **Stop MCP Server**

Click **Start MCP Server** — a dialog confirms it's listening on port 5100.

### 2. Install the MCP Server

```bash
cd mcp_server
pip install -r requirements.txt
```

### 3. Register with Claude Code

```bash
claude mcp add cinema4d -- python /absolute/path/to/mcp_server/server.py
```

Verify the connection:
```bash
claude mcp list
```

---

## Available Tools

| Tool | Description |
|---|---|
| `ping` | Check if the C4D plugin is reachable |
| `get_scene_objects` | List all objects in the scene (name, type, position, rotation, scale) |
| `get_active_object` | Return the currently selected object |
| `create_object` | Create a primitive: `cube`, `sphere`, `cylinder`, `cone`, `plane`, `torus`, `capsule`, `pyramid`, `platonic`, `null`, `camera`, `light` |
| `set_position` | Set world-space position (x, y, z in cm) |
| `set_rotation` | Set rotation in degrees (H/P/B) |
| `set_scale` | Set scale factors |
| `set_name` | Rename an object |
| `delete_object` | Delete an object by name or active selection |
| `add_material` | Create a material with an RGB color and optionally assign it to an object |
| `render_frame` | Render the current frame and save as PNG |
| `execute_python` | Run arbitrary Python inside Cinema4D (`c4d` and `doc` are pre-injected) |

---

## Usage Examples

Once Claude Code is connected, you can give natural language instructions:

> "Create a red sphere at position (100, 0, 0) and render the scene."

> "List all objects in the scene and move the cube up by 200 units."

> "Execute Python to iterate all objects and print their names."

The `execute_python` tool gives you full access to the Cinema4D Python API for anything beyond the built-in tools.

---

## Architecture Notes

The plugin uses a thread-safe queue to bridge the background HTTP thread and Cinema4D's main thread (the only thread allowed to modify the scene). Commands arrive via HTTP POST, are queued, and processed on the main thread via `SpecialEventAdd` / `CoreMessage`. Results are returned synchronously with a 30-second timeout.

---

## Notes

- The HTTP server only binds to `127.0.0.1` — it is not accessible from the network.
- The plugin ID `1064441` is a placeholder. For production/distribution, register a unique ID at [plugincafe.maxon.net](https://plugincafe.maxon.net).
- `execute_python` runs `exec()` inside Cinema4D — treat it as a trusted local tool.

---

## License

MIT
