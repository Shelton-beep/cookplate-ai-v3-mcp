from typing import Literal
from pydantic import BaseModel, Field
DAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
SLOTS = ['Breakfast','Morning Snack','Lunch','Afternoon Snack','Dinner']
Appliance = Literal['Air fryer','Microwave','Stovetop','No cook']
class Ingredient(BaseModel):
    inventory_id: str
    amount: str
class DraftMeal(BaseModel):
    slot: str
    name: str
    appliance: Appliance
    minutes: int = Field(ge=1,le=180)
    ingredients: list[Ingredient]
    steps: list[str]
    safety: str
class DraftDay(BaseModel):
    meals: list[DraftMeal]
    groceries: list[str]
class Meal(BaseModel):
    slot: str
    name: str
    appliance: Appliance
    minutes: int
    ingredients: list[str]
    steps: list[str]
    safety: str
    status: Literal['draft','unplanned'] = 'draft'
    source_id: str | None = None
class Day(BaseModel):
    day: str
    meals: list[Meal]
class Plan(BaseModel):
    days: list[Day]
    groceries: list[str]
    notes: list[str]
