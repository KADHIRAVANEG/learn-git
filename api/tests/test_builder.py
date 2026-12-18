import json
import subprocess
import pytest
from pydantic import ValidationError
from api.question_bank import QuestionSpec, Criterion
from api.db import Exam
from api.routes import exams


def test_literal_criteria(tmp_path):
    subprocess.run(['git', 'init', '-b', 'main', str(tmp_path)], check=True, capture_output=True)
    value = "$(touch compromised); ' literal"
    (tmp_path / 'answer.txt').write_text(value + '\n')
    subprocess.run(['git', '-C', str(tmp_path), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), '-c', 'user.name=Test', '-c', 'user.email=t@t',
                    'commit', '-m', 'answer'], check=True, capture_output=True)
    check = Criterion(kind='content', value=value)
    assert subprocess.run(['sh', '-c', check.compile()], cwd=tmp_path).returncode == 0
    assert not (tmp_path / 'compromised').exists()
    with pytest.raises(ValidationError):
        QuestionSpec(title='Test', text='Test', criteria=[check, check], files={'../escape': 'bad'})


def test_snapshot_summary():
    exam = Exam(id=500, title='Snapshot', code='C', opens=0, closes=100, minutes=1, amount=1, marks=10, hints=True,
                bank=json.dumps({'q': ['Original task', 'Hint', 'true', 'false']}))
    from api.db import Sitting
    sitting = Sitting(questions='["q"]', results='[1]', deadline=100)
    result = exams.summary(exam, sitting)
    assert result['score'] == 5
    assert result['questions'][0]['text'] == 'Original task'


def test_custom_exam_api(monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import app
    from api.db import SessionLocal, User, Classroom
    from api.deps import get_admin_user
    with SessionLocal() as db:
        db.add_all([User(reg_no='BuilderAdmin', password_hash='unused', is_admin=True), Classroom(code='BUILD', name='Builder')])
        db.commit()
    app.dependency_overrides[get_admin_user] = lambda: 'BuilderAdmin'
    try:
        client = TestClient(app)
        spec = dict(title='Ready file', text='Commit ready', files={'start.txt': 'Start'},
                    criteria=[dict(kind='file'), dict(kind='content', value='ready')])
        row = client.post('/api/exams/bank/questions', json=spec).json()
        settings = dict(title='Custom', code='BUILD', opens=exams.now(), closes=exams.now()+600,
                        minutes=5, amount=1, marks=10, question_ids=[row['id']])
        response = client.post('/api/exams/', json=settings)
        assert response.status_code == 200, response.text
        spec['text'] = 'Changed later'
        assert client.put('/api/exams/bank/questions/'+str(row['id']), json=spec).is_success
        with SessionLocal() as db:
            exam = db.get(Exam, response.json()['id'])
            assert json.loads(exam.bank)[str(row['id'])][0] == 'Commit ready'
            assert json.loads(exam.files) == {'start.txt': 'Start'}
    finally:
        app.dependency_overrides.clear()


@pytest.mark.skipif(not __import__('os').getenv('COURSE_IMAGE'), reason='requires Docker')
def test_template_and_custom_grading(monkeypatch):
    import os
    import time
    from uuid import uuid4
    from api import exam_workspace as workspace
    monkeypatch.setattr(workspace.wm, 'WORKSPACE_IMAGE', os.environ['COURSE_IMAGE'])
    monkeypatch.setattr(workspace.wm, 'NETWORK', 'none')
    token = uuid4().hex
    name = 'exam-' + token
    client = workspace.wm.client()
    try:
        workspace.ensure(token, int(time.time())+60, {'answer.txt': 'ready\n'})
        spec = QuestionSpec(title='Template', text='Commit file', criteria=[Criterion(kind='file'), Criterion(kind='content', value='ready')])
        assert workspace.grade(token, ['q'], bank={'q': spec.bank_entry()}) == [2]
    finally:
        from docker.errors import NotFound
        try:
            client.containers.get(name).remove(force=True)
        except NotFound:
            pass
        client.volumes.get(name).remove()
