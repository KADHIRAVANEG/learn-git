"""Reusable questions and immutable exam snapshots."""
from alembic import op
import sqlalchemy as sa
revision = '05_builder'
down_revision = '04_exams'


def upgrade():
    op.create_table('questions', sa.Column('id', sa.Integer, primary_key=True), sa.Column('spec', sa.String, nullable=False))
    op.add_column('exams', sa.Column('bank', sa.String))
    op.add_column('exams', sa.Column('files', sa.String))


def downgrade():
    op.drop_column('exams', 'files')
    op.drop_column('exams', 'bank')
    op.drop_table('questions')
