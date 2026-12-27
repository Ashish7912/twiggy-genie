from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth import current_user
from app.db import get_session
from app.models import Dish, Restaurant, User
from app.rules import RuleError, travel_minutes, why_blocked

router = APIRouter(prefix="/api")


class SearchFilters(BaseModel):
    query: str = Field(default="", description="Dish or restaurant name")
    cuisine: str = Field(default="", description="For example Chinese or Biryani")
    veg_only: bool = False
    max_price: int | None = Field(default=None, gt=0, description="Rupees per dish")
    min_rating: float | None = Field(default=None, ge=0, le=5)
    max_eta: int | None = Field(default=None, gt=0, description="Minutes")
    min_spice: int | None = Field(default=None, ge=0, le=5)
    max_spice: int | None = Field(default=None, ge=0, le=5)
    limit: int = Field(default=10, ge=1, le=20)


def matches_words(query: str, name: str) -> bool:
    """Every query word must start a word in the name. Numbers match exactly."""
    name_words = name.lower().replace("(", "").replace(")", "").split()
    for word in query.lower().split():
        if word.isdigit():
            if word not in name_words:
                return False
        elif not any(n.startswith(word.rstrip("s")) for n in name_words):
            return False
    return True


def dish_matches(dish: Dish, eta: int, f: SearchFilters) -> bool:
    return (
        (not f.veg_only or dish.veg_type == "veg")
        and (f.max_price is None or dish.price <= f.max_price)
        and (f.max_eta is None or eta <= f.max_eta)
        and (f.min_spice is None or dish.spice_level >= f.min_spice)
        and (f.max_spice is None or dish.spice_level <= f.max_spice)
    )


def search_restaurants(session: Session, user: User, f: SearchFilters) -> list[dict]:
    """Open restaurants in the user's city, with dishes that are safe for them."""
    rows = session.exec(
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == user.city, Restaurant.is_open)
    ).all()

    found: dict[str, dict] = {}
    for restaurant, dish in rows:
        if f.cuisine and f.cuisine.strip().lower() != restaurant.cuisine.lower():
            continue
        if f.min_rating is not None and restaurant.rating < f.min_rating:
            continue
        if not (
            matches_words(f.query, dish.name)
            or matches_words(f.query, restaurant.name)
        ):
            continue
        eta = dish.prep_minutes + travel_minutes(restaurant, user)
        if why_blocked(dish, user) or not dish_matches(dish, eta, f):
            continue

        entry = found.setdefault(
            restaurant.id,
            {
                "restaurant_id": restaurant.id,
                "name": restaurant.name,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "dishes": [],
            },
        )
        entry["dishes"].append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "price": dish.price,
                "spice_level": dish.spice_level,
                "rating": dish.rating,
                "eta_minutes": eta,
            }
        )

    for entry in found.values():
        entry["dishes"].sort(key=lambda d: d["rating"], reverse=True)
        entry["dishes"] = entry["dishes"][:5]
    ranked = sorted(found.values(), key=lambda r: r["rating"], reverse=True)
    return ranked[: f.limit]


def get_menu(session: Session, user: User, restaurant_id: str) -> dict:
    """The full menu, with every dish marked safe or not for this user."""
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise RuleError(f"There is no restaurant with id {restaurant_id}")
    dishes = session.exec(
        select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
    ).all()
    return {
        "restaurant_id": restaurant.id,
        "name": restaurant.name,
        "cuisine": restaurant.cuisine,
        "city": restaurant.city,
        "rating": restaurant.rating,
        "is_open": restaurant.is_open,
        "dishes": [
            {
                "dish_id": dish.id,
                "name": dish.name,
                "price": dish.price,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "rating": dish.rating,
                "prep_minutes": dish.prep_minutes,
                "blocked_reason": why_blocked(dish, user),
            }
            for dish in dishes
        ],
    }


@router.get("/restaurants")
def search(
    filters: Annotated[SearchFilters, Query()],
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return search_restaurants(session, user, filters)


@router.get("/restaurants/{restaurant_id}/menu")
def menu(
    restaurant_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return get_menu(session, user, restaurant_id)
