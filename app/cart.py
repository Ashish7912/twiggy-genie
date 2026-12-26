from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth import current_user
from app.db import get_session
from app.models import CartItem, Dish, Restaurant, User
from app.rules import RuleError, check_dish, travel_minutes

router = APIRouter(prefix="/api/cart")
MAX_QUANTITY = 20


class CartChange(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=0, le=MAX_QUANTITY)


def cart_rows(session: Session, user: User):
    return session.exec(
        select(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(CartItem.user_id == user.id)
        .order_by(Dish.id)
    ).all()


def view_cart(session: Session, user: User) -> dict:
    rows = cart_rows(session, user)
    if not rows:
        return {
            "restaurant_id": None,
            "restaurant_name": None,
            "items": [],
            "total": 0,
            "eta_minutes": None,
            "budget": user.budget,
            "over_budget": False,
        }

    restaurant = rows[0][2]
    items = [
        {
            "dish_id": dish.id,
            "name": dish.name,
            "price": dish.price,
            "quantity": item.quantity,
            "line_total": dish.price * item.quantity,
        }
        for item, dish, _ in rows
    ]
    total = sum(item["line_total"] for item in items)
    slowest = max(dish.prep_minutes for _, dish, _ in rows)
    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "items": items,
        "total": total,
        "eta_minutes": slowest + travel_minutes(restaurant, user),
        "budget": user.budget,
        "over_budget": total > user.budget,
    }


def set_quantity(session: Session, user: User, dish_id: str, quantity: int) -> dict:
    """Set the exact quantity of a dish. 0 removes it."""
    item = session.get(CartItem, (user.id, dish_id))
    if quantity == 0:
        if item:
            session.delete(item)
            session.commit()
        return view_cart(session, user)

    if quantity < 0 or quantity > MAX_QUANTITY:
        raise RuleError(f"Quantity must be between 0 and {MAX_QUANTITY}")
    dish = session.get(Dish, dish_id)
    if dish is None:
        raise RuleError(f"There is no dish with id {dish_id}")
    restaurant = session.get(Restaurant, dish.restaurant_id)
    check_dish(dish, restaurant, user)

    for _, _, current in cart_rows(session, user):
        if current.id != restaurant.id:
            raise RuleError(
                f"Your cart has items from {current.name}. "
                "Clear it before ordering from another restaurant"
            )

    if item is None:
        item = CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity)
    item.quantity = quantity
    session.add(item)
    session.commit()
    return view_cart(session, user)


def add_to_cart(session: Session, user: User, dish_id: str, quantity: int = 1) -> dict:
    """Add more of a dish to what is already in the cart."""
    if quantity < 1:
        raise RuleError("Quantity must be at least 1")
    item = session.get(CartItem, (user.id, dish_id))
    already = item.quantity if item else 0
    return set_quantity(session, user, dish_id, already + quantity)


def clear_cart(session: Session, user: User) -> dict:
    for item, _, _ in cart_rows(session, user):
        session.delete(item)
    session.commit()
    return view_cart(session, user)


@router.get("")
def get_cart(
    user: User = Depends(current_user), session: Session = Depends(get_session)
):
    return view_cart(session, user)


@router.post("/items")
def add_item(
    body: CartChange,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return add_to_cart(session, user, body.dish_id, body.quantity)


@router.put("/items")
def change_item(
    body: CartChange,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return set_quantity(session, user, body.dish_id, body.quantity)


@router.delete("")
def empty_cart(
    user: User = Depends(current_user), session: Session = Depends(get_session)
):
    return clear_cart(session, user)