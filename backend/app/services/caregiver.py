"""Public view shared by generated and previously saved plans."""
import logging
import re

from app.agents.variety import main_components
from app.schemas.meal_plan import DAYS, SLOTS, Meal
from app.services.recipe_generator import unplanned

log = logging.getLogger(__name__)
# Never display a recipe with internal references in place of usable directions.
INTERNAL = re.compile(
    r'\b(?:retrieval|candidates?|mcp|rag|agent[s]?|traceback|exception|error|'
    r'fallback|embedding[s]?|template|automated review|vector search|catalog matching)\b'
    r'|\w+_agent\b|(?:inventory|source|recipe|plan)[ _-]id\b'
    r'|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', re.I
)


def caregiver_plan(plan, key):
    # Rebuild the calendar so absent days or slots also count as gaps.
    calendar = {d['day']: d['meals'] for d in plan.get('days') or []}
    days = []
    count = 0
    for day in DAYS:
        entries = {m['slot']: m for m in calendar.get(day, [])}
        meals = []
        lunch_parts = set()
        for slot in SLOTS:
            entry = entries.get(slot)
            meal = unplanned(slot)
            if entry and entry.get('status') == 'draft':
                try:
                    candidate = Meal.model_validate(entry)
                    content = [candidate.name, candidate.safety, *candidate.ingredients, *candidate.steps]
                    if (not candidate.ingredients or not candidate.steps or
                            any(not line.strip() or INTERNAL.search(line) or
                                (candidate.source_id and "-" in candidate.source_id and candidate.source_id in line)
                                for line in content)):
                        raise ValueError('Incomplete or internal recipe content')
                    if slot in ('Lunch', 'Dinner'):
                        labels = [line.rsplit(' — ', 1)[-1] for line in candidate.ingredients]
                        parts = main_components(candidate.name, labels, candidate.source_id)
                        if slot == 'Lunch':
                            lunch_parts = parts
                        elif not lunch_parts.isdisjoint(parts):
                            meals.append(unplanned(slot).model_dump(exclude={'source_id'}))
                            continue
                    meal = candidate
                    count += 1
                except ValueError:
                    log.warning('Withheld invalid recipe for %s %s in %s', day, slot, key)
            meals.append(meal.model_dump(exclude={'source_id'}))
        days.append({'day': day, 'meals': meals})
    status = 'failed' if not count else 'complete' if count == len(DAYS)*len(SLOTS) else 'partial'
    log.info('Plan %s status=%s planned=%d', key, status, count)
    return {
        'id': key,  # Feedback linkage only
        'status': status,
        'days': days if count else [],
        'groceries': [item for item in plan.get('groceries') or []
                      if isinstance(item, str) and not INTERNAL.search(item)] if count else [],
    }
