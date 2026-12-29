import asyncio

from app.agents import graph
from app.agents.coverage import select_batch
from app.agents.matching import bind
from app.data.catalog import TEMPLATES


def test_new_templates_match_available_inventory_and_use_unique_ids():
    stock = [dict(id=name, name=name) for name in
             ['noodles', 'pasta', 'bacon', 'breakfast sausage', 'eggs', 'chilli beans']]
    matched = {key: bind(dict(roles=roles), stock) for key, _, _, roles, _ in TEMPLATES}
    assert len(matched) == len(TEMPLATES)
    assert matched['noodles-egg'] == [['noodles', 'eggs']]
    assert matched['pasta-chili'] == [['pasta', 'chilli beans']]
    assert matched['bacon-eggs'] and matched['sausage-eggs']


def test_new_ingredient_gets_a_slot_even_when_ranked_below_first_batch():
    options = [dict(key=str(i), inventory_ids=['rice']) for i in range(15)]
    options.append(dict(key='last', inventory_ids=['noodles']))
    batch = select_batch(options, set(), 12)
    assert len(batch) == 12
    assert options[-1] in batch


def run_graph(monkeypatch, skip=None, reject=False):
    stock = [dict(id=name, name=name, quantity='1') for name in ['noodles','eggs','beans','rice']]
    candidates = [dict(category='Main', key=key, id=key, inventory_ids=ids)
                  for key, ids in [('beans-rice',['beans','rice']), ('noodles-egg',['noodles','eggs'])]]
    batches, audits = [], []

    async def tool(name, *args):
        return dict(candidates=candidates, mode='test') if name == 'recipe_search' else []

    async def ask(schema, prompt, data):
        if schema == graph.Proposals:
            batches.append([c['key'] for c in data['candidates']])
            recipes, skipped = [], []
            for c in data['candidates']:
                if c['key'] == 'noodles-egg' and len(batches) < 3:
                    if skip:
                        skipped.append(dict(key=c['key'],reason=skip))
                    continue
                recipe = dict(name=' and '.join(c['inventory_ids']), slot='Lunch', minutes=10,
                              appliance='Stovetop' if c['key']=='noodles-egg' else 'Microwave',
                              ingredients=[dict(inventory_id=i,amount='1 serving') for i in c['inventory_ids']],
                              steps=['Follow package directions.'], safety='Check temperature.')
                recipes.append(dict(key=c['key'], recipe=recipe))
            return schema(recipes=recipes, skipped=skipped)
        if schema == graph.Review:
            audits.extend(p['key'] for p in data['recipes'])
            return schema(verdicts=[dict(key=p['key'], acceptable=not (reject and p['key']=='noodles-egg'),
                                        reason='test') for p in data['recipes']])
        return schema(items=[])

    monkeypatch.setattr(graph, 'kitchen_tool', tool)
    monkeypatch.setattr(graph, 'ask', ask)
    result = asyncio.run(graph.build_graph(None, None).ainvoke(
        dict(stock=stock, restrictions='', servings=1)))
    return result, batches, audits


def test_coverage_pass_recovers_silent_omission_and_reviews_it(monkeypatch):
    result, batches, audits = run_graph(monkeypatch)
    assert len(batches) == 3 and batches[-1] == ['noodles-egg']
    assert audits == ['beans-rice', 'noodles-egg']
    assert result['coverage']['unused'] == []
    assert result['omissions'][0]['reason'] == 'unreported'
    meals = [m for day in result['plan']['days'] for m in day['meals'] if m['status']=='draft']
    assert len(meals) == 12
    assert sum(m['appliance']=='Stovetop' for m in meals) == 5


def test_explicit_skip_is_accounted_for(monkeypatch):
    result, batches, audits = run_graph(monkeypatch, skip='unsafe_preparation')
    assert len(batches) <= 2 and audits == ['beans-rice']
    assert result['omissions'][0]['reason'] == 'unsafe_preparation'
    assert 'noodles' in result['coverage']['unused']


def test_coverage_cannot_override_independent_review(monkeypatch):
    result, batches, audits = run_graph(monkeypatch, reject=True)
    assert len(batches)==3 and 'noodles-egg' in audits
    assert result['coverage']['used'] == ['beans','rice']
    assert [r['key'] for r in result['approved']] == ['beans-rice']
