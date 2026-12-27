import hashlib
import math
import secrets
from datetime import datetime, timedelta, timezone

from models import Restaurant, Dish, CartItem, Confirmation, Order, OrderItem
from rules import check_dish, needs_reconfirm, clean_description

CITY_CENTER = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
CONFIRM_TTL_MIN = 10
MAX_QTY = 20
# (status, seconds after placing). Short on purpose so the simulator is easy to demo.
STAGES = [("PLACED", 0), ("ACCEPTED", 10), ("PREPARING", 30),
          ("OUT_FOR_DELIVERY", 90), ("DELIVERED", 180)]


class CommerceError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------- location and ETA ----------

def user_location(user):
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    if user.city in CITY_CENTER:
        return CITY_CENTER[user.city]
    raise CommerceError("no_location", "Set a city or address first.")


def distance_km(lat1, lng1, lat2, lng2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def eta_minutes(user, restaurant, prep_minutes):
    """ETA = prep time + 5 min handover + 3 min per km."""
    ulat, ulng = user_location(user)
    km = distance_km(ulat, ulng, restaurant.lat, restaurant.lng)
    return round(prep_minutes + 5 + km * 3)


# ---------- search and menu ----------

def search_restaurants(db, user, cuisine=None, veg_only=False, max_price=None,
                       min_rating=None, max_eta=None, min_spice=None,
                       query=None, limit=5, max_spice=None,
                       restaurant_name=None):
    q = db.query(Restaurant).filter(Restaurant.city == user.city,
                                    Restaurant.is_open == True)  # noqa: E712
    if max_price is None:
        max_price = user.budget
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))   # "Indian" finds North and South
    if restaurant_name:
        q = q.filter(Restaurant.name.ilike(f"%{restaurant_name}%"))
    if min_rating:
        q = q.filter(Restaurant.rating >= min_rating)

    # match each word, so "veg biryani" finds "Veg Dum Biryani"
    words = (query or "").lower().replace("non-veg", "").replace("non veg", "").split()
    if "veg" in words:
        veg_only = True
        words.remove("veg")

    results = []
    for r in q.all():
        matches = []
        for d in db.query(Dish).filter(Dish.restaurant_id == r.id).all():
            if not check_dish(user.diet, user.allergens, d)[0]:
                continue                                   # unsafe dishes never appear
            if veg_only and d.veg_type != "veg":
                continue
            if max_price is not None and d.price > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            if not all(w in d.name.lower() for w in words):
                continue
            eta = eta_minutes(user, r, d.prep_minutes)
            if max_eta is not None and eta > max_eta:
                continue
            matches.append({"dish_id": d.id, "name": d.name, "price": d.price,
                            "spice_level": d.spice_level, "veg_type": d.veg_type,
                            "rating": d.rating, "eta_minutes": eta})
        if matches:
            matches.sort(key=lambda m: -m["rating"])
            results.append({"restaurant_id": r.id, "name": r.name, "cuisine": r.cuisine,
                            "rating": r.rating,
                            "description": f"{r.cuisine} restaurant in {r.city}",
                            "dishes": matches[:3]})
    results.sort(key=lambda x: -x["rating"])
    return results[:limit]

def get_menu(db, user, restaurant_id):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise CommerceError("not_found", "Restaurant not found.")
    menu = []
    for d in db.query(Dish).filter(Dish.restaurant_id == r.id).all():
        ok, why = check_dish(user.diet, user.allergens, d)
        menu.append({"dish_id": d.id, "name": d.name, "price": d.price,
                     "spice_level": d.spice_level, "veg_type": d.veg_type,
                     "eta_minutes": eta_minutes(user, r, d.prep_minutes),
                     "allowed": ok, "blocked_reason": why})
    return {"restaurant_id": r.id, "name": r.name, "is_open": r.is_open,
            "description": f"{r.cuisine} restaurant in {r.city}", "menu": menu}


# ---------- menu page ----------

def browse_dishes(db, user):
    """Every dish this user may safely order in their city, grouped by dish name."""
    rows = (db.query(Dish, Restaurant).join(Restaurant, Restaurant.id == Dish.restaurant_id)
            .filter(Restaurant.city == user.city, Restaurant.is_open == True).all())  # noqa: E712
    groups = {}
    for d, r in rows:
        if not check_dish(user.diet, user.allergens, d)[0]:
            continue
        name = d.name.split(" (")[0]
        size = d.name[len(name):].strip(" ()")
        group = groups.setdefault(name, {"name": name, "options": []})
        group["options"].append({
            "dish_id": d.id, "size": size, "restaurant": r.name, "cuisine": r.cuisine,
            "price": d.price, "rating": d.rating, "spice_level": d.spice_level,
            "veg_type": d.veg_type, "eta_minutes": eta_minutes(user, r, d.prep_minutes)})
    for group in groups.values():
        group["options"].sort(key=lambda o: (-o["rating"], o["price"]))
    return sorted(groups.values(), key=lambda g: g["name"])


