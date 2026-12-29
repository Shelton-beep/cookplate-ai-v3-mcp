from app.db import DB, checked_pool
from types import SimpleNamespace
from fastapi.exceptions import RequestValidationError
from app import auth, organizations
from app.services.planning import PlanningJob
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio, os
from app.services.caregiver import caregiver_plan
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request as HTTPRequest
from pydantic import BaseModel, Field
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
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
            app.state.kitchens = {}
            try:
                yield
            finally:
                tasks = [k.job.task for k in app.state.kitchens.values() if k.job]
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    finally: await db.pool.close()
app=FastAPI(title='CookPlate AI',version='3.0.0',lifespan=lifespan)
app.include_router(auth.router)
app.include_router(organizations.router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({'detail':'Check your inputs.'}, status_code=422)


@app.middleware('http')
async def protect(request, call_next):
    path = request.url.path
    try:
        if request.method in ('POST','PUT'):
            maximum = 51*1024*1024 if path=='/scan' else 256*1024
            length = request.headers.get('content-length','')
            if not length.isdecimal() or len(length)>10 or int(length)>maximum:
                raise HTTPException(413)
        if request.method not in ('GET','HEAD'):
            if request.headers.get('origin') != auth.ORIGIN or request.headers.get('x-cookplate') != '1':
                raise HTTPException(403)
        if path not in ('/','/health','/auth/begin','/auth/finish','/auth/logout'):
            if path.startswith('/auth/'):
                await auth.identity(request)
            else:
                space, account = await auth.member(request, touch=True)
                state = request.app.state
                if request.method=='POST' and path in ('/scan','/plan'):
                    await auth.limit(state.db,'ai:'+str(account),24,3600)
                    await auth.limit(state.db,'ai:global',120,3600)
                if space not in state.kitchens:
                    state.kitchens[space] = SimpleNamespace(db=DB(space,state.db.pool),graph=state.graph,job=None)
                request.state.kitchen = state.kitchens[space]
        response = await call_next(request)
    except HTTPException as exc:
        response = JSONResponse({'detail':'Access unavailable.'},status_code=exc.status_code)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


app.post('/scan',response_model=Scan)(scan)
@app.get('/')
@app.get('/health')
async def health():return {'status':'ok','version':'3.0.0'}
@app.get('/inventory')
async def inventory(request:HTTPRequest):return await request.state.kitchen.db.inventory()
class InventoryUpdate(BaseModel):
    foods:list[Food]=Field(max_length=100)
@app.put('/inventory')
async def update_inventory(body:InventoryUpdate,request:HTTPRequest):
    current = request.state.kitchen.job
    if current and not current.task.done():
        raise HTTPException(423, 'Please save changes after planning finishes.')
    return await request.state.kitchen.db.replace_inventory(body.foods)
@app.get('/plans/latest')
async def latest(request:HTTPRequest):
    rows = await request.state.kitchen.db.rows("""
        SELECT id, plan FROM cp_plans
        WHERE space=%s AND inventory = (
            SELECT COALESCE(jsonb_agg((to_jsonb(i) - 'space') ORDER BY name,id), '[]'::jsonb)
            FROM cp_inventory i WHERE available AND space=%s
        )
        AND jsonb_path_exists(plan, '$.days[*].meals[*] ? (@.status == "draft")')
        ORDER BY created_at DESC, id DESC LIMIT 1
    """,(request.state.kitchen.db.space,)*2)
    return caregiver_plan(rows[0]['plan'], rows[0]['id']) if rows else None

class Feedback(BaseModel):
    plan_id:str; meal_name:str=Field(max_length=300); liked:bool
@app.post('/feedback')
async def feedback(body:Feedback,request:HTTPRequest):
    db=request.state.kitchen.db; rows=await db.rows('SELECT plan FROM cp_plans WHERE id=%s AND space=%s',(body.plan_id,db.space))
    if not rows or not any(m['name']==body.meal_name and m['status']=='draft' for d in rows[0]['plan']['days'] for m in d['meals']):raise HTTPException(404,'Meal not found')
    await db.execute('INSERT INTO cp_feedback VALUES (%s,%s,%s) ON CONFLICT(plan_id,meal_name) DO UPDATE SET liked=excluded.liked',(body.plan_id,body.meal_name,body.liked));return {'ok':True}
@app.post('/plan')
async def plan(req: Request, request: HTTPRequest, background: bool = False):
    state = request.state.kitchen
    # No await between checking and registering the job on this event loop.
    job = state.job
    if not job or job.task.done():
        job = state.job = PlanningJob(state, req)
    matches = job.req == req
    if background or not matches:
        return JSONResponse({'job': job.key, 'matches': matches}, status_code=202)
    await asyncio.shield(job.task)
    await auth.member(request)
    if job.error:
        raise HTTPException(job.error, 'Could not finish planning. Please try again.')
    return job.result


@app.get('/plan/status')
async def status(request: HTTPRequest, job: str = ''):
    current = request.state.kitchen.job
    if not current or (job and job != current.key) or (not job and current.task.done()):
        return {'phase': 'idle'}
    return current.snapshot()


@app.get('/plan/events')
async def events(request: HTTPRequest, job: str):
    current = request.state.kitchen.job
    if not current or current.key != job:
        raise HTTPException(404)
    async def authorized_events():
        async for event in current.events():
            try:
                await auth.member(request)
            except HTTPException:
                return
            yield event
    return StreamingResponse(authorized_events(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})
