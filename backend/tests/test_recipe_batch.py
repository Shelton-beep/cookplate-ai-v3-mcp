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


def test_flat_recipe_and_misplaced_omission_still_require_valid_fields():
    batch = graph.Proposals(recipes=[
        dict(key='flat', **draft()),
        dict(key='skip', reason='unsafe_preparation'),
        dict(key='incomplete', name='No steps'),
    ])
    assert [row.key for row in batch.recipes] == ['flat']
    assert [row.key for row in batch.skipped] == ['skip']


def test_timeout_and_missing_recipe_retry_only_unanswered_keys(monkeypatch):
    calls = []
    async def fake(schema, prompt, data, timeout):
        keys = [c['key'] for c in data['candidates']]
        calls.append(keys)
        if keys == ['6','7'] and calls.count(keys) == 1:
            raise TimeoutError()
        if len(keys) == 6:
            return schema(recipes=[dict(key=k,recipe=draft()) for k in keys[:4]]
                          + [dict(key='4')], skipped=[dict(key='5',reason='dietary_conflict')])
        return schema(recipes=[dict(key=k,recipe=draft()) for k in keys])
    monkeypatch.setattr(graph, 'invoke', fake)
    data = dict(candidates=[dict(key=str(i),inventory_ids=['a']) for i in range(8)],
                inventory=[dict(id='a')], unused_inventory_ids=['a'], review_feedback=[])
    out = asyncio.run(graph.ask(graph.Proposals, 'Test', data))
    assert [r.key for r in out.recipes] == list('0123467')
    assert [r.key for r in out.skipped] == ['5']
    assert calls.count(['6','7']) == 2 and ['4'] in calls
    assert len(calls) == 4


def test_skip_variants_preserve_explicit_exclusions(caplog):
    batch = graph.Proposals(recipes=[dict(candidate_key='a', reason_code='Unsafe Preparation')],
                            skipped=['b', dict(key='c', reason='free form explanation'),
                                     dict(key='d', reason='missing-directions')])
    assert {r.key:r.reason for r in batch.skipped} == {
        'a':'unsafe_preparation', 'b':'other', 'c':'other', 'd':'missing_directions'}
    assert not batch.recipes
    assert not caplog.records
    assert graph.Proposals(recipes=[], skipped={'e':'dietary_conflict'}).skipped[0].reason=='dietary_conflict'


def test_malformed_temperature_repaired_before_review():
    batch = graph.Proposals(recipes=[
        dict(key='ok', recipe=draft(safety='165\x00b0F (74\x00b0C)')),
        dict(key='bad', recipe=draft(safety='1\x0065 F')),
    ])
    assert [p.key for p in batch.recipes] == ['ok']
    assert batch.recipes[0].recipe.safety == '165°F (74°C)'
