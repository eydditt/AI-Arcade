import uuid
import hashlib

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, Response, HTTPException
from sqlalchemy import select
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from gateway.db import init_db, get_db, RefreshToken, now, utc
from gateway import accounts, security, limits
from shared.recorder import event
from shared.arcade import setting

@asynccontextmanager
async def lifespan(app):
    init_db()
    security.secret()
    yield

app = FastAPI(
    title="AI Arcade Gateway",
    version="1.0",
    lifespan=lifespan
)

class RegisterBody(BaseModel):
    email: str = Field(max_length=254)
    username: str = Field(max_length=100)
    password: str = Field(max_length=256)
    password_again: str = Field(max_length=256)

class LoginBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)

class EmailBody(BaseModel):
    email: str = Field(max_length=254)

class ResetBody(BaseModel):
    token: str = Field(max_length=256)
    password: str = Field(max_length=256)

class PasswordBody(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)

class UsernameBody(BaseModel):
    password: str = Field(max_length=256)
    username: str = Field(max_length=100)

class DeleteBody(BaseModel):
    password: str = Field(max_length=256)

@app.middleware("http")
async def headers(request, call_next):
    request_id = uuid.uuid4().hex
    request.state.request_id = request_id

    response = await call_next(request)

    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Request-ID"] = request_id

    event(
        "gateway",
        "http_request",
        request_id=request_id,
        status=response.status_code,
        method=request.method
    )

    return response

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    event("gateway", "validation_failed", "rejected")

    return JSONResponse(
        status_code=422,
        content={"detail": "Invalid request fields."}
    )

@app.exception_handler(accounts.AccountError)
async def account_error(request, exc):
    event("gateway", "account_rejected", "rejected")

    return JSONResponse(
        status_code=exc.status,
        content={"detail": exc.message}
    )

@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    event("gateway", "unexpected_error", "error")

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Something went wrong. Please try again."
        },
        headers={"Cache-Control": "no-store"}
    )

def player(request: Request, db=Depends(get_db)):
    return security.current_player(request, db)

def address(request):
    return request.client.host if request.client else "local"

def email_key(email):
    return hashlib.sha256(
        email.strip().lower().encode()
    ).hexdigest()

def set_session(response, user, refresh):
    response.set_cookie(
        "arcade_access",
        security.make_access_token(user),
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=900
    )

    response.set_cookie(
        "arcade_refresh",
        refresh,
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=604800
    )

def clear_session(response):
    response.delete_cookie(
        "arcade_access",
        secure=True,
        httponly=True,
        samesite="strict"
    )

    response.delete_cookie(
        "arcade_refresh",
        secure=True,
        httponly=True,
        samesite="strict"
    )

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "gateway",
        "password_reset_enabled": setting("SMTP_DISABLED","0")!="1"
    }

@app.post("/api/auth/register", status_code=201)
def register(
    body: RegisterBody,
    request: Request,
    db=Depends(get_db)
):
    limits.take("register", address(request))

    user = accounts.register(
        db,
        body.email,
        body.username,
        body.password,
        body.password_again
    )

    return accounts.public_user(user)

@app.post("/api/auth/login")
def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db=Depends(get_db)
):
    who = address(request) + ":" + email_key(body.email)
    member = limits.take("login", who)
    user = accounts.login(db, body.email, body.password)
    limits.release("login", who, member)

    refresh = security.make_refresh_token(db, user)
    set_session(response, user, refresh)

    return accounts.public_user(user)

@app.post("/api/auth/refresh")
def refresh(
    request: Request,
    response: Response,
    db=Depends(get_db)
):
    user, refresh_token = security.rotate_refresh_token(
        db,
        request.cookies.get("arcade_refresh", "")
    )

    set_session(response, user, refresh_token)

    return accounts.public_user(user)

@app.get("/api/me")
def me(user=Depends(player)):
    return accounts.public_user(user)

@app.post("/api/auth/logout")
def logout_session(request: Request, response: Response, db=Depends(get_db)):
    # Logout remains available after access expiry. A valid, unused refresh
    # credential can revoke its owner's sessions; an invalid credential cannot.
    try:
        user = security.current_player(request, db)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        token = request.cookies.get("arcade_refresh", "")
        row = db.scalar(select(RefreshToken).where(
            RefreshToken.token_hash == accounts.digest(token)).with_for_update()) if token else None
        if row and not row.revoked and not row.used_at and utc(row.expires_at) > now():
            accounts.revoke_player(db, row.user_id)
    else:
        accounts.revoke_player(db, user.id)
    clear_session(response)
    return {"message": "Signed out."}

@app.post("/api/auth/logout-everywhere")
def logout(
    response: Response,
    user=Depends(player),
    db=Depends(get_db)
):
    accounts.revoke_player(db, user.id)
    clear_session(response)

    return {"message": "Signed out."}

@app.post("/api/auth/forgot")
def forgot(
    body: EmailBody,
    request: Request,
    db=Depends(get_db)
):
    if setting("SMTP_DISABLED","0")=="1":return {"message":"Password reset is off."}
    limits.take("forgot", address(request) + ":" + email_key(body.email))

    try:
        accounts.request_reset(db, body.email)
    except Exception:
        event("gateway", "password_reset_delivery", "error")

    return {
        "message": "If that email has an account, a link is on its way."
    }

@app.post("/api/auth/reset")
def reset(body: ResetBody, db=Depends(get_db)):
    accounts.reset_password(
        db, body.token, body.password
    )

    return {"message": "Password reset. Please sign in."}

@app.post("/api/account/password")
def change_password(
    body: PasswordBody,
    response: Response,
    user=Depends(player),
    db=Depends(get_db)
):
    accounts.change_password(
        db,
        user,
        body.current_password,
        body.new_password
    )

    clear_session(response)

    return {"message": "Password updated."}

@app.post("/api/account/username")
def change_username(
    body: UsernameBody,
    user=Depends(player),
    db=Depends(get_db)
):
    accounts.change_username(
        db,
        user,
        body.password,
        body.username
    )

    return accounts.public_user(user)

@app.post("/api/account/delete")
def delete_account(
    body: DeleteBody,
    response: Response,
    user=Depends(player),
    db=Depends(get_db)
):
    accounts.delete_account(
        db, user, body.password
    )

    clear_session(response)

    return {"message": "Account deleted."}

from gateway.game_routes import router as game_router
app.include_router(game_router)
