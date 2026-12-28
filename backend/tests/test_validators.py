from app.schemas.inventory import Food
from app.schemas.meal_plan import DraftMeal, Ingredient, DAYS, SLOTS
from app.services.food_classification import classify
from app.validators.inventory_validator import validate_inventory,parse_amount
from app.validators.meal_validator import validate_meal
from app.validators.dietary_validator import validate_dietary
from app.services.recipe_generator import render_recipe,unplanned

def setup():
    stock={s.id:s for s in classify([Food(name='Eggs',quantity='12 eggs'),Food(name='Frozen Beef and Broccoli',quantity='2 packages'),Food(name='Waffles',quantity='4 count')])}
    meal=DraftMeal(slot='Breakfast',name='Eggs',appliance='Microwave',minutes=5,ingredients=[Ingredient(inventory_id='food_001',amount='2 count')],steps=['Cook eggs.'],safety='Check doneness.')
    return stock,meal

def test_unknown_id():
    s,m=setup(); m.ingredients[0].inventory_id='bread'; assert validate_inventory(m,s,{})[0]
def test_bread_in_title_or_steps():
    s,m=setup(); m.name='Eggs and Toast'; assert validate_meal(m,s,5); m.name='Eggs'; m.steps=['Add bread']; assert validate_meal(m,s,5)
def test_wrong_protein():
    s,m=setup(); m.name='Chicken bowl'; m.ingredients=[Ingredient(inventory_id='food_002',amount='1 package')]; assert validate_meal(m,s,5)
def test_stock_depletion_disabled():
    s,m=setup(); assert not validate_inventory(m,s,{'food_001':10})[0]; assert not validate_inventory(m,s,{'food_001':11})[0]
def test_breakfast_only():
    s,m=setup(); m.slot='Dinner'; m.ingredients=[Ingredient(inventory_id='food_003',amount='1 count')]; assert validate_inventory(m,s,{})[0]
def test_unknown_quantity():
    s,m=setup(); s['food_001'].quantity='unknown'; assert not validate_inventory(m,s,{})[0]
def test_render_canonical():
    s,m=setup(); assert render_recipe(m,s).ingredients==['2 count — Eggs']
def test_stovetop():
    s,m=setup(); m.appliance='Stovetop'; assert validate_meal(m,s,0)
def test_exclusion(): assert validate_dietary(['Eggs'],'no eggs')
def test_schedule_constants(): assert len(DAYS)*len(SLOTS)==35 and unplanned('Lunch').status=='unplanned'
def test_units(): assert parse_amount('1 kg')==('g',1000)

def test_out_of_stock():
    assert not classify([Food(name="Eggs",quantity="0 eggs"),Food(name="Bread",quantity="out of stock")])
