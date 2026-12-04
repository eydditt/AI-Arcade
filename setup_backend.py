
from pathlib import Path
import textwrap

ROOT = Path(__file__).parent


def write(name, content):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        textwrap.dedent(content).lstrip(),
        encoding="utf-8"
    )
    print(f"[CREATED] {name}")


for package in ["shared", "gateway", "mystery", "kitchen", "quiz"]:
    write(f"{package}/__init__.py", "")


# ==================================================
# SHARED CONFIGURATION
# ==================================================

write("shared/arcade.py", '''
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

def setting(name, default=None):
    value = os.getenv(name, "").strip()

    if value:
        return value

    if default is None:
        raise RuntimeError(f"{name} is missing from .env")

    return default

def llm_settings():
    return {
        "LLM_PROVIDER": setting("LLM_PROVIDER", "fake"),
        "LLM_MODEL": setting("LLM_MODEL", "fake"),
        "LLM_API_KEY": setting("LLM_API_KEY", ""),
        "LLM_BASE_URL": setting("LLM_BASE_URL", "")
    }

def is_fake():
    return setting("LLM_PROVIDER", "fake").lower() == "fake"
''')


# ==================================================
# STRUCTURED LOGGING
# ==================================================

write("shared/recorder.py", '''
import time
import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

CALLS = []

log_dir = Path(__file__).resolve().parent.parent / "logs"
log_dir.mkdir(exist_ok=True)

def event(service, step, outcome="ok", **fields):
    logger = logging.getLogger("arcade." + service)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = RotatingFileHandler(
            log_dir / (service + ".jsonl"),
            maxBytes=5000000,
            backupCount=3,
            encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)

    row = {
        "time": datetime.now(timezone.utc).isoformat(),
        "service": service,
        "level": "INFO" if outcome == "ok" else "WARNING",
        "step": step,
        "outcome": outcome,
        **fields
    }

    logger.info(json.dumps(row))

def record(game, step, started, input_tokens,
           output_tokens, model, outcome="ok", retries=0):

    ended = time.time()

    row = {
        "game": game,
        "step": step,
        "started_at": datetime.fromtimestamp(
            started, timezone.utc
        ).isoformat(),
        "ended_at": datetime.fromtimestamp(
            ended, timezone.utc
        ).isoformat(),
        "latency_s": ended - started,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "model": model,
        "outcome": outcome,
        "retries": retries
    }

    CALLS.append(row)

    event(game, step, outcome, **{
        k: v for k, v in row.items()
        if k not in {"game", "step", "outcome"}
    })

    return row
''')


# ==================================================
# PRACTICE MODEL
# ==================================================

write("shared/fake_model.py", '''
import json

FAKE_ANSWERS = {
    "mystery": "I was near the library when the lights went out.",
    "kitchen": json.dumps({
        "name": "Garden Rice Bowl",
        "ingredients": ["rice", "carrot", "onion"],
        "instructions": [
            "Cook the rice",
            "Cook the vegetables",
            "Combine and serve"
        ],
        "score": 8,
        "reason": "Balanced ingredients"
    }),
    "quiz": json.dumps({
        "pick": "A",
        "reason": "This is my best answer."
    })
}

def fake_reply(game):
    return FAKE_ANSWERS[game]
''')


# ==================================================
# MODEL AGNOSTIC ADAPTER
# ==================================================

