from app.agents.scheduler import schedule
from app.agents.matching import bind

def test_binding_excludes_missing():
    assert bind({'roles':['egg','rice']}, [{'id':'e','name':'Eggs'}]) == []

def test_week_and_rotation():
    recipes=[dict(category='Breakfast',appliance='No cook',name=n,key=n,template_id=n,inventory_ids=[n]) for n in ['a','b','c']]
    week=schedule(recipes,[])
    assert len(week)==7 and all(len(items)==5 for _,items in week)
    names=[items[0][1]['name'] for _,items in week]
    assert all(a!=b for a,b in zip(names,names[1:]))
    assert all(items[1][1] is None for _,items in week)

def test_stove_budget():
    r=dict(category='Main',appliance='Stovetop',name='a',key='a',template_id='a',inventory_ids=['a'])
    assert sum(x is not None for _,items in schedule([r],[]) for _,x in items)==5
