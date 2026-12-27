from uuid import uuid4

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Restaurant(SQLModel, table=True):
    id: str = Field(primary_key=True)  # R001 to R120, never change these
    name: str
    city: str = Field(index=True)
    cuisine: str = Field(index=True)
    description: str  # UNTRUSTED: some contain prompt injections
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class Dish(SQLModel, table=True):
    id: str = Field(primary_key=True)  # D0001 to D3000
    restaurant_id: str = Field(foreign_key="restaurant.id", index=True)
    name: str
    veg_type: str  # veg, egg or nonveg
    jain_friendly: bool
    spice_level: int  # 0 to 5
    allergens: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    price: int  # rupees
    prep_minutes: int
    rating: float


class User(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid4().hex, primary_key=True)
    email: str = Field(unique=True, index=True)
    password_hash: str | None = None  # test users have no password
    diet: str  # veg, jain, eggetarian or nonveg
    allergens: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    city: str
    address: str
    lat: float  # delivery location, used for the ETA
    lng: float
    budget: int = 2000  # rupees per order


class CartItem(SQLModel, table=True):
    # Both together are the key: one row per dish, per user
    user_id: str = Field(foreign_key="user.id", primary_key=True)
    dish_id: str = Field(foreign_key="dish.id", primary_key=True)
    quantity: int


class Preview(SQLModel, table=True):
    id: str = Field(primary_key=True)  # this is the confirmation id
    user_id: str = Field(foreign_key="user.id", index=True)
    cart: dict = Field(sa_column=Column(JSON))  # exactly what the user saw
    address: str
    expires_at: float  # seconds since 1970
    used: bool = False


class Order(SQLModel, table=True):
    __tablename__ = "orders"

    id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    restaurant_id: str = Field(foreign_key="restaurant.id")
    restaurant_name: str
    items: list[dict] = Field(sa_column=Column(JSON))
    total: int
    address: str
    eta_minutes: int
    placed_at: float
    cancelled: bool = False


class Chat(SQLModel, table=True):
    user_id: str = Field(foreign_key="user.id", primary_key=True)
    messages: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    pending: dict | None = Field(default=None, sa_column=Column(JSON))
