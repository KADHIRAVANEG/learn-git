"""Classroom membership and current assignment."""
import sqlalchemy as sa
from alembic import op

revision = "03_classes"
down_revision = "02_activity"


def upgrade():
    op.create_table("classrooms", sa.Column("code", sa.String, primary_key=True),
                    sa.Column("name", sa.String, nullable=False), sa.Column("announcement", sa.String),
                    sa.Column("target", sa.Integer), sa.Column("deadline", sa.String))
    op.create_table("members", sa.Column("code", sa.String, primary_key=True), sa.Column("user_id", sa.String, primary_key=True))


def downgrade():
    op.drop_table("members")
    op.drop_table("classrooms")
