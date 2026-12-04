import time
import uuid
import secrets
import jwt

from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import select

from gateway import config
from gateway.db import User, RefreshToken, now, utc
from gateway.accounts import digest, revoke_player
from shared.arcade import setting

def secret():
    value = setting("JWT_SECRET")

    if len(value.encode()) < 32:
        raise RuntimeError("JWT_SECRET requires at least 32 bytes.")

    return value

def make_access_token(user):
    timestamp = int(time.time())

    return jwt.encode({
        "sub": str(user.id),
        "iat": timestamp,
        "exp": timestamp + config.ACCESS_MINUTES * 60,
        "jti": uuid.uuid4().hex,
        "role": user.role,
        "ver": user.token_version
    }, secret(), algorithm=config.JWT_ALGORITHM)

def read_token(token):
    try:
        return jwt.decode(
            token,
            secret(),
            algorithms=[config.JWT_ALGORITHM],
            options={
                "require": [
                    "sub", "iat", "exp",
                    "jti", "role", "ver"
                ]
            }
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please sign in again.")

def make_refresh_token(db, user, family=None):
    token = secrets.token_urlsafe(48)

    db.add(RefreshToken(
        token_hash=digest(token),
        user_id=user.id,
        family=family or uuid.uuid4().hex,
        expires_at=now() + timedelta(days=config.REFRESH_DAYS)
    ))

    db.commit()
    return token

def rotate_refresh_token(db, token):
    row = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == digest(token))
        .with_for_update()
    )

    if not row:
        raise HTTPException(401, "Invalid session.")

    if row.used_at:
        revoke_player(db, row.user_id)
        raise HTTPException(401, "Session reuse detected.")

    if row.revoked or utc(row.expires_at) <= now():
        raise HTTPException(401, "Session expired.")

    user = db.get(User, row.user_id)

    if not user:
        raise HTTPException(401, "Invalid session.")

    row.used_at = now()

    new_refresh = make_refresh_token(
        db, user, row.family
    )

    return user, new_refresh

def current_player(request, db):
    token = request.cookies.get("arcade_access")

    if not token:
        raise HTTPException(401, "Please sign in.")

    claims = read_token(token)
    user = db.get(User, int(claims["sub"]))

    if not user or user.token_version != claims["ver"]:
        raise HTTPException(401, "Session expired.")

    return user
