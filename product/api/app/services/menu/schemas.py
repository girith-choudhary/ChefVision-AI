from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class IngredientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    category: str = "Uncategorized"
    base_unit: str = Field(min_length=1, max_length=24)
    description: str | None = None
    active: bool = True


class RecipeCreate(BaseModel):
    restaurant_id: int
    name: str = Field(min_length=1, max_length=180)
    category: str = "finished_dish"
    price: Decimal = Field(default=Decimal("0"), ge=0)
    active: bool = True


class RecipeIngredientCreate(BaseModel):
    item_id: int
    quantity: Decimal = Field(gt=0)


class PurchaseLineCreate(BaseModel):
    invoice_id: int
    item_id: int
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3, default="USD")
    allocated_tax: Decimal = Field(default=Decimal("0"), ge=0)
    allocated_charges: Decimal = Field(default=Decimal("0"), ge=0)


class PriceImpactRequest(BaseModel):
    item_id: int
    price_change_percent: float


class RecipeCostingRequest(BaseModel):
    recipe_id: int
    target_food_cost_percent: float = 30.0
    suggested_price: Decimal | None = Field(default=None, ge=0)

