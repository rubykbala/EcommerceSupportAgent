"""Small async MCP client used by FastAPI and the deterministic learning mode."""
import json
import os
import sys
import asyncio
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call_excel_tool(name: str, arguments: dict) -> str:
    """Start the local Excel MCP server, invoke one tool, and return its text result."""
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "backend.excel_mcp_server"],
        env=os.environ.copy(),
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await asyncio.wait_for(session.initialize(), timeout=30)
            # Discover tool schemas before invocation. This also verifies that
            # the MCP server is exposing the Excel actions expected by the app.
            await asyncio.wait_for(session.list_tools(), timeout=30)
            result = await asyncio.wait_for(session.call_tool(name, arguments=arguments), timeout=60)
            if result.isError:
                message = "\n".join(item.text for item in result.content if hasattr(item, "text"))
                raise RuntimeError(message or f"Excel MCP tool {name} failed")
            text = "\n".join(item.text for item in result.content if hasattr(item, "text"))
            from .runtime_tools import record_tool
            record_tool(name, "Called the Excel MCP server")
            return text


def parse_mcp_json(text: str):
    """Parse JSON text returned by an Excel MCP tool, with a readable fallback for plain text."""
    return json.loads(text)


def collect_mcp_trace(path: str | Path) -> list[dict]:
    """Read tool-call events written by the MCP server for the current request."""
    trace_path = Path(path)
    if not trace_path.exists():
        return []
    try:
        return [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    finally:
        trace_path.unlink(missing_ok=True)
