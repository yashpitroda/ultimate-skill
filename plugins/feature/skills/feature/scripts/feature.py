#!/usr/bin/env python3
"""The workflow engine behind /feature. Scripts decide; agents only do the work.

State lives in docs/features/<id>/state.json on branch feature/<id>.
Every step is: next() -> run/deploy/gate -> save. Nothing is kept in memory, so
a crash or a repeated event just repeats the unfinished step. Standard library only.
"""
import argparse
import contextlib
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: no lock, so do not run two commands at once there.
    fcntl = None

SKILL = Path(__file__).resolve().parent.parent
CONFIG = ".claude/feature.json"
ITEMS = "docs/features"
MODELS = ["haiku", "sonnet", "opus"]
MAX_ROUNDS = 3
READ = "Read,Glob,Grep,Write"
CODE = "Read,Glob,Grep,Write,Edit,Bash"

# name: (model, max turns, max dollars, tools, files it may write; "" prefix = item folder)
RUNS = {
    "product-write": ("sonnet", 80, 3, READ, ["requirements.md", "stories.json"]),
    "product-check": ("sonnet", 25, 1, READ, ["product-review.json"]),
    "architecture-feasibility": ("sonnet", 25, 1, READ, ["feasibility.json"]),
    "design-brief": ("sonnet", 80, 3, READ, ["flows.md", "design-brief.md", "screens.json"]),
    "design-check": ("sonnet", 25, 1, READ, ["design-review.json"]),
    "architecture-plan": ("opus", 60, 5, READ + ",Edit", ["plan.json", "threat-model.md", "api-contract.yaml", "/docs/architecture.md"]),
    "architecture-check": ("sonnet", 25, 1, READ, ["plan-review.json"]),
    "development-build": ("sonnet", 80, 3, CODE, ["/**"]),
    "development-review": ("sonnet", 25, 1, READ + ",Bash(git diff *),Bash(git log *)", ["review.json"]),
    "development-security": ("opus", 40, 3, READ + ",Bash(git diff *),Bash(git log *)", ["security.json"]),
    "qa-cases": ("sonnet", 80, 3, READ, ["cases.json"]),
    "qa-test": ("sonnet", 80, 3, "Read,Glob,Grep,Write,Edit,Bash(curl *),Bash(npx playwright *)", ["report.json", "evidence/**", "tests/**"]),
    "release-final-review": ("opus", 60, 5, "Read,Glob,Grep,Write,Bash(curl *),Bash(npx playwright *)", ["final-review.json"]),
}
# QA and Release run in a folder holding only these, so they cannot read the code.
ISOLATED = {
    "qa-cases": ["requirements.md", "stories.json", "screens", "screens.json"],
    "qa-test": ["requirements.md", "stories.json", "cases.json", "screens", "api-contract.yaml", "tests"],
    "release-final-review": ["requirements.md", "stories.json", "cases.json", "screens", "report.json", "evidence"],
}
STEPS = {
    "fix": ["development-build", "development-review", "merge", "test", "deploy-int", "qa-test", "gate4", "release", "watch"],
    "small": ["product-write", "gate1", "qa-cases", "development-build", "development-review",
              "merge", "test", "deploy-int", "qa-test", "gate4", "release", "watch"],
    "full": ["product-write", "product-check", "gate1", "architecture-feasibility", "design-brief",
             "screens", "design-check", "gate2", "architecture-plan", "architecture-check", "qa-cases",
             "gate3", "development-build", "development-review", "development-security", "merge", "test", "deploy-int",
             "qa-test", "release-final-review", "gate4", "release", "watch"],
}
GATES = {
    "gate1": ("Scope", ["requirements.md", "stories.json"]),
    "gate2": ("Design", ["feasibility.json", "flows.md", "screens.json", "screens", "usability.md"]),
    "gate3": ("Plan", ["plan.json", "threat-model.md", "api-contract.yaml", "cases.json"]),
    "gate4": ("Release", ["report.json"]),
}
SENSITIVE = ["auth", "permissions", "payments", "personal-data", "data-format", "api", "external-service"]
# Runs whose only output is {"verdict": "pass" | "fail", "findings": [...]}.
VERDICTS = ["product-check", "design-check", "architecture-check", "development-review",
            "development-security", "release-final-review"]
# A failed check sends the item back to whoever wrote the thing.
WRITER = {"product-check": "product-write", "design-check": "screens", "architecture-check": "architecture-plan",
          "development-review": "development-build", "development-security": "development-build",
          "release-final-review": "development-build"}
DEFECTS = {"implementation": "development-build", "security": "development-build",
           "architecture": "architecture-plan", "requirement": "product-write", "design": "screens",
           "test": "qa-cases", "environment": "deploy-int", "external": "deploy-int"}
# Which unattended job may carry out each kind of step. Each job holds only its own secrets.
PHASES = {"plan": ("gate", "skip", "screens", "merge"), "int": ("deploy-int",), "prod": ("release", "watch")}
REQUIRED = ["test", "deploy_int", "rollback_int", "deploy_prod", "smoke", "rollback"]
# Seconds before each re-check of a failed health command: one network drop must not undo a release.
HEALTH_WAITS = (30, 90)


