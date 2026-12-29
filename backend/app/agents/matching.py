from app.validators.egg_rule import uses_eggs
import re
from itertools import product, islice
from app.data.catalog import ALIASES

def matches(role, name):
    # A prepared beef dish is not a standalone vegetable.
    if role == 'vegetable' and re.search(r'\b(?:beef|chicken|pork|fish)\b', name, re.I):
        return False
    return bool(re.search(r'\b(?:'+ALIASES.get(role,re.escape(role))+r')\b',name,re.I))

def bind(template, stock):
    if template.get('category') not in (None, 'Breakfast'):
        if uses_eggs(template.get('title'), template.get('id'), *template['roles']):
            return []
        stock = [food for food in stock if not uses_eggs(food['name'])]
    groups=[[f['id'] for f in stock if matches(role,f['name'])] for role in template['roles']]
    return list(islice((list(ids) for ids in product(*groups) if len(set(ids))==len(ids)), 8))

def category(slot):
    return 'Breakfast' if slot=='Breakfast' else 'Snack' if 'Snack' in slot else 'Main'
