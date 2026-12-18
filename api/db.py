import os
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "/dbdata/progress.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    reg_no = Column(String, primary_key=True, index=True)
    password_hash = Column(String, nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    recovery_code_hash = Column(String, nullable=True)
    last_seen = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Progress(Base):
    __tablename__ = "progress"
    user_id = Column(String, primary_key=True)
    task_id = Column(String, primary_key=True)
    completed_at = Column(DateTime, default=datetime.utcnow)


class Attempt(Base):
    __tablename__ = "attempts"
    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    task_id = Column(String, nullable=False)
    passed = Column(Boolean, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class Classroom(Base):
    __tablename__ = "classrooms"
    code = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    announcement = Column(String, default="")
    target = Column(Integer, default=0)
    deadline = Column(String, default="")


class Member(Base):
    __tablename__ = "members"
    code = Column(String, primary_key=True)
    user_id = Column(String, primary_key=True)


class Exam(Base):
    bank = Column(String)
    files = Column(String)
    __tablename__ = "exams"
    id = Column(Integer, primary_key=True)
    code = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    opens = Column(Integer, nullable=False)
    closes = Column(Integer, nullable=False)
    minutes = Column(Integer, nullable=False)
    amount = Column(Integer, nullable=False)
    marks = Column(Integer, nullable=False)
    hints = Column(Boolean, nullable=False)


class Sitting(Base):
    __tablename__ = "sittings"
    exam_id = Column(Integer, primary_key=True)
    student = Column(String, primary_key=True)
    token = Column(String, unique=True, nullable=False)
    questions = Column(String, nullable=False)
    deadline = Column(Integer, nullable=False, index=True)
    submitted = Column(Integer)
    lease = Column(Integer, default=0, nullable=False)
    results = Column(String)


class Question(Base):
    __tablename__ = 'questions'
    id = Column(Integer, primary_key=True)
    spec = Column(String, nullable=False)
