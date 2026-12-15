"""Scheduled practical exams and one durable attempt per learner."""
from alembic import op
import sqlalchemy as sa

revision = "04_exams"
down_revision = "03_classes"


def upgrade():
    op.create_table("exams", sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("code", sa.String, index=True, nullable=False),
                    sa.Column("title", sa.String, nullable=False),
                    *[sa.Column(key, sa.Integer, nullable=False) for key in ("opens", "closes", "minutes", "amount", "marks")],
                    sa.Column("hints", sa.Boolean, nullable=False))
    op.create_table("sittings", sa.Column("exam_id", sa.Integer, primary_key=True),
                    sa.Column("student", sa.String, primary_key=True),
                    sa.Column("token", sa.String, unique=True, nullable=False),
                    sa.Column("questions", sa.String, nullable=False),
                    sa.Column("deadline", sa.Integer, index=True, nullable=False),
                    sa.Column("submitted", sa.Integer),
                    sa.Column("lease", sa.Integer, nullable=False),
                    sa.Column("results", sa.String))


def downgrade():
    op.drop_table("sittings")
    op.drop_table("exams")
