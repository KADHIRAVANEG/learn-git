"""Run python -m api.provision inside the API container to create a reserved administrator."""
from getpass import getpass
from sqlalchemy import func
from .db import SessionLocal, User
from .routes.auth import ADMIN_REG_NOS
from .utils import get_password_hash
from .workspace_manager import is_safe_reg_no


def main():
    name = input("Reserved registration number: ").strip()
    if not is_safe_reg_no(name) or name not in ADMIN_REG_NOS:
        raise SystemExit("Set ADMIN_REG_NOS first.")
    password = getpass("New password: ")
    if len(password) < 12 or password != getpass("Confirm password: "):
        raise SystemExit("Use matching passwords of at least 12 characters.")
    with SessionLocal() as db:
        if db.query(User).filter(func.lower(User.reg_no) == name.lower()).first():
            raise SystemExit("Account exists. No changes made.")
        db.add(User(reg_no=name, password_hash=get_password_hash(password), is_admin=True))
        db.commit()


if __name__ == "__main__":
    main()
