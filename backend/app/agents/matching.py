import re
from itertools import product, islice
from app.data.catalog import ALIASES

def matches(role, name):
    return bool(re.search(r'\b(?:'+ALIASES.get(role,re.escape(role))+r')\b',name,re.I))

def bind(template, stock):
    groups=[[f['id'] for f in stock if matches(role,f['name'])] for role in template['roles']]
    return list(islice((list(ids) for ids in product(*groups) if len(set(ids))==len(ids)), 8))

def category(slot):
    return 'Breakfast' if slot=='Breakfast' else 'Snack' if 'Snack' in slot else 'Main'
