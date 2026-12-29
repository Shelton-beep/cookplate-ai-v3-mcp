from collections import Counter, defaultdict
from itertools import product

from app.agents.variety import main_components
from app.schemas.meal_plan import DAYS, SLOTS


def schedule(recipes, memory, stock=None):
    """Choose snacks and mains in pairs so a slot swap isn't a new menu."""
    disliked = {m['meal_name'].casefold() for m in memory if not m['liked']}
    groups = defaultdict(list)
    components = {}
    for recipe in recipes:
        if recipe['category'] == 'Main':
            labels = [stock[i].name if stock is not None else i for i in recipe['inventory_ids']]
            components[recipe['key']] = main_components(recipe['name'], labels, recipe['template_id'])
        groups[recipe['category']].append(recipe)

    uses, families, pairs, ingredients = Counter(), Counter(), Counter(), Counter()
    previous, last_slot = {}, {}
    stove_left = 5
    week = []
    for day in DAYS:
        meals = {}
        used_today = set()
        for group, slots in [('Breakfast', SLOTS[:1]), ('Snack', SLOTS[1::2]), ('Main', SLOTS[2::2])]:
            options = groups[group]
            choices = product(options or [None], repeat=len(slots))
            # With one stovetop use left a pair may only fill one slot.
            if group == 'Main' or not options or (stove_left < len(slots) and all(r['appliance'] == 'Stovetop' for r in options)):
                choices = product(options + [None], repeat=len(slots))

            def allowed(choice):
                if sum(r is not None and r['appliance'] == 'Stovetop' for r in choice) > stove_left:
                    return False
                if group == 'Main' and all(choice):
                    lunch, dinner = choice
                    return components[lunch['key']].isdisjoint(components[dinner['key']])
                return True

            def score(choice):
                selected = [r for r in choice if r]
                assigned = [(slot, r['name'].strip().casefold()) for slot, r in zip(slots, choice) if r]
                names = tuple(r['name'].strip().casefold() for r in selected)
                foods = [frozenset(r['inventory_ids']) for r in selected]
                templates = [r['template_id'] for r in selected]
                yesterday = previous.get(group, set())
                return (
                    -len(selected),
                    sum(n in disliked for n in names),
                    len(names) - len(set(names)),
                    len(foods) - len(set(foods)),
                    sum(len(ids & used_today) for ids in foods) if group == 'Snack' else 0,
                    len(foods[0] & foods[1]) if group == 'Snack' and len(foods) == 2 else 0,
                    -len(set().union(*foods) - ingredients.keys()),
                    sum(uses[n] for n in names),
                    pairs[group, tuple(sorted(names))],
                    sum(n in yesterday for n in names),
                    len(templates) - len(set(templates)),
                    sum(families[t] for t in templates),
                    sum(last_slot.get(slot) == name for slot, name in assigned),
                    sum(ingredients[i] / len(ids) for ids in foods for i in ids),
                    tuple(r['key'] if r else '~' for r in choice),
                )

            best = min((choice for choice in choices
                        if allowed(choice)),
                       key=score)
            today = []
            for slot, recipe in zip(slots, best):
                meals[slot] = recipe
                if recipe:
                    name = recipe['name'].strip().casefold()
                    today.append(name)
                    last_slot[slot] = name
                    uses[name] += 1
                    families[recipe['template_id']] += 1
                    ingredients.update(recipe['inventory_ids'])
                    used_today.update(recipe['inventory_ids'])
                    stove_left -= recipe['appliance'] == 'Stovetop'
            previous[group] = set(today)
            pairs[group, tuple(sorted(today))] += 1
        week.append((day, [(slot, meals[slot]) for slot in SLOTS]))
    return week
