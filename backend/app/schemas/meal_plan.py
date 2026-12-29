from app.schemas.text import CheckedText
from typing import Literal, get_args
from pydantic import BaseModel, Field, field_validator
DAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
SLOTS = ['Breakfast','Morning Snack','Lunch','Afternoon Snack','Dinner']
Appliance = Literal['Air fryer','Microwave','Stovetop','No cook']
class Ingredient(BaseModel):
    inventory_id: CheckedText
    amount: CheckedText
class DraftMeal(BaseModel):
    slot: CheckedText
    name: CheckedText
    appliance: Appliance
    minutes: int = Field(ge=1,le=180)
    ingredients: list[Ingredient]
    steps: list[CheckedText]
    safety: CheckedText

    @field_validator('appliance', mode='before')
    @classmethod
    def normalize_appliance(cls, value):
        if isinstance(value, str):
            label = ' '.join(value.casefold().replace('-', ' ').split())
            for known in get_args(Appliance):
                if label == known.casefold():
                    return known
        return value


class DraftDay(BaseModel):
    meals: list[DraftMeal]
    groceries: list[CheckedText]
class Meal(BaseModel):
    slot: CheckedText
    name: CheckedText
    appliance: Appliance
    minutes: int
    ingredients: list[CheckedText]
    steps: list[CheckedText]
    safety: CheckedText
    status: Literal['draft','unplanned'] = 'draft'
    source_id: CheckedText | None = None
class Day(BaseModel):
    day: CheckedText
    meals: list[Meal]
class Plan(BaseModel):
    days: list[Day]
    groceries: list[CheckedText]
    notes: list[CheckedText]
