from app.services.caregiver import caregiver_plan
import asyncio, logging, os, uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from pydantic import BaseModel, Field
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from app.db import DB
from app.agents.graph import build_graph
from app.schemas.inventory import Scan, Request, Food
from app.services.food_recognition import scan

@asynccontextmanager
async def lifespan(app):
    db=DB(); await db.open()
    try:
        async with AsyncPostgresSaver.from_conn_string(os.environ.get('DIRECT_DATABASE_URL') or os.environ['DATABASE_URL']) as saver:
            await saver.setup(); app.state.db=db; app.state.graph=build_graph(db,saver); app.state.lock=asyncio.Lock(); yield
    finally: await db.pool.close()
app=FastAPI(title='CookPlate AI',version='3.0.0',lifespan=lifespan)
app.post('/scan',response_model=Scan)(scan)
@app.get('/')
@app.get('/health')
async def health():return {'status':'ok','version':'3.0.0'}
@app.get('/inventory')
async def inventory(request:HTTPRequest):return await request.app.state.db.inventory()
class InventoryUpdate(BaseModel):
    foods:list[Food]=Field(max_length=100)
@app.put('/inventory')
async def update_inventory(body:InventoryUpdate,request:HTTPRequest):return await request.app.state.db.replace_inventory(body.foods)
@app.get('/plans/latest')
async def latest(request:HTTPRequest):
    rows=await request.app.state.db.rows('SELECT id,plan FROM cp_plans WHERE inventory = (SELECT COALESCE(jsonb_agg(to_jsonb(i) ORDER BY name,id), \'[]\'::jsonb) FROM cp_inventory i WHERE available) ORDER BY created_at DESC LIMIT 1')
    return caregiver_plan(rows[0]['plan'], rows[0]['id']) if rows else None
class Feedback(BaseModel):
    plan_id:str; meal_name:str=Field(max_length=300); liked:bool
@app.post('/feedback')
async def feedback(body:Feedback,request:HTTPRequest):
    db=request.app.state.db; rows=await db.rows('SELECT plan FROM cp_plans WHERE id=%s',(body.plan_id,))
    if not rows or not any(m['name']==body.meal_name and m['status']=='draft' for d in rows[0]['plan']['days'] for m in d['meals']):raise HTTPException(404,'Meal not found')
    await db.execute('INSERT INTO cp_feedback VALUES (%s,%s,%s) ON CONFLICT(plan_id,meal_name) DO UPDATE SET liked=excluded.liked',(body.plan_id,body.meal_name,body.liked));return {'ok':True}
@app.post('/plan')
async def plan(req:Request,request:HTTPRequest):
    state=request.app.state
    if state.lock.locked():raise HTTPException(409,'A plan is already generating.')
    async with state.lock:
        key=str(uuid.uuid4())
        try:
            stock=[f for f in await state.db.replace_inventory(req.foods) if f['available']]
            if not stock:raise HTTPException(422,'Confirm available inventory first.')
            result=await asyncio.wait_for(state.graph.ainvoke({'stock':stock,'servings':req.servings,'restrictions':req.restrictions},{'configurable':{'thread_id':key}}),timeout=480)
            view = caregiver_plan(result['plan'], key)
            if view['status'] != 'failed':
                await state.db.save(key,stock,result['plan'])
            return view
        except HTTPException:raise
        except TimeoutError:
            logging.getLogger(__name__).warning('Planning timed out for %s', key)
            raise HTTPException(504,'Planning took too long. Please try again.')
        except Exception as exc:
            logging.getLogger(__name__).error('Planning failed: %s',type(exc).__name__);raise HTTPException(502,'Could not create a meal plan. Please try again.')