write("shared/model_adapter.py", '''
import time
import json
from dataclasses import dataclass

from shared.arcade import setting, llm_settings
from shared.recorder import record
from shared.fake_model import fake_reply

@dataclass
class ModelResponse:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency: float
    cost_usd: float | None

class ModelError(Exception):
    pass

class ModelAdapter:

    PROVIDERS = {
        "google": "gemini",
        "gemini": "gemini",
        "openai": "openai",
        "anthropic": "anthropic",
        "groq": "groq",
        "openrouter": "openrouter",
        "ollama": "ollama"
    }

    def __init__(self):
        config = llm_settings()

        self.provider = config["LLM_PROVIDER"].lower()
        self.model = config["LLM_MODEL"]
        self.api_key = config["LLM_API_KEY"]
        self.base_url = config["LLM_BASE_URL"]

        if self.provider != "fake":
            if self.provider not in self.PROVIDERS:
                raise ModelError("Unsupported provider.")

            if not self.api_key and self.provider != "ollama":
                raise ModelError("API key is missing.")

            if not self.model or self.model == "fake":
                raise ModelError("Configure a valid model.")

    def qualified_model(self):
        if self.provider == "fake":
            return "fake"

        prefix = self.PROVIDERS[self.provider]

        if self.model.startswith(prefix + "/"):
            return self.model

        return prefix + "/" + self.model

    def generate(self, game, step, system,
                 prompt, fake_output=None):

        started = time.time()

        if self.provider == "fake":
            text = (
                fake_output
                if fake_output is not None
                else fake_reply(game)
            )

            record(game, step, started, 0, 0, "fake")

            return ModelResponse(
                text, "fake", 0, 0,
                time.time() - started, 0.0
            )

        import litellm

        model = self.qualified_model()

        params = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 1024,
            "timeout": 45,
            "num_retries": 0
        }

        if self.api_key:
            params["api_key"] = self.api_key

        if self.base_url:
            params["api_base"] = self.base_url

        try:
            response = litellm.completion(**params)
            text = response.choices[0].message.content

            if not isinstance(text, str) or not text.strip():
                raise ModelError("Empty response.")

            usage = getattr(response, "usage", None)
            input_tokens = getattr(usage, "prompt_tokens", None)
            output_tokens = getattr(usage, "completion_tokens", None)

            cost = None

            if input_tokens is not None and output_tokens is not None:
                cost = (
                    input_tokens * float(
                        setting("PRICE_INPUT_PER_M", "0")
                    )
                    + output_tokens * float(
                        setting("PRICE_OUTPUT_PER_M", "0")
                    )
                ) / 1000000

            record(
                game, step, started,
                input_tokens, output_tokens, model
            )

            return ModelResponse(
                text, model,
                input_tokens, output_tokens,
                time.time() - started, cost
            )

        except Exception:
            record(
                game, step, started,
                None, None, model,
                outcome="error"
            )

            raise ModelError(
                "Model unavailable. Please try again."
            ) from None

    def generate_json(
        self, game, step, system,
        prompt, schema, fake_output=None
    ):
        response = self.generate(
            game, step,
            system + "\\nReturn valid JSON only.",
            prompt,
            fake_output
        )

        text = response.text.strip()

        if text.startswith("```"):
            text = "\\n".join(text.splitlines()[1:-1])

        try:
            return schema.model_validate(json.loads(text))
        except Exception:
            raise ModelError("Invalid model output.") from None

    def test_connection(self):
        result = self.generate(
            "system",
            "connection_test",
            "Return a short confirmation.",
            "Reply with OK.",
            fake_output="OK"
        )

        return {
            "connected": True,
            "provider": self.provider,
            "model": result.model,
            "latency": result.latency
        }

def get_model():
    return ModelAdapter()
''')


# ==================================================
# GATEWAY CONFIGURATION
# ==================================================

write("gateway/config.py", '''
MIN_PASSWORD = 10
MAX_PASSWORD = 256
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,20}"

RESERVED_NAMES = {
    "admin", "root", "moderator",
    "administrator", "system", "support", "arcade"
}

COMMON_PASSWORDS = {
    "password123",
    "password1234",
    "1234567890",
    "qwertyuiop",
    "admin12345",
    "abcdefghij",
    "iloveyou123"
}

RESET_MINUTES = 30
ACCESS_MINUTES = 15
REFRESH_DAYS = 7
JWT_ALGORITHM = "HS256"

LIMITS = {
    "login": (5, 900),
    "register": (10, 3600),
    "forgot": (3, 3600),
    "action": (30, 60),
    "new_game": (10, 3600),
    "leaderboard": (30, 60)
}

DAILY_MODEL_ACTIONS = 300

GAME_URLS = {
    "mystery": "http://127.0.0.1:8101",
    "kitchen": "http://127.0.0.1:8102",
    "quiz": "http://127.0.0.1:8103"
}
''')


# ==================================================
# DATABASE
# ==================================================

