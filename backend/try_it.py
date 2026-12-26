import secrets
from db import SessionLocal
from models import User
from commerce import *

db = SessionLocal()
u = User(email=f"t{secrets.token_hex(3)}@x.com", password_hash="x",
         diet="veg", allergens=["peanut"], city="Bengaluru")
db.add(u); db.commit()

res = search_restaurants(db, u, max_price=300, max_eta=40, min_spice=3)
print("restaurants found:", len(res))
dish = res[0]["dishes"][0]
print("picked:", dish)

print("cart:", add_to_cart(db, u, dish["dish_id"], 2)["total"])
try:
    place_order(db, u, "made-up-id")
except CommerceError as e:
    print("blocked as expected:", e.code)

p = preview_order(db, u)
print("preview id:", p["confirmation_id"])
order = place_order(db, u, p["confirmation_id"])
print("placed:", order["order_id"], order["status"])
try:
    place_order(db, u, p["confirmation_id"])
except CommerceError as e:
    print("reuse blocked:", e.code)
    