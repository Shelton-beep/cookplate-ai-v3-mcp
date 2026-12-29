from copy import deepcopy
from types import SimpleNamespace

from app.agents.scheduler import schedule
from app.agents.variety import main_components, prioritize_alternatives
from app.services.caregiver import caregiver_plan


def main(key, name, ids):
    return dict(category='Main', template_id=key, key=key, name=name,
                appliance='Microwave', inventory_ids=ids)


def test_wednesday_is_corrected_with_an_approved_alternative():
    lunch = main('hotdog-veg', 'Sliced hot dogs with mashed potatoes and peas', ['dogs','mash','peas'])
    dinner = main('potato-veg-egg', 'Mashed potato bowl with eggs and peas', ['potato','egg','peas'])
    alternate = main('chicken-bowl', 'Chicken and rice', ['chicken','rice'])
    for _, meals in schedule([lunch, dinner, alternate], []):
        pair = [meals[2][1], meals[4][1]]
        assert all(pair)
        assert alternate in pair
        assert set(pair[0]['inventory_ids']).isdisjoint(pair[1]['inventory_ids'])
    for _, meals in schedule([lunch, dinner], []):
        assert sum(bool(meal) for _, meal in meals) == 1


def test_sides_match_across_labels_and_packages():
    assert main_components('Bowl', ['Instant mashed potatoes']) & main_components('Plate', ['Mashed potato'])
    assert main_components('Chicken', ['white rice']) & main_components('Beef', ['brown rice'])
    assert main_components('Lunch', ['Frozen peas']) & main_components('Dinner', ['Fresh peas'])
    assert main_components('Bowl', ['Peas']).isdisjoint(main_components('Plate', ['Chickpeas']))
    stock = {'a': SimpleNamespace(name='Instant mashed potatoes'), 'b': SimpleNamespace(name='Potato mash')}
    for _, meals in schedule([main('a','Plate',['a']), main('b','Bowl',['b'])], [], stock):
        assert sum(bool(meal) for _, meal in meals) == 1


def test_revision_prioritizes_non_overlapping_foods():
    stock = [dict(id=k,name=k) for k in ['peas','egg','chicken','rice']]
    approved = [main('a','Eggs with peas',['egg','peas'])]
    repeat = dict(id='b', title='Chicken with peas', inventory_ids=['chicken','peas'])
    better = dict(id='c', title='Chicken and rice', inventory_ids=['chicken','rice'])
    assert prioritize_alternatives([repeat,better], approved, stock)[0] == better


def test_legacy_plan_does_not_serve_the_same_side_twice():
    common = dict(status='draft', appliance='Microwave', minutes=5,
                  steps=['Prepare.'], safety='Check temperature.')
    lunch = dict(common,slot='Lunch',name='Hot dogs',ingredients=['1 cup — Mashed potatoes'])
    dinner = dict(common,slot='Dinner',name='Egg bowl',ingredients=['1 cup — Potato mash'])
    saved = dict(days=[dict(day='Wednesday',meals=[lunch,dinner])])
    original = deepcopy(saved)
    meals = caregiver_plan(saved,'key')['days'][2]['meals']
    assert meals[2]['status']=='draft' and meals[4]['status']=='unplanned'
    assert saved == original


def test_snacks_prefer_other_fruit_than_breakfast():
    breakfast = dict(main('a','Pancakes with banana',['banana','pancakes']),category='Breakfast')
    snacks = [dict(main(n,n,[n]),category='Snack') for n in ('banana','apple','orange')]
    for _, meals in schedule([breakfast,*snacks], []):
        assert {meals[i][1]['name'] for i in (1,3)} == {'apple','orange'}
