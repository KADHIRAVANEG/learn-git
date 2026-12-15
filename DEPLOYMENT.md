# Deployment

The application uses one Docker host, SQLite and dynamically created student containers. Read [UPGRADE.md](UPGRADE.md) before updating an existing installation.

## Initial setup

Install Docker Engine, the Compose plugin and Python 3. Allow inbound ports 80 and 443. Restrict administrative SSH access to the operators who need it. Clone the repository and create the configuration.

```sh
cp .env.example .env
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

Put the generated value in SECRET_KEY. Set ADMIN_REG_NOS to reserved administrator registration numbers, CORS_ORIGIN to the frontend HTTPS origin and COOKIE_SECURE=true when using HTTPS.

Change the site address `:80` in caddy/Caddyfile to your domain. Point DNS at the server. Caddy manages certificates and renewal. The default file serves HTTP for local testing.

```sh
docker compose build workspace-image
docker compose up -d --build
docker compose exec api python -m api.provision
docker compose ps
```

The provisioning command prompts for a reserved name and a password of at least 12 characters. Public registration cannot claim reserved names. Only Caddy publishes ports. API startup applies Alembic migrations before starting Uvicorn.

## Verification

Open the site, sign in as administrator and create a classroom. Register a student, join the classroom, open the terminal and complete an exercise. Verify password recovery and CSV export. Schedule a short test exam and verify reconnection, submission and results before scheduling a class.

API health is available at /api/health. Use `docker compose logs -f api` to inspect migration, terminal and grading errors. A successful health response does not verify the Docker daemon or terminal routing.

## Updates and rollback

Update outside active exam windows. Back up data first, retain the previous source revision and image tags, then rebuild both workspace and application images.

```sh
docker compose build workspace-image
docker compose up -d --build
docker compose logs --tail 100 api
```

Restart Caddy when its mounted configuration changes. Existing student containers continue using their original image until recreated. Keep exam images, question definitions and signing secrets stable throughout active exams. A database rollback may require restoring the matching backup along with previous images.

The GitHub deployment workflow requires EC2_HOST and EC2_SSH_KEY secrets and a checkout at ~/learn-git on the remote host. It runs after successful main-branch push CI. Review its username and paths for your server. It does not provide automatic rollback or backups.

## Persistence and backups

The Compose progress_data volume holds SQLite accounts, progress, classrooms and exam records. Separate student- volumes hold practice repositories and checkpoints. Exam volumes use an exam- prefix and remain after grading. Container removal does not remove these named volumes.

Schedule maintenance, close active exams and stop writers before taking filesystem backups. Copy the complete database volume and every student and exam volume, retain the configuration secret securely, and verify restoration on a separate host. Do not use `docker compose down --volumes` on an installation whose data must be retained. Inspect actual volume names with `docker volume ls` because the Compose project name affects service volume names.

## Capacity and operations

Practice containers have a 256 MB memory limit and half a CPU limit. Exam shells and graders each have a 192 MB limit and half a CPU limit. A student may have both practice and exam containers. Account for application services, grader bursts, persistent disk usage and image builds. Measure realistic concurrent sessions on the intended host before setting class capacity.

WEB_CONCURRENCY controls Uvicorn workers. SQLite, local volumes and Docker scheduling remain tied to one host. Multi-host scheduling, PostgreSQL and shared rate limiting are not implemented. The idle reaper removes inactive practice containers while preserving volumes. Exam expiry and grading use a separate worker and durable attempt records.

If grading fails, the attempt remains submitted and retries after its 90-second claim expires. Check API logs and Docker availability. Keep host clocks synchronized. Define a retention policy for exam volumes because automatic deletion is disabled.

See [SECURITY.md](SECURITY.md) for current access controls and isolation limits.
