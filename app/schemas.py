"""The exact shape of what each MCP tool returns."""

from typing import Literal

from pydantic import BaseModel


class FoundDish(BaseModel):
    dish_id: str
    name: str
    price: int
    spice_level: int
    rating: float
    eta_minutes: int


class FoundRestaurant(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    rating: float
    dishes: list[FoundDish]


class SearchResult(BaseModel):
    restaurants: list[FoundRestaurant]


class MenuDish(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    blocked_reason: str | None


class Menu(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    city: str
    rating: float
    is_open: bool
    dishes: list[MenuDish]


class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int


class Cart(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    total: int
    eta_minutes: int | None
    budget: int
    over_budget: bool


class OrderPreview(BaseModel):
    confirmation_id: str
    expires_in_seconds: int
    address: str
    cart: Cart
    needs_second_confirmation: bool
    warning: str | None


class OrderInfo(BaseModel):
    order_id: str
    status: Literal[
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "CANCELLED",
    ]
    restaurant_name: str
    items: list[CartLine]
    total: int
    address: str
    eta_minutes: int
