from contextlib import asynccontextmanager
import json
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


class MCPToolError(Exception):
    """Raised when an MCP tool call or authentication fails."""


def _unwrap_exception_message(exc: BaseException) -> str:
    """Extract the leaf error message from any ExceptionGroup/TaskGroup wrapper."""
    if isinstance(exc, BaseExceptionGroup):
        parts = [_unwrap_exception_message(sub) for sub in exc.exceptions]
        return "; ".join(p for p in parts if p)
    return str(exc) or type(exc).__name__


@asynccontextmanager
async def open_authenticated_mcp_session(*, asgi_app, token: str):
    """Open a Streamable HTTP MCP ClientSession authenticated with the user's JWT."""
    headers = {"Authorization": f"Bearer {token}"}
    transport = httpx2.ASGITransport(app=asgi_app)
    yielded = False
    caller_error: BaseException | None = None

    try:
        async with httpx2.AsyncClient(
            transport=transport,
            base_url="http://127.0.0.1:8000",
            headers=headers,
            timeout=30.0,
        ) as http_client:
            async with streamable_http_client(
                "http://127.0.0.1:8000/mcp", http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    yielded = True
                    try:
                        yield session
                    except BaseException as exc:
                        caller_error = exc
                        raise
    except BaseException as exc:
        if caller_error is not None and exc is caller_error:
            raise
        if caller_error is not None:
            raise caller_error
        if isinstance(exc, MCPToolError):
            raise
        detail = _unwrap_exception_message(exc)
        raise MCPToolError(f"MCP connection/authentication failed: {detail}") from exc


async def invoke_mcp_tool(
    session: ClientSession, tool_name: str, arguments: dict
) -> tuple[bool, dict | str]:
    """Call an MCP tool on an initialized ClientSession and parse its output."""
    result = await session.call_tool(tool_name, arguments or {})
    if getattr(result, "is_error", False):
        text = ""
        if result.content:
            text = getattr(result.content[0], "text", str(result.content[0]))
        return False, text or f"Tool '{tool_name}' failed."

    if getattr(result, "structured_content", None) is not None:
        return True, result.structured_content
    if result.content:
        raw = getattr(result.content[0], "text", "")
        try:
            return True, json.loads(raw)
        except json.JSONDecodeError:
            return True, {"text": raw}
    return True, {}
