import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api import exam_workspace as workspace
from api.db import SessionLocal, User, Classroom, Member
from api.main import app
from api.routes import auth, exams
from api.utils import get_password_hash


def test_exam_lifecycle(monkeypatch):
    from api.utils import _rate_limit_hits
    _rate_limit_hits.clear()
    clock = [1000]
    monkeypatch.setattr(exams, "now", lambda: clock[0])
    monkeypatch.setattr(auth, "start_workspace_safely", lambda user: None)
    monkeypatch.setattr(workspace, "ensure", lambda token, deadline: None)
    graded = []

    def grade(token, questions):
        graded.append(token)
        return [2, 1, 0]

    monkeypatch.setattr(workspace, "grade", grade)
    with SessionLocal() as db:
        db.add(Classroom(code="LAB", name="Testing"))
        db.add(Member(code="LAB", user_id="Candidate"))
        for name in ["Candidate", "Examiner", "Visitor"]:
            db.add(User(reg_no=name, is_admin=name == "Examiner", password_hash=get_password_hash("test-password")))
        db.commit()

    def login(name):
        client = TestClient(app)
        assert client.post("/api/auth/login", json=dict(reg_no=name, password="test-password")).is_success
        return client

    teacher, student, visitor = map(login, ["Examiner", "Candidate", "Visitor"])
    path = "/api/exams/"
    settings = dict(code="LAB", title="Timed lab", opens=1010, closes=1050, minutes=30, amount=3, marks=5)
    assert student.post(path, json=settings).status_code == 403
    exam = teacher.post(path, json=settings).json()
    url = path + str(exam["id"])
    assert visitor.get(path).json() == []
    assert visitor.post(url + "/start").status_code == 403
    assert student.post(url + "/start").status_code == 409
    clock[0] = 1010
    first = student.post(url + "/start").json()
    assert first["deadline"] == 1050
    assert len({q["text"] for q in first["questions"]}) == 3
    assert not any(q["hint"] for q in first["questions"])
    token = first["terminal"].split("/")[2]
    headers = {"X-Exam-Token": token}
    gate = "/api/internal/authorize-exam"
    assert visitor.get(gate, headers=headers).status_code == 403
    assert student.get(gate, headers=headers).status_code == 200
    clock[0] = 1045
    resumed = student.post(url + "/start").json()
    assert all(first[key] == resumed[key] for key in ["terminal", "questions", "deadline"])
    clock[0] = 1050
    assert student.get(gate, headers=headers).status_code == 403
    exams.sweep()
    exams.sweep()
    assert student.post(url + "/submit").json()["score"] == 7.5
    assert student.post(url + "/start").status_code == 409
    assert graded == [token]
    assert student.get(url + "/results.csv").status_code == 403
    assert "Candidate,Graded,7.5,15" in teacher.get(url + "/results.csv").text


@pytest.mark.skipif(not os.getenv("COURSE_IMAGE"), reason="requires Docker")
def test_independent_grader(monkeypatch):
    wm = workspace.wm
    monkeypatch.setattr(wm, "WORKSPACE_IMAGE", os.environ["COURSE_IMAGE"])
    monkeypatch.setattr(wm, "NETWORK", "none")
    token = uuid4().hex
    name = "exam-" + token
    try:
        workspace.ensure(token, exams.now() + 120)
        c = wm.client().containers.get(name)
        result = c.exec_run(["sh", "-ec", """
            cd /data/repo
            echo ready > plan.txt
            echo '*.tmp' > .gitignore
            git add .
            git commit -m 'feat: plan'
            git tag -a v2.0 -m release
            git switch -c docs
            echo docs > notes.txt
            git add notes.txt
            git commit -m notes
            git branch review
            git switch main
            git merge --no-ff docs -m merge
        """])
        assert result.exit_code == 0, result.output
        assert workspace.grade(token, list(workspace.BANK)) == [2] * 6
    finally:
        try:
            wm.client().containers.get(name).remove(force=True)
        except wm.NotFound:
            pass
        wm.client().volumes.get(name).remove()


@pytest.mark.skipif(not os.getenv("COURSE_IMAGE"), reason="requires Docker")
def test_shell_stops_without_scheduler(monkeypatch):
    wm = workspace.wm
    monkeypatch.setattr(wm, "WORKSPACE_IMAGE", os.environ["COURSE_IMAGE"])
    monkeypatch.setattr(wm, "NETWORK", "none")
    token = uuid4().hex
    name = "exam-" + token
    deadline = exams.now() + 5
    workspace.ensure(token, deadline)
    client = wm.client()
    container = client.containers.get(name)
    try:
        assert container.status == "running"
        container.wait(timeout=9)
        assert deadline <= exams.now() <= deadline + 3
    finally:
        container.remove(force=True)
        client.volumes.get(name).remove()
