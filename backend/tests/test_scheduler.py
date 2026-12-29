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


def options(group, names):
    return [dict(category=group, name=n, key=n, template_id=n, inventory_ids=[n],
                 appliance='No cook') for n in names]


def test_swapping_lunch_and_dinner_is_not_variety():
    from collections import Counter
    mains = options('Main', ['chicken and fries', 'chicken and rice', 'soup', 'fish'])
    snacks = options('Snack', ['banana', 'orange', 'yogurt', 'nuts'])
    week = schedule(mains + snacks, [])
    for first, second in [(1, 3), (2, 4)]:
        pairs = [frozenset(items[i][1]['name'] for i in (first, second)) for _, items in week]
        assert all(len(pair) == 2 for pair in pairs)
        assert len(set(pairs)) >= 5
        counts = Counter(n for pair in pairs for n in pair)
        assert max(counts.values()) - min(counts.values()) <= 1


def test_full_pool_does_not_repeat():
    mains = options('Main', [str(i) for i in range(14)])
    week = schedule(mains, [])
    assert len({r['name'] for _, items in week for _, r in items if r}) == 14


def test_example_inventory_expands_choices():
    from app.data.catalog import TEMPLATES
    stock = [dict(id=n, name=n) for n in ('chicken', 'rice', 'vegetables', 'fries',
                                         'bananas', 'oranges', 'pancakes', 'waffles')]
    for group, minimum in [('Main', 5), ('Snack', 3), ('Breakfast', 4)]:
        assert sum(len(bind(dict(roles=roles), stock))
                   for _, cat, _, roles, _ in TEMPLATES if cat == group) >= minimum


def test_revision_reaches_unseen_templates(monkeypatch):
    import asyncio
    from app.agents import graph

    candidates = [dict(id=str(i), key=str(i), category='Main', inventory_ids=['rice'])
                  for i in range(15)]
    batches = []

    async def tool(name, *args):
        return dict(candidates=candidates, mode='test') if name == 'recipe_search' else []

    async def ask(schema, prompt, data):
        if schema is graph.Proposals:
            batches.append([c['key'] for c in data['candidates']])
            return schema(recipes=[])
        return schema(items=[])

    monkeypatch.setattr(graph, 'kitchen_tool', tool)
    monkeypatch.setattr(graph, 'ask', ask)
    result = asyncio.run(graph.build_graph(None, None).ainvoke(
        dict(stock=[], servings=1, restrictions='')))
    assert len(batches) == 2
    assert batches[0] == [str(i) for i in range(12)]
    assert batches[1][:3] == ['12', '13', '14']
    assert not result['approved']


def test_mixed_protein_blocks_either_source_even_with_different_products():
    from types import SimpleNamespace
    stock = {key: SimpleNamespace(name=name) for key, name in
             [('a', 'Frozen chicken'), ('b', 'Eggs'), ('c', 'Chicken breast'),
              ('d', 'Liquid egg whites'), ('e', 'Salmon')]}
    mains = options('Main', ['Rice bowl', 'Grilled strips', 'Scramble', 'Fish plate'])
    for meal, ids in zip(mains, [['a', 'b'], ['c'], ['d'], ['e']]):
        meal['inventory_ids'] = ids
    for other in mains[1:]:
        for _, items in schedule([mains[0], other], [], stock):
            assert sum(r is not None for _, r in items) == (2 if other is mains[3] else 1)
