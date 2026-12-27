import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")


async def _call(password, name, arguments):
    server = StdioServerParameters(command=sys.executable, args=[SERVER],
                                   env={**os.environ, "DB_PASSWORD": password})
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            return result.content[0].text


def call_tool(password, name, **arguments):
    return asyncio.run(_call(password, name, arguments))