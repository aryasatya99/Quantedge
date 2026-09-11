"""create ml_walk_forward_runs table

Revision ID: a1c9e7f34b02
Revises: 8f1c2a9d4b71
Create Date: 2026-08-11 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a1c9e7f34b02'
down_revision: Union[str, None] = '8f1c2a9d4b71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('ml_walk_forward_runs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('symbol', sa.String(length=20), nullable=False),
    sa.Column('window_mode', sa.String(length=20), nullable=False),
    sa.Column('training_window', sa.Integer(), nullable=False),
    sa.Column('prediction_horizon', sa.Integer(), nullable=False),
    sa.Column('retrain_every', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('reason', sa.String(length=1000), nullable=True),
    sa.Column('observations_used', sa.Integer(), nullable=False),
    sa.Column('num_predictions', sa.Integer(), nullable=False),
    sa.Column('num_evaluable_predictions', sa.Integer(), nullable=False),
    sa.Column('ml_accuracy', sa.Float(), nullable=True),
    sa.Column('ml_precision', sa.Float(), nullable=True),
    sa.Column('ml_recall', sa.Float(), nullable=True),
    sa.Column('ml_f1_score', sa.Float(), nullable=True),
    sa.Column('ml_roc_auc', sa.Float(), nullable=True),
    sa.Column('total_return', sa.Float(), nullable=True),
    sa.Column('annualized_return', sa.Float(), nullable=True),
    sa.Column('annualized_volatility', sa.Float(), nullable=True),
    sa.Column('sharpe_ratio', sa.Float(), nullable=True),
    sa.Column('max_drawdown', sa.Float(), nullable=True),
    sa.Column('num_trades', sa.Integer(), nullable=True),
    sa.Column('win_rate', sa.Float(), nullable=True),
    sa.Column('equity_curve', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_ml_walk_forward_runs_user_id'), 'ml_walk_forward_runs', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_ml_walk_forward_runs_user_id'), table_name='ml_walk_forward_runs')
    op.drop_table('ml_walk_forward_runs')
