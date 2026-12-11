"""Run after `python server.py reset`."""

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(staff, tool, arguments=None):
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("server.py"))],
        env={**os.environ, "BONTERRA_STAFF": staff},
    )
    with open(Path(__file__).with_name("demo-mcp.log"), "a") as log:
        async with stdio_client(server, errlog=log) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                if tool == "list_tools":
                    return [item.name for item in (await session.list_tools()).tools]
                result = await session.call_tool(tool, arguments=arguments or {})
                if result.isError:
                    raise RuntimeError(result.content[0].text)
                return result.structuredContent


def show_request(step, result):
    request = result["request"]
    print(f"{step}. {request['status']}: request #{request['id']} | {request['purpose']} | ${request['amount']}")


async def main():
    tools = await call("case_worker_a", "list_tools")
    print(f"Found {len(tools)} MCP tools:")
    for tool in tools:
        print(f"  - {tool}")
    print()
    before = (await call("case_worker_a", "funding_summary", {"fund_id": 1}))["fund"]
    print(f"Before this run: ${before['paid']} already paid, ${before['available']} available\n")
    created = await call("case_worker_a", "create_request", {
        "participant_id": 1, "fund_id": 1, "purpose": "Rent", "amount": "300.00"})
    request_id = created["request"]["id"]
    show_request(1, created)
    approved = await call("manager_a", "decide_request", {"request_id": request_id, "decision": "approve"})
    show_request(2, approved)
    paid = await call("finance_a", "record_payment", {"request_id": request_id})
    show_request(3, paid)
    fund = (await call("case_worker_a", "funding_summary", {"fund_id": 1}))["fund"]
    print(f"\n4. {fund['name']} balance after this run")
    print(f"   Fund total:          ${fund['allocation']}")
    print(f"   Paid by this run:    ${paid['request']['amount']}")
    print(f"   Paid by all requests: ${fund['paid']}")
    print(f"   Still committed:     ${fund['committed']}")
    print(f"   Available:           ${fund['available']}")


if __name__ == "__main__":
    asyncio.run(main())
