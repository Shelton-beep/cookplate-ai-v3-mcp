import re
from app.schemas.inventory import Stock
from app.schemas.meal_plan import DraftMeal

# Quantities are deliberately restricted to comparable explicit units.
def parse_amount(value: str):
    m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(g|kg|oz|lb|ml|l|count|package|packages|egg|eggs|slice|slices|cup|cups)?\s*',value,re.I)
    if not m: return None
    n=float(m[1]); unit=(m[2] or 'count').lower()
    factors={'kg':('g',1000),'lb':('g',453.59237),'oz':('g',28.349523125),'l':('ml',1000),'eggs':('count',1),'egg':('count',1),'packages':('package',1),'slices':('slice',1),'cups':('cup',1)}
    unit,factor=factors.get(unit,(unit,1))
    return unit,n*factor

def validate_inventory(meal: DraftMeal, stock: dict[str,Stock], used: dict[str,float]):
    errors=[]; delta={}
    for item in meal.ingredients:
        if item.inventory_id not in stock:
            errors.append('Unknown inventory ID: '+item.inventory_id); continue
        food=stock[item.inventory_id]
        if meal.slot not in food.allowed_slots: errors.append(f'{food.name} not allowed in {meal.slot}')
        if not item.amount.strip():
            errors.append('Provide a suggested recipe amount')
    if not meal.ingredients: errors.append('No ingredients')
    return errors,delta
