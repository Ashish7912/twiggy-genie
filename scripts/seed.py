import json
from pathlib import Path

from sqlmodel import Session, select

from app.db import create_tables, engine
from app.models import Dish, Restaurant

DATA = Path(__file__).parent.parent / "data"


def load(filename):
    return json.loads((DATA / filename).read_text(encoding="utf-8"))


def seed():
    create_tables()
    with Session(engine) as session:
        if session.exec(select(Restaurant)).first():
            print("Already seeded, nothing to do")
            return

        restaurants = [Restaurant(**row) for row in load("restaurants.json")]
        session.add_all(restaurants)
        session.flush()  # send restaurants first, dishes point to them

        dishes = [Dish(**row) for row in load("dishes.json")]
        session.add_all(dishes)
        session.commit()
        print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes")


if __name__ == "__main__":
    seed()