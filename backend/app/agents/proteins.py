"""Recognize main protein sources across inventory labels and recipe names."""
import re

from app.data.catalog import TEMPLATES

ROLES = {key: roles for key, group, _, roles, _ in TEMPLATES if group == 'Main'}
SOURCES = {
    'chicken': r'chickens?|rotisserie chicken',
    'turkey': r'turkey',
    'beef': r'beef|steaks?|hamburgers?|veal|brisket',
    'pork': r'pork|ham|bacon|prosciutto|pepperoni',
    'lamb': r'lamb|mutton',
    'fish': r'fish|salmon|cod|tilapia|tuna|trout|sardines?|haddock',
    'shellfish': r'shrimp|prawns?|crab|lobster|scallops?',
    'egg': r'eggs?|omelettes?|omelets?|frittata',
    'beans': r'beans?|chickpeas?|garbanzos?|hummus',
    'soy': r'soy|soybeans?|tofu|tempeh|edamame',
    'lentils': r'lentils?',
    'dairy': r'cheese|cheddar|mozzarella|yogh?urt|paneer',
    'processed meat': r'hot ?dogs?|sausages?|frankfurters?',
}
PATTERNS = {key: re.compile(r'\b(?:' + pattern + r')\b') for key, pattern in SOURCES.items()}


def proteins(name, ingredients, template=''):
    sources = set()
    for label in (name, *ingredients, *ROLES.get(template, ())):
        text = label.casefold().replace('-', ' ').replace('_', ' ')
        text = re.sub(r'\b(?:green|string) beans?\b', '', text)
        sources.update(key for key, pattern in PATTERNS.items() if pattern.search(text))
    return sources
