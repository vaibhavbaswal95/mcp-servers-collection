"""
web-search-server/server.py
============================
MCP server wrapping web search (Brave Search API or DuckDuckGo).
Set BRAVE_API_KEY env var for Brave, or leave unset for DuckDuckGo fallback.
"""

import os
import json
import asyncio
import httpx

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
except ImportError:
    print("MCP not installed. Run: pip install mcp")
    exit(1)

app = Server("web-search-server")

BRAVE_API_KEY = os.environ.get("BRAVE_API_KEY", "")


async def brave_search(query: str, count: int = 5) -> list[dict]:
    """Search using Brave Search API."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "X-Subscription-Token": BRAVE_API_KEY,
            },
            params={"q": query, "count": count},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get("web", {}).get("results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": item.get("description", ""),
            })
        return results


async def duckduckgo_search(query: str, count: int = 5) -> list[dict]:
    """Search using DuckDuckGo (no API key needed)."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=count):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                })
        return results
    except ImportError:
        return [{"title": "Error", "url": "", "snippet": "duckduckgo_search not installed. Run: pip install duckduckgo-search"}]


@app.list_tools()
async def list_tools():
    return [
        Tool(
            name="web_search",
            description="Search the web and return relevant results with titles, URLs, and snippets.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "count": {"type": "integer", "default": 5, "minimum": 1, "maximum": 10},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="fetch_page",
            description="Fetch and extract the text content of a web page.",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"},
                    "max_chars": {"type": "integer", "default": 3000},
                },
                "required": ["url"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        if name == "web_search":
            query = arguments["query"]
            count = arguments.get("count", 5)

            if BRAVE_API_KEY:
                results = await brave_search(query, count)
                source = "Brave Search"
            else:
                results = await duckduckgo_search(query, count)
                source = "DuckDuckGo"

            formatted = f"Search results for '{query}' (via {source}):\n\n"
            for i, r in enumerate(results, 1):
                formatted += f"{i}. **{r['title']}**\n"
                formatted += f"   URL: {r['url']}\n"
                formatted += f"   {r['snippet']}\n\n"

            return [TextContent(type="text", text=formatted)]

        elif name == "fetch_page":
            url = arguments["url"]
            max_chars = arguments.get("max_chars", 3000)

            async with httpx.AsyncClient(
                follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (compatible; MCPBot/1.0)"},
                timeout=15,
            ) as client:
                resp = await client.get(url)
                resp.raise_for_status()

            # Extract text using simple HTML stripping
            import re
            html = resp.text
            # Remove scripts and styles
            html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.DOTALL | re.IGNORECASE)
            # Remove HTML tags
            text = re.sub(r"<[^>]+>", " ", html)
            # Clean whitespace
            text = re.sub(r"\s+", " ", text).strip()
            text = text[:max_chars]

            return [TextContent(type="text", text=f"Content from {url}:\n\n{text}")]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as e:
        return [TextContent(type="text", text=f"Error: {e}")]


if __name__ == "__main__":
    backend = "Brave" if BRAVE_API_KEY else "DuckDuckGo"
    print(f"Web Search MCP Server starting (backend: {backend})")
    asyncio.run(stdio_server(app))