class Stop(Exception):
    """A clear message for the user; no traceback."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def git(*args, check=True):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode:
        raise Stop("git {} failed: {}".format(" ".join(args), result.stderr.strip()))
    return result.stdout.strip()


@contextlib.contextmanager
def lock():
    """One command at a time per checkout: a run switches branches and resets the tree."""
    with open(git("rev-parse", "--git-path", "feature.lock"), "w") as handle:
        if fcntl:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stop("another feature command is running in this checkout; wait for it to finish")
        yield


def keep(patch, name):
    """Save discarded changes under .git, because the user may have edited a file during the run."""
    if patch:
        folder = Path(git("rev-parse", "--git-path", "feature-discarded"))
        folder.mkdir(exist_ok=True)
        file = folder / "{}-{}.patch".format(name, now().strftime("%Y%m%dT%H%M%S"))
        file.write_bytes(patch)
        print("discarded changes are kept in {}".format(file), flush=True)


def fetch_main(main):
    """Origin's main when there is one, so nobody else's pushed work is left out of a release."""
    if "origin" not in git("remote").split():
        return main
    git("fetch", "-q", "origin", main)
    return "origin/" + main


def config():
    """Read from the main branch, so a feature branch cannot change the commands that deploy it."""
    local = Path(CONFIG)
    main = "main"
    if local.exists():
        main = json.loads(local.read_text()).get("main", "main")
    for ref in ("origin/" + main, main):
        text = git("show", "{}:{}".format(ref, CONFIG), check=False)
        if text:
            break
    else:
        raise Stop("{} is not committed on {}. Run /feature setup.".format(CONFIG, main))
    data = json.loads(text)
    data.setdefault("main", "main")
    data.setdefault("gates", "chat")
    data.setdefault("commands", {})
    return data


def item_dir(item):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", item):
        raise Stop("bad feature id: " + item)
    return Path(ITEMS) / item


def remote_mode():
    return config()["gates"] == "pr" and bool(git("remote", check=False))


def load(item):
    branch = "feature/" + item
    if git("branch", "--show-current") != branch:
        if git("status", "--porcelain"):
            raise Stop("uncommitted changes; commit or stash them before switching to " + branch)
        git("switch", "-q", branch)
    if remote_mode() and git("rev-parse", "--verify", "-q", "origin/" + branch, check=False):
        git("merge", "-q", "--ff-only", "origin/" + branch)
    return json.loads((item_dir(item) / "state.json").read_text())


def save(state, message):
    folder = item_dir(state["id"])
    (folder / "state.json").write_text(json.dumps(state, indent=2) + "\n")
    git("add", "-A", str(folder))
    if git("diff", "--cached", "--name-only"):
        git("commit", "-q", "-m", "chore({}): {}".format(state["id"], message))
        if os.environ.get("CI") or remote_mode():
            git("push", "-q", "-u", "origin", "HEAD")


def items():
    """Every item on every feature branch, local or remote, newest state wins."""
    found = {}
    remote = remote_mode()
    if remote:
        git("fetch", "-q", "origin")
    refs = git("for-each-ref", "--format=%(refname:short)", "refs/heads/feature", "refs/remotes/origin/feature").split()
    # The last one read wins: origin when GitHub drives, the local branch otherwise.
    for ref in sorted(refs, key=lambda r: r.startswith("origin/") == remote):
        item = ref.split("feature/", 1)[1]
        text = git("show", "{}:{}/{}/state.json".format(ref, ITEMS, item), check=False)
        if text:
            found[item] = json.loads(text)
    return found


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("{}: {}".format(path.name, error))


def fingerprint(folder, names):
    prints = {}
    for name in names:
        path = folder / name
        files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
        for file in files:
            if file.is_file():
                prints[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return prints


# --- paths and routing -------------------------------------------------------

def choose_path(size, sensitive, asked=None):
    """The rules give the shortest path allowed; the user may only ask for a longer one."""
    unknown = set(sensitive) - set(SENSITIVE)
    if unknown:
        raise Stop("unknown sensitive areas: {}. Use: {}".format(", ".join(unknown), ", ".join(SENSITIVE)))
    allowed = "full" if sensitive else {"bug": "fix", "small": "small", "large": "full"}[size]
    order = ["fix", "small", "full"]
    return order[max(order.index(allowed), order.index(asked or allowed))]


def tasks(folder, path):
    if path != "full" or not (folder / "plan.json").exists():
        return [{"id": "T-001", "difficulty": "normal"}]
    return read_json(folder / "plan.json")["tasks"]


def current_task(state):
    """The next task not yet built and reviewed. A changed task counts as not done."""
    if state.get("fixing"):
        return {"id": "FIX", "difficulty": "normal"}
    for task in tasks(item_dir(state["id"]), state["path"]):
        if state["tasks_done"].get(task["id"]) != task_print(task):
            return task
    return None


def task_print(task):
    return hashlib.sha256(json.dumps(task, sort_keys=True).encode()).hexdigest()


def goto(state, step):
    """Move to a step. Moving back drops every approval at or after it."""
    steps = STEPS[state["path"]]
    if step not in steps:  # short paths have no design or plan step
        step = "product-write" if "product-write" in steps and step in ("screens", "qa-cases") else "development-build"
    if step == "screens":
        state["screens_before"] = fingerprint(item_dir(state["id"]), ["screens"])
    if state["path"] == "small" and steps.index(step) <= steps.index("gate1"):
        state["tasks_done"] = {}  # its one task has no text of its own, so new requirements must rebuild it
    for gate in list(state["approvals"]):
        if gate in steps and steps.index(gate) >= steps.index(step):
            del state["approvals"][gate]
    state["step"] = step


def advance(state):
    steps = STEPS[state["path"]]
    index = steps.index(state["step"]) + 1
    if index == len(steps):
        state["status"] = "done"
    else:
        state["step"] = steps[index]


def changed_approval(state):
    """A file edited after approval reopens its gate and everything after it."""
    folder = item_dir(state["id"])
    for gate, record in state["approvals"].items():
        if gate != "gate4" and fingerprint(folder, GATES[gate][1]) != record["files"]:
            return gate
    return None


def int_owner(others, item):
    for other, state in others.items():
        if other != item and state.get("holds_int") and state["status"] == "active":
            return other
    return None


def next_action(state, others=None):
    """(kind, detail). Pure apart from reading the item folder."""
    if state["status"] != "active":
        return state["status"], state.get("blocked_reason", "")
    if state.get("paused"):
        return "wait", "paused"
    reopened = changed_approval(state)
    if reopened and STEPS[state["path"]].index(state["step"]) > STEPS[state["path"]].index(reopened):
        goto(state, reopened)
    step = state["step"]
    if step.startswith("gate"):
        return "gate", step
    if step in ("screens", "design-check") and not read_json(item_dir(state["id"]) / "screens.json"):
        return "skip", "no screens change"
    if step == "screens":
        return "screens", ""
    if step == "merge":
        owner = int_owner(others or {}, state["id"])
        return ("wait", "int is held by " + owner) if owner else ("merge", "")
    if step == "watch":
        # A rollback undoes the newest release, so only that one may answer for prod.
        for other, released in (others or {}).items():
            if (other != state["id"] and released["step"] == "watch" and released["status"] == "active"
                    and not released.get("paused") and released.get("released", "") > state.get("released", "")):
                return "wait", "watching the newer release " + other
    if step == "development-build" and current_task(state) is None:
        return "skip", "nothing left to build"
    if step in ("deploy-int", "release", "watch"):
        return step, ""
    return "run", step


# --- checks ------------------------------------------------------------------

def need(condition, message, problems):
    if not condition:
        problems.append(message)


def check_stories(folder):
    problems = []
    stories = read_json(folder / "stories.json")
    ids = [c["id"] for s in stories for c in s.get("criteria", [])]
    need(stories, "stories.json has no stories", problems)
    for story in stories:
        need(story.get("criteria"), "{} has no criteria".format(story.get("id")), problems)
    need(len(ids) == len(set(ids)), "criterion IDs repeat", problems)
    return problems


def criteria(folder):
    return {c["id"]: c for s in read_json(folder / "stories.json") for c in s["criteria"]}


def check_cases(folder):
    problems = []
    cases = read_json(folder / "cases.json")
    wanted = criteria(folder)
    for case in cases:
        need(case.get("level") in ("unit", "api", "browser"), "{}: bad level".format(case.get("id")), problems)
        need(case.get("criterion") in wanted, "{}: unknown criterion".format(case.get("id")), problems)
    for key, criterion in wanted.items():
        levels = [c["level"] for c in cases if c.get("criterion") == key]
        need(levels, "{} has no test case".format(key), problems)
        if criterion.get("must", True):
            need(set(levels) - {"unit"}, "{} is a must-have and needs an api or browser case".format(key), problems)
    return problems


def check_plan(folder):
    problems = []
    plan = read_json(folder / "plan.json")["tasks"]
    depends = {t["id"]: t.get("depends", []) for t in plan}
    need(len(depends) == len(plan), "task IDs repeat", problems)
    for key in criteria(folder):
        need(any(key in t.get("criteria", []) for t in plan), "no task covers " + key, problems)
    for task in plan:
        need(task.get("difficulty") in ("simple", "normal", "hard"), task["id"] + ": bad difficulty", problems)
    done = set()
    for key, wanted in depends.items():  # tasks are built in the order listed
        need(set(wanted) <= done, key + " depends on a task that is not listed before it", problems)
        done.add(key)
    return problems


def check_screens(folder):
    problems = []
    for screen in read_json(folder / "screens.json"):
        for name in screen["states"]:
            pattern = "{}-{}.*".format(screen["id"], name)
            need(list((folder / "screens").glob(pattern)), "missing screens/" + pattern, problems)
    return problems


def screen_problems(state):
    folder = item_dir(state["id"])
    problems = check_screens(folder)
    before = state.get("screens_before")
    if before and fingerprint(folder, ["screens"]) == before:
        problems.append("no screen file has changed since it was sent back")
    return problems


def check_brief(folder):
    screens = read_json(folder / "screens.json")
    return [] if all(s.get("id") and s.get("states") for s in screens) else ["each screen needs an id and states"]


def check_verdict(path):
    data = read_json(path)
    return [] if data.get("verdict") in ("pass", "fail") else [path.name + ": verdict must be pass or fail"]


def check_report(folder, commit):
    problems = []
    report = read_json(folder / "report.json")
    named = str(report.get("commit") or "")
    need(len(named) >= 7 and commit.startswith(named),
         "report.json names commit {!r}, but {} is under test".format(named, commit), problems)
    rows = {r.get("case"): r for r in report["results"]}
    for case in read_json(folder / "cases.json"):
        if case["level"] == "unit":
            continue
        row = rows.get(case["id"])
        need(row and row.get("result") in ("pass", "fail", "not_tested"), case["id"] + " has no result", problems)
        if row and row.get("result") == "pass":
            need((folder / row.get("evidence", "?")).is_file(), case["id"] + " passed without evidence", problems)
    return problems


def check_output(run, folder, commit=""):
    checks = {
        "product-write": lambda: check_stories(folder),
        "design-brief": lambda: check_brief(folder),
        "architecture-plan": lambda: check_plan(folder),
        "qa-cases": lambda: check_cases(folder),
        "qa-test": lambda: check_report(folder, commit),
    }
    try:
        if run in checks:
            return checks[run]()
        name = RUNS[run][4][0]
        if name.startswith("/"):
            return []
        if run in VERDICTS:
            return check_verdict(folder / name)
        read_json(folder / name)
        return []
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        return ["wrong structure: {}".format(error)]


# --- running agents -------------------------------------------------------------

def model_for(run, state):
    model = RUNS[run][0]
    task = current_task(state) if run == "development-build" else None
    if task:
        model = {"simple": "haiku", "normal": "sonnet", "hard": "opus"}[task["difficulty"]]
        if model == "haiku" and state["sensitive"]:
            model = "sonnet"
    # Two tries on the assigned model, then one on the next one up.
    failed = state["rounds"].get(run, 0)
    if run == "development-build":
        failed += state["rounds"].get("development-review", 0)
    if failed >= 2:
        model = MODELS[min(MODELS.index(model) + 1, 2)]
    return model


def allowed(path, run, folder, extra_protected=()):
    """Is this changed file one the run may write?"""
    item = folder.as_posix() + "/"
    for pattern in RUNS[run][4]:
        if pattern == "/**":
            protected = [".github/*", ".claude/*", "ops/*", ITEMS + "/*", *extra_protected]
            if not any(fnmatch.fnmatch(path, p) for p in protected):
                return True
        elif pattern.startswith("/"):
            if path == pattern[1:]:
                return True
        elif fnmatch.fnmatch(path, item + pattern):
            return True
    return False


def prompt_for(run, state, folder):
    text = (SKILL / "references" / (run + ".md")).read_text()
    facts = {
        "Feature folder": folder.as_posix(),
        "Request": state["request"],
        "Base branch": config()["main"],
        "Commit under test": state.get("tested_commit", ""),
        "int address": config().get("int_url", ""),
        "Test command": config()["commands"].get("test", ""),
    }
    if run == "development-build":
        facts["Task"] = json.dumps(current_task(state))
    if state.get("feedback"):
        facts["Fix these first"] = state["feedback"]
    return text + "\n## This run\n\n" + "\n".join("- {}: {}".format(k, v) for k, v in facts.items() if v) + "\n"


def clean_env():
    """Agents and project commands never get the GitHub token."""
    return {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}


def claude(prompt, model, turns, dollars, tools, cwd):
    """One agent with an empty context. Returns (ok, cost, message)."""
    command = [os.environ.get("FEATURE_CLAUDE", "claude"), "-p", "--model", model,
               "--max-turns", str(turns), "--max-budget-usd", str(dollars),
               "--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "dontAsk",
               "--allowedTools", tools, "--no-session-persistence", "--output-format", "json"]
    env = clean_env()
    # A crash hides what the agent spent, so its whole limit is counted.
    unknown = " Its cost is unknown, so its ${} limit was counted.".format(dollars)
    try:
        done = subprocess.run(command, input=prompt, cwd=cwd, env=env, capture_output=True, text=True, timeout=3600)
    except subprocess.TimeoutExpired:
        return False, dollars, "The agent timed out after 60 minutes." + unknown
    except OSError as error:
        return False, 0, "The agent could not start: {}".format(error)
    try:
        data = json.loads(done.stdout)
    except ValueError:
        return False, dollars, "The agent crashed with exit code {}.{}\n{}".format(
            done.returncode, unknown, (done.stderr.strip() or done.stdout.strip())[-1000:])
    message = data.get("result") or data.get("subtype") or ""
    return not data.get("is_error"), data.get("total_cost_usd", 0), str(message)[:2000]


def run_agent(state, out):
    """Run the current step's agent and leave its changes in out/ as a patch."""
    run = state["step"]
    folder = item_dir(state["id"])
    if git("status", "--porcelain"):
        raise Stop("uncommitted changes; a run needs a clean tree")
    out.mkdir(parents=True, exist_ok=True)
    result = {"run": run, "base": git("rev-parse", "HEAD"), "cost": 0, "ok": True, "message": ""}
    tests = config()["commands"].get("test")
    if run == "development-review" and tests:
        # Do not pay for a reviewer while the tests fail.
        passed, log = shell(tests)
        discard(state)
        if not passed:
            result.update(ok=True, tests_failed=log)
            (out / "result.json").write_text(json.dumps(result))
            (out / "patch").write_text("")
            return result
    if run == "test":
        done = shell(tests)
        result.update(passed=done[0], log=done[1])
        discard(state)
        (out / "result.json").write_text(json.dumps(result))
        (out / "patch").write_text("")
        return result
    model, turns, dollars, tools = model_for(run, state), *RUNS[run][1:4]
    if run in ("qa-test", "release-final-review"):
        # A CLI or library has no URL; the project names what QA may run to reach it.
        tools = ",".join([tools, *config().get("qa_tools", [])])
    if run in ISOLATED:
        # Without an allow rule, file tools work only inside the working folder.
        tools = tools.replace("Read,Glob,Grep,", "")
    prompt = prompt_for(run, state, folder)
    earlier = earlier_output(run, folder)
    if run in ISOLATED:
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / folder).mkdir(parents=True)
            for name in ISOLATED[run]:
                source = folder / name
                if source.is_dir():
                    shutil.copytree(source, work / folder / name)
                elif source.exists():
                    shutil.copy(source, work / folder / name)
            result["ok"], result["cost"], result["message"] = claude(prompt, model, turns, dollars, tools, work)
            same_branch(state)
            for file in (work / folder).rglob("*"):
                relative = file.relative_to(work).as_posix()
                if file.is_file() and not file.is_symlink() and allowed(relative, run, folder):
                    Path(relative).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(file, relative)
    else:
        result["ok"], result["cost"], result["message"] = claude(prompt, model, turns, dollars, tools, ".")
    same_branch(state)
    for file, written in earlier.items():
        if file.exists() and file.stat().st_mtime_ns == written:
            file.unlink()
    result["model"] = model
    git("add", "-A")
    patch = subprocess.run(["git", "diff", "--cached", "--binary", "--no-renames", result["base"]],
                           capture_output=True, check=True).stdout
    (out / "patch").write_bytes(patch)
    (out / "result.json").write_text(json.dumps(result))
    git("reset", "-q", "--hard", result["base"])
    return result


