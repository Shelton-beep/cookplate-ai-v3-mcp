from copy import deepcopy
from app.services.caregiver import caregiver_plan
from app.schemas.meal_plan import DAYS, SLOTS


def test_saved_and_new_week():
    recipe = dict(name='Scrambled eggs', source_id='eggs', status='draft',
                  appliance='Microwave', minutes=3, ingredients=['2 eggs'],
                  steps=['Cook eggs thoroughly.'], safety='Check for egg allergy.')
    dinner = dict(recipe, name='Salmon', source_id='fish-veg', ingredients=['Salmon'],
                  steps=['Cook thoroughly.'], safety='Check for bones.')
    snack = dict(recipe, name='Apple', ingredients=['Apple'], source_id=None, steps=['Wash and slice.'])
    days = []
    for i, day in enumerate(DAYS):
        mains = {'Lunch': dict(dinner, name='Tofu', ingredients=['Tofu'], source_id=None), 'Dinner': dinner}
        if i % 2:
            mains = {slot:dict(dinner, name=name, ingredients=[name], source_id=None)
                     for slot, name in [('Lunch','Chicken'),('Dinner','Beans')]}
        days.append(dict(day=day, meals=[dict(mains.get(slot, recipe if slot=='Breakfast' else snack), slot=slot) for slot in SLOTS]))
    plan = dict(days=days, groceries=['Milk', 'Grocery agent error'],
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


def test_saved_chicken_dishes_with_different_sides_do_not_share_a_day():
    common = dict(status='draft', appliance='Microwave', minutes=10,
                  steps=['Cook thoroughly.'], safety='Check temperature.')
    lunch = dict(common, slot='Lunch', name='Rice bowl', ingredients=['1 serving — Chicken breast', 'Rice'])
    dinner = dict(common, slot='Dinner', name='Strips and fries', ingredients=['2 — Frozen chicken strips', 'Fries'])
    saved = dict(days=[dict(day='Monday', meals=[lunch, dinner])])
    original = deepcopy(saved)
    meals = caregiver_plan(saved, 'saved')['days'][0]['meals']
    assert meals[2]['status'] == 'draft'
    assert meals[4]['status'] == 'unplanned'
    assert saved == original
