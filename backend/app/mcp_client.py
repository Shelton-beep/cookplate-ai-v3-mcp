import json
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def kitchen_tool(name, arguments=None, space=None):
    params = StdioServerParameters(command=sys.executable, env={'CP_WORKSPACE':str(space)}, args=['-m','app.mcp_server'])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments or {})
            if result.isError:
                raise RuntimeError('Kitchen MCP tool failed: '+name)
            data = result.structuredContent
            if data is not None:
                return data.get('result', data)
            texts = [json.loads(c.text) for c in result.content if c.type == 'text']
            return texts[0] if len(texts)==1 else texts
