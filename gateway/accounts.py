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
