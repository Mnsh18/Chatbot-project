"""add suggested questions to website integrations

Revision ID: 6e8762fb8d6c
Revises: 2b7aafb57baa
Create Date: 2026-11-30 15:34:46.474560

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6e8762fb8d6c'
down_revision: Union[str, Sequence[str], None] = '2b7aafb57baa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "website_integrations",
        sa.Column(
            "suggested_questions",
            sa.JSON(),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column(
        "website_integrations",
        "suggested_questions",
    )
