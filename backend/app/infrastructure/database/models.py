"""
SQLAlchemy ORM Models

File ini berisi representasi tabel database (ORM Model), TERPISAH dari
domain entities. Lihat penjelasan trade-off lengkap di dokumentasi
Milestone 2 Part 2.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base


class UserModel(Base):
    """Representasi tabel 'users' di PostgreSQL."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class HoldingModel(Base):
    """Representasi tabel 'holdings' di PostgreSQL."""

    __tablename__ = "holdings"
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_holdings_user_symbol"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    average_buy_price: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WatchlistItemModel(Base):
    """Representasi tabel 'watchlist_items' di PostgreSQL."""

    __tablename__ = "watchlist_items"
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_user_symbol"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StrategyModel(Base):
    """
    Representasi tabel 'strategies' di PostgreSQL.

    entry_rule/exit_rule/position_sizing disimpan sebagai JSONB --
    struktur data deklaratif (indicator/operator/angka), BUKAN kode
    yang dieksekusi. Lihat app/domain/entities/strategy_definition.py.
    """

    __tablename__ = "strategies"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    symbol: Mapped[str | None] = mapped_column(String(20), nullable=True)
    timeframe: Mapped[str | None] = mapped_column(String(20), nullable=True)
    entry_rule: Mapped[dict] = mapped_column(JSONB, nullable=False)
    exit_rule: Mapped[dict] = mapped_column(JSONB, nullable=False)
    position_sizing: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class HistoricalPriceBarModel(Base):
    """
    Representasi tabel 'historical_price_bars' di PostgreSQL --
    persistence permanen untuk bar OHLCV yang sudah pernah diambil dari
    vendor eksternal (lihat HistoricalPriceRepository). Unique
    constraint (symbol, date, interval) mencegah duplikat & jadi target
    ON CONFLICT untuk upsert idempotent.
    """

    __tablename__ = "historical_price_bars"
    __table_args__ = (
        UniqueConstraint("symbol", "date", "interval", name="uq_historical_price_bar"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    interval: Mapped[str] = mapped_column(String(20), nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    adjusted_close: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MLWalkForwardRunModel(Base):
    """
    Representasi tabel 'ml_walk_forward_runs' di PostgreSQL --
    persistence untuk hasil walk-forward backtest yang disimpan atas
    nama seorang user (lihat MLWalkForwardRun). `equity_curve` disimpan
    sebagai JSONB (list angka murni, BUKAN objek/kode yang
    dieksekusi) -- model ML terlatih itu sendiri TIDAK PERNAH disimpan
    di sini, lihat MLModelRepository/InMemoryMLModelRepository untuk itu.
    """

    __tablename__ = "ml_walk_forward_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    window_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    training_window: Mapped[int] = mapped_column(Integer, nullable=False)
    prediction_horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    retrain_every: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    observations_used: Mapped[int] = mapped_column(Integer, nullable=False)
    num_predictions: Mapped[int] = mapped_column(Integer, nullable=False)
    num_evaluable_predictions: Mapped[int] = mapped_column(Integer, nullable=False)
    ml_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_roc_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    annualized_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    annualized_volatility: Mapped[float | None] = mapped_column(Float, nullable=True)
    sharpe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_drawdown: Mapped[float | None] = mapped_column(Float, nullable=True)
    num_trades: Mapped[int | None] = mapped_column(Integer, nullable=True)
    win_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    equity_curve: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
