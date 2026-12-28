import os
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
class DB:
    async def open(self):
        self.pool=AsyncConnectionPool(os.environ['DATABASE_URL'],open=False,min_size=1,max_size=5,kwargs={'row_factory':dict_row,'prepare_threshold':None})
        await self.pool.open(wait=True)
        async with self.pool.connection() as c:
            await c.execute(SCHEMA)
            from app.data.catalog import TEMPLATES
            for key,cat,title,roles,appliance in TEMPLATES:
                await c.execute('INSERT INTO cp_recipes(id,category,title,roles,appliance) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(key,cat,title,Jsonb(roles),appliance))
    async def rows(self,sql,args=()):
        async with self.pool.connection() as c:
            return await (await c.execute(sql,args)).fetchall()
    async def execute(self,sql,args=()):
        async with self.pool.connection() as c: await c.execute(sql,args)
    async def inventory(self):
        return await self.rows('SELECT id,name,quantity,available FROM cp_inventory ORDER BY name,id')
    async def replace_inventory(self,foods):
        import uuid
        async with self.pool.connection() as c:
            await c.execute('SELECT pg_advisory_xact_lock(891234)')
            await c.execute('UPDATE cp_inventory SET available=false')
            for f in foods:
                key=str(uuid.uuid5(uuid.NAMESPACE_URL,'cookplate:'+f.name.strip().casefold()))
                available=f.quantity.strip().lower() not in {'0','none','out of stock','unavailable','empty'}
                await c.execute('INSERT INTO cp_inventory VALUES (%s,%s,%s,%s) ON CONFLICT(id) DO UPDATE SET name=excluded.name,quantity=excluded.quantity,available=excluded.available',(key,f.name.strip(),f.quantity,available))
        return await self.inventory()
    async def memory(self):
        return await self.rows('SELECT f.meal_name,f.liked FROM cp_feedback f JOIN cp_plans p ON p.id=f.plan_id ORDER BY p.created_at DESC LIMIT 200')
    async def save(self,key,stock,plan):
        await self.execute('INSERT INTO cp_plans(id,inventory,plan) VALUES (%s,%s,%s) ON CONFLICT(id) DO NOTHING',(key,Jsonb(stock),Jsonb(plan)))
