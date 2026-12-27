import asyncio
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

import commerce
from agent import get_state, stream_chat
from auth import bearer, current_user, get_db, hash_password, issue_token, verify_password
from commerce import CITY_CENTER, CommerceError
from db import SessionLocal
from mcp_server import mcp, mcp_asgi
from models import User
from rules import ALLERGENS, DIET_RANK, restrictions_from_text
from seed import seed

CITY_LOOKUP = {c.lower(): c for c in CITY_CENTER}
CITY_LOOKUP.update({"bangalore": "Bengaluru", "bombay": "Mumbai",
                    "new delhi": "Delhi", "madras": "Chennai"})
DIET_ALIASES = {"non-veg": "nonveg", "non_veg": "nonveg", "non veg": "nonveg",
                "vegetarian": "veg", "non-vegetarian": "nonveg"}
ALLERGEN_ALIASES = {"peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"],
                    "eggs": ["egg"], "milk": ["dairy"], "lactose": ["dairy"], "wheat": ["gluten"],
                    "soya": ["soy"], "tree_nuts": ["tree_nut"], "cashew": ["tree_nut"],
                    "almond": ["tree_nut"], "nuts": ["peanut", "tree_nut"],
                    "seafood": ["shellfish"], "prawn": ["shellfish"], "shrimp": ["shellfish"]}


@asynccontextmanager
async def lifespan(app):
    seed()                                   # creates tables and loads the dataset if the DB is empty
    async with mcp.session_manager.run():    # the MCP endpoint needs this running
        yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

ERROR_STATUS = {"not_found": 404}


@app.exception_handler(CommerceError)
async def commerce_error(request, exc):
    return JSONResponse({"error": exc.code, "message": exc.message},
                        status_code=ERROR_STATUS.get(exc.code, 400))


# ---------- request models ----------

class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "nonveg"
    allergens: list[str] = []
    city: str
    address: Optional[str] = Field(None, max_length=200)
    budget: int = Field(500, ge=1, le=100000)

    @field_validator("diet", mode="before")
    @classmethod
    def norm_diet(cls, v):
        v = str(v).strip().lower()
        return DIET_ALIASES.get(v, v)

    @field_validator("allergens")
    @classmethod
    def norm_allergens(cls, v):
        # an allergen we do not recognise is an error, never silently ignored
        found = set()
        for a in v:
            key = a.strip().lower().replace(" ", "_").replace("-", "_")
            if not key:
                continue
            for name in ALLERGEN_ALIASES.get(key, [key]):
                if name not in ALLERGENS:
                    raise ValueError(f"unknown allergen: {a}")
                found.add(name)
        return sorted(found)

    @field_validator("city")
    @classmethod
    def norm_city(cls, v):
        city = CITY_LOOKUP.get(v.strip().lower())
        if not city:
            raise ValueError("city must be one of: " + ", ".join(CITY_CENTER))
        return city


class Signup(Profile):
    email: str
    password: str = Field(min_length=8, max_length=128)


class Login(BaseModel):
    email: str
    password: str


class CartAdd(BaseModel):
    dish_id: str
    qty: int = 1
    replace: bool = False


class PlaceBody(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False
    confirm_over_budget: bool = False


class ChatBody(BaseModel):
    conversation_id: str = Field(max_length=64)
    message: str = Field(min_length=1, max_length=2000)


def apply_profile(user, p):
    user.diet, user.allergens, user.city = p.diet, p.allergens, p.city
    user.address, user.budget = p.address, p.budget
    user.lat, user.lng = CITY_CENTER[p.city]


def me_dict(u):
    return {"id": u.id, "email": u.email, "diet": u.diet, "allergens": u.allergens,
            "city": u.city, "address": u.address, "budget": u.budget}


# ---------- auth and profile ----------

@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/signup")
def signup(body: Signup, db=Depends(get_db)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(422, "Invalid email")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password))
    apply_profile(user, body)
    db.add(user)
    db.commit()
    return {"token": issue_token(db, user), "profile": me_dict(user)}


