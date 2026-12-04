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
