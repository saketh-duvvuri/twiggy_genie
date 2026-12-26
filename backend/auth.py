import hashlib
import hmac
import os
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

from commerce import now
from db import SessionLocal
from models import ApiToken, User

bearer = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(password):
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + h.hex()


def verify_password(password, stored):
    salt_hex, h_hex = stored.split(":")
    h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(h.hex(), h_hex)      # constant-time comparison


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db, user):
    token = secrets.token_urlsafe(32)
    db.add(ApiToken(token_hash=_hash_token(token), user_id=user.id, created_at=now()))
    db.commit()
    return token


def user_from_token(db, token):
    row = db.get(ApiToken, _hash_token(token))
    return db.get(User, row.user_id) if row else None


def current_user(creds=Depends(bearer), db=Depends(get_db)):
    user = user_from_token(db, creds.credentials) if creds else None
    if not user:
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token")
    return user