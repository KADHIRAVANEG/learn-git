import json
import os
from fastapi.testclient import TestClient
from api.main import app
from api.routes import auth
from api.validators import VALIDATORS


def test_health_endpoint():
    assert TestClient(app).get("/api/health").json()["status"] == "ok"


def test_curriculum():
    with open(os.environ["TASKS_PATH"]) as source:
        tasks = json.load(source)
    seen = set()
    for task in sorted(tasks, key=lambda t: t["order"]):
        assert task["id"] not in seen
        assert task["check"] in VALIDATORS
        assert not task["prereq"] or task["prereq"] in seen
        seen.add(task["id"])


def test_student(monkeypatch):
    monkeypatch.setattr(auth, "start_workspace_safely", lambda user: None)
    c = TestClient(app)
    assert c.get("/api/tasks/").status_code == 401
    credentials = dict(reg_no="Student", password="password")
    code = c.post("/api/auth/register", json=credentials).json()["recovery_code"]
    assert c.get("/api/admin/users").status_code == 403
    assert c.post("/api/tasks/second-commit/check").status_code == 409
    reset = dict(reg_no="Student", recovery_code=code, new_password="replacement")
    response = c.post("/api/auth/forgot-password", json=reset)
    assert c.get("/api/auth/me").status_code == 401
    assert response.json()["new_recovery_code"] != code
    assert c.post("/api/auth/forgot-password", json=reset).status_code == 401
    assert c.post("/api/auth/login", json=credentials).status_code == 401
    credentials["password"] = reset["new_password"]
    assert c.post("/api/auth/login", json=credentials).status_code == 200


def test_reports(monkeypatch):
    from api.db import User, SessionLocal
    from api.utils import get_password_hash
    monkeypatch.setattr(auth, "start_workspace_safely", lambda user: None)
    with SessionLocal() as db:
        db.add(User(reg_no="Instructor", password_hash=get_password_hash("instructor-password"), is_admin=True))
        db.commit()
    c = TestClient(app)
    assert c.get("/api/admin/progress.csv").status_code == 401
    assert c.post("/api/auth/login", json=dict(reg_no="Instructor", password="instructor-password")).is_success
    assert c.get("/api/admin/progress.csv").text.startswith("Registration,Completed")
    assert c.get("/api/admin/lessons").json()[0]["title"] == "Initialize a repository"


def test_classroom_permissions(monkeypatch):
    from api.db import User, SessionLocal
    from api.utils import get_password_hash
    monkeypatch.setattr(auth, "start_workspace_safely", lambda user: None)
    with SessionLocal() as db:
        for name in ["Teacher", "Member", "Other"]:
            db.add(User(reg_no=name, password_hash=get_password_hash("class-password"), is_admin=name == "Teacher"))
        db.commit()

    def login(name):
        client = TestClient(app)
        assert client.post("/api/auth/login", json=dict(reg_no=name, password="class-password")).is_success
        return client

    teacher = login("Teacher")
    member = login("Member")
    other = login("Other")
    path = "/api/classes/"
    assert member.post(path, json={"name": "Test"}).status_code == 403
    code = teacher.post(path, json={"name": "Batch A"}).json()["code"]
    assert member.post(path + code + "/join").is_success
    assert member.post(path + code + "/join").is_success
    assert other.get(path).json() == []
    update = dict(target=10, deadline="2027-02-01", announcement="Review")
    assert member.post(path + code + "/assignment", json=update).status_code == 403
    assert teacher.post(path + code + "/assignment", json=update).is_success
    assert teacher.post(path + code + "/enroll", json={"students": ["Other"]}).is_success
    result = member.get(path).json()[0]
    assert result["target"] == 10
    assert len(result["board"]) == 2
    assert {r["name"] for r in result["board"]} == {"You", "Classmate"}