write("gateway/db.py", '''
from datetime import datetime, timezone
from sqlalchemy import (
    create_engine, String, Integer, Float,
    DateTime, ForeignKey, Index, func,
    UniqueConstraint, event
)
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, sessionmaker
)
from shared.arcade import setting

engine = create_engine(
    setting("DATABASE_URL"),
    pool_pre_ping=True
)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False
)

def now():
    return datetime.now(timezone.utc)

def utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    username: Mapped[str] = mapped_column(String(20))
    game_id: Mapped[str] = mapped_column(String(20), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="player")
    token_version: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now
    )

Index("users_email_unique", func.lower(User.email), unique=True)
Index("users_username_unique", func.lower(User.username), unique=True)

class ResetToken(Base):
    __tablename__ = "reset_tokens"

    token_hash: Mapped[str] = mapped_column(
        String(64), primary_key=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    token_hash: Mapped[str] = mapped_column(
        String(64), primary_key=True
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )

    family: Mapped[str] = mapped_column(String(64))

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    revoked: Mapped[int] = mapped_column(default=0)

class GameResult(Base):
    __tablename__ = "game_results"

    __table_args__ = (
        UniqueConstraint("game", "game_instance"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )

    game: Mapped[str] = mapped_column(String(20))
    game_instance: Mapped[str] = mapped_column(String(64))
    score: Mapped[float] = mapped_column(Float, default=0)
    moves: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now
    )

def init_db():
    Base.metadata.create_all(engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
''')


# ==================================================
# ACCOUNT MANAGEMENT
# ==================================================

write("gateway/accounts.py", '''
import re
import hashlib
import secrets
from datetime import timedelta
from argon2 import PasswordHasher
from email_validator import validate_email, EmailNotValidError
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError

from gateway import config
from gateway.db import User, ResetToken, RefreshToken, now, utc

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))

class AccountError(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status
        super().__init__(message)

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def clean_email(email):
    try:
        return validate_email(
            email.strip(),
            check_deliverability=False
        ).normalized.lower()
    except EmailNotValidError:
        raise AccountError("Type a valid email address.")

def check_username(username):
    if not re.fullmatch(config.USERNAME_PATTERN, username):
        raise AccountError(
            "Username must contain 3-20 letters, numbers or underscores."
        )

    if username.lower() in config.RESERVED_NAMES:
        raise AccountError("Username is reserved.")

def check_password(password, email, username):
    if not config.MIN_PASSWORD <= len(password) <= config.MAX_PASSWORD:
        raise AccountError("Password must contain 10-256 characters.")

    if password.lower() in config.COMMON_PASSWORDS:
        raise AccountError("Choose a less common password.")

    if password.lower() in {email.lower(), username.lower()}:
        raise AccountError("Password cannot equal email or username.")

def verify_password(stored, password):
    try:
        return hasher.verify(stored, password)
    except Exception:
        return False

def public_user(user):
    return {
        "username": user.username,
        "game_id": user.game_id,
        "role": user.role
    }

def register(db, email, username, password, again):
    email = clean_email(email)
    username = username.strip()

    check_username(username)
    check_password(password, email, username)

    if password != again:
        raise AccountError("Passwords do not match.")

    user = User(
        email=email,
        username=username,
        password_hash=hasher.hash(password),
        game_id="AA-" + secrets.token_hex(6).upper()
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise AccountError("Email or username is taken.", 409)

    return user

def login(db, email, password):
    user = db.scalar(
        select(User).where(
            func.lower(User.email) == email.strip().lower()
        )
    )

    valid = verify_password(
        user.password_hash if user else DUMMY_HASH,
        password
    )

    if not user or not valid:
        raise AccountError("Email or password is wrong.", 401)

    return user

def revoke_player(db, user_id):
    user = db.get(User, user_id)

    if user:
        user.token_version += 1

    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id)
        .values(revoked=1)
    )

    db.commit()

def request_reset(db, email):
    from gateway.mailer import send_reset

    user = db.scalar(
        select(User).where(
            func.lower(User.email) == email.strip().lower()
        )
    )

    if user:
        token = secrets.token_urlsafe(32)

        db.add(ResetToken(
            token_hash=digest(token),
            user_id=user.id,
            expires_at=now() + timedelta(minutes=30)
        ))

        db.commit()
        send_reset(user.email, token)

def reset_password(db, token, new_password):
    row = db.scalar(
        select(ResetToken)
        .where(ResetToken.token_hash == digest(token))
        .with_for_update()
    )

    if not row or row.used_at or utc(row.expires_at) <= now():
        raise AccountError("Invalid or expired reset token.")

    user = db.get(User, row.user_id)

    if not user:
        raise AccountError("Invalid reset token.")

    check_password(
        new_password, user.email, user.username
    )

    user.password_hash = hasher.hash(new_password)
    row.used_at = now()

    revoke_player(db, user.id)

def change_password(db, user, current, new):
    if not verify_password(user.password_hash, current):
        raise AccountError("Current password is wrong.", 401)

    check_password(new, user.email, user.username)

    user.password_hash = hasher.hash(new)
    revoke_player(db, user.id)

def change_username(db, user, password, username):
    if not verify_password(user.password_hash, password):
        raise AccountError("Current password is wrong.", 401)

    username = username.strip()
    check_username(username)

    user.username = username

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountError("Username is taken.", 409)

def delete_account(db, user, password):
    if not verify_password(user.password_hash, password):
        raise AccountError("Current password is wrong.", 401)

    db.delete(user)
    db.commit()
''')


