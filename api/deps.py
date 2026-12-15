import hmac
import os
from fastapi import Depends, Request, HTTPException
from sqlalchemy.orm import Session
from .db import get_db, User


def session_stamp(user):
    return hmac.digest(os.environ["SECRET_KEY"].encode(), user.password_hash.encode(), "sha256").hex()


def session_user(request, db):
    reg_no = request.session.get("reg_no")
    user = db.get(User, reg_no) if reg_no else None
    if user and hmac.compare_digest(request.session.get("stamp", ""), session_stamp(user)):
        return user
    request.session.clear()


def get_current_user(request: Request, db: Session = Depends(get_db)):
    user = session_user(request, db)
    if not user:
        raise HTTPException(401, "not authenticated")
    return user.reg_no


def get_admin_user(reg_no: str = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.get(User, reg_no).is_admin:
        raise HTTPException(403, "admin only")
    return reg_no
