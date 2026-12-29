from app.validators.egg_rule import uses_eggs
import re
from app.schemas.meal_plan import DraftMeal, SLOTS
from app.schemas.inventory import Stock

def validate_meal(meal: DraftMeal, stock: dict[str,Stock], stovetop_left: int):
    errors=[]
    if meal.slot not in SLOTS: errors.append('Invalid slot')
    if not meal.name.strip() or not meal.steps or not all(s.strip() for s in meal.steps) or not meal.safety.strip(): errors.append('Incomplete recipe')
    if meal.appliance=='Stovetop' and stovetop_left<=0: errors.append('Stovetop budget exhausted')
    names=' '.join(stock[i.inventory_id].name for i in meal.ingredients if i.inventory_id in stock).lower()
    text=' '.join([meal.name,*meal.steps]).lower()
    if meal.slot != 'Breakfast' and uses_eggs(names, text, *(i.amount for i in meal.ingredients)):
        errors.append('Eggs are reserved for breakfast')
    for word in ['chicken','beef','pork','turkey','salmon','tuna','shrimp','tofu','bread','toast','rice','butter','oil','milk','salt','pepper','cheese','eggs','waffles','pancakes']:
        if re.search(r'\b'+word+r'\b',text) and not re.search(r'\b'+word+r'\b',names):
            errors.append(f'Unconfirmed food mentioned: {word}')
    if meal.slot!='Breakfast' and re.search(r'\b(?:breakfast sandwich|breakfast burrito|waffles?|pancakes?|cereal)\b',text): errors.append('Breakfast product outside breakfast')
    if meal.appliance!='Stovetop' and re.search(r'\b(?:skillet|stovetop|frying pan)\b', ' '.join(meal.steps),re.I): errors.append('Appliance mismatch')
    return errors
