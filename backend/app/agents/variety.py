"""Shared comparison for proposed mains, reviewed recipes and saved meals."""
import re

from app.agents.proteins import proteins

# Match common sides even when two packages have different inventory IDs.
SIDES = {
    'potato': r'potato(?:es)?|fries|hash\s*browns?|tater tots?',
    'rice': r'rice',
    'pasta': r'pasta|noodles?|macaroni|spaghetti|penne',
    'peas': r'peas?',
    'broccoli': r'broccoli|brocolli',
    'carrots': r'carrots?',
    'green beans': r'(?:green|string) beans?',
    'corn': r'corn|sweetcorn',
    'spinach': r'spinach',
    'cauliflower': r'cauliflower',
    'bread': r'bread|toast',
}
SIDE_PATTERNS = {key: re.compile(r'\b(?:' + pattern + r')\b') for key, pattern in SIDES.items()}


def main_components(name, labels, template=None):
    labels = [' '.join(label.casefold().split()) for label in labels]
    parts = {'food:' + label for label in labels if label and label not in ('water', 'potable water')}
    parts.add('dish:' + ' '.join(name.casefold().split()))
    parts.update('protein:' + p for p in proteins(name, labels, template))
    for label in [name.casefold(), *labels]:
        text = label.replace('-', ' ').replace('_', ' ')
        parts.update('side:' + side for side, pattern in SIDE_PATTERNS.items() if pattern.search(text))
    return parts


def prioritize_alternatives(options, approved, stock):
    """Try candidates that complement an approved main first on revision."""
    mains = [r for r in approved if r['category'] == 'Main']
    if not mains:
        return options
    names = {f['id']: f['name'] for f in stock}

    def components(row):
        labels = [names[i] for i in row['inventory_ids']]
        return main_components(row.get('name', row.get('title', '')), labels,
                               row.get('template_id') or row['id'])

    reviewed = [components(r) for r in mains]

    def priority(candidate):
        parts = components(candidate)
        return -sum(parts.isdisjoint(other) for other in reviewed)

    return sorted(options, key=priority)


def rotation_batch(options, approved, stock, limit):
    """Look for two compatible days before picking extra options for review.

    Four mutually disjoint mains can alternate all week. Prefer sets needing
    at most one stovetop recipe so the weekly stove limit remains feasible.
    """
    labels = {f['id']: f['name'] for f in stock}
    reviewed = [r for r in approved if r['category'] == 'Main']
    keys = {r['key'] for r in reviewed}
    pool = reviewed + options
    parts = {r['key']: main_components(
        r.get('name') or r.get('title', ''), [labels[i] for i in r['inventory_ids']],
        r.get('template_id') or r['id']) for r in pool}
    pool.sort(key=lambda r: (r.get('appliance') == 'Stovetop', r['key'] not in keys,
                             len(r['inventory_ids'])))
    best, rank = [], ()
    for first in pool:
        chosen, used, stove = [], set(), 0
        for row in [first, *pool]:
            cost = int(row.get('appliance') == 'Stovetop')
            if stove + cost > 1 or not used.isdisjoint(parts[row['key']]):
                continue
            stove += cost
            used.update(parts[row['key']])
            chosen.append(row)
            if len(chosen) == 4:
                break
        score = (len(chosen), sum(r['key'] in keys for r in chosen), -stove)
        if score > rank:
            best, rank = chosen, score
    priority = {r['key'] for r in best} - keys
    return sorted(options, key=lambda r: r['key'] not in priority)[:limit]