# ---------- "your usual" ----------

def get_usual(db, user):
    """The dish this user ordered most often that is still safe and available for them."""
    rows = (db.query(OrderItem, Order).join(Order, Order.id == OrderItem.order_id)
            .filter(Order.user_id == user.id, Order.status != "CANCELLED").all())
    stats = {}
    for item, order in rows:
        count, latest = stats.get(item.dish_id, (0, order.id))
        stats[item.dish_id] = (count + 1, max(latest, order.id))
    for dish_id, (count, _) in sorted(stats.items(), key=lambda kv: kv[1], reverse=True):
        dish = db.get(Dish, dish_id)
        rest = db.get(Restaurant, dish.restaurant_id) if dish else None
        if not rest or not rest.is_open or rest.city != user.city:
            continue
        if not check_dish(user.diet, user.allergens, dish)[0]:
            continue                        # the profile may have changed since
        return {"found": True, "dish_id": dish.id, "name": dish.name, "price": dish.price,
                "restaurant_name": rest.name, "times_ordered": count}
    return {"found": False, "dish_id": None, "name": None, "price": None,
            "restaurant_name": None, "times_ordered": 0}


# ---------- cart ----------

def _cart_rows(db, user):
    return (db.query(CartItem, Dish).join(Dish, Dish.id == CartItem.dish_id)
            .filter(CartItem.user_id == user.id).all())


def view_cart(db, user):
    rows = _cart_rows(db, user)
    items = [{"dish_id": d.id, "name": d.name, "price": d.price, "qty": c.qty,
              "line_total": d.price * c.qty} for c, d in rows]
    total = sum(i["line_total"] for i in items)
    restaurant, eta = None, None
    if rows:
        r = db.get(Restaurant, rows[0][1].restaurant_id)
        restaurant = {"id": r.id, "name": r.name, "is_open": r.is_open}
        eta = eta_minutes(user, r, max(d.prep_minutes for _, d in rows))
    return {"restaurant": restaurant, "items": items, "total": total,
            "eta_minutes": eta, "needs_extra_confirmation": needs_reconfirm(total)}


def add_to_cart(db, user, dish_id, qty=1, replace=False):
    """qty is added to the cart. With replace=True it sets the quantity; 0 removes."""
    if not 0 <= qty <= MAX_QTY:
        raise CommerceError("bad_qty", f"Quantity must be 0 to {MAX_QTY}.")
    dish = db.get(Dish, dish_id)
    if not dish:
        raise CommerceError("not_found", "Dish not found.")
    existing = db.query(CartItem).filter_by(user_id=user.id, dish_id=dish_id).first()

    if replace and qty == 0:                      # removing is always allowed
        if existing:
            db.delete(existing)
            db.commit()
        return view_cart(db, user)
    if qty < 1:
        raise CommerceError("bad_qty", "Quantity must be at least 1.")

    rest = db.get(Restaurant, dish.restaurant_id)
    if rest.city != user.city:
        raise CommerceError("wrong_city", f"{rest.name} does not deliver to {user.city}.")
    if not rest.is_open:
        raise CommerceError("restaurant_closed", f"{rest.name} is closed.")
    ok, why = check_dish(user.diet, user.allergens, dish)
    if not ok:
        raise CommerceError("blocked", f"{dish.name} {why}.")
    rows = _cart_rows(db, user)
    if rows and rows[0][1].restaurant_id != dish.restaurant_id:
        raise CommerceError("one_restaurant", "Your cart has items from another restaurant. Clear it first.")

    new_qty = qty if replace else (existing.qty + qty if existing else qty)
    new_qty = min(new_qty, MAX_QTY)
    if existing:
        existing.qty = new_qty
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish_id, qty=new_qty))
    db.commit()
    return view_cart(db, user)


# ---------- preview and place ----------

def _cart_hash(user, rows):
    parts = sorted(f"{d.id}:{c.qty}:{d.price}" for c, d in rows)
    return hashlib.sha256(f"{user.id}|{user.address}|{user.city}|{parts}".encode()).hexdigest()


