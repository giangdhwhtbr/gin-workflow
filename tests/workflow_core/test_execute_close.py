"""`gin execute close`: each end state of a summary, the two refusals, a mixed summary, and a second call. Each test
runs in a copy of a repository that `gin orchestrate` set up once per class (see test_execute_prepare); the tests
run on the markdown backend and again on Beads with the `bd` skip guard, and the tests of epic comments run on
Beads only."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_execute_prepare import WORKFLOW, Base  # noqa: E402
from test_orchestrate import git  # noqa: E402
from workflow_core import lifecycle_cli  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402

RESULTS = f".agent-workflow/runtime/execute/{WORKFLOW}.results.json"


class CloseBase(Base):
    def setUp(self):
        super().setUp()
        self.payload = self.ready()  # claims the tracks and writes the run file
        self.count = 0
        self.started = git(self.root, "rev-parse", "HEAD").strip()  # where `prepare` started the tracks

    # helpers

    def commit(self, name: str = "src/reader.py") -> str:
        self.count += 1
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{self.count}\n", encoding="utf-8")
        git(self.root, "add", name)
        git(self.root, "commit", "-q", "-m", f"change {self.count}")
        return git(self.root, "rev-parse", "--short", "HEAD")

    def approve(self, number: int, head: str, mode: str = "independent", cycle: int = 1, **verdicts: str) -> None:
        self.append("review.completed", number, {
            "scope": "track", "mode": mode, "spec": verdicts.get("spec", "approved"),
            "code": verdicts.get("code", "approved"), "cycle": cycle, "actor": "reviewer:claude:session-1", "head": head})

    def entry(self, number: int, state: str = "approved", **fields) -> dict:
        base = {"id": self.ids[number], "state": state, "commits": [], "tests": [], "question": None, "blocker": None,
                "cause": None, "open_findings": [], "learn": [],
                "review": {"mode": None, "spec": None, "code": None, "cycles": 0, "actor": None}}
        return {**base, **fields}

    def done(self, number: int, commits: list[str], **fields) -> dict:
        return self.entry(number, commits=commits, tests=[{"command": "pytest -q", "status": "passed"}], **fields)

    def write(self, *entries: dict) -> Path:
        path = self.root / RESULTS
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"workflow_id": WORKFLOW, "epic": self.epic, "tracks": list(entries)}),
                        encoding="utf-8")
        return path

    def run_close(self, *entries: dict, text: bool = False) -> tuple[int, dict | str, str]:
        self.write(*entries)
        out, err = io.StringIO(), io.StringIO()
        argv = ["execute", "close", "--workflow-id", WORKFLOW, "--results", RESULTS, "--repository", str(self.root)]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv if text else [*argv, "--json"])
        if text:
            return code, out.getvalue(), err.getvalue()
        try:
            return code, json.loads(out.getvalue()), err.getvalue()
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out.getvalue()}{err.getvalue()}") from None

    def actions(self, payload: dict) -> dict[str, str]:
        return {item["id"]: item["action"] for item in payload["tracks"]}

    def detail(self, payload: dict, number: int) -> str:
        return next(item["detail"] for item in payload["tracks"] if item["id"] == self.ids[number])

    def snapshot(self) -> tuple:
        return (len(self.all_events()), [self.status(number) for number in (1, 2, 3)],
                lifecycle_cli._epic_record(self.root, self.epic, comments=True)[0])

    def reason(self, number: int) -> str:
        shown = self.tracker("show", self.ids[number])
        return (shown[0] if isinstance(shown, list) else shown)["close_reason"]


class Shared:
    """Behaviour both backends share."""

    def test_approved_track_is_closed_with_the_reason(self):
        sha = self.commit()
        self.approve(1, sha, cycle=2)
        code, payload, _ = self.run_close(self.done(1, [sha]))
        self.assertEqual((0, "ok"), (code, payload["status"]), payload)
        self.assertEqual({self.ids[1]: "closed"}, self.actions(payload))
        expected = (f"commits {sha}; tests 1 passed: pytest -q; spec approved, code approved; cycle 2; "
                    "reviewer reviewer:claude:session-1")
        self.assertEqual(expected, self.detail(payload, 1))
        self.assertEqual("closed", self.status(1))
        self.assertEqual(expected, self.reason(1))
        self.assertEqual(f"gin execute prepare --workflow-id {WORKFLOW} --json", payload["next"])
        self.assertEqual((self.epic, WORKFLOW, None), (payload["epic"], payload["workflow_id"], payload["push"]))
        self.assertEqual(["id", "state", "action", "detail"], list(payload["tracks"][0]))

    def test_self_checked_track_reason_names_self_check(self):
        sha = self.commit()
        self.approve(1, sha, mode="self_check")
        code, payload, _ = self.run_close(self.done(1, [sha]))
        self.assertEqual(0, code, payload)
        self.assertTrue(self.detail(payload, 1).endswith("; cycle 1; reviewer self_check"), payload)

    def test_refuses_a_commit_missing_from_the_branch(self):
        git(self.root, "checkout", "-q", "-b", "elsewhere")
        stray = self.commit()
        git(self.root, "checkout", "-q", "feat/demo")
        self.approve(1, stray)
        code, payload, _ = self.run_close(self.done(1, [stray]))
        self.assertEqual((1, "refused"), (code, payload["status"]))
        self.assertEqual(f"commit {stray} is not on feat/demo", self.detail(payload, 1))
        self.assertEqual("in_progress", self.status(1))
        self.assertEqual("none", payload["next"])

    def test_closes_an_approved_track_whose_summary_lists_no_commit(self):
        sha = self.commit()
        self.approve(1, sha)
        code, payload, _ = self.run_close(self.done(1, []))
        self.assertEqual((0, {self.ids[1]: "closed"}), (code, self.actions(payload)), payload)
        self.assertTrue(self.detail(payload, 1).startswith(f"commits {sha}; "), payload)
        self.assertEqual("closed", self.status(1))

    def test_close_names_every_commit_since_the_start_in_order(self):
        first, second = self.commit(), self.commit()
        self.approve(1, second)
        code, payload, _ = self.run_close(self.done(1, [second]))
        self.assertEqual(0, code, payload)
        self.assertTrue(self.detail(payload, 1).startswith(f"commits {second}, {first}; "), payload)

    def test_refuses_a_track_without_a_commit_since_its_start(self):
        self.approve(1, self.started)
        code, payload, _ = self.run_close(self.done(1, []))
        self.assertEqual((1, f"no commit since its review base {self.started[:7]}"), (code, self.detail(payload, 1)))
        self.assertEqual("in_progress", self.status(1))

    def test_refuses_a_track_without_a_commit_when_no_review_is_recorded(self):
        code, payload, _ = self.run_close(self.done(1, []))
        self.assertEqual((1, "no approved review recorded"), (code, self.detail(payload, 1)))

    def test_a_sibling_commit_is_not_a_commit_of_the_track(self):
        sha = self.commit()
        self.approve(1, sha)
        self.approve(3, sha)  # track 3 committed nothing; its review head is the sibling's commit
        code, payload, _ = self.run_close(self.done(1, []), self.done(3, []))
        self.assertEqual((1, {self.ids[1]: "closed", self.ids[3]: "refused"}), (code, self.actions(payload)), payload)
        self.assertEqual(f"no commit since its review base {self.started[:7]}", self.detail(payload, 3))

    def test_a_sibling_commit_in_the_summary_is_not_a_commit_of_the_track(self):
        sha = self.commit()
        self.approve(1, sha)
        code, payload, _ = self.run_close(
            self.done(1, []), self.done(3, [sha], state="failed", cause="tests fail"))
        self.assertEqual((1, "refused"), (code, self.actions(payload)[self.ids[1]]), payload)

    def test_a_later_sibling_commit_does_not_refuse_a_reviewed_track(self):
        first = self.commit()
        self.approve(1, first)
        second = self.commit("src/tiny.py")
        self.approve(3, second)
        code, payload, _ = self.run_close(self.done(1, []), self.done(3, []))
        self.assertEqual((0, {self.ids[1]: "closed", self.ids[3]: "closed"}), (code, self.actions(payload)), payload)
        self.assertTrue(self.detail(payload, 1).startswith(f"commits {first}; "), payload)
        self.assertTrue(self.detail(payload, 3).startswith(f"commits {second}; "), payload)

    def test_a_track_worktree_refuses_a_commit_made_after_the_review(self):
        path = self.worktree(1)
        run_file = self.root / self.payload["run_file"]
        run = json.loads(run_file.read_text(encoding="utf-8"))
        next(item for item in run["tracks"] if item["id"] == self.ids[1]).update(worktree=str(path),
                                                                                  branch="feat/demo-t1")
        run_file.write_text(json.dumps(run), encoding="utf-8")
        (path / "a.py").write_text("1\n", encoding="utf-8")
        git(path, "add", "a.py")
        git(path, "commit", "-q", "-m", "a")
        reviewed = git(path, "rev-parse", "--short", "HEAD").strip()
        self.approve(1, reviewed)
        (path / "b.py").write_text("2\n", encoding="utf-8")
        git(path, "add", "b.py")
        git(path, "commit", "-q", "-m", "b")
        later = git(path, "rev-parse", "--short", "HEAD").strip()
        code, payload, _ = self.run_close(self.done(1, []))
        self.assertEqual((1, True), (code, self.detail(payload, 1).startswith(f"commit {later}")), payload)
        self.assertIn("is newer than the approved review", self.detail(payload, 1))
        self.assertEqual("in_progress", self.status(1))
        self.approve(1, later)
        self.assertEqual(0, self.run_close(self.done(1, []))[0])

    def test_refuses_without_an_approved_review_event(self):
        sha = self.commit()
        self.assertEqual("no approved review recorded", self.detail(self.run_close(self.done(1, [sha]))[1], 1))
        self.approve(1, sha, code="changes_requested")
        code, payload, _ = self.run_close(self.done(1, [sha]))
        self.assertEqual((1, "no approved review recorded"), (code, self.detail(payload, 1)))
        self.approve(1, sha)
        self.approve(2, sha)  # another track's review does not count
        self.assertEqual(0, self.run_close(self.done(1, [sha]))[0])

    def test_refuses_when_a_commit_is_newer_than_the_review(self):
        reviewed = self.commit()
        self.approve(1, reviewed)
        newer = self.commit()
        code, payload, _ = self.run_close(self.done(1, [reviewed, newer]))
        self.assertEqual((1, f"commit {newer} is newer than the approved review"), (code, self.detail(payload, 1)))
        self.assertEqual("in_progress", self.status(1))

    def test_refuses_a_self_check_on_non_docs_files(self):
        sha = self.commit("src/guide.py")
        self.approve(2, sha, mode="self_check")
        code, payload, _ = self.run_close(self.done(2, [sha]))
        self.assertEqual((1, "self check recorded on a diff with non-docs files"), (code, self.detail(payload, 2)))

    def test_refuses_a_self_check_when_an_unlisted_commit_has_non_docs_files(self):
        self.commit("src/guide.py")
        docs = self.commit("docs/guide.md")
        self.approve(2, docs, mode="self_check")
        code, payload, _ = self.run_close(self.done(2, [docs]))
        self.assertEqual((1, "self check recorded on a diff with non-docs files"), (code, self.detail(payload, 2)))

    def test_closes_a_self_check_on_docs_files(self):
        docs = self.commit("docs/guide.md")
        self.approve(2, docs, mode="self_check")
        self.assertEqual(0, self.run_close(self.done(2, []))[0])

    def test_refusal_closes_the_other_tracks_and_exits_1(self):
        sha = self.commit()
        self.approve(1, sha)
        other = self.commit("src/tiny.py")  # track 3 has no review
        code, payload, _ = self.run_close(self.done(3, [other]), self.done(1, [sha]))
        self.assertEqual((1, "refused"), (code, payload["status"]))
        self.assertEqual({self.ids[3]: "refused", self.ids[1]: "closed"}, self.actions(payload))
        self.assertEqual(["in_progress", "closed"], [self.status(3), self.status(1)])
        self.assertEqual(f"gin execute prepare --workflow-id {WORKFLOW} --json", payload["next"])

    def test_changes_requested_failed_and_blocked_stay_in_progress_with_an_event(self):
        code, payload, _ = self.run_close(
            self.entry(1, "changes_requested", open_findings=[{"id": "F1", "summary": "s", "location": "l"},
                                                              {"id": "F2", "summary": "s", "location": "l"}]),
            self.entry(2, "failed", cause="tests fail"), self.entry(3, "blocked", blocker="needs a key"))
        self.assertEqual((0, "ok", "none"), (code, payload["status"], payload["next"]))
        self.assertEqual(["left_in_progress"] * 3, [item["action"] for item in payload["tracks"]])
        self.assertEqual(["review cycle cap reached: F1, F2", "tests fail", "needs a key"],
                         [item["detail"] for item in payload["tracks"]])
        self.assertEqual(["in_progress"] * 3, [self.status(number) for number in (1, 2, 3)])
        held = self.events("execute.held")
        self.assertEqual([("changes_requested", "review cycle cap reached: F1, F2"), ("failed", "tests fail"),
                          ("blocked", "needs a key")],
                         [(event.payload["state"], event.payload["cause"]) for event in held])
        self.assertEqual([self.ids[1], self.ids[2], self.ids[3]], [event.payload["task_id"] for event in held])
        self.run_close(self.entry(2, "failed", cause="tests fail"))
        self.assertEqual(3, len(self.events("execute.held")))  # the same hold is one event

    def test_held_track_is_left_by_the_next_prepare(self):
        self.run_close(self.entry(2, "failed", cause="tests fail"))
        code, payload = self.prepare()
        left = {item["id"]: item["reason"] for item in payload["left"]}
        self.assertEqual("failed", left[self.ids[2]])

    def test_mixed_summary_exits_0(self):
        sha = self.commit()
        self.approve(1, sha)
        code, payload, _ = self.run_close(self.done(1, [sha]), self.entry(2, "failed", cause="x"),
                                          self.entry(3, "needs_clarification", question="which format?"))
        self.assertEqual((0, "ok"), (code, payload["status"]))
        self.assertEqual(["closed", "left_in_progress"], [item["action"] for item in payload["tracks"]][:2])
        self.assertIn(payload["tracks"][2]["action"], ("left_in_progress", "question_posted"))
        self.assertEqual(["closed", "in_progress", "in_progress"], [self.status(n) for n in (1, 2, 3)])

    def test_second_call_reports_already_closed_and_writes_nothing(self):
        sha = self.commit()
        self.approve(1, sha)
        summary = self.done(1, [sha], learn=[{"fact": "a fact", "evidence": "e"}])
        self.assertEqual(0, self.run_close(summary)[0])
        before = self.snapshot()
        code, payload, _ = self.run_close(summary)
        self.assertEqual((0, "ok", "none"), (code, payload["status"], payload["next"]))
        self.assertEqual({self.ids[1]: "already_closed"}, self.actions(payload))
        self.assertEqual(before, self.snapshot())

    def test_already_closed_is_skipped_before_any_check(self):
        self.close(1)
        code, payload, _ = self.run_close(self.done(1, []))  # no commit, no review: still not refused
        self.assertEqual((0, {self.ids[1]: "already_closed"}), (code, self.actions(payload)))

    def test_invalid_summary_exits_2_and_writes_nothing(self):
        sha = self.commit()
        self.approve(1, sha)
        before = self.snapshot()
        for value in ({"workflow_id": WORKFLOW, "epic": self.epic}, {"tracks": []}, [1]):
            (self.root / RESULTS).write_text(json.dumps(value), encoding="utf-8")
            code, _, err = self.close_cli()
            self.assertEqual(2, code, value)
            self.assertIn("invalid summary", err)
        broken = self.done(1, [sha])
        del broken["learn"]  # the valid first track must not be closed because the second is invalid
        self.write(self.done(2, [sha]), broken)
        self.assertEqual((2, True), (self.close_cli()[0], "invalid summary" in self.close_cli()[2]))
        (self.root / RESULTS).write_text("not json", encoding="utf-8")
        code, _, err = self.close_cli()
        self.assertEqual((2, True), (code, "is not JSON" in err))
        (self.root / RESULTS).unlink()
        code, _, err = self.close_cli()
        self.assertEqual((2, True), (code, "cannot read results file" in err))
        self.assertEqual(before, self.snapshot())

    def close_cli(self) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["execute", "close", "--workflow-id", WORKFLOW, "--results", RESULTS, "--json",
                             "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_unknown_track_exits_2(self):
        sha = self.commit()
        self.approve(1, sha)
        before = self.snapshot()
        stranger = {**self.done(1, [sha]), "id": self.ids[4]}  # a real bead that the run file does not hold
        self.write(self.done(1, [sha]), stranger)
        code, _, err = self.close_cli()
        self.assertEqual(2, code)
        self.assertIn(f"summary names {self.ids[4]}, which the run file does not hold", err)
        self.assertEqual(before, self.snapshot())

    def test_missing_run_file_exits_2(self):
        (self.root / self.payload["run_file"]).unlink()
        sha = self.commit()
        self.approve(1, sha)
        self.write(self.done(1, [sha]))
        code, _, err = self.close_cli()
        self.assertEqual(2, code)
        self.assertIn("cannot read run file", err)
        self.assertEqual("in_progress", self.status(1))

    def test_summary_of_another_workflow_or_epic_exits_2(self):
        path = self.write(self.done(1, []))
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, value in (("workflow_id", "other"), ("epic", "x-1")):
            path.write_text(json.dumps({**data, key: value}), encoding="utf-8")
            self.assertEqual(2, self.close_cli()[0], key)

    def test_text_output_has_one_line_per_track(self):
        sha = self.commit()
        self.approve(1, sha)
        code, out, _ = self.run_close(self.done(1, [sha]), self.entry(2, "failed", cause="tests fail"), text=True)
        lines = out.strip().splitlines()
        self.assertEqual(0, code)
        self.assertEqual(2, len(lines), out)
        self.assertTrue(lines[0].startswith(f"{self.ids[1]}: closed (commits {sha}"), lines)
        self.assertEqual(f"{self.ids[2]}: left_in_progress (tests fail)", lines[1])


class MarkdownTests(Shared, CloseBase):
    backend = "markdown"

    def test_markdown_backend_prints_the_question(self):
        code, out, _ = self.run_close(self.entry(1, "needs_clarification", question="which format?"), text=True)
        self.assertEqual(0, code)
        self.assertIn("which format?", out)
        self.assertIn(f"{self.ids[1]}: left_in_progress", out)
        self.assertEqual("in_progress", self.status(1))


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class BeadsTests(Shared, CloseBase):
    backend = "beads"

    def comments(self) -> list[str]:
        record = lifecycle_cli._epic_record(self.root, self.epic, comments=True)[0]
        return [str(comment["text"]) for comment in record.get("comments") or []]

    def test_needs_clarification_posts_the_question_and_keeps_in_progress(self):
        code, payload, _ = self.run_close(self.entry(1, "needs_clarification", question="which format?"))
        self.assertEqual((0, {self.ids[1]: "question_posted"}), (code, self.actions(payload)))
        self.assertIn(f"[gin question] {self.ids[1]}: which format?", self.comments())
        self.assertEqual("in_progress", self.status(1))

    def test_the_same_question_is_posted_once(self):
        summary = self.entry(1, "needs_clarification", question="which format?")
        self.run_close(summary)
        code, payload, _ = self.run_close(summary)
        self.assertEqual((0, {self.ids[1]: "left_in_progress"}), (code, self.actions(payload)))
        self.assertEqual(1, len([text for text in self.comments() if "[gin question]" in text]))
        self.comment(f"[gin answer] {self.ids[1]}: JSON lines")
        self.run_close(summary)  # answered, so the same question may be asked again
        self.assertEqual(2, len([text for text in self.comments() if "[gin question]" in text]))

    def test_learn_entries_are_posted_on_the_epic(self):
        learn = [{"fact": "the cache is keyed by path.", "evidence": "tests pass"}, {"fact": "", "evidence": "none"}]
        code, payload, _ = self.run_close(self.entry(1, "failed", cause="x", learn=learn))
        self.assertEqual(0, code)
        self.assertIn(f"[gin learn] execute {self.ids[1]}: the cache is keyed by path. Evidence: tests pass",
                      self.comments())
        self.assertIn("warning: learn entry without fact is not posted", self.detail(payload, 1))
        self.run_close(self.entry(1, "failed", cause="x", learn=learn))
        self.assertEqual(1, len([text for text in self.comments() if "[gin learn]" in text]))

    def comment(self, text: str) -> None:
        self.tracker("comments", "add", self.epic, text)

    def test_prepare_after_close_selects_the_newly_ready_track(self):
        sha = self.commit()
        self.approve(1, sha)
        self.assertEqual(0, self.run_close(self.done(1, [sha]))[0])
        payload = self.ready()
        self.assertEqual({2, 3, 6}, {entry["number"] for entry in payload["tracks"]})

    def test_prepare_after_an_answer_carries_it(self):
        self.run_close(self.entry(1, "needs_clarification", question="which format?"))
        left = {item["id"]: item["reason"] for item in self.prepare()[1]["left"]}
        self.assertEqual("question", left[self.ids[1]])
        self.comment(f"[gin answer] {self.ids[1]}: JSON lines")
        entry = next(entry for entry in self.ready()["tracks"] if entry["id"] == self.ids[1])
        self.assertEqual([{"question": "which format?", "answer": "JSON lines"}], entry["answers"])


if __name__ == "__main__":
    unittest.main()
