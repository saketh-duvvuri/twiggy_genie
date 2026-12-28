import json
from pathlib import Path
from db import engine, SessionLocal
from models import Base, Restaurant, Dish, User
from auth import hash_password
from commerce import CITY_CENTER

DATA = Path(__file__).resolve().parent.parent / "data"   # twiggy-genie/data

def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)

# Public test logins for reviewers. Recreated on start, so they survive redeploys.
DEMO_PASSWORD = "Twiggy@123"
DEMO_USERS = [("demo.veg@twiggy.test", "veg", ["peanut"], "Chennai", 500),
              ("demo.nonveg@twiggy.test", "nonveg", [], "Hyderabad", 800)]

def seed_demo_users(db):
    for email, diet, allergens, city, budget in DEMO_USERS:
        if not db.query(User).filter_by(email=email).first():
            lat, lng = CITY_CENTER[city]
            db.add(User(email=email, password_hash=hash_password(DEMO_PASSWORD), diet=diet,
                        allergens=allergens, city=city, budget=budget, lat=lat, lng=lng))
    db.commit()

def seed():
    Base.metadata.create_all(engine)          # make tables if missing
    db = SessionLocal()
    try:
        if db.query(Restaurant).count() > 0:  # already seeded, do nothing
            seed_demo_users(db)
            print("already seeded")
            return
        db.add_all([Restaurant(**r) for r in load("restaurants.json")])
        db.flush()                            # Postgres needs restaurants saved before dishes
        db.add_all([Dish(**d) for d in load("dishes.json")])
        db.commit()
        seed_demo_users(db)
        print("restaurants:", db.query(Restaurant).count())
        print("dishes:", db.query(Dish).count())
    finally:
        db.close()

if __name__ == "__main__":
    seed()