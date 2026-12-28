from copy import deepcopy
from app.services.caregiver import caregiver_plan
from app.schemas.meal_plan import DAYS, SLOTS


def test_saved_and_new_week():
    recipe = dict(name='Scrambled eggs', source_id='eggs', status='draft',
                  appliance='Microwave', minutes=3, ingredients=['2 eggs'],
                  steps=['Cook eggs thoroughly.'], safety='Check for egg allergy.')
    plan = dict(days=[dict(day=d, meals=[dict(recipe, slot=s) for s in SLOTS])
                      for d in DAYS], groceries=['Milk', 'Grocery agent error'],
                notes=['Retrieval: vector', '23 candidates'])
    original = deepcopy(plan)
    view = caregiver_plan(plan, 'feedback-key')
    assert plan == original
    assert view['status'] == 'complete' and view['id'] == 'feedback-key'
    assert 'notes' not in view and 'source_id' not in str(view)
    assert view['groceries'] == ['Milk']
    assert view['days'][0]['meals'][0]['safety'] == recipe['safety']
    plan['days'][0]['meals'][0]['status'] = 'unplanned'
    plan['days'][1]['meals'][0]['steps'] = ['Retrieval agent error']
    plan['days'].pop()
    partial = caregiver_plan(plan, 'key')
    assert partial['status'] == 'partial'
    assert 'agent error' not in str(partial)
    assert partial['days'][-1]['meals'][0]['status'] == 'unplanned'
    assert caregiver_plan(partial, 'key') == partial


def test_no_usable_meals():
    for days in ([], [dict(day=DAYS[0], meals=[dict(slot=SLOTS[0], status='unplanned')])]):
        view = caregiver_plan(dict(days=days, groceries=['Milk']), 'key')
        assert view['status'] == 'failed'
        assert not view['days'] and not view['groceries']
