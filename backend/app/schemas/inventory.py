from app.schemas.text import CheckedText
from pydantic import BaseModel, Field

class Food(BaseModel):
    name: CheckedText = Field(min_length=1,max_length=150)
    quantity: CheckedText = Field(max_length=100)

class Scan(BaseModel):
    foods: list[Food]

class Request(BaseModel):
    foods: list[Food] = Field(min_length=1,max_length=100)
    servings: int = Field(ge=1,le=12)
    restrictions: CheckedText = Field(default='',max_length=1000)

class Stock(BaseModel):
    id: str
    name: str
    quantity: str
    allowed_slots: list[str]
