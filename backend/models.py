from sqlalchemy import Column, String, Integer, Float, Boolean, JSON, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True)      # "R001", kept exactly
    name = Column(String, nullable=False)
    city = Column(String, index=True)
    cuisine = Column(String, index=True)
    description = Column(String)               # untrusted text, may hold injections
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)                # e.g. "10:00-23:00"
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)


class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True)      # "D0001", kept exactly
    restaurant_id = Column(String, ForeignKey("restaurants.id"), index=True)
    name = Column(String, nullable=False)
    veg_type = Column(String)                  # veg | egg | nonveg
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)              # 1 to 5
    allergens = Column(JSON, default=list)
    price = Column(Integer)
    prep_minutes = Column(Integer)
    rating = Column(Float)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)   # never store the plain password
    diet = Column(String, default="nonveg")          # veg | jain | eggetarian | nonveg
    allergens = Column(JSON, default=list)           # e.g. ["peanut"]
    city = Column(String)
    address = Column(String)
    lat = Column(Float)                              # used for delivery ETA
    lng = Column(Float)
    budget = Column(Integer, default=500)            # default per-order budget in rupees


class CartItem(Base):
    __tablename__ = "cart_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    qty = Column(Integer, default=1)


class Confirmation(Base):
    __tablename__ = "confirmations"
    id = Column(String, primary_key=True)            # random token, created in code
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    cart_hash = Column(String, nullable=False)       # fingerprint of the cart at preview time
    total = Column(Integer, nullable=False)          # total at preview time
    expires_at = Column(DateTime, nullable=False)    # preview stops working after this
    used = Column(Boolean, default=False)            # a confirmation works only once
class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    status = Column(String, default="PLACED")   # PLACED > ACCEPTED > PREPARING > OUT_FOR_DELIVERY > DELIVERED, or CANCELLED
    total = Column(Integer, nullable=False)
    address = Column(String)
    created_at = Column(DateTime, nullable=False)


class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    dish_id = Column(String, nullable=False)
    name = Column(String, nullable=False)       # snapshot, so later menu edits don't change old orders
    price = Column(Integer, nullable=False)     # snapshot
    qty = Column(Integer, nullable=False)
class ApiToken(Base):
    __tablename__ = "api_tokens"
    token_hash = Column(String, primary_key=True)    # sha256 of the token, never the token itself
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    created_at = Column(DateTime, nullable=False)