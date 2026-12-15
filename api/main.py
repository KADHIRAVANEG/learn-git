import base64
from contextlib import asynccontextmanager
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from datetime import datetime
import os
import threading
import time

from .db import User, SessionLocal, Sitting
from .deps import session_user
from .routes import auth, tasks, admin, classes, exams
import api.workspace_manager as workspace_manager
from .utils import touch_last_seen


@asynccontextmanager
async def lifespan(app):
    stop = threading.Event()
    worker = threading.Thread(target=exams.scheduler, args=(stop,), daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)


app = FastAPI(title="learn-git API", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


secret_key = os.environ.get("SECRET_KEY")
if not secret_key or secret_key == "dev-only-insecure-key-change-me":
    import warnings
    warnings.warn(
        "SECRET_KEY is insecure! Do not use 'dev-only-insecure-key-change-me' in production. "
        "You must set a strong SECRET_KEY via environment variables.",
        RuntimeWarning
    )
    # Alternatively, raise an error if environment is production. Let's raise an error entirely unless it's explicitly allowed.
    # Actually, let's just raise ValueError to be strict.
    raise ValueError("SECRET_KEY environment variable is not set securely. Please set a strong SECRET_KEY.")

secure_cookie = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

app.add_middleware(SessionMiddleware, secret_key=secret_key, https_only=secure_cookie, same_site="lax")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("CORS_ORIGIN", "*")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(exams.router, prefix="/api/exams", tags=["exams"])
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["tasks"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(classes.router, prefix="/api/classes", tags=["classes"])


@app.get("/api/internal/authorize-exam")
def authorize_exam(request: Request):
    with SessionLocal() as db:
        user = session_user(request, db)
        if not user:
            return Response(status_code=401)
        token = request.headers.get("X-Exam-Token", "")
        attempt = db.query(Sitting).filter_by(token=token, student=user.reg_no).first()
        if attempt and not attempt.submitted and exams.now() < attempt.deadline:
            credential = base64.b64encode(exams.workspace.credential(token).encode()).decode()
            return Response(status_code=200, headers={"Authorization": "Basic " + credential})
        return Response(status_code=403)


@app.get("/api/health")
def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.get("/api/internal/authorize-terminal")
def authorize_terminal(request: Request):
    target_reg_no = request.headers.get("X-Reg-No", "")
    with SessionLocal() as db:
        user = session_user(request, db)
        if not user:
            return Response(status_code=401)
        if user.reg_no == target_reg_no or user.is_admin:
            touch_last_seen(db, target_reg_no)
            return Response(status_code=200)
    return Response(status_code=403)


# ---- Idle reaper ----
IDLE_WORKSPACE_HOURS = float(os.environ.get("IDLE_WORKSPACE_HOURS", "24"))
REAPER_INTERVAL_SECONDS = 3600


def _idle_reaper_loop():
    while True:
        time.sleep(REAPER_INTERVAL_SECONDS)
        try:
            db = SessionLocal()
            users = db.query(User.reg_no, User.last_seen).all()
            db.close()
            last_seen_map = {u[0].lower(): u[1] for u in users}
            workspace_manager.reap_idle_workspaces(last_seen_map, IDLE_WORKSPACE_HOURS)
        except Exception:
            pass


threading.Thread(target=_idle_reaper_loop, daemon=True).start()
