"""update chatbot database schema

Revision ID: 57cfb68cafc6
Revises: 
Create Date: 2026-10-30 14:47:36.046757

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '57cfb68cafc6'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add ON DELETE CASCADE to documents foreign key."""

    op.drop_constraint(
        'documents_ibfk_1',
        'documents',
        type_='foreignkey'
    )

    op.create_foreign_key(
        'fk_documents_knowledge_base_id',
        'documents',
        'knowledge_bases',
        ['knowledge_base_id'],
        ['id'],
        ondelete='CASCADE'
    )


def downgrade() -> None:
    """Remove ON DELETE CASCADE from documents foreign key."""

    op.drop_constraint(
        'fk_documents_knowledge_base_id',
        'documents',
        type_='foreignkey'
    )

    op.create_foreign_key(
        'documents_ibfk_1',
        'documents',
        'knowledge_bases',
        ['knowledge_base_id'],
        ['id']
    )