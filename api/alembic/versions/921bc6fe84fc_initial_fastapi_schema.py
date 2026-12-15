"""Baseline fresh databases and recognize the previously auto-created schema."""
from alembic import op
import sqlalchemy as sa

revision = "921bc6fe84fc"
down_revision = None


def upgrade():
    tables = sa.inspect(op.get_bind()).get_table_names()
    if "users" not in tables:
        op.create_table("users", sa.Column("reg_no", sa.String, primary_key=True),
                        sa.Column("password_hash", sa.String, nullable=False),
                        sa.Column("is_admin", sa.Boolean, nullable=False),
                        sa.Column("recovery_code_hash", sa.String),
                        sa.Column("last_seen", sa.DateTime),
                        sa.Column("created_at", sa.DateTime))
    if "progress" not in tables:
        op.create_table("progress", sa.Column("user_id", sa.String, primary_key=True),
                        sa.Column("task_id", sa.String, primary_key=True),
                        sa.Column("completed_at", sa.DateTime))


def downgrade():
    raise RuntimeError("Restore the pre-upgrade backup to undo the baseline.")
