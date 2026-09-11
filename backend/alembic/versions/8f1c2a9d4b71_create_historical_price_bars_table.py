"""create historical_price_bars table

Revision ID: 8f1c2a9d4b71
Revises: 703c6ea748e8
Create Date: 2026-08-11 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f1c2a9d4b71'
down_revision: Union[str, None] = '703c6ea748e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('historical_price_bars',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('symbol', sa.String(length=20), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('interval', sa.String(length=20), nullable=False),
    sa.Column('open', sa.Numeric(precision=20, scale=8), nullable=False),
    sa.Column('high', sa.Numeric(precision=20, scale=8), nullable=False),
    sa.Column('low', sa.Numeric(precision=20, scale=8), nullable=False),
    sa.Column('close', sa.Numeric(precision=20, scale=8), nullable=False),
    sa.Column('adjusted_close', sa.Numeric(precision=20, scale=8), nullable=True),
    sa.Column('volume', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('symbol', 'date', 'interval', name='uq_historical_price_bar'),
    )
    op.create_index(
        op.f('ix_historical_price_bars_symbol'), 'historical_price_bars', ['symbol'], unique=False
    )
    op.create_index(
        op.f('ix_historical_price_bars_date'), 'historical_price_bars', ['date'], unique=False
    )
    # Composite index untuk query symbol+date range yang efisien (pola akses utama).
    op.create_index(
        'ix_historical_price_bars_symbol_date',
        'historical_price_bars',
        ['symbol', 'date'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_historical_price_bars_symbol_date', table_name='historical_price_bars')
    op.drop_index(op.f('ix_historical_price_bars_date'), table_name='historical_price_bars')
    op.drop_index(op.f('ix_historical_price_bars_symbol'), table_name='historical_price_bars')
    op.drop_table('historical_price_bars')
