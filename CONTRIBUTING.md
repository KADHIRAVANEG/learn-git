# Contributing to learn-git

Run `python3 server.py` to build the workspace image and start the local stack. Open http://localhost. Caddy routes the API and terminals through the same origin. Backend and terminal ports are not published separately.

## Development

The backend uses Python 3.12, FastAPI, SQLAlchemy and Alembic. The frontend uses React, TypeScript and Vite. Install dependencies in a Python virtual environment and run commands from the repository root.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r api/requirements.txt pytest httpx flake8
python -m pytest -q api/tests
flake8 --max-line-length 150 api
cd webapp
npm ci
npm run build
```

Docker tests skip unless COURSE_IMAGE is set. To run the complete repository walkthrough and independent exam grader, build the image and run the suite from the root.

```sh
docker build -t learn-git-test workspace
COURSE_IMAGE=learn-git-test python -m pytest -q api/tests
```

Use an isolated local deployment for the browser scripts in tests/course.cjs and tests/exams.cjs. Their configuration and side effects are described in [README.md](README.md).

## Course changes

Add tasks to tasks/tasks.json with a unique id, sequential order, tier, title, description, clue, hint, example, check and prereq. Supply check_args when needed. Register validators in api/validators.py. Maintain the executable walkthrough in tests/course.json. Check both unfinished and completed repository states.

Practice checks combine repository state and successful command markers. The push check also creates a teammate commit for the next lesson. Keep that behavior separate from exam scoring.

## Exam changes

The fixed question bank and two criteria per question live in api/exam_workspace.py. Scheduling and durable attempts live in api/routes/exams.py. Published exams reference bank identifiers, so keep their meanings stable while any attempt or retained result depends on them. Reusable custom questions use validated specifications in api/question_bank.py. Custom exams snapshot specifications and starting files when scheduled. Add criterion types with literal argument handling and grading tests.

Add a new Alembic revision for schema changes. Test fresh installation and upgrades with existing records. API startup runs migrations before starting Uvicorn.

## Pull requests

Describe the behavior changed and relevant verification. Include screenshots for interface changes. Do not commit secrets, runtime databases, student work or test credentials. Report vulnerabilities privately using [SECURITY.md](SECURITY.md).
