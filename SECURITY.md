# Security policy

Only the latest main branch is maintained. Report vulnerabilities privately to the maintainer using the contact on the repository owner's GitHub profile. Include reproduction steps and the affected revision.

## Access and data

Signed sessions use SECRET_KEY. Authorization reloads the user from SQLite and checks a stamp derived from the password hash. Password resets invalidate existing sessions. New administrator names must be reserved in ADMIN_REG_NOS and provisioned with `docker compose exec api python -m api.provision`.

Passwords and recovery codes use Werkzeug password hashing. Recovery codes rotate after reset. Keep the replacement code because email recovery is unavailable.

Caddy authorizes practice terminals for their owner or an administrator. Exam terminals require the owner, an open attempt and an unexpired deadline. The proxy supplies a separate credential to the exam terminal service.

## Workspaces

Practice containers run as learner (UID 1000), with a private student volume at /data, CPU, memory and process limits, dropped capabilities and no-new-privileges. Exam containers use separate volumes and an independent timer. Grading stops the exam container and mounts its volume read-only in a separate container without networking.

The internal Docker network restricts outbound access but does not isolate peers from each other. Containers share the host kernel. The API has access to the host Docker socket, which gives it control over the host daemon. Deploy on a dedicated host and treat API code execution as a host compromise.

## Current limits

Practice command markers are writable by students. They support learning feedback and do not establish assessment integrity. Exam grading inspects repository state independently. Exams do not provide identity verification, browser restrictions or proctoring.

Authentication rate limits are stored in each API process and trust X-Real-IP when present. They are not a shared global limit. Use a trusted ingress and review proxy headers before public deployment. Terminal activity is recorded on authorization requests, not continuously for an established shell connection.

## Operations

Serve public installations over HTTPS, set COOKIE_SECURE=true and restrict CORS_ORIGIN. Keep the signing secret stable during active exams. Publish only Caddy's ports. Back up the database and private student and exam volumes. Checkpoints share the student's volume and do not replace independent backups. See [DEPLOYMENT.md](DEPLOYMENT.md) and [UPGRADE.md](UPGRADE.md).
