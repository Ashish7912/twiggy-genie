from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from app.db import get_session
from app.models import Dish, Restaurant

app = FastAPI(title="Twiggy Genie")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, session: Session = Depends(get_session)):
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    dishes = session.exec(
        select(Dish).where(Dish.restaurant_id == restaurant_id)
    ).all()
    return {
        "restaurant_id": restaurant.id,
        "name": restaurant.name,
        "is_open": restaurant.is_open,
        "dishes": dishes,
    }
   
   
  