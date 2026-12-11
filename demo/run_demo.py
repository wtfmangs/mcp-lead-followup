"""Start demo_server.py over stdio and call its tools like Claude would.

Usage: python demo/run_demo.py
"""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent / "demo_server.py"


def show(result) -> str:
    items = []
    for c in result.content:
        if getattr(c, "type", "") != "text":
            continue
        try:
            items.append(json.loads(c.text))
        except ValueError:
            items.append(c.text)
    return json.dumps(items[0] if len(items) == 1 else items, indent=2)


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Tools the server offers:")
            for tool in tools.tools:
                print(f"  - {tool.name}")

            print("\n> list_stale_leads(days=7)")
            print(show(await session.call_tool("list_stale_leads", {"days": 7})))

            print('\n> get_lead(name="Maya Patel")')
            print(show(await session.call_tool("get_lead", {"name": "Maya Patel"})))

            print('\n> get_lead(name="Arjun Rao")')
            print(show(await session.call_tool("get_lead", {"name": "Arjun Rao"})))


if __name__ == "__main__":
    asyncio.run(main())
