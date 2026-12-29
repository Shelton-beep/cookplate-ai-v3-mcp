"""Rebind historical mains to current catalog candidates before review."""
from app.schemas.meal_plan import DraftMeal


def saved_mains(plans, candidates, stock):
    available = {f['name'].strip().casefold(): f['id'] for f in stock}
    matches = {(c['id'], frozenset(c['inventory_ids'])): c['key']
               for c in candidates if c['category'] == 'Main'}
    found = {}
    for plan in plans:
        for day in plan.get('days') or []:
            for meal in day.get('meals') or []:
                if meal.get('slot') not in ('Lunch', 'Dinner') or meal.get('status') != 'draft':
                    continue
                try:
                    ingredients = []
                    for line in meal['ingredients']:
                        amount, name = line.rsplit(' — ', 1)
                        ingredients.append(dict(amount=amount, inventory_id=available[name.strip().casefold()]))
                    ids = frozenset(i['inventory_id'] for i in ingredients)
                    key = matches.get((meal.get('source_id'), ids))
                    if not key or key in found or len(ids) != len(ingredients):
                        continue
                    recipe = DraftMeal.model_validate({**meal, 'slot': 'Lunch', 'ingredients': ingredients})
                    found[key] = recipe.model_dump()
                except (KeyError, ValueError, TypeError, AttributeError):
                    continue
    return found