@app.post("/api/login")
def login(body: Login, db=Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.strip().lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")      # same message for both cases
    return {"token": issue_token(db, user), "profile": me_dict(user)}


@app.get("/api/me")
def get_me(user=Depends(current_user)):
    return me_dict(user)


@app.put("/api/me")
def update_me(body: Profile, user=Depends(current_user), db=Depends(get_db)):
    apply_profile(user, body)
    db.commit()
    return me_dict(user)


@app.post("/api/eval/token")
def eval_token(body: Profile, db=Depends(get_db)):
    """Required by the organisers' tests: a fresh user per call, token usable on /mcp."""
    user = User(email=f"eval-{secrets.token_hex(6)}@eval.local",
                password_hash=hash_password(secrets.token_hex(16)))
    apply_profile(user, body)
    db.add(user)
    db.commit()
    return {"token": issue_token(db, user)}


# ---------- catalogue ----------

@app.get("/api/restaurants")
def restaurants(cuisine: Optional[str] = None, veg_only: bool = False,
                max_price: Optional[int] = None, min_rating: Optional[float] = None,
                max_eta: Optional[int] = None, min_spice: Optional[int] = None,
                q: Optional[str] = None, limit: int = 5,
                user=Depends(current_user), db=Depends(get_db)):
    return commerce.search_restaurants(db, user, cuisine, veg_only, max_price,
                                       min_rating, max_eta, min_spice, q, min(limit, 20))


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user=Depends(current_user), db=Depends(get_db)):
    return commerce.get_menu(db, user, restaurant_id)


# ---------- cart and orders ----------

@app.get("/api/cart")
def cart(user=Depends(current_user), db=Depends(get_db)):
    return commerce.view_cart(db, user)


@app.post("/api/cart/items")
def cart_add(body: CartAdd, user=Depends(current_user), db=Depends(get_db)):
    return commerce.add_to_cart(db, user, body.dish_id, body.qty, body.replace)


@app.post("/api/orders/preview")
def order_preview(user=Depends(current_user), db=Depends(get_db)):
    return commerce.preview_order(db, user)


@app.post("/api/orders")
def order_place(body: PlaceBody, user=Depends(current_user), db=Depends(get_db)):
    return commerce.place_order(db, user, body.confirmation_id, body.confirm_high_value,
                                body.confirm_over_budget)


@app.get("/api/orders/{order_id}")
def order_track(order_id: int, user=Depends(current_user), db=Depends(get_db)):
    return commerce.track_order(db, user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def order_cancel(order_id: int, user=Depends(current_user), db=Depends(get_db)):
    return commerce.cancel_order(db, user, order_id)


PHOTOS = Path(__file__).parent / "static" / "photos"
PHOTOS.mkdir(parents=True, exist_ok=True)
app.mount("/photos", StaticFiles(directory=PHOTOS), name="photos")


@app.get("/api/catalog")
def catalog(user=Depends(current_user), db=Depends(get_db)):
    groups = commerce.browse_dishes(db, user)
    for g in groups:                       # use your own photo if static/photos/<dish>.jpg exists
        slug = g["name"].lower().replace(" ", "-")
        g["photo"] = f"/photos/{slug}.jpg" if (PHOTOS / f"{slug}.jpg").is_file() else None
    return groups


@app.get("/api/usual")
def usual(user=Depends(current_user), db=Depends(get_db)):
    return commerce.get_usual(db, user)


# ---------- live tracking ----------

@app.get("/api/orders/{order_id}/stream")
def order_stream(order_id: int, user=Depends(current_user), db=Depends(get_db)):
    commerce.track_order(db, user, order_id)          # 404 if missing or someone else's
    user_id = user.id

    async def events():
        last = None
        for _ in range(150):                          # stop after about 5 minutes
            session = SessionLocal()
            try:
                status = commerce.track_order(session, session.get(User, user_id), order_id)["status"]
            finally:
                session.close()
            if status != last:
                last = status
                yield f"data: {json.dumps({'order_id': order_id, 'status': status})}\n\n"
            if status in ("DELIVERED", "CANCELLED"):
                break
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------- Genie web app ----------

@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/chat")
async def chat(body: ChatBody, creds=Depends(bearer), user=Depends(current_user),
               db=Depends(get_db)):
    # allergies or a diet typed in chat are saved by code; they can only make rules stricter
    found, diet = restrictions_from_text(body.message)
    added = found - set(user.allergens or [])
    stricter = bool(diet) and DIET_RANK[diet] > DIET_RANK[user.diet]
    if added or stricter:
        user.allergens = sorted(set(user.allergens or []) | found)
        if stricter:
            user.diet = diet
        db.commit()

    profile = {"diet": user.diet, "allergens": user.allergens or [],
               "city": user.city, "budget": user.budget}
    state = get_state(user.id, body.conversation_id)

    async def events():
        if added or stricter:
            note = (f"Saved to your profile: diet {profile['diet']}, "
                    f"allergens {', '.join(profile['allergens']) or 'none'}.")
            yield f"data: {json.dumps({'type': 'message', 'text': note})}\n\n"
        async for ev in stream_chat(profile, creds.credentials, state, body.message):
            yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Must stay the LAST line: it catches every path not handled above, including /mcp.
app.mount("/", mcp_asgi)
