import json
from pathlib import Path
from db import engine, SessionLocal
from models import Base, Restaurant, Dish

DATA = Path(__file__).resolve().parent.parent / "data"   # twiggy-genie/data

def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)

def seed():
    Base.metadata.create_all(engine)          # make tables if missing
    db = SessionLocal()
    try:
        if db.query(Restaurant).count() > 0:  # already seeded, do nothing
            print("already seeded")
            return
        db.add_all([Restaurant(**r) for r in load("restaurants.json")])
        db.add_all([Dish(**d) for d in load("dishes.json")])
        db.commit()
        print("restaurants:", db.query(Restaurant).count())
        print("dishes:", db.query(Dish).count())
    finally:
        db.close()

if __name__ == "__main__":
    seed()