# ==================================================
# PASSWORD RESET EMAIL
# ==================================================

write("gateway/mailer.py", '''
import smtplib
from email.message import EmailMessage
from shared.arcade import setting

def send_reset(email, token):
    message = EmailMessage()
    message["Subject"] = "AI Arcade password reset"
    message["From"] = "no-reply@arcade.local"
    message["To"] = email

    site = setting("SITE_URL", "https://localhost:8443")

    message.set_content(
        "Reset your AI Arcade password. "
        "This link expires in 30 minutes.\\n\\n"
        + site + "/reset#" + token
    )

    with smtplib.SMTP(
        setting("SMTP_HOST", "127.0.0.1"),
        int(setting("SMTP_PORT", "1025")),
        timeout=10
    ) as smtp:
        smtp.send_message(message)
''')


# ==================================================
# JWT SECURITY
# ==================================================

write("gateway/security.py", '''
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
''')


# ==================================================
# REDIS RATE LIMITER
# ==================================================

write("gateway/limits.py", '''
import time
import uuid
import redis

from datetime import datetime, timezone
from fastapi import HTTPException
from shared.arcade import setting
from gateway import config

client = redis.Redis.from_url(
    setting("REDIS_URL"),
    decode_responses=True
)

SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local cap = tonumber(ARGV[3])

redis.call('ZREMRANGEBYSCORE', key, 0, now-window)

if redis.call('ZCARD', key) >= cap then
    local first = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    return math.max(
        1,
        math.ceil(window-now+tonumber(first[2]))
    )
end

redis.call('ZADD', key, now, ARGV[4])
redis.call('EXPIRE', key, window)

return 0
"""

def too_many(wait, message="Too many requests. Please wait."):
    return HTTPException(
        429,
        message,
        headers={"Retry-After": str(max(1, int(wait)))}
    )

def take(rule, who):
    cap, window = config.LIMITS[rule]

    wait = client.eval(
        SLIDING_WINDOW,
        1,
        f"arcade:limit:{rule}:{who}",
        time.time(),
        window,
        cap,
        uuid.uuid4().hex
    )

    if wait:
        raise too_many(wait)

def take_daily_model_action(player_id):
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"arcade:daily:{player_id}:{date}"

    with client.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, 86400)
        count, _ = pipe.execute()

    if count > config.DAILY_MODEL_ACTIONS:
        raise too_many(3600, "Daily model action budget reached.")
''')


# ==================================================
# FASTAPI GATEWAY
# ==================================================

write("gateway/main.py", '''
import uuid
import hashlib

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from gateway.db import init_db, get_db
from gateway import accounts, security, limits
from shared.recorder import event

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
        "service": "gateway"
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
    limits.take(
        "login",
        address(request) + ":" + email_key(body.email)
    )

    user = accounts.login(
        db, body.email, body.password
    )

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
    limits.take("forgot", address(request))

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
''')


# ==================================================
# START SCRIPT
# ==================================================

write("start_gateway.cmd", r'''
@echo off
cd /d "%~dp0"
gateway\.venv\Scripts\python.exe -m uvicorn gateway.main:app --host 127.0.0.1 --port 8100 --no-access-log
''')


print()
print("=" * 55)
print("AI ARCADE BACKEND FOUNDATIONS CREATED")
print("MODEL AGNOSTIC ADAPTER CREATED")
print("=" * 55)
print("Next: run start_gateway.cmd")
