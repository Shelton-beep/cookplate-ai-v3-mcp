import asyncio

from app.agents import graph
from app.agents.history import saved_mains
from app.agents.scheduler import schedule


def test_saved_mains_rebound_and_reviewed(monkeypatch):
    stock = [dict(id='new', name='Chicken', quantity='2')]
    candidate = dict(id='poultry', key='poultry:new', category='Main', inventory_ids=['new'])
    meal = dict(slot='Dinner', status='draft', name='Chicken', source_id='poultry',
                ingredients=['1 serving — Chicken'], steps=['Follow package directions.'],
                minutes=20, appliance='Air fryer', safety='Check temperature.')
    plans = [dict(days=[dict(meals=[meal, meal])])]
    assert not saved_mains(plans, [candidate], [])
    assert not saved_mains(plans, [], stock)
    previous = saved_mains(plans, [candidate], stock)
    assert len(previous) == 1
    candidate['previous_recipe'] = previous[candidate['key']]
    reviewed = []

    async def tool(name, *args):
        return dict(candidates=[candidate], mode='test') if name == 'recipe_search' else []

    async def ask(schema, prompt, data):
        if schema is graph.Proposals:
            return schema(recipes=[])
        if schema is graph.Review:
            reviewed.append(data['servings'])
            return schema(verdicts=[dict(key=candidate['key'], acceptable=data['servings']==1,
                                         reason='Check portions')])
        return schema(items=[])

    monkeypatch.setattr(graph, 'kitchen_tool', tool)
    monkeypatch.setattr(graph, 'ask', ask)
    planner = graph.build_graph(None, None)

    def run(restrictions='', servings=1):
        return asyncio.run(planner.ainvoke(dict(stock=stock, servings=servings,
                                                restrictions=restrictions)))['approved']

    assert not run('avoid chicken')
    assert not reviewed
    assert not run(servings=2)
    assert 2 in reviewed
    assert run()[0]['ingredients'][0]['inventory_id'] == 'new'


def test_beef_and_two_saved_mains_cover_week_without_same_day_duplicates():
    recipes = [dict(name=name, key=name, category='Main', template_id=name,
                    inventory_ids=ids, appliance=appliance)
               for name, ids, appliance in [
                   ('Beef and peas', ['beef', 'peas'], 'Stovetop'),
                   ('Chicken and fries', ['chicken', 'fries'], 'Air fryer'),
                   ('Chicken rice bowl', ['chicken', 'rice', 'peas'], 'Microwave')]]
    chicken_only_pairs = schedule(recipes, [])
    assert sum(r is not None for _, items in chicken_only_pairs for _, r in items) == 8
    for _, items in chicken_only_pairs:
        assert sum(bool(r and 'chicken' in r['inventory_ids']) for _, r in items) <= 1
    recipes.append(dict(name='Bean bowl', key='beans', category='Main', template_id='beans-rice',
                        inventory_ids=['beans', 'rice'], appliance='Microwave'))
    recipes.append(dict(name='Salmon', key='salmon', category='Main', template_id='salmon',
                        inventory_ids=['salmon'], appliance='Microwave'))
    for _, items in schedule(recipes, []):
        assert items[2][1]['name'] != items[4][1]['name']
    renamed = dict(recipes[0], name='Peas with beef', key='renamed')
    sparse = schedule([recipes[0], renamed], [])
    counts = [sum(r is not None for _, r in items) for _, items in sparse]
    assert max(counts) == 1
    assert counts == [1, 0, 1, 0, 1, 0, 1]
