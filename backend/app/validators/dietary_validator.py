import re

def explicit_exclusions(restrictions: str) -> list[str]:
    # Limited literal checks; not a clinical allergy parser.
    return [m.strip().lower() for m in re.findall(r'(?:^|[;,\n])\s*(?:no |avoid |allergic to )([^;,\n]+)',restrictions,re.I) if m.strip()]

def validate_dietary(names: list[str], restrictions: str) -> list[str]:
    return ['Explicit exclusion matched: '+term for term in explicit_exclusions(restrictions) if any(re.search(r'\b'+re.escape(term)+r'\b',name,re.I) for name in names)]
