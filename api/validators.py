import api.workspace_manager as workspace_manager


def run_git(reg_no, *args):
    """Run git inside the student's running container via docker exec."""
    return workspace_manager.run_git_in_container(reg_no, *args)


def check_repo_exists(reg_no, _args):
    ok, _ = run_git(reg_no, "rev-parse", "--git-dir")
    return ok


def check_has_commit(reg_no, _args):
    ok, out = run_git(reg_no, "log", "--oneline")
    return ok and len(out) > 0


def check_branch_exists(reg_no, args):
    ok, out = run_git(reg_no, "branch", "--list", args["branch"])
    return ok and args["branch"] in out


def check_current_branch_is(reg_no, args):
    ok, out = run_git(reg_no, "rev-parse", "--abbrev-ref", "HEAD")
    return ok and out == args["branch"]


def check_branch_merged_into(reg_no, args):
    ok, out = run_git(reg_no, "branch", "--merged", args["into"])
    branches = [b.strip().lstrip("* ").strip() for b in out.splitlines()]
    return ok and args["branch"] in branches


def check_stash_not_empty(reg_no, _args):
    ok, out = run_git(reg_no, "stash", "list")
    return ok and len(out) > 0


def check_rebase_onto(reg_no, args):
    branch, onto = args["branch"], args["onto"]
    ok, _ = run_git(reg_no, "rev-parse", "--verify", branch)
    if not ok:
        return False
    ok, _ = run_git(reg_no, "merge-base", "--is-ancestor", onto, branch)
    if not ok:
        return False
    ok, ahead = run_git(reg_no, "rev-list", "--count", f"{onto}..{branch}")
    if not ok or not ahead.isdigit() or int(ahead) < 1:
        return False
    ok, merges = run_git(reg_no, "log", "--merges", "--oneline", f"{onto}..{branch}")
    return ok and merges.strip() == ""


def check_tag_exists(reg_no, args):
    ok, out = run_git(reg_no, "tag", "--list", args["tag"])
    return ok and args["tag"] in out.splitlines()


def check_branch_deleted(reg_no, args):
    ok, out = run_git(reg_no, "branch", "--list", args["branch"])
    return ok and args["branch"] not in out


def check_manual_review(reg_no, _args):
    return False


VALIDATORS = {
    "repo_exists": check_repo_exists,
    "has_commit": check_has_commit,
    "branch_exists": check_branch_exists,
    "current_branch_is": check_current_branch_is,
    "branch_merged_into": check_branch_merged_into,
    "stash_not_empty": check_stash_not_empty,
    "rebase_onto": check_rebase_onto,
    "tag_exists": check_tag_exists,
    "branch_deleted": check_branch_deleted,
    "manual_review": check_manual_review,
}


def activity(user, event):
    container = workspace_manager.client().containers.get(workspace_manager.container_name(user))
    return container.exec_run(["test", "-f", f"/data/.lessons/{event}"]).exit_code == 0


def matches(user, *args):
    ok, output = run_git(user, *args)
    return ok and bool(output)


def practice(user, *args):
    return run_git(user, "-C", "practice", *args)


def cloned(user, _args):
    return (practice(user, "rev-parse", "--show-toplevel") == (True, "/data/repo/practice")
            and practice(user, "remote", "get-url", "origin") == (True, "/data/practice.git"))


def remote_task(user, pull):
    if not cloned(user, {}):
        return False
    ok, local = practice(user, "rev-parse", "--verify", "refs/heads/main")
    remote = ("--git-dir=/data/practice.git",)
    if not ok or practice(user, *remote, "rev-parse", "refs/heads/main") != (True, local):
        return False
    marker = "refs/lessons/teammate"
    exists, teammate = practice(user, *remote, "rev-parse", "--verify", marker)
    if pull:
        return exists and practice(user, "merge-base", "--is-ancestor", teammate, local)[0]
    if exists:
        return True
    ok, tree = practice(user, *remote, "rev-parse", "main^{tree}")
    if not ok:
        return False
    ok, commit = practice(user, *remote, "-c", "user.name=Teammate", "commit-tree", tree, "-p", local, "-m", "Team checkpoint")
    return (ok and practice(user, *remote, "update-ref", "refs/heads/main", commit, local)[0]
            and practice(user, *remote, "update-ref", marker, commit)[0])


def has_two(user, _args):
    ok, count = run_git(user, "rev-list", "--count", "HEAD")
    return ok and count.isdigit() and int(count) >= 2


def renamed(user, args):
    ok, log = run_git(user, "reflog", "show", "--format=%gs", args["new_name"])
    return ok and f"renamed refs/heads/old-name to refs/heads/{args['new_name']}" in log


VALIDATORS.update({
    "has_two_commits": has_two,
    "status": lambda u, a: activity(u, "status") and matches(u, "diff", "--name-only"),
    "is_ignored": lambda u, a: matches(u, "check-ignore", "--", a["file"]),
    "log_oneline": lambda u, a: activity(u, "log"),
    "diff_staged": lambda u, a: activity(u, "diff") and matches(u, "diff", "--cached", "--name-only"),
    "show_commit": lambda u, a: activity(u, "show"),
    "amend_commit": lambda u, a: activity(u, "amend"),
    "stash_popped": lambda u, a: activity(u, "pop") and matches(u, "status", "--porcelain"),
    "branch_renamed": renamed,
    "multi_tag": lambda u, a: len(run_git(u, "tag")[1].splitlines()) >= a["min_count"],
    "blame": lambda u, a: activity(u, "blame"),
    "shortlog": lambda u, a: activity(u, "shortlog"),
    "revert_commit": lambda u, a: activity(u, "revert"),
    "cherry_picked": lambda u, a: activity(u, "cherry-pick") and check_current_branch_is(u, {"branch": a["target"]}),
    "reset_hard": lambda u, a: activity(u, "reset"),
    "interactive_rebase": lambda u, a: activity(u, "interactive"),
    "commit_with_message": lambda u, a: run_git(u, "log", "-1", "--format=%s")[1].startswith(a["message"]),
    "has_remote": cloned,
    "pushed": lambda u, a: remote_task(u, False),
    "pulled": lambda u, a: remote_task(u, True),
    "conflict_resolved": lambda u, a: (practice(u, "ls-files", "-u") == (True, "")
                                       and practice(u, "rev-parse", "--verify", "HEAD^2")[0]),
})


def release_lab(user, options):
    ok, output = run_git(user, "-C", "lab", *options["args"])
    if not ok:
        return False
    expected = options["expect"]
    if expected.startswith("!"):
        return expected[1:] not in output
    if options["args"][0] in ("diff", "worktree", "stash") and expected:
        return expected in output
    return output == expected


VALIDATORS["release_lab"] = release_lab
