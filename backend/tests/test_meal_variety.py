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
    dinner = main('potato-veg-beans', 'Mashed potato bowl with beans and peas', ['potato','beans','peas'])
    alternate = main('chicken-bowl', 'Chicken and rice', ['chicken','rice'])
    for _, meals in schedule([lunch, dinner, alternate], [])[::2]:
        pair = [meals[2][1], meals[4][1]]
        assert all(pair)
        assert alternate in pair
        assert set(pair[0]['inventory_ids']).isdisjoint(pair[1]['inventory_ids'])
    counts = [sum(bool(m) for _,m in meals) for _,meals in schedule([lunch,dinner], [])]
    assert counts == [1, 0, 1, 0, 1, 0, 1]


def test_sides_match_across_labels_and_packages():
    assert main_components('Bowl', ['Instant mashed potatoes']) & main_components('Plate', ['Mashed potato'])
    assert main_components('Chicken', ['white rice']) & main_components('Beef', ['brown rice'])
    assert main_components('Lunch', ['Frozen peas']) & main_components('Dinner', ['Fresh peas'])
    assert main_components('Bowl', ['Peas']).isdisjoint(main_components('Plate', ['Chickpeas']))
    stock = {'a': SimpleNamespace(name='Instant mashed potatoes'), 'b': SimpleNamespace(name='Potato mash')}
    week = schedule([main('a','Plate',['a']), main('b','Bowl',['b'])], [], stock)
    assert [sum(bool(m) for _,m in meals) for _,meals in week] == [1, 0, 1, 0, 1, 0, 1]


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
    dinner = dict(common,slot='Dinner',name='Bean bowl',ingredients=['1 cup — Potato mash'])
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


def test_next_day_checks_both_slots_and_all_components():
    recipes = [main(k, k, [k]) for k in ['Chicken and rice', 'Beef and peas', 'Tuna', 'Tofu',
                                          'Chicken with carrots', 'Pork and rice']]
    yesterday = set()
    for _, meals in schedule(recipes, []):
        today = set()
        for slot, recipe in meals[2::2]:
            assert recipe is not None
            parts = main_components(recipe['name'], recipe['inventory_ids'])
            assert parts.isdisjoint(yesterday | today)
            today.update(parts)
        yesterday = today


def test_saved_plan_swaps_are_blocked_but_return_after_a_break():
    def meal(slot, name):
        return dict(slot=slot,name=name,status='draft',appliance='Microwave',minutes=5,
                    ingredients=['1 cup — '+name],steps=['Prepare.'],safety='Check temperature.')
    plan = dict(days=[dict(day=day, meals=[meal('Lunch',a),meal('Dinner',b)])
                      for day,a,b in [('Monday','Chicken','Peas'),('Tuesday','Green peas','Roast chicken'),
                                      ('Wednesday','Chicken','Peas')]])
    view = caregiver_plan(plan, 'key')
    assert [[m['status'] for m in d['meals'][2::2]] for d in view['days'][:3]] == [
        ['draft','draft'], ['unplanned','unplanned'], ['draft','draft']]
