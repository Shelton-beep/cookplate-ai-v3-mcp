import re
from app.schemas.inventory import Food, Stock
from app.schemas.meal_plan import SLOTS

def classify(foods: list[Food]) -> list[Stock]:
    result = []
    for i, food in enumerate(foods):
        name = food.name.strip()
        if not name or re.search(r'^(?:0(?:\.0+)?(?:\s|$)|out of stock|none$)',food.quantity.strip(),re.I):
            continue
        breakfast = re.search(r'\b(?:breakfast|waffles?|pancakes?|cereal)\b',name,re.I)
        result.append(Stock(id=f'food_{i+1:03}',name=name,quantity=food.quantity,allowed_slots=['Breakfast'] if breakfast else list(SLOTS)))
    return result
