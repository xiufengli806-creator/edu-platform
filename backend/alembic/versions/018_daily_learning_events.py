"""Store dated vocabulary and character practice for home statistics."""
import sqlalchemy as sa
from alembic import op

revision = "018_daily_learning"
down_revision = "017"
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("daily_learning_events"):
        return
    op.create_table(
        "daily_learning_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("owner_id", sa.String(36), nullable=False),
        sa.Column("item", sa.String(120), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_daily_learning_owner_time", "daily_learning_events", ["kind", "owner_id", "occurred_at"],
    )


def downgrade():
    op.drop_table("daily_learning_events")
