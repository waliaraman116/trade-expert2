"""SQLAlchemy ORM models mirroring docs/02-database-design.md.

These are the durable system-of-record tables. Money columns use Numeric(38, 18).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, Text, func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MONEY = Numeric(38, 18)


class Base(DeclarativeBase):
    pass


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String, default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    mode: Mapped[str] = mapped_column(String, default="paper")
    base_currency: Mapped[str] = mapped_column(String, default="USD")
    starting_equity: Mapped[float] = mapped_column(MONEY, nullable=False)
    cash: Mapped[float] = mapped_column(MONEY, nullable=False)
    equity: Mapped[float] = mapped_column(MONEY, nullable=False)
    capital_tier: Mapped[int] = mapped_column(SmallInteger, default=0)
    preservation_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    is_halted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Instrument(Base):
    __tablename__ = "instruments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String, nullable=False)
    asset_class: Mapped[str] = mapped_column(String, nullable=False)
    venue: Mapped[str] = mapped_column(String, nullable=False)
    tick_size: Mapped[float] = mapped_column(MONEY, nullable=False)
    lot_size: Mapped[float] = mapped_column(MONEY, nullable=False)
    min_notional: Mapped[float] = mapped_column(MONEY, nullable=False)
    fee_bps_taker: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    fee_bps_maker: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    is_fractional: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Strategy(Base):
    __tablename__ = "strategies"
    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    family: Mapped[str] = mapped_column(String, nullable=False)
    state: Mapped[str] = mapped_column(String, default="research")
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    artifact_uri: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Signal(Base):
    __tablename__ = "signals"
    id: Mapped[uuid.UUID] = _uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    strategy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("strategies.id"))
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("model_versions.id"), nullable=True)
    side: Mapped[str] = mapped_column(String, nullable=False)
    regime: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    prob_win: Mapped[float | None] = mapped_column(Numeric(6, 5), nullable=True)
    expected_r: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    feature_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)
    entry_ref: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    stop_ref: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    tp_ref: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    decision: Mapped[str] = mapped_column(String, nullable=False)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[uuid.UUID] = _uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    signal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("signals.id"), nullable=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    broker_order_id: Mapped[str | None] = mapped_column(String, nullable=True)
    side: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, nullable=False)
    qty: Mapped[float] = mapped_column(MONEY, nullable=False)
    limit_price: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    stop_price: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    status: Mapped[str] = mapped_column(String, default="pending")
    mode: Mapped[str] = mapped_column(String, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Fill(Base):
    __tablename__ = "fills"
    id: Mapped[uuid.UUID] = _uuid_pk()
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id"))
    qty: Mapped[float] = mapped_column(MONEY, nullable=False)
    price: Mapped[float] = mapped_column(MONEY, nullable=False)
    fee: Mapped[float] = mapped_column(MONEY, nullable=False)
    filled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    broker_fill_id: Mapped[str | None] = mapped_column(String, nullable=True)


class Position(Base):
    __tablename__ = "positions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    side: Mapped[str] = mapped_column(String, nullable=False)
    qty: Mapped[float] = mapped_column(MONEY, nullable=False)
    avg_entry: Mapped[float] = mapped_column(MONEY, nullable=False)
    stop_price: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    tp_price: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    realized_pnl: Mapped[float] = mapped_column(MONEY, default=0)
    status: Mapped[str] = mapped_column(String, default="open")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RiskEvent(Base):
    __tablename__ = "risk_events"
    id: Mapped[uuid.UUID] = _uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    kind: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[str] = mapped_column(String, nullable=False)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)


def make_engine(database_url: str):
    return create_async_engine(database_url, pool_pre_ping=True)


def make_session_factory(database_url: str) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(make_engine(database_url), expire_on_commit=False)