def _validate_cart(db, user, rows):
    """Run on preview AND place, so a changed profile or closed restaurant is caught."""
    if not rows:
        raise CommerceError("empty_cart", "Your cart is empty.")
    rest = db.get(Restaurant, rows[0][1].restaurant_id)
    if rest.city != user.city:
        raise CommerceError("wrong_city", f"{rest.name} does not deliver to {user.city}.")
    if not rest.is_open:
        raise CommerceError("restaurant_closed", f"{rest.name} is closed.")
    for _, d in rows:
        ok, why = check_dish(user.diet, user.allergens, d)
        if not ok:
            raise CommerceError("blocked", f"{d.name} {why}.")
    return rest


def preview_order(db, user):
    rows = _cart_rows(db, user)
    _validate_cart(db, user, rows)
    cart = view_cart(db, user)
    warnings = []
    if cart["total"] > user.budget:
        warnings.append(f"Total Rs {cart['total']} is above the budget of Rs {user.budget}. Ask the user.")
    if needs_reconfirm(cart["total"]):
        warnings.append("Large order: it needs a second, separate confirmation.")
    conf = Confirmation(id=secrets.token_urlsafe(16), user_id=user.id,
                        cart_hash=_cart_hash(user, rows), total=cart["total"],
                        expires_at=now() + timedelta(minutes=CONFIRM_TTL_MIN))
    db.add(conf)
    db.commit()
    return {"confirmation_id": conf.id, "expires_in_minutes": CONFIRM_TTL_MIN, "cart": cart,
            "delivery_address": user.address or f"{user.city} (default location)",
            "warnings": warnings}


def place_order(db, user, confirmation_id, confirm_high_value=False, confirm_over_budget=False):
    conf = db.get(Confirmation, confirmation_id)
    if not conf or conf.user_id != user.id or conf.used:
        raise CommerceError("invalid_confirmation", "Unknown or used confirmation id.")
    if conf.expires_at < now():
        raise CommerceError("expired_confirmation", "Confirmation expired. Preview again.")
    rows = _cart_rows(db, user)
    rest = _validate_cart(db, user, rows)
    if _cart_hash(user, rows) != conf.cart_hash:
        raise CommerceError("cart_changed", "Cart or address changed. Preview again.")
    total = sum(d.price * c.qty for c, d in rows)
    if total > user.budget and not confirm_over_budget:
        raise CommerceError("over_budget", f"Rs {total} is above the budget of Rs {user.budget}. Ask the user first.")
    if needs_reconfirm(total) and not (confirm_high_value and conf.warned):
        conf.warned = True
        db.commit()
        raise CommerceError("high_value", f"Total is Rs {total}. Ask the user again, then retry with the same id.")
    claimed = db.query(Confirmation).filter(Confirmation.id == conf.id,
                                            Confirmation.used == False).update({"used": True})  # noqa: E712
    if not claimed:
        raise CommerceError("invalid_confirmation", "This confirmation was already used.")
    order = Order(user_id=user.id, restaurant_id=rest.id, status="PLACED", total=total,
                  address=user.address or f"{user.city} (default location)", created_at=now())
    db.add(order)
    db.flush()
    for c, d in rows:
        db.add(OrderItem(order_id=order.id, dish_id=d.id, name=d.name, price=d.price, qty=c.qty))
        db.delete(c)
    db.commit()
    return _order_dict(db, order)


# ---------- tracking ----------

def _refresh(db, order):
    """Simulator: status follows elapsed time, no background job needed."""
    if order.status in ("CANCELLED", "DELIVERED"):
        return
    secs = (now() - order.created_at).total_seconds()
    status = "PLACED"
    for name, start in STAGES:
        if secs >= start:
            status = name
    if status != order.status:
        order.status = status
        db.commit()


def _order_dict(db, order):
    items = db.query(OrderItem).filter_by(order_id=order.id).all()
    return {"order_id": order.id, "status": order.status, "total": order.total,
            "address": order.address,
            "items": [{"name": i.name, "qty": i.qty, "price": i.price} for i in items]}


def _own_order(db, user, order_id):
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:     # same error for "missing" and "not yours"
        raise CommerceError("not_found", "Order not found.")
    return order


def track_order(db, user, order_id):
    order = _own_order(db, user, order_id)
    _refresh(db, order)
    return _order_dict(db, order)


def cancel_order(db, user, order_id):
    order = _own_order(db, user, order_id)
    _refresh(db, order)
    if order.status not in ("PLACED", "ACCEPTED"):
        raise CommerceError("too_late", f"Order is {order.status} and can't be cancelled.")
    order.status = "CANCELLED"
    db.commit()
    return _order_dict(db, order)