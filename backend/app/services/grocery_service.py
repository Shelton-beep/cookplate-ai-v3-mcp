def consolidate(items: list[str]) -> list[str]:
    unique={}
    for item in items:
        if item.strip(): unique.setdefault(item.strip().casefold(),item.strip())
    return list(unique.values())
