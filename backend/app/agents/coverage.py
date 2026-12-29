"""Bounded candidate selection and weekly inventory coverage review."""
from collections import Counter
import logging
import time

from app.validators.dietary_validator import validate_dietary
from app.agents.matching import category

log = logging.getLogger(__name__)


def select_batch(options, covered, limit):
    """Preserve ranking for ties, while spreading scarce batch slots across foods."""
    remaining = list(options)
    seen = set(covered)
    selected = []
    while remaining and len(selected) < limit:
        best = max(remaining, key=lambda c: len(set(c['inventory_ids']) - seen))
        remaining.remove(best)
        seen.update(best['inventory_ids'])
        selected.append(best)
    return selected


def coverage_agent(state):
    stock = {f['id']: f['name'] for f in state['stock']}
    used = set(state['used'])
    missing = stock.keys() - used
    gaps = {category(m['slot']) for day in state['plan']['days']
            for m in day['meals'] if m['status'] == 'unplanned'}
    approved = {r['key'] for r in state['approved']}
    reasons = {row['key']: row['reason'] for row in state['omissions']}
    rejected = {row['key'] for row in state['feedback'] if 'key' in row}
    matched = set()
    targets = []
    for candidate in state['candidates']:
        ids = set(candidate['inventory_ids'])
        matched.update(ids)
        key = candidate['key']
        if not ids & missing and candidate['category'] not in gaps:
            continue
        if key in rejected or key in approved or not ids <= stock.keys():
            continue
        if validate_dietary([stock[i] for i in ids], state['restrictions']):
            continue
        # A targeted pass may revisit a silent omission, never an explicit safety rejection.
        if key not in state['attempted'] or reasons.get(key) in ('unreported', 'invalid_output'):
            targets.append(key)
    # Reserve time for both model calls and the final database save.
    enough_time = state.get('deadline', float('inf')) - time.monotonic() >= 225
    retry = enough_time and state['revision'] < 3 and not state.get('coverage_pass') and bool(targets)
    log.info('Inventory review: used=%d available=%d unmatched=%d targeted=%d omissions=%s',
             len(used), len(stock), len(stock.keys() - matched), len(targets) if retry else 0,
             dict(Counter(reasons.values())))
    return {'coverage_keys': targets if retry else [],
            'coverage_pass': True, 'gap_groups': sorted(gaps),
            'coverage': {'used': sorted(used), 'unused': sorted(missing),
                         'unmatched': sorted(stock.keys() - matched)}}
