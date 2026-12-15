import csv
import io
from collections import defaultdict
from fastapi.responses import Response
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel
import os
from ..db import get_db, User, Progress, Attempt, Member, Sitting
from ..deps import get_admin_user
from ..utils import generate_recovery_code, get_password_hash
import api.workspace_manager as workspace_manager

router = APIRouter()

TASKS_PATH = os.environ.get("TASKS_PATH", "/app/tasks/tasks.json")
try:
    import json
    with open(TASKS_PATH) as f:
        TASKS = json.load(f)
except Exception:
    TASKS = []


class AdminResetPasswordReq(BaseModel):
    new_password: str


@router.get("/users")
def admin_students(admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at).all()
    total_tasks = len(TASKS)
    out = []
    by_user = defaultdict(list)
    for record in db.query(Progress).order_by(Progress.completed_at):
        by_user[record.user_id].append(record)
    for u in users:
        done = by_user[u.reg_no]
        last_activity = done[-1].completed_at if done else None
        out.append({
            "reg_no": u.reg_no, "is_admin": u.is_admin, "created_at": u.created_at,
            "completed_count": len(done), "total_tasks": total_tasks,
            "last_activity": last_activity, "completed_tasks": [d.task_id for d in done],
            "last_seen": u.last_seen
        })
    return out


@router.delete("/users/{reg_no}")
def admin_delete_student(reg_no: str, request: Request, admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    if reg_no == request.session.get("reg_no"):
        raise HTTPException(status_code=400, detail={"error": "you cannot delete your own account while signed in"})

    user = db.query(User).filter(User.reg_no == reg_no).first()
    if not user:
        raise HTTPException(status_code=404, detail={"error": "no such student"})

    if db.query(Sitting).filter_by(student=reg_no).first():
        raise HTTPException(409, "This student has exam records. Archive them before deleting the account.")
    db.delete(user)
    db.query(Attempt).filter_by(user_id=reg_no).delete()
    db.query(Member).filter_by(user_id=reg_no).delete()
    db.query(Progress).filter(Progress.user_id == reg_no).delete()
    db.commit()

    try:
        workspace_manager.remove_workspace(reg_no)
    except Exception:
        pass
    return {"ok": True, "deleted": reg_no}


@router.post("/users/{reg_no}/reset-password")
def admin_reset_password(reg_no: str, req: AdminResetPasswordReq, admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail={"error": "password must be at least 6 characters"})

    user = db.query(User).filter(User.reg_no == reg_no).first()
    if not user:
        raise HTTPException(status_code=404, detail={"error": "no such student"})

    new_recovery_code = generate_recovery_code()
    user.password_hash = get_password_hash(req.new_password)
    user.recovery_code_hash = get_password_hash(new_recovery_code)
    db.commit()
    return {"ok": True, "reg_no": reg_no, "new_recovery_code": new_recovery_code}


@router.get("/metrics")
def admin_metrics(admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    total_students = db.query(User).count()
    time_15m = datetime.utcnow() - timedelta(minutes=15)
    time_1h = datetime.utcnow() - timedelta(hours=1)

    active_15m = db.query(User).filter(User.last_seen > time_15m).count()
    active_1h = db.query(User).filter(User.last_seen > time_1h).count()

    try:
        cm = workspace_manager.get_metrics()
    except Exception:
        raise HTTPException(503, "Metrics unavailable")

    workspaces = cm.get("workspaces", [])
    running = [w for w in workspaces if w.get("status") == "running"]

    return {
        "students": {"total": total_students, "active_last_15min": active_15m, "active_last_hour": active_1h},
        "workspaces": {
            "running": len(running),
            "stopped": len(workspaces) - len(running),
            "total_ever_created": len(workspaces),
            "total_mem_used_mb": round(sum(w.get("mem_used_mb") or 0 for w in running), 1),
            "total_mem_cap_mb": round(sum(w.get("mem_limit_mb") or 0 for w in running), 1),
            "detail": workspaces,
        },
        "core_services": cm.get("core_services", []),
        "idle_workspace_hours": float(os.environ.get("IDLE_WORKSPACE_HOURS", "24")),
    }


@router.post("/users/{reg_no}/stop-terminal")
def admin_stop_terminal(reg_no: str, admin_user: str = Depends(get_admin_user)):
    try:
        workspace_manager.remove_workspace(reg_no)
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})


@router.get("/progress.csv")
def export_progress(admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Registration", "Completed", "Total", "Last seen", *[task["id"] for task in TASKS]])
    for row in admin_students(admin_user, db):
        if row["is_admin"]:
            continue
        name = row["reg_no"]
        if name.startswith(("-", "+", "=", "@")):
            name = "'" + name
        writer.writerow([name, row["completed_count"], row["total_tasks"], row["last_seen"],
                         *[int(task["id"] in row["completed_tasks"]) for task in TASKS]])
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=progress.csv"})


@router.get("/lessons")
def lessons(admin_user: str = Depends(get_admin_user), db: Session = Depends(get_db)):
    from sqlalchemy import func
    counts = db.query(Attempt.task_id, func.count(), func.count(func.distinct(Attempt.user_id))).join(
        User, User.reg_no == Attempt.user_id).filter(User.is_admin.is_(False)).group_by(Attempt.task_id)
    attempts = {task: (total, learners) for task, total, learners in counts}
    completed = dict(db.query(Progress.task_id, func.count()).join(
        User, User.reg_no == Progress.user_id).filter(User.is_admin.is_(False)).group_by(Progress.task_id).all())
    return [{"title": t["title"], "attempts": attempts.get(t["id"], (0, 0))[0],
             "learners": attempts.get(t["id"], (0, 0))[1], "completed": completed.get(t["id"], 0)} for t in TASKS]
