"""add cascade delete and unique holding per user symbol

Revision ID: dcb27775019a
Revises: fdb256bd00bc
Create Date: 2026-08-10 19:58:56.514947

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dcb27775019a'
down_revision: Union[str, None] = 'fdb256bd00bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint('uq_holdings_user_symbol', 'holdings', ['user_id', 'symbol'])
    op.drop_constraint('holdings_user_id_fkey', 'holdings', type_='foreignkey')
    op.create_foreign_key(
        'holdings_user_id_fkey', 'holdings', 'users', ['user_id'], ['id'], ondelete='CASCADE'
    )
    op.drop_constraint('watchlist_items_user_id_fkey', 'watchlist_items', type_='foreignkey')
    op.create_foreign_key(
        'watchlist_items_user_id_fkey',
        'watchlist_items',
        'users',
        ['user_id'],
        ['id'],
        ondelete='CASCADE',
    )


def downgrade() -> None:
    op.drop_constraint('watchlist_items_user_id_fkey', 'watchlist_items', type_='foreignkey')
    op.create_foreign_key('watchlist_items_user_id_fkey', 'watchlist_items', 'users', ['user_id'], ['id'])
    op.drop_constraint('holdings_user_id_fkey', 'holdings', type_='foreignkey')
    op.create_foreign_key('holdings_user_id_fkey', 'holdings', 'users', ['user_id'], ['id'])
    op.drop_constraint('uq_holdings_user_symbol', 'holdings', type_='unique')
