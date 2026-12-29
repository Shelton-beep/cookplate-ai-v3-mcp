from app.validators.egg_rule import uses_eggs
from collections import Counter, defaultdict
from itertools import combinations, product
from functools import lru_cache

from app.agents.variety import main_components
from app.schemas.meal_plan import DAYS, SLOTS


def capacity_for_week(groups, components):
    """Find the most slots fillable from each point, reserving stove uses across days."""
    mains = groups['Main']
    choices = []
    for size in (2, 1, 0):
        for pair in combinations(mains, size):
            parts = [components[r['key']] for r in pair]
            if size == 2 and not parts[0].isdisjoint(parts[1]):
                continue
            cost = sum(r['appliance'] == 'Stovetop' for r in pair)
            choices.append((size, cost, frozenset().union(*parts)))

    # Breakfast and snacks only affect future feasibility through stove use.
    def required_stove(group, slots):
        if not groups[group]:
            return 0
        return slots if all(r['appliance'] == 'Stovetop' for r in groups[group]) else 0

    breakfast = required_stove('Breakfast', 1)
    snacks = required_stove('Snack', 2)
    maximum = 2 + bool(groups['Breakfast']) + 2 * bool(groups['Snack'])

    @lru_cache(None)
    def capacity(days, blocked, budget, stage=0):
        if not days:
            return 0
        if stage < 2:
            required = (breakfast, snacks)[stage]
            available = (1 if groups['Breakfast'] else 0) if stage == 0 else (2 if groups['Snack'] else 0)
            # A mandatory stove use can fill at least as many slots here as later.
            cost = min(required, budget)
            return available - required + cost + capacity(days, blocked, budget-cost, stage+1)
        best = 0
        for size, cost, parts in choices:
            if cost > budget or not blocked.isdisjoint(parts):
                continue
            best = max(best, size + capacity(days-1, parts, budget-cost))
            if best == 2 + (days-1)*maximum:
                break
        return best

    return capacity


def schedule(recipes, memory, stock=None):
    """Choose snacks and mains in pairs so a slot swap isn't a new menu."""
    disliked = {m['meal_name'].casefold() for m in memory if not m['liked']}
    groups = defaultdict(list)
    components = {}
    for recipe in recipes:
        labels = [stock[i].name if stock is not None else i for i in recipe['inventory_ids']]
        if recipe['category'] != 'Breakfast' and uses_eggs(
                recipe['name'], recipe['template_id'], *labels, *recipe.get('steps', [])):
            continue
        if recipe['category'] == 'Main':
            components[recipe['key']] = main_components(recipe['name'], labels, recipe['template_id'])
        groups[recipe['category']].append(recipe)

    uses, families, pairs, ingredients = Counter(), Counter(), Counter(), Counter()
    previous, last_slot = {}, {}
    stove_left = 5
    week = []
    capacity = capacity_for_week(groups, components)
    previous_mains = frozenset()
    for day_index, day in enumerate(DAYS):
        meals = {}
        used_today = set()
        for group, slots in [('Breakfast', SLOTS[:1]), ('Snack', SLOTS[1::2]), ('Main', SLOTS[2::2])]:
            options = groups[group]
            if group == 'Main':
                options = [r for r in options if previous_mains.isdisjoint(components[r['key']])]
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

            def weekly_fill(selected):
                budget = stove_left - sum(r['appliance']=='Stovetop' for r in selected)
                days = len(DAYS) - day_index
                if group == 'Main':
                    blocked = frozenset().union(*(components[r['key']] for r in selected))
                    return len(selected) + capacity(days-1, blocked, budget)
                stage = 1 if group == 'Breakfast' else 2
                return len(selected) + capacity(days, previous_mains, budget, stage)

            def score(choice):
                selected = [r for r in choice if r]
                assigned = [(slot, r['name'].strip().casefold()) for slot, r in zip(slots, choice) if r]
                names = tuple(r['name'].strip().casefold() for r in selected)
                foods = [frozenset(r['inventory_ids']) for r in selected]
                templates = [r['template_id'] for r in selected]
                yesterday = previous.get(group, set())
                return (
                    -weekly_fill(selected),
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
            if group == 'Main':
                previous_mains = frozenset().union(*(components[r['key']] for r in best if r))
            previous[group] = set(today)
            pairs[group, tuple(sorted(today))] += 1
        week.append((day, [(slot, meals[slot]) for slot in SLOTS]))
    return week
