"""Safety rules. Every path to a cart or an order must use these."""

from math import asin, cos, radians, sin, sqrt

from app.models import Dish, Restaurant, User

MINUTES_PER_KM = 2.5  # about 24 km/h, typical city traffic


def why_blocked(dish: Dish, user: User) -> str | None:
    """Return the reason this user must not get this dish, or None if safe."""
    unsafe = set(dish.allergens) & set(user.allergens)
    if unsafe:
        return f"contains {', '.join(sorted(unsafe))}, which you are allergic to"
    if user.diet == "nonveg":
        return None
    if dish.veg_type == "nonveg":
        return f"is non-vegetarian and your diet is {user.diet}"
    if dish.veg_type == "egg" and user.diet != "eggetarian":
        return f"contains egg and your diet is {user.diet}"
    if user.diet == "jain" and not dish.jain_friendly:
        return "is not Jain-friendly"
    return None


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance on the Earth (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371 * asin(sqrt(a))


def travel_minutes(restaurant: Restaurant, user: User) -> int:
    km = distance_km(restaurant.lat, restaurant.lng, user.lat, user.lng)
    return round(km * MINUTES_PER_KM)



class RuleError(Exception):
    """An action is not allowed. The message is safe to show to the user."""


def check_dish(dish: Dish, restaurant: Restaurant, user: User):
    """Stop if this user can't order this dish right now."""
    if not restaurant.is_open:
        raise RuleError(f"{restaurant.name} is closed and can't take orders")
    if restaurant.city != user.city:
        raise RuleError(f"{restaurant.name} does not deliver to {user.city}")
    reason = why_blocked(dish, user)
    if reason:
        raise RuleError(f"{dish.name} {reason}")