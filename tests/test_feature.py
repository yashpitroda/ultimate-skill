import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins/feature/skills/feature/scripts"))
import feature  # noqa: E402


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True)


class EngineTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        base = Path(temp.name)
        self.log = base / "log"
        env = {"FEATURE_CLAUDE": str(ROOT / "tests/fake_claude.py"), "FAKE_LOG": str(self.log), "FAKE": "",
               "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t", "CI": "", "GITHUB_OUTPUT": ""}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        self.repo = base / "repo"
        self.repo.mkdir()
        os.chdir(self.repo)
        git("init", "-q", "-b", "main")
        self.deploys = base / "deploys"
        self.configure()

    def configure(self, **commands):
        record = "echo {} >> " + str(self.deploys)
        base = {"test": "true", "deploy_int": record.format("int"), "deploy_prod": record.format("prod"),
                "smoke": "true", "rollback": record.format("rollback")}
        base.update(commands)
        Path(".claude").mkdir(exist_ok=True)
        Path(".claude/feature.json").write_text(json.dumps({"commands": base, "sensitive_paths": ["payments/*"]}))
        git("add", "-A")
        git("commit", "-q", "-m", "config")

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            feature.main(list(args))
        return out.getvalue()

    def state(self, item="do-it"):
        return feature.load(item)

    def deployed(self):
        return self.deploys.read_text().split() if self.deploys.exists() else []

    def drive_to_release(self, size, approvals):
        self.run_cli("new", "do it", "--size", size)
        gates = []
        for _ in range(12):
            self.run_cli("drive", "do-it")
            step = self.state()["step"]
            if step == "screens":
                folder = Path("docs/features/do-it/screens")
                folder.mkdir()
                (folder / "SC-01-default.html").write_text("x")
                self.run_cli("screens-done", "do-it")
            elif step.startswith("gate"):
                gates.append(step)
                self.run_cli("approve", "do-it")
            else:
                break
        self.assertEqual(len(gates), approvals, gates)
        self.assertEqual(self.state()["status"], "done", self.state())
        self.assertEqual(self.deployed(), ["int", "prod"])

    def test_fix_path_has_one_approval(self):
        self.drive_to_release("bug", 1)

    def test_small_path_has_two_approvals(self):
        self.drive_to_release("small", 2)

    def test_full_path_has_four_approvals_and_builds_each_task(self):
        self.drive_to_release("large", 4)
        self.assertEqual(set(self.state()["tasks_done"]), {"T-001", "T-002"})

    def test_sensitive_area_forces_full_and_path_cannot_be_shortened(self):
        self.assertEqual(feature.choose_path("bug", ["payments"]), "full")
        self.assertEqual(feature.choose_path("large", [], "fix"), "full")
        self.assertEqual(feature.choose_path("bug", [], "small"), "small")

    def test_qa_cannot_see_the_code(self):
        self.drive_to_release("small", 2)
        for entry in map(json.loads, self.log.read_text().splitlines()):
            if entry["title"].startswith("# QA"):
                self.assertNotIn("app.txt", entry["files"])
                self.assertNotIn("Read,", entry["argv"][entry["argv"].index("--allowedTools") + 1])

    def test_three_failed_reviews_block(self):
        os.environ["FAKE"] = "reject"
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["status"], "blocked")
        self.assertEqual(self.deployed(), [])

    def test_protected_files_are_rejected(self):
        os.environ["FAKE"] = "cheat"
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["status"], "blocked")
        self.assertFalse(Path(".github").exists())
        self.assertFalse(Path("app.txt").exists())

    def test_touching_a_sensitive_file_moves_to_full(self):
        os.environ["FAKE"] = "pay"
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.assertEqual((self.state()["path"], self.state()["step"]), ("full", "gate1"))

    def test_code_changed_after_testing_is_not_released(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        Path("late.txt").write_text("x")
        git("add", "-A")
        git("commit", "-q", "-m", "late")
        with self.assertRaises(feature.Stop):
            self.run_cli("approve", "do-it")
        self.assertEqual(self.state()["step"], "merge")

    def test_editing_an_approved_file_reopens_its_gate(self):
        self.run_cli("new", "do it", "--size", "small")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        with open("docs/features/do-it/requirements.md", "a") as file:
            file.write("more")
        self.assertEqual(feature.next_action(self.state()), ("gate", "gate1"))

    def test_int_holds_one_item_at_a_time(self):
        state = {"id": "b", "status": "active", "step": "merge", "path": "fix", "approvals": {}}
        other = {"a": {"holds_int": True, "status": "active"}}
        self.assertEqual(feature.next_action(state, other)[0], "wait")

    def test_failed_smoke_test_rolls_back(self):
        self.configure(smoke="false")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["status"], "blocked")
        self.assertEqual(self.deployed(), ["int", "prod", "rollback"])

    def test_failed_health_check_rolls_back_and_opens_an_incident(self):
        self.configure(health="false")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.deployed(), ["int", "prod", "rollback"])
        self.assertEqual(len(feature.items()), 2)

    def test_no_rollback_command_means_no_release(self):
        self.configure(rollback="")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["status"], "blocked")
        self.assertEqual(self.deployed(), [])

    def test_crashed_run_is_repeated_and_stale_result_ignored(self):
        self.run_cli("new", "do it", "--size", "bug")
        state = self.state()
        with tempfile.TemporaryDirectory() as out:
            feature.run_agent(state, Path(out))
            self.assertEqual(state["step"], "development-build")
            feature.apply_run(state, Path(out))
            self.assertEqual(feature.apply_run(state, Path(out)), "stale result ignored")

    def test_tick_names_one_run(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.assertIn("run next: do-it", self.run_cli("tick"))

    def test_a_run_that_never_finishes_blocks(self):
        self.run_cli("new", "do it", "--size", "bug")
        for _ in range(4):
            self.run_cli("tick")
        self.assertEqual(self.state()["status"], "blocked")

    def test_change_between_gates_restarts_and_drops_approvals(self):
        self.run_cli("new", "do it", "--size", "small")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("changes", "do-it", "add cc")
        self.assertEqual((self.state()["step"], self.state()["approvals"]), ("product-write", {}))

    def test_a_screen_change_request_waits_for_changed_screens(self):
        self.run_cli("new", "do it", "--size", "large")
        folder = Path("docs/features/do-it/screens")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        folder.mkdir()
        (folder / "SC-01-default.html").write_text("x")
        self.run_cli("screens-done", "do-it")
        self.run_cli("drive", "do-it")
        self.run_cli("changes", "do-it", "bigger button")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["step"], "screens")
        with self.assertRaises(feature.Stop):
            self.run_cli("screens-done", "do-it")

    def test_untested_code_never_reaches_main(self):
        self.configure(smoke="false")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        Path("hotfix.txt").write_text("x")
        git("add", "-A")
        git("commit", "-q", "-m", "hotfix")
        self.run_cli("retry", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["step"], "gate4")
        files = subprocess.run(["git", "ls-tree", "--name-only", "main"], capture_output=True, text=True).stdout
        self.assertNotIn("hotfix.txt", files.split())

    def test_hanging_command_counts_as_failure(self):
        with mock.patch("feature.subprocess.run", side_effect=subprocess.TimeoutExpired("x", 1)):
            self.assertFalse(feature.shell("x")[0])


