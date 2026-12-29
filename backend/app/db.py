import asyncio
import logging
import os
from functools import wraps
from psycopg import OperationalError
from pathlib import Path
from dotenv import load_dotenv
from psycopg_pool import AsyncConnectionPool
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
SCHEMA='''
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS cp_inventory (id text PRIMARY KEY, name text NOT NULL, quantity text NOT NULL, available boolean NOT NULL DEFAULT true);
CREATE TABLE IF NOT EXISTS cp_recipes (id text PRIMARY KEY, category text NOT NULL, title text NOT NULL, roles jsonb NOT NULL, appliance text NOT NULL, embedding vector(1536));
CREATE TABLE IF NOT EXISTS cp_plans (id text PRIMARY KEY, created_at timestamptz DEFAULT now(), inventory jsonb NOT NULL, plan jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS cp_feedback (plan_id text REFERENCES cp_plans(id), meal_name text NOT NULL, liked boolean NOT NULL, PRIMARY KEY(plan_id,meal_name));
'''
def retry_disconnect(operation):
    """Only use for reads and idempotent writes with a stable key."""
    @wraps(operation)
    async def run(*args, **kwargs):
        for attempt in range(3):
            try:
                return await operation(*args, **kwargs)
            except OperationalError as exc:
                if attempt == 2 or (exc.sqlstate and not exc.sqlstate.startswith(('08', '57P0'))):
                    raise
                logging.getLogger(__name__).warning('Retrying %s after %s', operation.__name__, type(exc).__name__)
                await asyncio.sleep(0.3 * (2 ** attempt))
    return run


def checked_pool(url, *, checkpoints=False):
    return AsyncConnectionPool(
        url, open=False, min_size=0, max_size=3 if checkpoints else 5,
        max_idle=60, timeout=10, check=AsyncConnectionPool.check_connection,
        kwargs={'row_factory': dict_row, 'prepare_threshold': None,
                'autocommit': checkpoints, 'connect_timeout': 8},
    )


ACCESS_SCHEMA = Path(__file__).with_name('access.sql').read_text()


class DB:
    def __init__(self, space=None, pool=None):
        self.space = space
        self.pool = pool

    async def open(self, *, bootstrap=True):
        self.pool = checked_pool(os.environ['DATABASE_URL'])
        await self.pool.open(wait=True)
        if not bootstrap:
            return
        async with self.pool.connection() as c:
            await c.execute(SCHEMA)
            await c.execute(ACCESS_SCHEMA)
            from app.data.catalog import TEMPLATES
            for key,cat,title,roles,appliance in TEMPLATES:
                await c.execute('INSERT INTO cp_recipes(id,category,title,roles,appliance) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(key,cat,title,Jsonb(roles),appliance))
    @retry_disconnect
    async def rows(self,sql,args=()):
        async with self.pool.connection() as c:
            return await (await c.execute(sql,args)).fetchall()
    async def execute(self,sql,args=()):
        async with self.pool.connection() as c: await c.execute(sql,args)
    async def inventory(self):
        return await self.rows('SELECT id,name,quantity,available FROM cp_inventory WHERE space=%s ORDER BY name,id',(self.space,))
    async def replace_inventory(self,foods):
        import uuid
        async with self.pool.connection() as c:
            await c.execute('SELECT id FROM cp_spaces WHERE id=%s FOR UPDATE',(self.space,))
            previous = await (await c.execute('SELECT id,name FROM cp_inventory WHERE space=%s',
                                              (self.space,))).fetchall()
            known = {r['name'].strip().casefold(): r['id'] for r in previous}
            await c.execute('UPDATE cp_inventory SET available=false WHERE space=%s',(self.space,))
            for f in foods:
                normalized=f.name.strip().casefold()
                key=known.get(normalized) or str(uuid.uuid5(self.space, normalized))
                available=f.quantity.strip().lower() not in {'0','none','out of stock','unavailable','empty'}
                await c.execute('INSERT INTO cp_inventory(id,name,quantity,available,space) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET name=excluded.name,quantity=excluded.quantity,available=excluded.available WHERE cp_inventory.space=excluded.space',(key,f.name.strip(),f.quantity,available,self.space))
        return await self.inventory()
    async def memory(self):
        return await self.rows('SELECT f.meal_name,f.liked FROM cp_feedback f JOIN cp_plans p ON p.id=f.plan_id WHERE p.space=%s ORDER BY p.created_at DESC LIMIT 200',(self.space,))
    @retry_disconnect
    async def save(self,key,stock,plan):
        await self.execute('INSERT INTO cp_plans(id,inventory,plan,space) VALUES (%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(key,Jsonb(stock),Jsonb(plan),self.space))
