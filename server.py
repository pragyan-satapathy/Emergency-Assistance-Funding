"""MCP entry point. Run `python server.py reset` before normal startup."""

import sys

from mcp.server.fastmcp import FastMCP

from service import (
    create_request,
    decide_request,
    funding_summary,
    get_request,
    list_funds,
    list_participants,
    list_requests,
    record_payment,
)
from storage import db_path, reset


mcp = FastMCP("Emergency Assistance")

for tool in (
    list_participants,
    list_funds,
    create_request,
    decide_request,
    record_payment,
    get_request,
    list_requests,
    funding_summary,
):
    mcp.tool()(tool)


if __name__ == "__main__":
    if sys.argv[1:] == ["reset"]:
        reset()
        print(f"Seeded {db_path()}")
    elif len(sys.argv) == 1:
        mcp.run(transport="stdio")
    else:
        raise SystemExit("Usage: python server.py [reset]")
