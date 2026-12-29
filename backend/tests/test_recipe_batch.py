import asyncio

import pytest
from pydantic import ValidationError

from app.agents import graph


def draft(**changes):
    return dict(dict(slot='Lunch', name='Chicken', appliance='Air fryer', minutes=15,
                     ingredients=[dict(inventory_id='a', amount='1 serving')],
                     steps=['Follow package directions.'], safety='Check temperature.'), **changes)


def test_malformed_items_do_not_discard_valid_recipes(caplog):
    batch = graph.Proposals.model_validate({'recipes': [
        dict(key='one', recipe=draft(appliance=' Air Fryer ')),
        dict(key='two', recipe=draft(minutes=0)),
        dict(key='three', recipe=draft(appliance='private-value')),
        dict(key='four', recipe=draft(safety=None)),
        None,
        dict(key='five', recipe=draft(appliance='no-cook')),
    ]})
    assert [(p.key, p.recipe.appliance) for p in batch.recipes] == [
        ('one', 'Air fryer'), ('five', 'No cook')]
    assert 'recipe.minutes' in caplog.text
    assert 'recipe.appliance' in caplog.text
    assert 'private-value' not in caplog.text
    with pytest.raises(ValidationError):
        graph.Proposals.model_validate({'recipes': None})


def test_partial_batch_reaches_review_and_retries_only_missing_main(monkeypatch):
    batches = []
    reviewed = []
    async def tool(name, *args):
        if name != 'recipe_search':
            return []
        return dict(mode='test', candidates=[
            dict(key=k, id=k, category='Main', inventory_ids=['a']) for k in ['one', 'two']])

    async def ask(schema, prompt, data):
        if schema is graph.Proposals:
            keys = [c['key'] for c in data['candidates']]
            batches.append(keys)
            return schema(recipes=[dict(key=k, recipe=draft(
                minutes=0 if k=='two' and len(batches)==1 else 15)) for k in keys])
        if schema is graph.Review:
            reviewed.extend(row['key'] for row in data['recipes'])
            return schema(verdicts=[dict(key=row['key'], acceptable=row['key']=='one',
                                         reason='reviewed') for row in data['recipes']])
        return schema(items=[])

    monkeypatch.setattr(graph, 'kitchen_tool', tool)
    monkeypatch.setattr(graph, 'ask', ask)
    result = asyncio.run(graph.build_graph(None, None).ainvoke(
        dict(stock=[dict(id='a', name='Chicken', quantity='2')], servings=1, restrictions='')))
    assert batches == [['one', 'two'], ['two']]
    assert reviewed == ['one', 'two']
    assert [r['key'] for r in result['approved']] == ['one']
