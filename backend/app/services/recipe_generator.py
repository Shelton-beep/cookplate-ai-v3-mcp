from app.schemas.meal_plan import DraftMeal, Meal
from app.schemas.inventory import Stock

def render_recipe(draft: DraftMeal, stock: dict[str,Stock]) -> Meal:
    return Meal(slot=draft.slot,name=draft.name,appliance=draft.appliance,minutes=draft.minutes,ingredients=[f'{i.amount} — {stock[i.inventory_id].name}' for i in draft.ingredients],steps=draft.steps,safety=draft.safety)

def unplanned(slot: str) -> Meal:
    return Meal(slot=slot,name='Not planned — review inventory',appliance='No cook',minutes=0,ingredients=[],steps=[],safety='Caregiver must arrange an appropriate meal or snack; do not skip required meals.',status='unplanned')
