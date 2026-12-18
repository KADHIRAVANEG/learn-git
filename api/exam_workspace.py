"""Run a timed shell and inspect the stopped volume in a separate read-only container."""
import time
import io
import tarfile
import base64
import hmac
import os
from docker.errors import NotFound, APIError
from . import workspace_manager as wm

# Each objective has two independently scored criteria. Only fixed instructor checks run here.
BANK = {
    "plan": ("Commit plan.txt containing the line ready on main.", "Stage the file before committing.",
             "git cat-file -e refs/heads/main:plan.txt", "git show refs/heads/main:plan.txt | grep -qx ready"),
    "branch": ("Create a branch named review with a committed notes.txt on it.", "Switch branches before adding the note.",
               "git show-ref --verify --quiet refs/heads/review", "git cat-file -e refs/heads/review:notes.txt"),
    "release": ("Create an annotated tag named v2.0 on a commit.", "An annotated tag stores a message.",
                "git rev-parse --verify -q 'refs/tags/v2.0^{commit}'", 'test "$(git cat-file -t refs/tags/v2.0)" = tag'),
    "ignore": ("Commit .gitignore on main with a line that ignores *.tmp.", "A wildcard matches any filename stem.",
               "git cat-file -e refs/heads/main:.gitignore", "git show refs/heads/main:.gitignore | grep -Fxq '*.tmp'"),
    "history": ("Make two or more commits on main, including a subject starting with feat: .", "Check the one-line log on main.",
                'test "$(git rev-list --count refs/heads/main)" -ge 2', "git log --format=%s refs/heads/main | grep -q '^feat: .'"),
    "merge": ("Merge a branch called docs into main using a merge commit. Keep the docs branch.", "Use a non-fast-forward merge.",
              "git show-ref --verify --quiet refs/heads/docs",
              'ref=$(git rev-parse --verify refs/heads/docs) && git log --merges --format=%P refs/heads/main | grep -F " $ref"'),
}

LIMITS = dict(cap_drop=["ALL"], security_opt=["no-new-privileges"], pids_limit=96, mem_limit="192m", nano_cpus=500_000_000)


def credential(token):
    key = os.environ["SECRET_KEY"].encode()
    return "exam:" + hmac.digest(key, ("terminal/" + token).encode(), "sha256").hex()


def ensure(token, deadline, files=None):
    client = wm.client()
    name = "exam-" + token
    try:
        existing = client.containers.get(name)
        if existing.status == "running":
            return
        existing.remove(force=True)
    except NotFound:
        pass
    if files:
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode='w') as archive:
            for path, content in files.items():
                info = tarfile.TarInfo(path)
                raw = content.encode()
                info.size, info.mode = len(raw), 0o644
                archive.addfile(info, io.BytesIO(raw))
        encoded = base64.b64encode(payload.getvalue()).decode()
        client.containers.run(wm.WORKSPACE_IMAGE, ['sh', '-ec', 'echo "$1" | base64 -d > /data/template.tar', 'seed', encoded],
                              volumes={name: {'bind': '/data', 'mode': 'rw'}}, network_mode='none', remove=True, **LIMITS)
    # The shell is terminated by the container clock even during API downtime.
    command = """set -e
    left=$(( $1 - $(date +%s) ))
    [ "$left" -gt 0 ]
    mkdir -p /data/repo
    cd /data/repo
    if [ ! -d .git ]; then
      if [ -f /data/template.tar ]; then tar xf /data/template.tar; fi
      /usr/bin/git init -q -b main
      if [ -f /data/template.tar ]; then /usr/bin/git add .; /usr/bin/git commit -qm 'Exam starting files'; fi
    fi
    touch /data/.exam-ready
    exec timeout -s KILL "$left" ttyd -c "$2" -W -p 7681 bash --norc
    """
    try:
        client.containers.run(wm.WORKSPACE_IMAGE, ["sh", "-c", command, "exam", str(deadline), credential(token)],
                              name=name,
                              volumes={name: {"bind": "/data", "mode": "rw"}}, network=wm.NETWORK, init=True, detach=True, **LIMITS)
    except APIError as exc:
        if exc.status_code != 409 or client.containers.get(name).status != "running":
            raise
    for _ in range(30):
        if (client.containers.get(name).status == "running"
                and client.containers.get(name).exec_run(["test", "-f", "/data/.exam-ready"]).exit_code == 0):
            return
        time.sleep(.1)
    raise RuntimeError("Exam terminal did not start")


def grade(token, questions, bank=None):
    bank = bank or BANK
    client = wm.client()
    name = "exam-" + token
    try:
        client.containers.get(name).remove(force=True)
    except NotFound:
        pass
    client.volumes.get(name)  # Never create a blank replacement when grading.
    checks = [test for q in questions for test in bank[q][2:]]
    script = "cd /data/repo || exit 2\n" + "\n".join(
        f"if ( {test} ) >/dev/null 2>&1; then echo 1; else echo 0; fi" for test in checks)
    raw = client.containers.run(wm.WORKSPACE_IMAGE, ["timeout", "15", "sh", "-c", script],
                                network_mode="none", read_only=True, remove=True, environment={"GIT_NO_REPLACE_OBJECTS": "1"},
                                volumes={name: {"bind": "/data", "mode": "ro"}}, **LIMITS)
    values = raw.splitlines()
    if len(values) != len(checks) or any(x not in (b"0", b"1") for x in values):
        raise RuntimeError("Incomplete exam evaluation")
    return [int(a) + int(b) for a, b in zip(values[::2], values[1::2])]
