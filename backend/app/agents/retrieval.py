import logging
from app.agents.history import saved_mains
from langchain_openai import OpenAIEmbeddings
from app.agents.matching import bind

async def retrieve(db, stock):
    rows=await db.rows('SELECT id,category,title,roles,appliance,embedding IS NULL AS missing FROM cp_recipes ORDER BY id')
    try:
        embed=OpenAIEmbeddings(model='text-embedding-3-small',request_timeout=25,max_retries=0)
        missing=[r for r in rows if r['missing']]
        if missing:
            vectors=await embed.aembed_documents([r['title']+' '+ ' '.join(r['roles']) for r in missing])
            for r,v in zip(missing,vectors):
                await db.execute('UPDATE cp_recipes SET embedding=%s::vector WHERE id=%s',(str(v),r['id']))
        query=await embed.aembed_query('American meals using '+', '.join(f['name'] for f in stock))
        rows=await db.rows('SELECT id,category,title,roles,appliance FROM cp_recipes ORDER BY embedding <=> %s::vector NULLS LAST,id',(str(query),))
        mode='vector + exact ingredient matching'
    except Exception:
        logging.getLogger(__name__).warning('Embedding retrieval unavailable; using catalog matching')
        mode='catalog matching fallback'
    candidates=[]
    for r in rows:
        for ids in bind(r,stock):
            candidates.append({**{k:r[k] for k in ('id','category','title','appliance')},'inventory_ids':ids,'key':r['id']+':'+','.join(ids)})
    history = await db.rows("""
        SELECT plan FROM cp_plans
        WHERE space=%s AND jsonb_path_exists(plan, '$.days[*].meals[*] ? (@.status == "draft")')
        ORDER BY created_at DESC LIMIT 30
    """,(db.space,))
    saved = saved_mains((row['plan'] for row in history), candidates, stock)
    for candidate in candidates:
        if candidate['key'] in saved:
            candidate['previous_recipe'] = saved[candidate['key']]
    logging.getLogger(__name__).info('Matched %d previous mains for review', len(saved))
    return candidates,mode
