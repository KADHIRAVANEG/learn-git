from datetime import date, datetime, timedelta
from secrets import token_hex
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import Classroom, Member, User, Progress, get_db
from ..deps import get_admin_user, get_current_user
from .tasks import TASKS

router = APIRouter()


class NewRoom(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")


class Assignment(BaseModel):
    announcement: str = Field(max_length=500)
    target: int = Field(ge=0, le=len(TASKS))
    deadline: date | None = None


class Enrollment(BaseModel):
    students: list[str] = Field(min_length=1, max_length=500)


def room(db, code):
    obj = db.get(Classroom, code)
    if not obj:
        raise HTTPException(404, "Classroom not found")
    return obj


@router.post("/")
def create(data: NewRoom, admin=Depends(get_admin_user), db: Session = Depends(get_db)):
    obj = Classroom(name=data.name.strip(), code=token_hex(5).upper())
    db.add(obj)
    db.commit()
    return {"code": obj.code}


@router.post("/{code}/assignment")
def assign(code: str, data: Assignment, admin=Depends(get_admin_user), db: Session = Depends(get_db)):
    obj = room(db, code)
    obj.target = data.target
    obj.deadline = data.deadline.isoformat() if data.deadline else ""
    obj.announcement = data.announcement
    db.commit()
    return {"ok": True}


@router.post("/{code}/enroll")
def enroll(code: str, data: Enrollment, admin=Depends(get_admin_user), db: Session = Depends(get_db)):
    room(db, code)
    names = set(data.students)
    valid = {u for u, in db.query(User.reg_no).filter(User.reg_no.in_(names), User.is_admin.is_(False))}
    if valid != names:
        raise HTTPException(400, "Unknown student accounts: " + ", ".join(sorted(names - valid)[:10]))
    for name in names:
        db.merge(Member(code=code, user_id=name))
    db.commit()
    return {"ok": True}


@router.post("/{code}/join")
def join(code: str, user=Depends(get_current_user), db: Session = Depends(get_db)):
    obj = room(db, code.upper())
    if db.get(User, user).is_admin:
        raise HTTPException(403, "Use a student account")
    db.merge(Member(code=obj.code, user_id=user))
    db.commit()
    return {"ok": True}


@router.get("/")
def classrooms(user=Depends(get_current_user), db: Session = Depends(get_db)):
    admin = db.get(User, user).is_admin
    query = db.query(Classroom)
    if not admin:
        query = query.join(Member, Member.code == Classroom.code).filter(Member.user_id == user)
    result = []
    for obj in query.order_by(Classroom.name):
        scores = db.query(Member.user_id, func.count(Progress.task_id)).outerjoin(
            Progress, Member.user_id == Progress.user_id).filter(Member.code == obj.code).group_by(
            Member.user_id).order_by(func.count(Progress.task_id).desc(), Member.user_id).all()
        board = [{"name": name if admin else ("You" if name == user else "Classmate"), "xp": count * 10}
                 for name, count in scores]
        result.append(dict(code=obj.code, name=obj.name, target=obj.target, deadline=obj.deadline, announcement=obj.announcement, board=board))
    return result


@router.get("/profile")
def profile(user=Depends(get_current_user), db: Session = Depends(get_db)):
    records = db.query(Progress).filter_by(user_id=user).order_by(Progress.completed_at.desc()).all()
    history = [{"title": TASKS[r.task_id]["title"], "date": r.completed_at.date()} for r in records if r.task_id in TASKS and r.completed_at]
    days = {row["date"] for row in history}
    cursor = datetime.utcnow().date()
    if cursor not in days:
        cursor -= timedelta(days=1)
    streak = 0
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    return dict(streak=streak, history=history)