class UnattendedTest(unittest.TestCase):
    """Every job starts from a fresh clone, as on GitHub Actions."""

    def setUp(self):
        EngineTest.setUp(self)
        self.base = self.repo.parent
        self.prs = self.base / "prs.json"
        os.environ.update(FEATURE_GH=str(ROOT / "tests/fake_gh.py"), FAKE_PRS=str(self.prs))
        self.configure(gates="pr")
        git("init", "-q", "--bare", "-b", "main", str(self.base / "origin.git"))
        git("remote", "add", "origin", str(self.base / "origin.git"))
        git("push", "-q", "-u", "origin", "main")
        self.run_cli("new", "do it", "--size", "small")
        self.clones = 0

    def configure(self, gates=None):
        if gates is None:
            return
        record = "echo {} >> " + str(self.deploys)
        commands = {"test": "true", "deploy_int": record.format("int"), "deploy_prod": record.format("prod"),
                    "smoke": "true", "rollback": "true"}
        Path(".claude").mkdir()
        Path(".claude/feature.json").write_text(json.dumps({"commands": commands, "gates": gates, "owners": ["me"]}))
        git("add", "-A")
        git("commit", "-q", "-m", "config")

    def clone(self):
        self.clones += 1
        path = self.base / "job{}".format(self.clones)
        git("clone", "-q", str(self.base / "origin.git"), str(path))
        os.chdir(path)

    def cli(self, *args):
        self.clone()
        os.environ["CI"] = "true"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            feature.main(list(args))
        os.environ["CI"] = ""
        return out.getvalue()

    def cycle(self):
        """plan, then agent and apply, then the int and prod jobs."""
        picked = self.cli("tick").rsplit("run next: ", 1)[1].strip()
        if picked != "nothing":
            out = str(self.base / "out{}".format(self.clones))
            self.cli("run", picked, "--dir", out)
            self.cli("apply", picked, "--dir", out)
        self.cli("tick", "--phase", "int")
        self.cli("tick", "--phase", "prod")

    deployed = EngineTest.deployed
    run_cli = EngineTest.run_cli

    def item(self):
        self.clone()
        return feature.items()["do-it"]

    def pr(self, **change):
        """Change the newest pull request, merging its branch first when asked to."""
        prs = json.loads(self.prs.read_text())
        url = sorted(prs)[-1]
        if change.get("state") == "MERGED":
            self.clone()
            git("merge", "--no-edit", "-q", "--squash", "origin/" + prs[url]["head"])
            git("commit", "-q", "-m", "gate")
            git("push", "-q", "origin", "main")
        prs[url].update(change)
        self.prs.write_text(json.dumps(prs))

    def until_gate(self, gate):
        for _ in range(15):
            self.cycle()
            state = self.item()
            if state["status"] != "active" or (state["step"] == gate and state.get("pr", {}).get("gate") == gate):
                return state
        self.fail("never reached " + gate)

    def test_merged_gates_take_it_to_done(self):
        self.until_gate("gate1")
        self.pr(state="MERGED", mergedBy={"login": "me"})
        self.until_gate("gate4")
        self.assertEqual(self.deployed(), ["int"])
        self.pr(state="MERGED", mergedBy={"login": "me"})
        for _ in range(3):
            self.cycle()
        self.assertEqual(self.item()["status"], "done", self.item())
        self.assertEqual(self.deployed(), ["int", "prod"])

    def test_changes_comment_and_stranger_merge(self):
        self.until_gate("gate1")
        self.pr(comments=[{"body": "/changes shorter", "author": {"login": "me"}}])
        self.cycle()
        self.assertEqual(self.until_gate("gate1")["pr"]["url"], "pr-2")
        self.pr(state="MERGED", mergedBy={"login": "stranger"})
        self.cycle()
        self.assertEqual(self.item()["status"], "blocked")
        self.assertEqual(self.deployed(), [])


if __name__ == "__main__":
    unittest.main()
