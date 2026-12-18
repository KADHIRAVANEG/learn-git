# Classroom upgrade

Schedule downtime and back up the stopped SQLite volume, every student volume and the legacy Git server volume before deploying. Test restores on a separate host. Keep the previous image tags and backups for rollback. Avoid removing volumes during upgrades.

1. Review registration numbers for duplicates that differ only by case. Resolve collisions before migration. The unique index rejects duplicates because Docker volume names are lowercase.
2. Stop old student terminals after saving work. For each existing root-owned student volume, migrate ownership to the new learner account (UID 1000) while the terminal is stopped. Test on a backup first. New volumes are initialized automatically.
3. Rebuild the workspace image and services with `docker compose build workspace-image` and `docker compose up -d --build`. API startup runs Alembic before Uvicorn. The baseline supports the previous FastAPI tables. Earlier schemas require separate review.
4. Retire the old Git daemon after archiving its data. Existing server repositories are not copied. New practice remotes use /data/practice.git in each student's volume. Preserve any existing practice clone before starting the new remote lessons.
5. Existing sessions require a fresh login. Reserve new administrator names in ADMIN_REG_NOS, recreate the API and run `docker compose exec api python -m api.provision`. Existing administrators keep their role.
6. Verify registration, terminal access, progress, recovery and instructor reports on a staging installation before opening the classroom.

## Learning tools

Use the terminal in /data/repo for the first 26 lessons. The Git wrapper records successful command categories in /data/.lessons for practice feedback. These student-writable markers do not provide exam integrity. Run commands directly from the indicated directory.

Save checkpoint replaces one local copy of the repository, remote and lesson markers. Finish Git operations before saving or restoring. Restoring replaces current files and preserves earned progress. Factory reset clears progress and the working repository but keeps the saved checkpoint and historical attempt statistics. Checkpoints share the workspace volume and cannot replace external backups.

## Verification

From the repository root, install api/requirements.txt, pytest, httpx and flake8 in Python 3.12. Build the disposable test image and run the suite.

```sh
docker build -t learn-git-test workspace
COURSE_IMAGE=learn-git-test python -m pytest -q api/tests
flake8 --max-line-length 150 api
cd webapp && npm ci && npm run build
```

## Exam deployment

Upgrade the API, Caddy configuration and frontend together, outside any open exam windows. Reload Caddy after replacing its configuration. Alembic revision 04_exams adds the schedule and attempt tables. Keep the signing secret and workspace image stable during active exams. Keep API and Docker host clocks synchronized.

Each attempt uses one additional container and a named volume prefixed with exam-. Student access ends when the timer expires or the student submits. The stopped volume stays available for instructor review and recovery. Include exam volumes and SQLite in backups and plan storage retention before scheduling a class. No automatic volume deletion is enabled. The admin API blocks deleting an account associated with exam attempts to preserve records.

When grading encounters an infrastructure error, the attempt stays submitted and the worker retries after the 90-second claim expires. Inspect API logs if an attempt remains in grading. Avoid changing objective identifiers or grading logic during an exam. Test capacity on the intended host before scheduling simultaneous sessions.

## Custom builder migration

Revision 05_builder adds reusable questions and nullable bank and files columns on exams. Existing exams continue using built-in objectives. Deploy the API and frontend together. Custom schedules retain snapshots when question definitions are edited.
