from collections import Counter
from app.schemas.meal_plan import DAYS,SLOTS
from app.agents.matching import category

def schedule(recipes, memory):
    counts=Counter(); ingredients=Counter(); last={}; stove=0; result=[]
    disliked={m['meal_name'].casefold() for m in memory if not m['liked']}
    for day in DAYS:
        meals=[]; today=set()
        for slot in SLOTS:
            options=[r for r in recipes if r['category']==category(slot) and (r['appliance']!='Stovetop' or stove<5)]
            def score(r):
                ids=set(r['inventory_ids']); prev=last.get(slot,set()); overlap=len(ids&prev)/max(1,len(ids|prev))
                return (r['name'].casefold() in disliked, r['key'] in today, overlap>=.65, counts[r['template_id']], counts[r['key']], sum(ingredients[i] for i in ids)/len(ids),r['key'])
            chosen=min(options,key=score) if options else None
            if chosen:
                counts[chosen['key']]+=1; counts[chosen['template_id']]+=1; ingredients.update(chosen['inventory_ids']); last[slot]=set(chosen['inventory_ids']); today.add(chosen['key']); stove+=chosen['appliance']=='Stovetop'
            meals.append((slot,chosen))
        result.append((day,meals))
    return result
