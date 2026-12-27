import asyncio
import json
import secrets
import time

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete, update
from sqlmodel import Session, select

from app.auth import current_user
from app.cart import cart_rows, view_cart
from app.db import engine, get_session
from app.models import CartItem, Order, Preview, User
from app.rules import RuleError, check_dish

router = APIRouter(prefix="/api/orders")

HIGH_AMOUNT = 2000  # rupees: always ask again above this
PREVIEW_SECONDS = 10 * 60

# Simulator: seconds after placing when each status starts (sped up for demos)
TIMELINE = [
    ("PLACED", 0),
    ("ACCEPTED", 20),
    ("PREPARING", 60),
    ("OUT_FOR_DELIVERY", 120),
    ("DELIVERED", 240),
]


class PlaceRequest(BaseModel):
    confirmation_id: str
    confirm_high_amount: bool = False


def high_amount_reason(total: int, user: User) -> str | None:
    if total > HIGH_AMOUNT:
        return f"The total ₹{total} is above ₹{HIGH_AMOUNT}"
    if total > user.budget:
        return f"The total ₹{total} is above your budget of ₹{user.budget}"
    return None


def check_cart(session: Session, user: User):
    """Check every dish again: the profile or restaurant may have changed."""
    rows = cart_rows(session, user)
    if not rows:
        raise RuleError("Your cart is empty")
    for _, dish, restaurant in rows:
        check_dish(dish, restaurant, user)


def preview_order(session: Session, user: User) -> dict:
    check_cart(session, user)
    cart = view_cart(session, user)

    # Only the newest preview can be used
    session.exec(delete(Preview).where(Preview.user_id == user.id, ~Preview.used))
    preview = Preview(
        id=secrets.token_urlsafe(16),
        user_id=user.id,
        cart=cart,
        address=user.address,
        expires_at=time.time() + PREVIEW_SECONDS,
    )
    session.add(preview)
    session.commit()

    reason = high_amount_reason(cart["total"], user)
    return {
        "confirmation_id": preview.id,
        "expires_in_seconds": PREVIEW_SECONDS,
        "address": f"{user.address}, {user.city}",
        "cart": cart,
        "needs_second_confirmation": reason is not None,
        "warning": reason,
    }


def place_order(
    session: Session,
    user: User,
    confirmation_id: str,
    confirm_high_amount: bool = False,
) -> dict:
    preview = session.get(Preview, confirmation_id)
    if preview is None or preview.user_id != user.id:
        raise RuleError("Invalid confirmation id. Preview the order first")
    if preview.used:
        raise RuleError("This confirmation id was already used")
    if time.time() > preview.expires_at:
        raise RuleError("This confirmation id has expired. Preview the order again")

    check_cart(session, user)
    cart = view_cart(session, user)
    if (
        cart["items"] != preview.cart["items"]
        or cart["total"] != preview.cart["total"]
        or user.address != preview.address
    ):
        raise RuleError("Your order changed after the preview. Preview it again")

    reason = high_amount_reason(cart["total"], user)
    if reason and not confirm_high_amount:
        raise RuleError(f"{reason}. Ask the user to confirm this amount again")

    # Mark it used in one step, so two requests at once can't both succeed
    result = session.exec(
        update(Preview)
        .where(Preview.id == confirmation_id, ~Preview.used)
        .values(used=True)
    )
    if result.rowcount != 1:
        session.rollback()
        raise RuleError("This confirmation id was already used")

    order = Order(
        id=f"ORD-{secrets.token_hex(4).upper()}",
        user_id=user.id,
        restaurant_id=cart["restaurant_id"],
        restaurant_name=cart["restaurant_name"],
        items=cart["items"],
        total=cart["total"],
        address=f"{user.address}, {user.city}",
        eta_minutes=cart["eta_minutes"],
        placed_at=time.time(),
    )
    session.add(order)
    session.exec(delete(CartItem).where(CartItem.user_id == user.id))
    session.commit()
    return describe(order)


def status_of(order: Order) -> str:
    """The simulator: work out the status from the time since placing."""
    if order.cancelled:
        return "CANCELLED"
    age = time.time() - order.placed_at
    return [name for name, start in TIMELINE if age >= start][-1]


def describe(order: Order) -> dict:
    return {
        "order_id": order.id,
        "status": status_of(order),
        "restaurant_name": order.restaurant_name,
        "items": order.items,
        "total": order.total,
        "address": order.address,
        "eta_minutes": order.eta_minutes,
    }


def find_order(session: Session, user: User, order_id: str) -> Order:
    order = session.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise RuleError(f"You have no order with id {order_id}")
    return order


def track_order(session: Session, user: User, order_id: str) -> dict:
    return describe(find_order(session, user, order_id))


def cancel_order(session: Session, user: User, order_id: str) -> dict:
    order = find_order(session, user, order_id)
    status = status_of(order)
    if status not in ("PLACED", "ACCEPTED"):
        raise RuleError(f"This order can't be cancelled, it is {status}")
    order.cancelled = True
    session.add(order)
    session.commit()
    return describe(order)


@router.post("/preview")
def preview(
    user: User = Depends(current_user), session: Session = Depends(get_session)
):
    return preview_order(session, user)


@router.post("")
def place(
    body: PlaceRequest,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return place_order(session, user, body.confirmation_id, body.confirm_high_amount)


@router.get("")
def my_orders(
    user: User = Depends(current_user), session: Session = Depends(get_session)
):
    orders = session.exec(
        select(Order).where(Order.user_id == user.id).order_by(Order.placed_at.desc())
    ).all()
    return [describe(order) for order in orders]


@router.get("/{order_id}")
def track(
    order_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return track_order(session, user, order_id)


@router.post("/{order_id}/cancel")
def cancel(
    order_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    return cancel_order(session, user, order_id)


async def status_updates(order_id: str):
    """Send the order each time its status changes, until it is finished."""
    last = None
    while last not in ("DELIVERED", "CANCELLED"):
        with Session(engine) as session:
            order = describe(session.get(Order, order_id))
        if order["status"] != last:
            last = order["status"]
            yield f"data: {json.dumps(order)}\n\n"
        await asyncio.sleep(2)


@router.get("/{order_id}/live")
def live(
    order_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    find_order(session, user, order_id)  # stops here if it isn't this user's order
    return StreamingResponse(
        status_updates(order_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
