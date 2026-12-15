import csv
import io
import json
import logging
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import exam_workspace as workspace
from ..db import Classroom, Exam, Member, SessionLocal, Sitting, User, get_db
from ..deps import get_admin_user, get_current_user

router = APIRouter()
log = logging.getLogger(__name__)


def now():
    return int(time.time())


class Schedule(BaseModel):
    code: str
    title: str = Field(min_length=1, max_length=100, pattern=r"\S")
    opens: int = Field(ge=0, le=4102444800)
    closes: int = Field(ge=0, le=4102444800)
    minutes: int = Field(ge=1, le=240)
    amount: int = Field(ge=1, le=len(workspace.BANK))
    marks: int = Field(ge=1, le=100)
    hints: bool = False


def student_exam(db, exam_id, student):
    exam = db.get(Exam, exam_id)
    if not exam or not db.get(Member, (exam.code, student)):
        raise HTTPException(403, "Classroom membership required")
    return exam


def summary(exam, sitting):
    data = dict(id=exam.id, title=exam.title, code=exam.code, opens=exam.opens, closes=exam.closes, minutes=exam.minutes,
                amount=exam.amount, marks=exam.marks, hints=exam.hints, now=now(), total=exam.amount * exam.marks)
    if sitting:
        ids = json.loads(sitting.questions)
        results = json.loads(sitting.results) if sitting.results else None
        data.update(deadline=sitting.deadline, submitted=sitting.submitted,
                    score=sum(results) * exam.marks / 2 if results else None,
                    questions=[dict(text=workspace.BANK[q][0], hint=workspace.BANK[q][1] if exam.hints else None,
                                    earned=results[i] * exam.marks / 2 if results else None) for i, q in enumerate(ids)])
    return data


@router.post("/")
def schedule(data: Schedule, admin=Depends(get_admin_user), db: Session = Depends(get_db)):
    if not db.get(Classroom, data.code) or data.closes <= max(now(), data.opens):
        raise HTTPException(400, "Select a classroom and a closing time after opening and after now.")
    exam = Exam(**data.model_dump())
    db.add(exam)
    db.commit()
    return summary(exam, None)


@router.get("/")
def listing(user=Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(Exam)
    if not db.get(User, user).is_admin:
        query = query.join(Member, Exam.code == Member.code).filter(Member.user_id == user)
    return [summary(e, db.get(Sitting, (e.id, user))) for e in query.order_by(Exam.opens.desc())]


@router.post("/{exam_id}/start")
def start(exam_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    exam = student_exam(db, exam_id, user)
    instant = now()
    if not exam.opens <= instant < exam.closes:
        raise HTTPException(409, "Exam is outside its scheduled window")
    key = (exam_id, user)
    attempt = db.get(Sitting, key)
    if not attempt:
        selected = secrets.SystemRandom().sample(list(workspace.BANK), exam.amount)
        attempt = Sitting(exam_id=exam_id, student=user, token=secrets.token_hex(16), questions=json.dumps(selected),
                          deadline=min(exam.closes, instant + exam.minutes * 60))
        db.add(attempt)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            attempt = db.get(Sitting, key)
    if attempt.submitted or now() >= attempt.deadline:
        raise HTTPException(409, "This attempt is closed")
    try:
        workspace.ensure(attempt.token, attempt.deadline)
    except Exception:
        log.exception("Exam startup failed")
        raise HTTPException(503, "Terminal unavailable. Resume to retry. Your original deadline applies.")
    db.refresh(attempt)
    if attempt.submitted or now() >= attempt.deadline:
        raise HTTPException(409, "This attempt is closed")
    return dict(**summary(exam, attempt), terminal=f"/exam-terminal/{attempt.token}/")


def finish(db, key):
    instant = now()
    # Persist submission before Docker work. A crashed worker's lease can be reclaimed.
    query = db.query(Sitting).filter_by(exam_id=key[0], student=key[1])
    query.filter(Sitting.submitted.is_(None), Sitting.deadline <= instant).update({Sitting.submitted: Sitting.deadline})
    query.filter(Sitting.submitted.is_(None)).update({Sitting.submitted: instant})
    lease = instant + 90
    claimed = query.filter(Sitting.results.is_(None), Sitting.lease <= instant).update({Sitting.lease: lease})
    db.commit()
    if claimed:
        attempt = db.get(Sitting, key)
        try:
            scores = workspace.grade(attempt.token, json.loads(attempt.questions))
        except Exception:
            log.exception("Grading failed, retrying after lease expiry")
            return
        query.filter_by(lease=lease).update({Sitting.results: json.dumps(scores)})
        db.commit()


@router.post("/{exam_id}/submit")
def submit(exam_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    exam = student_exam(db, exam_id, user)
    key = (exam_id, user)
    if not db.get(Sitting, key):
        raise HTTPException(409, "Start the exam first")
    finish(db, key)
    return summary(exam, db.get(Sitting, key))


def sweep():
    with SessionLocal() as db:
        pending = db.query(Sitting.exam_id, Sitting.student).filter(
            Sitting.results.is_(None), Sitting.lease <= now(), or_(Sitting.submitted.is_not(None), Sitting.deadline <= now())).all()
        for key in pending:
            finish(db, key)


def scheduler(stop):
    while not stop.wait(3):
        try:
            sweep()
        except Exception:
            log.exception("Exam scheduler failed")


@router.get("/{exam_id}/results.csv")
def export(exam_id: int, admin=Depends(get_admin_user), db: Session = Depends(get_db)):
    exam = db.get(Exam, exam_id)
    if not exam:
        raise HTTPException(404, "Exam not found")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Registration", "Status", "Score", "Maximum", *workspace.BANK])
    for member in db.query(Member).filter_by(code=exam.code).order_by(Member.user_id):
        name = member.user_id
        attempt = db.get(Sitting, (exam_id, name))
        data = summary(exam, attempt)
        points = {}
        status = "Not started"
        if attempt:
            status = "Graded" if attempt.results else "Grading" if attempt.submitted else "In progress"
            points = dict(zip(json.loads(attempt.questions), [q["earned"] for q in data["questions"]]))
        writer.writerow(["'" + name if name.startswith(("-", "+", "@", "=")) else name, status,
                         data.get("score"), data["total"], *[points.get(q) for q in workspace.BANK]])
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=exam-{exam_id}.csv"})
