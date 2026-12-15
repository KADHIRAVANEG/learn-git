import json
from pathlib import Path
import os
from uuid import uuid4
import pytest
from api.routes.tasks import TASKS
from api import workspace_manager as wm
from api.validators import VALIDATORS


@pytest.mark.skipif(not os.getenv("COURSE_IMAGE"), reason="requires disposable Docker workspace")
def test_course():
    user = uuid4().hex
    c = wm.client().containers.run(os.environ["COURSE_IMAGE"], name=wm.container_name(user), network_mode="none",
                                   volumes=["/data"], detach=True, command=["sleep", "600"])
    try:
        def execute(cmd):
            result = c.exec_run(["bash", "-ec", cmd])
            assert result.exit_code == 0, result.output

        execute("mkdir /data/repo && git init --bare -b main /data/practice.git")
        steps = json.loads((Path(__file__).parents[2] / "tests/course.json").read_text())
        for task, (title, step) in zip(TASKS.values(), steps, strict=True):
            assert title == task["title"]
            if task["order"] > 30:
                assert not VALIDATORS[task["check"]](user, task["check_args"]), task["id"]
            execute(step)
            assert VALIDATORS[task["check"]](user, task.get("check_args", {})), task["id"]
        assert wm.checkpoint(user, "save")
        execute("echo changed > /data/repo/file.txt")
        assert wm.checkpoint(user, "restore")
        execute("grep first /data/repo/file.txt")
    finally:
        c.remove(force=True, v=True)
