"""Protect safety-critical text from ambiguous character substitutions."""
import re
from typing import Annotated

from pydantic import AfterValidator

# A malformed Unicode escape can yield a NUL followed by the literal b0.
_DEGREE = re.compile(r'(?<=\d)\x00[bB]0(?=\s*[FCfc]\b)')


def checked_text(value: str) -> str:
    value = _DEGREE.sub('°', value)
    if '\x00' in value or re.search(r'[\ud800-\udfff]', value):
        # Never concatenate separated digits or guess a corrupted cooking instruction.
        raise ValueError('Unsupported character in text')
    return value


CheckedText = Annotated[str, AfterValidator(checked_text)]
