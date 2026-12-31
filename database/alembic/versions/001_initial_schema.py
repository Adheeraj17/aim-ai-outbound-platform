"""Initial schema migration for AIM COMPUTERS AI Outbound Calling Platform.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-31
"""
from alembic import op
import sqlalchemy as sa

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    from database.session import Base
    import database.models  # noqa: F401

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    from database.session import Base
    import database.models  # noqa: F401

    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
