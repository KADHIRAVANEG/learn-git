from alembic import command
from alembic.config import Config
import os
from pathlib import Path
from tempfile import TemporaryDirectory

scratch = TemporaryDirectory()
os.environ.update(SECRET_KEY="test-only-secret", DB_PATH=f"{scratch.name}/db.sqlite",
                  TASKS_PATH=str(Path(__file__).resolve().parents[2] / "tasks/tasks.json"), ADMIN_REG_NOS="")
command.upgrade(Config("api/alembic.ini"), "head")
