"""Minimal MCP (streamable HTTP, JSON-RPC) client for the McDonald's China MCP service."""
import json
import re

import httpx

from .config import MCD_MCP_ENDPOINT, MCD_MCP_KEY


class McdMcpError(RuntimeError):
    pass


def call_tool(name: str, arguments: dict | None = None, timeout: float = 40) -> dict:
    """Call an MCP tool. Returns {"text": <raw text>, "json": <parsed 'Original Response' or None>}."""
    if not MCD_MCP_KEY:
        raise McdMcpError("MCD_MCP_KEY is not set")
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments or {}},
    }
    headers = {
        "Authorization": f"Bearer {MCD_MCP_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    r = httpx.post(MCD_MCP_ENDPOINT, json=payload, headers=headers, timeout=timeout)
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise McdMcpError(str(body["error"]))
    text = "\n".join(c.get("text", "") for c in body["result"].get("content", []))
    return {"text": text, "json": _extract_json(text)}


def _extract_json(text: str):
    marker = "## Original Response"
    s = text[text.find(marker) + len(marker):] if marker in text else text
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
