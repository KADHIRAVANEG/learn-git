import sqlite3
from alembic import command
from alembic.config import Config


def test_existing_database(tmp_path, monkeypatch):
    db = tmp_path / "old.sqlite"
    monkeypatch.setenv("DB_PATH", str(db))
    with sqlite3.connect(db) as conn:
        conn.executescript("""
            CREATE TABLE users(reg_no TEXT PRIMARY KEY, password_hash TEXT, is_admin BOOLEAN,
                               recovery_code_hash TEXT, last_seen DATETIME, created_at DATETIME);
            CREATE TABLE progress(user_id TEXT, task_id TEXT, completed_at DATETIME, PRIMARY KEY(user_id, task_id));
            INSERT INTO users VALUES('Old', 'unused', 0, NULL, NULL, NULL);
            INSERT INTO progress VALUES('Old', 'init-repo', NULL);
        """)
        for _ in range(2):
            command.upgrade(Config("api/alembic.ini"), "head")
        assert conn.execute("SELECT user_id,task_id FROM progress").fetchall() == [("Old", "init-repo")]
        assert conn.execute("SELECT count(*) FROM attempts").fetchone() == (0,)
