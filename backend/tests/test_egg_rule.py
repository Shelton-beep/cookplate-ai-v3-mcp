from copy import deepcopy

from app.agents.matching import bind
from app.agents.scheduler import schedule
from app.data.catalog import TEMPLATES
from app.schemas.meal_plan import SLOTS
from app.services.caregiver import caregiver_plan
from app.validators.egg_rule import uses_eggs


def test_egg_catalog_and_legacy_bindings():
    egg_rows = [(key, category) for key, category, title, roles, _ in TEMPLATES
                if uses_eggs(key, title, *roles)]
    assert egg_rows and all(category == 'Breakfast' for _, category in egg_rows)
    stock = [dict(id='a', name='Eggs'), dict(id='b', name='Egg noodles')]
    assert bind(dict(category='Breakfast', roles=['egg']), stock)
    for category in ('Main','Snack'):
        assert not bind(dict(category=category, roles=['egg']), stock)
        assert not bind(dict(category=category, roles=['noodle']), stock)
    assert not uses_eggs('Eggplant', 'egg-free pasta')


def test_scheduler_reserves_egg_whites_and_omelets_for_breakfast():
    rows = [dict(key=c, template_id=c, category=c, inventory_ids=['liquid egg whites'],
                 name='Omelet', appliance='Microwave') for c in ['Breakfast','Snack','Main']]
    for _, meals in schedule(rows, []):
        assert [slot for slot,r in meals if r] == ['Breakfast']


def test_saved_nonbreakfast_egg_dishes_are_withheld_without_changing_records():
    recipe = dict(name='Bowl', status='draft', minutes=3, appliance='Microwave',
                  ingredients=['2 — Eggs'], steps=['Cook thoroughly.'], safety='Check temperature.')
    plan = dict(days=[dict(day='Monday', meals=[dict(recipe,slot=s) for s in SLOTS])])
    original = deepcopy(plan)
    meals = caregiver_plan(plan, 'key')['days'][0]['meals']
    assert [m['slot'] for m in meals if m['status']=='draft'] == ['Breakfast']
    assert plan == original
