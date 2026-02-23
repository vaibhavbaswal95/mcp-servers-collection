"""
filesystem-server/server.py
============================
MCP server that exposes filesystem operations to AI models.
Tools: read_file, write_file, list_directory, file_info, search_files
"""

import os
import json
import mimetypes
from pathlib import Path
from datetime import datetime

# MCP server framework
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
    import mcp.types as types
except ImportError:
    print("MCP not installed. Run: pip install mcp")
    exit(1)

# ── Configuration ──
# Restrict operations to this base directory for safety
BASE_DIR = Path(os.environ.get("MCP_FS_BASE_DIR", os.path.expanduser("~/Documents")))
BASE_DIR.mkdir(parents=True, exist_ok=True)

app = Server("filesystem-server")


def safe_path(path_str: str) -> Path:
    """Resolve path and ensure it's within BASE_DIR."""
    p = (BASE_DIR / path_str).resolve()
    if not str(p).startswith(str(BASE_DIR.resolve())):
        raise ValueError(f"Path '{path_str}' is outside allowed directory.")
    return p


# ── Tool definitions ──

@app.list_tools()
async def list_tools():
    return [
        Tool(
            name="read_file",
            description="Read the contents of a file. Returns text content.",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to base directory"}
                },
                "required": ["path"],
            },
        ),
        Tool(
            name="write_file",
            description="Write text content to a file. Creates the file if it doesn't exist.",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to base directory"},
                    "content": {"type": "string", "description": "Text content to write"},
                    "mode": {"type": "string", "enum": ["write", "append"], "default": "write"},
                },
                "required": ["path", "content"],
            },
        ),
        Tool(
            name="list_directory",
            description="List files and subdirectories in a directory.",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path (default: base directory)", "default": ""},
                    "show_hidden": {"type": "boolean", "default": False},
                },
            },
        ),
        Tool(
            name="file_info",
            description="Get metadata about a file (size, modified date, type).",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path"},
                },
                "required": ["path"],
            },
        ),
        Tool(
            name="search_files",
            description="Search for files matching a pattern in filename or content.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Search pattern (filename glob or content search)"},
                    "search_content": {"type": "boolean", "default": False, "description": "If true, search file contents too"},
                },
                "required": ["pattern"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        if name == "read_file":
            p = safe_path(arguments["path"])
            if not p.exists():
                return [TextContent(type="text", text=f"Error: File not found: {arguments['path']}")]
            if p.stat().st_size > 10 * 1024 * 1024:  # 10MB limit
                return [TextContent(type="text", text="Error: File too large (>10MB)")]
            content = p.read_text(encoding="utf-8", errors="replace")
            return [TextContent(type="text", text=content)]

        elif name == "write_file":
            p = safe_path(arguments["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = arguments.get("mode", "write")
            if mode == "append":
                with open(p, "a", encoding="utf-8") as f:
                    f.write(arguments["content"])
            else:
                p.write_text(arguments["content"], encoding="utf-8")
            return [TextContent(type="text", text=f"✅ Written {len(arguments['content'])} chars to {arguments['path']}")]

        elif name == "list_directory":
            path_str = arguments.get("path", "")
            p = safe_path(path_str) if path_str else BASE_DIR
            if not p.is_dir():
                return [TextContent(type="text", text=f"Error: Not a directory: {path_str}")]
            show_hidden = arguments.get("show_hidden", False)
            entries = []
            for item in sorted(p.iterdir()):
                if not show_hidden and item.name.startswith("."):
                    continue
                kind = "📁" if item.is_dir() else "📄"
                size = f"{item.stat().st_size:,} bytes" if item.is_file() else ""
                entries.append(f"{kind} {item.name}  {size}")
            result = f"Contents of {p}:\n" + "\n".join(entries) if entries else "Empty directory"
            return [TextContent(type="text", text=result)]

        elif name == "file_info":
            p = safe_path(arguments["path"])
            if not p.exists():
                return [TextContent(type="text", text=f"Error: Not found: {arguments['path']}")]
            stat = p.stat()
            mime, _ = mimetypes.guess_type(str(p))
            info = {
                "path": str(p),
                "name": p.name,
                "type": "directory" if p.is_dir() else "file",
                "mime_type": mime or "unknown",
                "size_bytes": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            }
            return [TextContent(type="text", text=json.dumps(info, indent=2))]

        elif name == "search_files":
            pattern = arguments["pattern"]
            search_content = arguments.get("search_content", False)
            matches = []
            for p in BASE_DIR.rglob(f"*{pattern}*"):
                if p.is_file():
                    matches.append(str(p.relative_to(BASE_DIR)))
            if search_content and matches == []:
                for p in BASE_DIR.rglob("*.txt"):
                    try:
                        if pattern.lower() in p.read_text(encoding="utf-8", errors="ignore").lower():
                            matches.append(f"{p.relative_to(BASE_DIR)} (content match)")
                    except Exception:
                        pass
            result = f"Found {len(matches)} match(es):\n" + "\n".join(matches[:50])
            return [TextContent(type="text", text=result)]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except ValueError as e:
        return [TextContent(type="text", text=f"Security error: {e}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {e}")]


# ── Run ──
if __name__ == "__main__":
    import asyncio
    print(f"Filesystem MCP Server starting. Base directory: {BASE_DIR}")
    asyncio.run(stdio_server(app))
