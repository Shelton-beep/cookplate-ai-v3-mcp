from app.services.planning import PlanningJob
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio, os
from app.services.caregiver import caregiver_plan
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from pydantic import BaseModel, Field
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from app.db import DB, checked_pool
from app.agents.graph import build_graph
from app.schemas.inventory import Scan, Request, Food
from app.services.food_recognition import scan

@asynccontextmanager
async def lifespan(app):
    db=DB(); await db.open()
    try:
        url = os.environ.get('DIRECT_DATABASE_URL') or os.environ['DATABASE_URL']
        async with checked_pool(url, checkpoints=True) as pool:
            saver = AsyncPostgresSaver(pool)
            await saver.setup()
            app.state.db = db
            app.state.graph = build_graph(db, saver)
            app.state.job = None
            try:
                yield
            finally:
                if app.state.job:
                    app.state.job.task.cancel()
                    await asyncio.gather(app.state.job.task, return_exceptions=True)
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
async def update_inventory(body:InventoryUpdate,request:HTTPRequest):
    current = request.app.state.job
    if current and not current.task.done():
        raise HTTPException(423, 'Please save changes after planning finishes.')
    return await request.app.state.db.replace_inventory(body.foods)
@app.get('/plans/latest')
async def latest(request:HTTPRequest):
    rows = await request.app.state.db.rows("""
        SELECT id, plan FROM cp_plans
        WHERE inventory = (
            SELECT COALESCE(jsonb_agg(to_jsonb(i) ORDER BY name,id), '[]'::jsonb)
            FROM cp_inventory i WHERE available
        )
        AND jsonb_path_exists(plan, '$.days[*].meals[*] ? (@.status == "draft")')
        ORDER BY created_at DESC, id DESC LIMIT 1
    """)
    return caregiver_plan(rows[0]['plan'], rows[0]['id']) if rows else None

class Feedback(BaseModel):
    plan_id:str; meal_name:str=Field(max_length=300); liked:bool
@app.post('/feedback')
async def feedback(body:Feedback,request:HTTPRequest):
    db=request.app.state.db; rows=await db.rows('SELECT plan FROM cp_plans WHERE id=%s',(body.plan_id,))
    if not rows or not any(m['name']==body.meal_name and m['status']=='draft' for d in rows[0]['plan']['days'] for m in d['meals']):raise HTTPException(404,'Meal not found')
    await db.execute('INSERT INTO cp_feedback VALUES (%s,%s,%s) ON CONFLICT(plan_id,meal_name) DO UPDATE SET liked=excluded.liked',(body.plan_id,body.meal_name,body.liked));return {'ok':True}
@app.post('/plan')
async def plan(req: Request, request: HTTPRequest, background: bool = False):
    state = request.app.state
    # No await between checking and registering the job on this event loop.
    job = state.job
    if not job or job.task.done():
        job = state.job = PlanningJob(state, req)
    matches = job.req == req
    if background or not matches:
        return JSONResponse({'job': job.key, 'matches': matches}, status_code=202)
    await asyncio.shield(job.task)
    if job.error:
        raise HTTPException(job.error, 'Could not finish planning. Please try again.')
    return job.result


@app.get('/plan/status')
async def status(request: HTTPRequest, job: str = ''):
    current = request.app.state.job
    if not current or (job and job != current.key) or (not job and current.task.done()):
        return {'phase': 'idle'}
    return current.snapshot()


@app.get('/plan/events')
async def events(request: HTTPRequest, job: str):
    current = request.app.state.job
    if not current or current.key != job:
        raise HTTPException(404)
    return StreamingResponse(current.events(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})