def earlier_output(run, folder):
    """What an earlier round of this check left. Unless rewritten, it proves nothing about this round."""
    files = []
    if run in VERDICTS:
        files = [folder / RUNS[run][4][0]]
    elif run == "qa-test":
        files = [folder / "report.json", *(folder / "evidence").rglob("*")]
    # unit.txt is this round's test log, written by the engine.
    return {f: f.stat().st_mtime_ns for f in files if f.is_file() and f != folder / "evidence/unit.txt"}


def same_branch(state):
    """Resetting any other branch would destroy its commits."""
    if git("branch", "--show-current") != "feature/" + state["id"]:
        raise Stop("the branch was switched during the run. Nothing was discarded; check `git status`.")


def discard(state):
    """Clear what a test run left in a tree that was clean before it."""
    same_branch(state)
    git("add", "-A")
    keep(subprocess.run(["git", "diff", "--cached", "--binary"], capture_output=True, check=True).stdout,
         state["id"] + "-test")
    git("reset", "-q", "--hard")


def shell(value):
    try:
        done = subprocess.run(value, shell=True, env=clean_env(), capture_output=True, text=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return False, "timed out after 30 minutes: " + value
    return done.returncode == 0, (done.stdout + done.stderr)[-3000:]


def fail(state, run, reason, back=None):
    """Count a failed round and send the item back, or block it."""
    state["rounds"][run] = state["rounds"].get(run, 0) + 1
    if state["rounds"][run] >= MAX_ROUNDS:
        block(state, "{} failed {} times. Last problem: {}".format(run, MAX_ROUNDS, reason))
        return
    state["feedback"] = reason[:4000]
    if back:
        goto(state, back)


def block(state, reason):
    state.update(status="blocked", blocked_reason=reason, holds_int=False)


def apply_run(state, out):
    """Check what the run changed before any of it is kept, then decide where to go."""
    result = json.loads((out / "result.json").read_text())
    run, folder = result["run"], item_dir(state["id"])
    patch = out / "patch"
    name = "{}-{}".format(state["id"], run)
    if run != state["step"] or result["base"] != git("rev-parse", "HEAD"):
        keep(patch.read_bytes(), name)
        return "stale result ignored"
    state["picks"] = {}
    if run == "test":
        if not result["passed"]:
            state["fixing"] = True
            fail(state, "test", "Tests fail after merging main:\n" + result["log"], "development-build")
            return "tests failed"
        evidence = folder / "evidence"
        evidence.mkdir(exist_ok=True)
        (evidence / "unit.txt").write_text(result["log"])
        state["tested_commit"] = result["base"]
        advance(state)
        return "tests passed"
    state["cost"].append({"run": run, "model": result.get("model", ""), "usd": result["cost"]})
    if "tests_failed" in result:
        fail(state, run, "Tests fail:\n" + result["tests_failed"], "development-build")
        return "tests failed"
    if not result["ok"]:
        keep(patch.read_bytes(), name)
        findings = state["feedback"]
        fail(state, run, result["message"])
        state["feedback"] = findings  # the next try still has to fix these, not the crash
        return "agent failed: " + result["message"]
    if patch.stat().st_size:
        # --no-renames keeps one path per line; a symlink could point a later write anywhere.
        names = git("apply", "--numstat", str(patch.resolve())).splitlines()
        paths = [line.split("\t", 2)[2] for line in names]
        bad = [p for p in paths if not allowed(p, run, folder, config().get("protected", []))]
        if bad or re.search(rb"^new (file )?mode 120000", patch.read_bytes(), re.M):
            keep(patch.read_bytes(), name)
            fail(state, run, "Changed files it may not write: " + ", ".join(bad or ["a symlink"]))
            return "patch rejected"
        git("apply", "--index", "--whitespace=nowarn", str(patch.resolve()))
    problems = check_output(run, folder, state.get("tested_commit", ""))
    if problems:
        keep(patch.read_bytes(), name)
        git("reset", "-q", "--hard", "HEAD")
        fail(state, run, "Output is invalid: " + "; ".join(problems[:10]))
        return "output invalid"
    if git("diff", "--cached", "--name-only"):
        git("commit", "-q", "-m", "feat({}): {}".format(state["id"], run))
    elif run == "development-build" and (state["fixing"] or not git(
            "diff", "--name-only", config()["main"] + "...HEAD", "--", ".", ":!" + ITEMS)):
        # An earlier task may already cover this one; the review judges that. A fix must change something.
        fail(state, run, "The build changed nothing. " + result["message"])
        return "nothing built"
    route_result(state, run, folder)
    return run + " done"


def route_result(state, run, folder):
    state["feedback"] = ""
    if run in VERDICTS:
        verdict = read_json(folder / RUNS[run][4][0])
        if verdict["verdict"] == "fail":
            if run == "release-final-review" and verdict.get("about") == "evidence":
                # The code may be fine; only QA can redo evidence.
                fail(state, run, "\n".join(map(str, verdict.get("findings", []))), "qa-test")
                return
            if run in ("development-security", "release-final-review"):
                state["fixing"] = True
            fail(state, run, "\n".join(map(str, verdict.get("findings", []))), WRITER[run])
            return
    if run == "development-review":
        task = current_task(state)
        if task and task["id"] != "FIX":
            state["tasks_done"][task["id"]] = task_print(task)
        state["fixing"] = False
        state["rounds"].pop("development-build", None)
        state["rounds"].pop(run, None)
        if current_task(state):
            state["step"] = "development-build"
            return
        upgrade_path(state)
        if state["step"] != run:
            return
    if run == "qa-test":
        return route_report(state, folder)
    advance(state)


def upgrade_path(state):
    """A short item that touched a sensitive file moves to Full."""
    patterns = config().get("sensitive_paths", [])
    if state["path"] == "full" or not patterns:
        return
    changed = git("diff", "--name-only", config()["main"] + "...HEAD").splitlines()
    hit = [f for f in changed if any(fnmatch.fnmatch(f.lower(), p.lower()) for p in patterns)]
    if hit:
        state.update(path="full", step="product-write", approvals={}, sensitive=state["sensitive"] + ["data-format"],
                     feedback="Now on the Full path: these sensitive files changed: " + ", ".join(hit))


def route_report(state, folder):
    levels = {c["id"]: c["level"] for c in read_json(folder / "cases.json")}
    bad = [r for r in read_json(folder / "report.json")["results"]
           if r.get("result") != "pass" and levels.get(r.get("case")) != "unit"]
    missing = []
    for case, level in levels.items():
        if level == "unit" and not git("grep", "-l", "-F", case, "--", ".", ":!" + ITEMS, check=False):
            missing.append({"case": case, "defect": "implementation", "detail": "no test names " + case})
    bad += missing
    if not bad:
        state["fixing"] = False
        advance(state)
        return
    # Earliest cause first: a wrong requirement makes the other failures noise.
    order = ["requirement", "design", "architecture", "test", "security", "implementation", "external", "environment"]
    kind = min((r.get("defect") if r.get("defect") in order else "implementation" for r in bad), key=order.index)
    fail(state, "qa-test", "\n".join("{}: {}".format(r.get("case"), r.get("detail", kind)) for r in bad), DEFECTS[kind])
    # Read after fail(): the short paths send most defects to the builder.
    state["fixing"] = state["step"] == "development-build"


# --- gates, deploys, release ------------------------------------------------------

def summary(state):
    folder = item_dir(state["id"])
    gate = state["step"]
    lines = ["# {}: ready for Gate {}, {}".format(state["id"], gate[-1], GATES[gate][0]), "",
             "Request: " + state["request"], "Path: {}".format(state["path"]), ""]
    if (folder / "stories.json").exists():
        lines += ["## Criteria", ""] + ["- {}: {}".format(k, c.get("text", "")) for k, c in criteria(folder).items()] + [""]
    if gate == "gate2" and not (folder / "usability.md").exists():
        lines += ["**No usability evidence recorded** (usability.md is missing).", ""]
    if gate == "gate4":
        report = read_json(folder / "report.json")
        lines += ["## Results on int ({})".format(state.get("tested_commit", "")[:8]), ""]
        lines += ["- {}: {}".format(r.get("case"), r.get("result")) for r in report["results"]]
        lines += ["", "## Code changed", "", git("diff", "--stat", config()["main"] + "...HEAD", "--", ".", ":!" + ITEMS)]
        rehearsed = state.get("rehearsed_commit") == state.get("tested_commit")
        lines += ["", "Rollback rehearsed on int: " + ("yes" if rehearsed else "**NO**")]
        lines += ["", "int: " + config().get("int_url", ""),
                  "Approving runs: " + config()["commands"].get("deploy_prod", "")]
        if not config()["commands"].get("health"):
            lines.append("No health command is configured, so nothing will monitor this release.")
    lines += ["", "Files: " + folder.as_posix(),
              "Cost so far: ${:.2f}".format(sum(c["usd"] for c in state["cost"]))]
    return "\n".join(lines)


def approve(state):
    gate = state["step"]
    if not gate.startswith("gate"):
        raise Stop("{} is at {}, not at a gate".format(state["id"], gate))
    if gate == "gate4":
        if git("diff", "--name-only", state["tested_commit"], "HEAD", "--", ".", ":!" + ITEMS):
            goto(state, "merge")
            save(state, "code changed after test")
            raise Stop("The code changed after testing, so it will be tested again.")
    state["approvals"][gate] = {"files": fingerprint(item_dir(state["id"]), GATES[gate][1]),
                                "date": now().isoformat()}
    state["feedback"] = ""
    advance(state)


def request_changes(state, text):
    gate = state["step"]
    back = {"gate1": "product-write", "gate2": "screens", "gate3": "architecture-plan", "gate4": "development-build"}
    if gate not in back:
        # A change of mind between gates restarts from the first step, so every approval is redone.
        if state["path"] == "fix":
            state["path"] = "small"
        state["request"] += "\nAlso: " + text
        state.update(fixing=False, feedback="The user added: " + text, approvals={}, tasks_done={},
                     step=STEPS[state["path"]][0])
        return
    if gate == "gate3":
        state["request"] += "\nAlso: " + text  # QA writes its cases after the planner has used up the feedback
    state["fixing"] = gate == "gate4"
    state["feedback"] = "The user asked for changes: " + text
    goto(state, back[gate])


def command(name, *, required=True):
    value = config()["commands"].get(name)
    if not value:
        if required:
            raise Stop("no `{}` command in {}; it is needed here. Nothing was run.".format(name, CONFIG))
        return True, ""
    return shell(value)


def merge_main(state):
    missing = [n for n in REQUIRED if not config()["commands"].get(n)]
    if missing:
        block(state, "Built and reviewed, but cannot release: no {} command.".format(", ".join(missing)))
        return
    main = config()["main"]
    for ref in (main, fetch_main(main)):  # a chat release may not be pushed yet, so local main counts too
        if subprocess.run(["git", "merge", "--no-edit", "-q", ref], capture_output=True).returncode:
            git("merge", "--abort", check=False)
            block(state, "Merge conflict with {}. Resolve it on feature/{}.".format(ref, state["id"]))
            return
    state["holds_int"] = True
    advance(state)


def deploy_int(state):
    """Deploy, rehearse the rollback, deploy again: QA then tests what a rehearsed rollback left behind."""
    for name in ("deploy_int", "rollback_int", "deploy_int"):
        ok, log = command(name)
        if not ok and name == "rollback_int":
            # Trying again would roll back to the build just deployed, which proves nothing.
            block(state, "The rollback rehearsal on int failed. Fix `rollback_int` and put the previous build "
                         "back on int before a retry.\n" + log)
            return
        if not ok:
            fail(state, "deploy-int", "int deploy failed:\n" + log)
            return
    state["rehearsed_commit"] = state["tested_commit"]
    advance(state)


def release(state):
    """Only reachable after Gate 4. Prod gets main, and only if main equals what was tested."""
    if "gate4" not in state["approvals"]:
        goto(state, "gate4")
        return
    cfg = config()
    main = cfg["main"]
    branch = git("branch", "--show-current")
    upstream = fetch_main(main)
    chat = cfg["gates"] == "chat"
    target = "HEAD" if chat else upstream
    if (git("diff", "--name-only", state["tested_commit"], target, "--", ".", ":!" + ITEMS)
            or chat and git("diff", "--name-only", "HEAD..." + upstream, "--", ".", ":!" + ITEMS)):
        state["feedback"] = "What would be released differs from what was tested, so it is tested again."
        goto(state, "merge")
        return
    if cfg["gates"] == "chat":
        git("switch", "-q", main)
        if subprocess.run(["git", "merge", "--ff-only", "-q", branch], capture_output=True).returncode:
            git("switch", "-q", branch)
            goto(state, "merge")
            return
    else:
        git("switch", "-q", "--detach", target)
    ok, log = command("deploy_prod")
    if ok:
        ok, log = command("smoke")
    if not ok:
        rolled, back_log = command("rollback")
        git("switch", "-q", branch)
        block(state, "Release failed and rollback {}. {} still holds the change.\n{}".format(
            "succeeded" if rolled else "ALSO FAILED: " + back_log, main, log))
        return
    git("switch", "-q", branch)
    state["holds_int"] = False
    hours = 24 if state["path"] == "fix" else 24 * 7
    state["released"] = now().isoformat()
    state["watch_until"] = (now() + datetime.timedelta(hours=hours)).isoformat()
    advance(state)


def watch(state):
    """One health check. A bad result rolls back and opens an incident."""
    if not config()["commands"].get("health"):
        state["status"] = "done"
        state["note"] = "Released without monitoring: no health command."
        return None
    ok, log = command("health")
    for wait in HEALTH_WAITS:
        if ok:
            break
        time.sleep(wait)
        ok, log = command("health")
    if not ok:
        rolled, back_log = command("rollback")
        block(state, "Health check failed {} times after release; rollback {}. {} still holds the change.\n{}".format(
            len(HEALTH_WAITS) + 1, "succeeded" if rolled else "ALSO FAILED: " + back_log, config()["main"], log))
        return "Production broke after releasing {}: {}".format(state["id"], log[-500:])
    if now() >= datetime.datetime.fromisoformat(state["watch_until"]):
        state["status"] = "done"
    return None


# --- commands ------------------------------------------------------------------

def new_item(request, size, sensitive, asked=None):
    path = choose_path(size, sensitive, asked)
    main = config()["main"]
    if git("status", "--porcelain"):
        raise Stop("uncommitted changes; commit or stash them first")
    words = re.findall(r"[a-z0-9]+", request.lower())[:4]
    item = "-".join(words) or "feature"
    taken = items()
    number = 2
    while item in taken or git("branch", "--list", "feature/" + item):
        item = "{}-{}".format("-".join(words) or "feature", number)
        number += 1
    git("switch", "-q", "-c", "feature/" + item, main)
    folder = item_dir(item)
    folder.mkdir(parents=True)
    (folder / "request.md").write_text(request + "\n")
    state = {"id": item, "request": request, "path": path, "sensitive": sensitive, "status": "active",
             "step": STEPS[path][0], "rounds": {}, "tasks_done": {}, "approvals": {}, "cost": [],
             "feedback": "", "fixing": False, "holds_int": False}
    if path == "fix":
        stories = [{"id": "S-01", "criteria": [{"id": "S-01.1", "text": request, "must": True}]}]
        case = {"id": "TC-001", "criterion": "S-01.1", "level": "api",
                "steps": "Reproduce the report", "expected": request}
        (folder / "stories.json").write_text(json.dumps(stories, indent=2))
        (folder / "cases.json").write_text(json.dumps([case], indent=2))
        (folder / "requirements.md").write_text("# Fix\n\n" + request + "\n")
    save(state, "start")
    return state


def open_gate(state):
    """In pr mode a gate is a pull request comment thread; merging approves it."""
    if config()["gates"] != "pr":
        return summary(state)
    gate, branch = state["step"], "feature/" + state["id"]

    def gh(*args):
        done = subprocess.run([os.environ.get("FEATURE_GH", "gh"), *args], capture_output=True, text=True)
        if done.returncode:
            raise Stop("gh {} failed: {}".format(args[1], done.stderr.strip()))
        return done.stdout.strip()

    opened = state.get("pr", {})
    if opened.get("gate") != gate:
        git("push", "-q", "-u", "origin", branch)
        url = gh("pr", "create", "--head", branch, "--base", config()["main"],
                 "--title", "{}: Gate {}, {}".format(state["id"], gate[-1], GATES[gate][0]),
                 "--body", summary(state) + "\n\nMerge to approve. To change something, comment `/changes <what>`.")
        state["pr"] = {"gate": gate, "url": url, "head": git("rev-parse", "HEAD")}
        return "opened " + url
    data = json.loads(gh("pr", "view", opened["url"], "--json", "state,mergedBy,comments,headRefOid"))
    owner = config().get("owners", [])
    for comment in data.get("comments", []):
        body = comment.get("body", "")
        if body.startswith("/changes ") and comment["author"]["login"] in owner:
            gh("pr", "close", opened["url"])
            state["pr"] = {}
            request_changes(state, body[len("/changes "):])
            return "changes requested"
    if data["state"] == "MERGED":
        if data["mergedBy"]["login"] not in owner:
            state["pr"] = {}  # a retry opens a new one
            block(state, "Gate merged by someone who is not an owner: " + data["mergedBy"]["login"])
            return "blocked"
        state["pr"] = {}
        approve(state)
        if gate != "gate4":
            # Gate merges are often squashed; take main back so the next gate has a clean diff.
            git("fetch", "-q", "origin", config()["main"])
            git("merge", "--no-edit", "-q", "-X", "ours", "origin/" + config()["main"])
        return "approved"
    if data["state"] == "CLOSED":
        state["pr"] = {}
        block(state, "The gate pull request was closed without merging.")
        return "blocked"
    return "waiting for " + opened["url"]


def over_budget(state):
    """Stop before an agent run. Gates, tests and deploys cost nothing, so finished work can still ship."""
    spent = sum(c["usd"] for c in state["cost"])
    budget = config().get("max_usd", 90)
    if spent >= budget and state["status"] == "active" and state["step"] in RUNS:
        block(state, "Spent ${:.2f}, over the ${} limit. Raise `max_usd` on main, and push it if there is "
                     "a remote, before a retry.".format(spent, budget))


def step(state, others, out=None):
    """Do exactly one thing. Returns (keep going, message)."""
    before = json.dumps(state, sort_keys=True)
    over_budget(state)
    kind, detail = next_action(state, others)
    message, again = detail, True
    if kind == "run":
        with tempfile.TemporaryDirectory() as temp:
            run_agent(state, Path(out or temp))
            message = apply_run(state, Path(out or temp))
    elif kind == "gate":
        if detail == "gate4":
            (item_dir(state["id"]) / "release-report.md").write_text(summary(state) + "\n")
        if config()["gates"] == "pr":
            message = open_gate(state)
            again = message in ("approved", "changes requested")
        else:
            message, again = summary(state), False
    elif kind == "skip":
        if state["step"] == "development-build":
            state["step"] = "development-review"  # nothing new to review either
        advance(state)
    elif kind == "screens":
        problems = screen_problems(state)
        if problems:
            again = False
            message = ("Make the screens in Claude Design with {}/design-brief.md, export them to {}/screens/, "
                       "then run screens-done. Still missing: {}. {}").format(
                           item_dir(state["id"]), item_dir(state["id"]), ", ".join(problems), state.get("feedback", ""))
        else:
            advance(state)
    elif kind == "merge":
        merge_main(state)
    elif kind == "deploy-int":
        deploy_int(state)
    elif kind == "release":
        release(state)
        if config()["gates"] == "chat" and state["status"] == "active" and state["step"] == "release":
            again = False
    elif kind == "watch":
        incident = watch(state)
        again = False
        if incident:
            save(state, "incident")
            new_item(incident, "bug", state["sensitive"])
            git("switch", "-q", "feature/" + state["id"])  # the caller still saves this item
            return False, incident
    else:
        again = False
    if json.dumps(state, sort_keys=True) != before:
        save(state, "{} -> {}".format(kind, state["step"]))
    if state["status"] == "blocked":
        return False, ("BLOCKED: {}\nChoose: `retry {}`, fix it yourself on feature/{}, or "
                       "`changes {} <what>`.").format(state["blocked_reason"], state["id"], state["id"], state["id"])
    if state["status"] == "done":
        return False, "done. " + state.get("note", "")
    return again, message


def drive(item, limit=60):
    others = items()
    state = load(item)
    for _ in range(limit):
        again, message = step(state, others)
        print("[{}] {}".format(state["step"], message), flush=True)
        if not again:
            return


def main(argv=None):
    parser = argparse.ArgumentParser(prog="feature")
    sub = parser.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new")
    new.add_argument("request")
    new.add_argument("--size", choices=["bug", "small", "large"], required=True)
    new.add_argument("--sensitive", default="")
    new.add_argument("--path", choices=["fix", "small", "full"])
    for name in ("drive", "approve", "screens-done", "pause", "resume", "retry"):
        sub.add_parser(name).add_argument("id")
    changes = sub.add_parser("changes")
    changes.add_argument("id")
    changes.add_argument("text")
    sub.add_parser("status")
    sub.add_parser("tick").add_argument("--phase", choices=list(PHASES), default="plan")
    for name in ("run", "apply"):
        part = sub.add_parser(name)
        part.add_argument("id")
        part.add_argument("--dir", required=True)
    args = parser.parse_args(argv)
    os.chdir(git("rev-parse", "--show-toplevel"))
    with contextlib.nullcontext() if args.cmd == "status" else lock():
        dispatch(args)


def dispatch(args):
    if args.cmd == "new":
        state = new_item(args.request, args.size, [s for s in args.sensitive.split(",") if s], args.path)
        print("{} on the {} path".format(state["id"], state["path"]))
    elif args.cmd == "status":
        for item, state in items().items():
            print("{}  {}  {}  {}".format(item, state["path"], state["status"], state["step"]))
    elif args.cmd == "drive":
        if remote_mode() and not os.environ.get("CI"):
            state = items()[args.id]
            print("GitHub drives this one: {} at {}".format(state["status"], state["step"]))
        else:
            drive(args.id)
    elif args.cmd == "tick":
        tick(args.phase)
    elif args.cmd == "run":
        run_agent(load(args.id), Path(args.dir))
    else:
        state = load(args.id)
        if args.cmd == "approve":
            if remote_mode():
                raise Stop("this item is approved by merging its pull request")
            approve(state)
        elif args.cmd == "changes":
            request_changes(state, args.text)
        elif args.cmd == "apply":
            print(apply_run(state, Path(args.dir)))
        elif args.cmd == "screens-done":
            problems = screen_problems(state)
            if state["step"] != "screens" or problems:
                raise Stop("not ready: " + (", ".join(problems) or "the item is at " + state["step"]))
            git("add", "-A", str(item_dir(args.id)), "docs")
            advance(state)
        elif args.cmd == "retry":
            steps = STEPS[state["path"]]
            if state["status"] == "blocked" and steps.index(state["step"]) > steps.index("merge"):
                goto(state, "merge")  # it lost int, and prod may have been rolled back
            state.update(status="active", rounds={}, picks={})
        else:
            state["paused"] = args.cmd == "pause"
        save(state, args.cmd)
        print("{}: {} at {}".format(state["id"], state["status"], state["step"]))


def count_pick(state, run):
    """An agent job that keeps crashing never reaches apply, so count how often it was started."""
    picks = state.setdefault("picks", {})
    picks[run] = picks.get(run, 0) + 1
    if picks[run] > MAX_ROUNDS:
        block(state, "The {} run was started {} times and never finished.".format(run, MAX_ROUNDS))
    save(state, "start " + run)
    return state["status"] == "active"


def tick(phase="plan"):
    """Unattended mode. Each job does only its own kinds of step; `plan` also names one agent run."""
    pick, wanted = "", set()
    for item in list(items()):
        try:
            others = items()
            if others[item]["status"] != "active":
                continue
            state = load(item)
            for _ in range(20):
                over_budget(state)
                kind, detail = next_action(state, others)
                if kind == "run":
                    if phase == "plan" and not pick and count_pick(state, detail):
                        pick = item
                    break
                owner = next((name for name, kinds in PHASES.items() if kind in kinds), phase)
                if owner != phase:
                    wanted.add(owner)
                    break
                again, message = step(state, others)
                print("{} [{}] {}".format(item, state["step"], message))
                if not again:
                    break
            if state["status"] == "blocked":
                save(state, "blocked")
        except Stop as error:
            print("{}: {}".format(item, error))
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a") as handle:
            handle.write("item={}\nint={}\nprod={}\n".format(
                pick, "true" if "int" in wanted else "", "true" if "prod" in wanted else ""))
    print("run next: " + (pick or "nothing"))


if __name__ == "__main__":
    try:
        main()
    except Stop as error:
        sys.exit("feature: {}".format(error))
