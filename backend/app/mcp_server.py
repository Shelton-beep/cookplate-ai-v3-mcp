"""Private stdio MCP server. Never expose this single-kitchen prototype publicly."""
import asyncio, os
from uuid import UUID
from mcp.server.fastmcp import FastMCP
from app.db import DB
from app.agents.retrieval import retrieve

mcp = FastMCP('CookPlate kitchen')

async def with_db(fn):
    db = DB(UUID(os.environ["CP_WORKSPACE"]))
    await db.open(bootstrap=False)
    try:
        return await fn(db)
    finally:
        await db.pool.close()

@mcp.tool()
async def inventory() -> list[dict]:
    """Read confirmed kitchen inventory."""
    return await with_db(lambda db: db.inventory())

@mcp.tool()
async def recipe_search(stock: list[dict]) -> dict:
    """Retrieve catalog recipes bound to the immutable run inventory snapshot."""
    async def run(db):
        candidates, mode = await retrieve(db, stock)
        return {'candidates': candidates, 'mode': mode}
    return await with_db(run)

@mcp.tool()
async def preference_memory() -> list[dict]:
    """Read caregiver ratings; preferences never override safety."""
    return await with_db(lambda db: db.memory())

if __name__ == '__main__':
    mcp.run(transport='stdio')
