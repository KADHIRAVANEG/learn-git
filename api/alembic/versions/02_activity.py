"""Store exercise attempts and enforce case-insensitive workspace ownership."""
from alembic import op
import sqlalchemy as sa

revision = "02_activity"
down_revision = "921bc6fe84fc"


def upgrade():
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_workspace ON users(lower(reg_no))")
    op.create_table("attempts", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("user_id", sa.String, nullable=False, index=True),
                    sa.Column("task_id", sa.String, nullable=False),
                    sa.Column("passed", sa.Boolean, nullable=False),
                    sa.Column("created_at", sa.DateTime))


def downgrade():
    op.drop_table("attempts")
    op.drop_index("uq_workspace", table_name="users")
