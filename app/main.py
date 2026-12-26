from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from app.auth import router as auth_router
from app.cart import router as cart_router
from app.db import create_tables, get_session
from app.models import Dish, Restaurant
from app.rules import RuleError
from app.search import router as search_router
from app.orders import router as orders_router

create_tables()

app = FastAPI(title="Twiggy Genie")
app.include_router(auth_router)
app.include_router(search_router)
app.include_router(cart_router)
app.include_router(orders_router)


@app.exception_handler(RuleError)
def rule_error(request, error: RuleError):
    return JSONResponse(status_code=400, content={"detail": str(error)})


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
   
   
  