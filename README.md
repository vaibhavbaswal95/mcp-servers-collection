# 🔌 MCP Servers Collection

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-blue?style=flat-square)](https://modelcontextprotocol.io)
[![Claude](https://img.shields.io/badge/Claude-AI-orange?style=flat-square&logo=anthropic&logoColor=white)](https://anthropic.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

> A collection of **Model Context Protocol (MCP) servers** — giving AI assistants access to files, search, databases, and APIs.

---

## 🤔 What is MCP?

MCP (Model Context Protocol) is an open standard that lets AI models like Claude talk to external tools and data sources. Think of it as a universal plugin system for AI.

```
┌────────────┐     MCP Protocol      ┌─────────────────┐
│   Claude   │ ◀──────────────────▶  │   MCP Server    │
│  (client)  │   JSON-RPC over stdio  │  (your plugin)  │
└────────────┘                        └─────────────────┘
                                              │
                                    ┌─────────┴────────┐
                                    │  Files / DB / API │
                                    └──────────────────┘
```

---

## 📦 Servers in This Collection

| Server | Description |
|--------|-------------|
| `filesystem-server` | Read, write, list files and directories |
| `web-search-server` | Search the web via Brave/DuckDuckGo |
| `sqlite-server` | Query SQLite databases with natural language |
| `weather-server` | Get weather data for any city |

---

## 🚀 Quickstart with Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "python",
      "args": ["/path/to/filesystem-server/server.py"]
    },
    "sqlite": {
      "command": "python",
      "args": ["/path/to/sqlite-server/server.py", "--db", "mydb.sqlite"]
    }
  }
}
```

---

## 🧠 What You'll Learn

- How MCP servers work under the hood
- How to expose tools and resources to AI models
- How to handle authentication and error cases
- How to test MCP servers locally
