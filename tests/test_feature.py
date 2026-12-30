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

INT = ["int", "rollback-int", "int"]  # deployed, rollback rehearsed, deployed again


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
        for patch in (mock.patch.dict(os.environ, env), mock.patch.object(feature, "HEALTH_WAITS", (0, 0))):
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
                "smoke": "true", "rollback": record.format("rollback"), "rollback_int": record.format("rollback-int")}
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
        self.assertEqual(self.deployed(), [*INT, "prod"])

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
        self.assertEqual(self.deployed(), [*INT, "prod", "rollback"])

    def test_failed_health_check_rolls_back_and_opens_an_incident(self):
        self.configure(health="false")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.deployed(), [*INT, "prod", "rollback"])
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

    def agent(self, before):
        """The fake agent, with something else happening in the checkout first."""
        path = self.repo.parent / "agent.py"
        path.write_text("#!{}\nimport runpy, subprocess\n{}\nrunpy.run_path({!r}, run_name='__main__')\n".format(
            sys.executable, before, str(ROOT / "tests/fake_claude.py")))
        path.chmod(0o755)
        os.environ["FEATURE_CLAUDE"] = str(path)

    def head(self, ref):
        return subprocess.run(["git", "rev-parse", ref], capture_output=True, text=True).stdout

    def test_a_user_edit_during_a_rejected_run_is_kept(self):
        self.run_cli("new", "do it", "--size", "small")
        self.agent("open('notes.txt', 'w').write('my words')")
        self.run_cli("drive", "do-it")
        kept = list(Path(".git/feature-discarded").glob("*.patch"))
        self.assertTrue(any("my words" in p.read_text() for p in kept))

    def test_leftovers_of_a_test_run_are_kept(self):
        self.run_cli("new", "do it", "--size", "bug")
        Path("notes.txt").write_text("my words")
        feature.discard(self.state())
        self.assertFalse(Path("notes.txt").exists())
        self.assertIn("my words", next(Path(".git/feature-discarded").glob("*.patch")).read_text())

    def test_switching_branch_during_a_run_resets_nothing(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("new", "other thing", "--size", "bug")
        before = self.head("feature/other-thing")
        self.agent("subprocess.run(['git', 'switch', '-q', 'feature/other-thing'])")
        with self.assertRaises(feature.Stop):
            self.run_cli("drive", "do-it")
        self.assertEqual(self.head("feature/other-thing"), before)

    def test_two_commands_cannot_run_at_once(self):
        self.run_cli("new", "do it", "--size", "bug")
        with feature.lock(), self.assertRaises(feature.Stop):
            self.run_cli("pause", "do-it")
        self.run_cli("pause", "do-it")

    def test_output_with_the_wrong_structure_is_rejected(self):
        self.run_cli("new", "do it", "--size", "small")
        folder = feature.item_dir("do-it")
        (folder / "stories.json").write_text('{"stories": []}')
        self.assertTrue(feature.check_output("product-write", folder))

    def test_plan_must_list_tasks_in_order(self):
        self.run_cli("new", "do it", "--size", "bug")
        folder = feature.item_dir("do-it")
        first = {"id": "T-001", "criteria": ["S-01.1"], "depends": [], "difficulty": "normal"}
        second = {"id": "T-002", "depends": ["T-001"], "difficulty": "normal"}
        for plan, good in (([first, second], True), ([second, first], False),
                           ([dict(first, depends=["T-002"]), second], False)):
            (folder / "plan.json").write_text(json.dumps({"tasks": plan}))
            self.assertEqual(not feature.check_plan(folder), good, plan)

    def test_a_defect_on_a_short_path_gives_the_builder_work(self):
        for size, defect in (("bug", "test"), ("bug", "requirement"), ("small", "requirement")):
            with self.subTest(size=size, defect=defect):
                name = "{} {}".format(size, defect)
                git("switch", "-q", "main")
                self.run_cli("new", name, "--size", size)
                state = self.state(name.replace(" ", "-"))
                folder = feature.item_dir(state["id"])
                (folder / "cases.json").write_text('[{"id": "TC-001", "level": "api"}]')
                (folder / "report.json").write_text(json.dumps(
                    {"results": [{"case": "TC-001", "result": "fail", "defect": defect}]}))
                state.update(step="qa-test", tasks_done={"T-001": feature.task_print(feature.tasks(folder, size)[0])})
                feature.route_report(state, folder)
                self.assertIsNotNone(feature.current_task(state))
                git("add", "-A")
                git("commit", "-q", "-m", "x")

    def test_a_plan_change_request_reaches_the_test_cases(self):
        self.run_cli("new", "do it", "--size", "large")
        state = self.state()
        state["step"] = "gate3"
        feature.request_changes(state, "test expired cards")
        state["feedback"] = ""
        self.assertIn("expired cards", feature.prompt_for("qa-cases", state, feature.item_dir("do-it")))

    def test_retry_after_int_or_prod_tests_again(self):
        self.configure(health="false")
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.run_cli("retry", "do-it")
        self.assertEqual((self.state()["step"], self.state()["approvals"]), ("merge", {}))

    def test_an_outage_rolls_back_only_the_newest_release(self):
        for item, released in (("a one", "2026-01-01"), ("b two", "2026-01-02")):
            git("switch", "-q", "main")
            self.run_cli("new", item, "--size", "bug")
            state = self.state(item.replace(" ", "-"))
            state.update(step="watch", released=released, watch_until="2099-01-01T00:00:00+00:00")
            feature.save(state, "released")
        git("switch", "-q", "main")
        # Broken until the rollback has run.
        self.configure(health="grep -q rollback " + str(self.deploys))
        self.run_cli("tick", "--phase", "prod")
        self.run_cli("tick", "--phase", "prod")
        self.assertEqual(self.deployed(), ["rollback"])
        found = feature.items()
        self.assertEqual((found["a-one"]["status"], found["b-two"]["status"]), ("active", "blocked"))
        self.assertEqual(len(found), 3)

    def test_work_pushed_by_others_is_tested_and_released(self):
        origin, mate = str(self.repo.parent / "origin.git"), self.repo.parent / "mate"
        git("init", "-q", "--bare", "-b", "main", origin)
        git("remote", "add", "origin", origin)
        git("push", "-q", "-u", "origin", "main")
        git("clone", "-q", origin, str(mate))

        def push(name):
            (mate / name).write_text("x")
            git("-C", str(mate), "add", "-A")
            git("-C", str(mate), "commit", "-q", "-m", name)
            git("-C", str(mate), "push", "-q")

        self.run_cli("new", "do it", "--size", "bug")
        push("before.txt")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        push("after.txt")
        self.run_cli("drive", "do-it")
        self.assertEqual((self.state()["step"], self.deployed()), ("gate4", [*INT, *INT]))
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.deployed(), [*INT, *INT, "prod"])
        files = subprocess.run(["git", "ls-tree", "--name-only", "main"], capture_output=True, text=True).stdout.split()
        self.assertTrue({"before.txt", "after.txt", "app.txt"} <= set(files), files)

    def test_sensitive_paths_ignore_case(self):
        os.environ["FAKE"] = "pay"
        with mock.patch.object(feature, "config", lambda: dict(
                json.loads(Path(".claude/feature.json").read_text()), main="main", gates="chat",
                sensitive_paths=["PAYMENTS/*"])):
            self.run_cli("new", "do it", "--size", "bug")
            self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["path"], "full")

    def test_release_gate_lists_the_changed_files(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.assertIn("app.txt", self.run_cli("drive", "do-it"))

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

    def test_a_task_already_covered_goes_to_review(self):
        os.environ["FAKE"] = "covered"
        self.drive_to_release("large", 4)

    def test_weak_evidence_goes_back_to_qa_not_the_builder(self):
        os.environ["FAKE"] = "weak"
        self.drive_to_release("large", 4)
        titles = [json.loads(line)["title"] for line in self.log.read_text().splitlines()]
        self.assertEqual(titles.count("# QA: test on int"), 2)
        self.assertEqual(titles.count("# Development: build one task"), 2)

    def test_an_agent_that_writes_nothing_cannot_pass_on_old_files(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        feature.save(self.state(), "report")
        os.environ["FAKE"] = "silent"
        for run in ("qa-test", "development-review"):
            with self.subTest(run=run), tempfile.TemporaryDirectory() as out:
                state = self.state()
                state["step"] = run
                feature.run_agent(state, Path(out))
                self.assertEqual(feature.apply_run(state, Path(out)), "output invalid")

    def test_old_evidence_is_dropped_but_the_unit_log_stays(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        evidence = feature.item_dir("do-it") / "evidence"
        (evidence / "old.txt").write_text("200")
        git("add", "-A")
        git("commit", "-q", "-m", "old")
        state = self.state()
        state["step"] = "qa-test"
        with tempfile.TemporaryDirectory() as out:
            feature.run_agent(state, Path(out))
            self.assertEqual(feature.apply_run(state, Path(out)), "qa-test done")
        self.assertEqual(sorted(p.name for p in evidence.iterdir()), ["TC-001.txt", "unit.txt"])

    def test_a_report_must_name_the_tested_commit(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        folder, commit = feature.item_dir("do-it"), self.state()["tested_commit"]
        for named, good in ((commit, True), (commit[:8], True), ("0" * 40, False), ("", False), (None, False)):
            report = json.loads((folder / "report.json").read_text())
            (folder / "report.json").write_text(json.dumps(dict(report, commit=named)))
            self.assertEqual(not feature.check_output("qa-test", folder, commit), good, named)

    def test_the_spending_limit_stops_agents_not_finished_work(self):
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        state = self.state()
        state["cost"].append({"run": "x", "usd": 1000})
        feature.save(state, "spent")
        self.run_cli("drive", "do-it")
        self.assertEqual((self.state()["status"], self.state()["step"]), ("active", "gate4"))
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertEqual((self.state()["status"], self.deployed()), ("done", [*INT, "prod"]))
        state["step"] = "qa-test"
        feature.over_budget(state)
        self.assertEqual(state["status"], "blocked")

    def test_a_crashed_agent_says_why_and_counts_its_limit(self):
        script = self.repo.parent / "agent.sh"
        os.environ["FEATURE_CLAUDE"] = str(script)

        def call(body):
            script.write_text("#!/bin/sh\n" + body + "\n")
            script.chmod(0o755)
            return feature.claude("x", "sonnet", 1, 3, "Read", ".")

        ok, cost, message = call("echo 'out of memory' >&2; exit 7")
        self.assertEqual((ok, cost), (False, 3))
        self.assertIn("exit code 7", message)
        self.assertIn("out of memory", message)
        self.assertEqual(call("""echo '{"is_error": true, "subtype": "error_max_turns", "total_cost_usd": 1}'"""),
                         (False, 1, "error_max_turns"))
        with mock.patch("feature.subprocess.run", side_effect=subprocess.TimeoutExpired("x", 1)):
            ok, cost, message = feature.claude("x", "sonnet", 1, 3, "Read", ".")
        self.assertEqual((ok, cost), (False, 3))
        self.assertIn("timed out", message)
        script.unlink()
        self.assertEqual(feature.claude("x", "sonnet", 1, 3, "Read", ".")[1], 0)

    def test_one_failed_health_check_does_not_roll_back(self):
        flag = self.repo.parent / "flag"
        self.configure(health="test -e {0} || {{ touch {0}; false; }}".format(flag))
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.run_cli("approve", "do-it")
        self.run_cli("drive", "do-it")
        self.assertTrue(flag.exists())
        self.assertEqual((self.state()["status"], self.state()["step"]), ("active", "watch"))
        self.assertEqual(self.deployed(), [*INT, "prod"])

    def test_a_failed_rollback_rehearsal_stops_the_release(self):
        # Fails once: a retry would roll back to the build it had just deployed and prove nothing.
        flag = self.repo.parent / "flag"
        self.configure(rollback_int="test -e {0} || {{ touch {0}; false; }}".format(flag))
        self.run_cli("new", "do it", "--size", "bug")
        self.run_cli("drive", "do-it")
        self.assertEqual(self.state()["status"], "blocked")
        self.assertIn("rollback", self.state()["blocked_reason"])
        self.assertEqual(self.deployed(), ["int"])

    def test_a_crash_is_shown_and_keeps_the_findings_to_fix(self):
        self.run_cli("new", "do it", "--size", "bug")
        state = self.state()
        state["feedback"] = "finding X"
        self.agent("import sys; sys.exit('out of memory')")
        with tempfile.TemporaryDirectory() as out:
            feature.run_agent(state, Path(out))
            message = feature.apply_run(state, Path(out))
        self.assertIn("out of memory", message)
        self.assertEqual((state["feedback"], state["rounds"]), ("finding X", {"development-build": 1}))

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
                    "smoke": "true", "rollback": "true", "rollback_int": record.format("rollback-int")}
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
        self.assertEqual(self.deployed(), INT)
        self.pr(state="MERGED", mergedBy={"login": "me"})
        for _ in range(3):
            self.cycle()
        self.assertEqual(self.item()["status"], "done", self.item())
        self.assertEqual(self.deployed(), [*INT, "prod"])

    def test_changes_comment_and_stranger_merge(self):
        self.until_gate("gate1")
        self.pr(comments=[{"body": "/changes shorter", "author": {"login": "me"}}])
        self.cycle()
        self.assertEqual(self.until_gate("gate1")["pr"]["url"], "pr-2")
        self.pr(state="MERGED", mergedBy={"login": "stranger"})
        self.cycle()
        self.assertEqual(self.item()["status"], "blocked")
        self.assertEqual(self.deployed(), [])
        self.cli("retry", "do-it")
        self.assertEqual(self.until_gate("gate1")["pr"]["url"], "pr-3")


if __name__ == "__main__":
    unittest.main()
