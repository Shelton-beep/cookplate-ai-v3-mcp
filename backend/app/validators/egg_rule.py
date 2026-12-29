"""Kitchen preference for explicit egg ingredients and egg dishes."""
import re

_EGG = re.compile(r'\b(?:eggs?|eggwhites?|eggyolks?|omelettes?|omelets?|frittatas?|quiches?)\b', re.I)
_FREE = re.compile(r'\begg[- ]free\b', re.I)


def uses_eggs(*labels):
    return any(_EGG.search(_FREE.sub('', label.replace('_', ' '))) for label in labels if label)
