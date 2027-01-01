"""`gin batch close` and `gin batch report`: question numbering, measurement and failure comments, the commit and
lint refusals, the question list and review table, `--epics`, `--abandon`, and the report sums. The tests that need
Beads carry the skip guard; the invalid-summary test needs none."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_batch_prepare import SKILLS, TQ_SECTION, commit_on, spec_text  # noqa: E402
from test_orchestrate import ENV, TRACK_1, git, make_template, plan_text  # noqa: E402
from workflow_core import batch, batch_cli, orchestrate  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402


def run(root: Path, command: str, *argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(["batch", command, *argv, "--repository", str(root)])
    return code, out.getvalue(), err.getvalue()


def question(ident: str, text: str, klass: str = "asked", options=("alpha", "beta"), tq: str | None = None,
             rejected: bool = False) -> dict:
    return {"id": ident, "text": text, "class": klass, "answer": None, "citation": None,
            "options": list(options), "tq": tq, "rejected": rejected}


def entry(epic: str, file: str | None = None, commits=(), questions=(), state: str = "drafted",
          cause: str | None = None) -> dict:
    return {"epic": epic, "state": state, "cause": cause, "file": file, "commits": list(commits), "points": None,
            "questions": list(questions)}


class InvalidSummary(unittest.TestCase):
    def test_invalid_summary_exits_2(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_template(Path(directory) / "repo")
            results = Path(directory) / "results.json"
            for body in ({"stage": "spec", "epics": []}, {"stage": "plan", "epics": [], "pending": []}):
                results.write_text(json.dumps(body), encoding="utf-8")
                code, out, err = run(root, "close", "--stage", "spec", "--results", str(results))
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith("error: "), err)
            results.write_text("not json", encoding="utf-8")
            self.assertEqual(run(root, "close", "--stage", "spec", "--results", str(results))[0], 2)
            self.assertEqual(run(root, "close", "--stage", "spec", "--results", str(results) + ".missing")[0], 2)


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class OnBeads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        root = make_template(Path(cls._templates.name) / "repo", "providers.task_tracking=beads")
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("clarify:\n  max_questions: 3\n")
        git(root, "commit", "-q", "-am", "max questions")
        init_beads(root)
        cls.template = root

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CODE_DISABLE_WORKFLOWS"}
        patcher = mock.patch.dict(os.environ, {**environment, "CLAUDE_CONFIG_DIR": directory.name}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.results = Path(directory.name) / "results.json"

    def tracker(self, *argv: str):
        return orchestrate._tracker(self.root, list(argv))

    def epic(self, title: str, *labels: str) -> str:
        made = self.tracker("create", title, "-t", "epic", "-d", "Do the thing.", "--labels",
                            ",".join(("kind:capability", *labels)))
        return (made[0] if isinstance(made, list) else made)["id"]

    def comment(self, bead: str, text: str) -> None:
        self.tracker("comments", "add", bead, text)

    def show(self, bead: str) -> dict:
        shown = self.tracker("show", bead, "--include-comments")
        return shown[0] if isinstance(shown, list) else shown

    def labels(self, bead: str) -> list[str]:
        return sorted(self.show(bead).get("labels") or [])

    def comments(self, bead: str) -> list[str]:
        return [item["text"] for item in self.show(bead).get("comments") or []]

    def state(self) -> dict[str, tuple[list[str], list[str]]]:
        rows = self.tracker("list", "--all", "--limit", "0")
        shown = self.tracker("show", *[row["id"] for row in rows], "--include-comments")
        return {record["id"]: (sorted(record.get("labels") or []),
                               [item["text"] for item in record.get("comments") or []]) for record in shown}

    def draft(self, title: str, text=spec_text) -> dict:
        """Prepare a new epic (worktree, label), commit its spec in the worktree, and return what `close` needs."""
        epic = self.epic(title)
        code, out, err = run(self.root, "prepare", "--stage", "spec", epic, "--skills", str(SKILLS), "--json")
        self.assertEqual(code, 0, err)
        [item] = json.loads(out)["draft"]
        worktree, file = Path(item["worktree"]), item["output"]
        (worktree / file).parent.mkdir(parents=True, exist_ok=True)
        (worktree / file).write_text(text(epic), encoding="utf-8")
        git(worktree, "add", file)
        git(worktree, "commit", "-q", "-m", f"docs(spec): {title} ({epic})")
        return {"epic": epic, "worktree": worktree, "file": file, "branch": item["branch"],
                "sha": git(worktree, "rev-parse", "HEAD")}

    def draft_plan(self, title: str, notes: str = "", open_tq: bool = False, text=None) -> dict:
        """An epic with a confirmed spec, prepared for the plan stage, with a plan committed in its worktree."""
        epic = self.epic(title)
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
                event_type="requirement.confirmed", workflow_id=epic, payload={"evidence": "spec.md"}))
        commit_on(self.root, "feat/x", ".planning/specs/2026-01-01-x-design.md",
                  spec_text(epic) + TQ_SECTION.format(decision="  Decision: flock\n"))
        code, out, err = run(self.root, "prepare", "--stage", "plan", epic, "--skills", str(SKILLS), "--json")
        self.assertEqual(code, 0, err)
        [item] = json.loads(out)["draft"]
        worktree, file = Path(item["worktree"]), item["output"]
        if open_tq:
            spec = worktree / item["spec"]
            spec.write_text(spec.read_text(encoding="utf-8") + "- TQ-2: Which queue?\n", encoding="utf-8")
            git(worktree, "add", item["spec"])
        body = text(epic) if text else plan_text(TRACK_1).replace(
            "# Plan: Demo\n", f"# Plan: Demo\n\nEpic: {epic}\n\n## Objective\nShip it.\n\nThen more.\n{notes}", 1)
        (worktree / file).parent.mkdir(parents=True, exist_ok=True)
        (worktree / file).write_text(body, encoding="utf-8")
        git(worktree, "add", file)
        git(worktree, "commit", "-q", "-m", f"docs(plan): {title} ({epic})")
        return {"epic": epic, "worktree": worktree, "file": file, "branch": item["branch"],
                "sha": git(worktree, "rev-parse", "HEAD")}

    def close(self, *entries: dict, pending=(), stage: str = "spec", extra=()) -> tuple[int, str, str]:
        self.results.write_text(json.dumps({"stage": stage, "epics": list(entries), "pending": list(pending)}),
                                encoding="utf-8")
        return run(self.root, "close", "--stage", stage, "--results", str(self.results), *extra)

    def ok(self, *entries: dict, **kwargs) -> str:
        code, out, err = self.close(*entries, **kwargs)
        self.assertEqual(code, 0, err)
        return out

    def test_questions_get_increasing_numbers(self):
        made = self.draft("Numbered")
        epic = made["epic"]
        for text in ("[gin question] spec-1: Old one? | a | b", "[gin answer] spec-1: a",
                     "[gin question] spec-2: Old two? | a | b", "[gin answer] spec-2: b"):
            self.comment(epic, text)
        out = self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Which store?", options=("sqlite", "files")), question("q2", "Retry how?")]))
        added = [text for text in self.comments(epic) if "spec-3" in text or "spec-4" in text]
        self.assertEqual(sorted(added), ["[gin question] spec-3: Which store? | sqlite | files",
                                         "[gin question] spec-4: Retry how? | alpha | beta"])
        self.assertEqual(out.splitlines()[:6], [
            epic, f"{epic}-3: Which store?", "  1. sqlite (recommended)", "  2. files",
            f"{epic}-4: Retry how?", "  1. alpha (recommended)"])
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_an_answered_question_is_not_posted_again(self):
        made = self.draft("Reasked")
        epic = made["epic"]
        for text in ("[gin question] spec-1: Which store? | sqlite | files", "[gin answer] spec-1: files"):
            self.comment(epic, text)
        self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Which store?", options=("sqlite", "files")), question("q2", "Retry how?")]))
        asked = [text for text in self.comments(epic) if text.startswith("[gin question]")]
        self.assertEqual(asked, ["[gin question] spec-1: Which store? | sqlite | files",
                                 "[gin question] spec-2: Retry how? | alpha | beta"])

    def test_a_question_answered_while_rejected_is_not_posted_again(self):
        made = self.draft("Reasked rejected")
        epic = made["epic"]
        for text in ("[gin question] spec-1: Which store? (citation rejected) | sqlite | files",
                     "[gin answer] spec-1: files"):
            self.comment(epic, text)
        self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Which store?", options=("sqlite", "files"))]))
        asked = [text for text in self.comments(epic) if text.startswith("[gin question]")]
        self.assertEqual(asked, ["[gin question] spec-1: Which store? (citation rejected) | sqlite | files"])

    def test_tq_questions_get_no_comment(self):
        made = self.draft("Technical")
        epic = made["epic"]
        self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "TQ-1 Which lock?", tq="TQ-1"), question("q2", "Which name?")]))
        asked = [text for text in self.comments(epic) if text.startswith("[gin question]")]
        self.assertEqual(asked, ["[gin question] spec-1: Which name? | alpha | beta"])
        self.assertIn("asked=2", " ".join(self.comments(epic)))

    def test_plan_question_list_includes_open_tqs(self):
        made = self.draft_plan("Needs answers", open_tq=True)
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Which name?"), question("q2", "TQ-2 Which queue?", tq="TQ-2")]), stage="plan")
        self.assertEqual([text for text in self.comments(epic) if text.startswith("[gin question]")],
                         ["[gin question] plan-1: Which name? | alpha | beta"])
        self.assertEqual(out.splitlines(), [epic, f"{epic}-1: Which name?", "  1. alpha (recommended)", "  2. beta",
                                            f"{epic}-TQ2: Which queue?"])
        code, shown, _ = run(self.root, "close", "--stage", "plan", "--epics", epic, "--json")
        payload = json.loads(shown)
        self.assertEqual(payload["view"], "questions")
        self.assertEqual([(item["key"], item["text"], item["options"]) for item in payload["questions"]],
                         [("plan-1", "Which name?", ["alpha", "beta"]), ("TQ-2", "Which queue?", [])])

    def test_plan_orchestrate_check_failure_fails_the_epic(self):
        made = self.draft_plan("Broken plan", text=lambda epic: f"# Plan: Broken\n\nEpic: {epic}\n")
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [question("q1", "Which?")]), stage="plan")
        [text] = self.comments(epic)
        self.assertTrue(text.startswith("[gin batch] plan: failed orchestrate --check: "), text)
        self.assertEqual(out.strip(), f"{epic}: failed {text.removeprefix('[gin batch] plan: failed ')}")
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_plan_review_table_lists_approvals(self):
        notes = ("\n## Notes\n- Approval needed: skip worktrees\n- Approval needed: change of execution strategy\n"
                 "- Approval needed: not a known one\n")
        made = self.draft_plan("Reviewed plan", notes=notes)
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Where?", klass="evidence"), question("q2", "How?", klass="assumed")]), stage="plan")
        self.assertEqual(out.splitlines(), [
            "| Epic | Step | File | Summary | Assumptions | Citations | Approvals |", "|---|---|---|---|---|---|---|",
            f"| {epic} | plan_review | {made['file']} | Ship it. Then more. | 1 | 1 | "
            "skip worktrees, change of execution strategy |"])
        code, shown, _ = run(self.root, "close", "--stage", "plan", "--epics", epic, "--json")
        [row] = json.loads(shown)["review"]
        self.assertEqual((row["step"], row["file"], row["approvals"]),
                         ("plan_review", made["file"], ["skip worktrees", "change of execution strategy"]))

    def test_measurement_comment_counts(self):
        made = self.draft("Measured")
        epic = made["epic"]
        self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Where?", klass="evidence"), question("q2", "How?", klass="assumed"),
            question("q3", "Why?", klass="asked"),
            question("q4", "Which?", klass="asked", rejected=True)]))
        self.assertIn("[gin batch] spec: evidence=2 assumed=1 asked=2 citations_rejected=1", self.comments(epic))

    def test_failed_epic_gets_failure_comment_and_label_removed(self):
        epic = self.epic("Stops")
        self.tracker("update", epic, "--add-label", batch.DRAFTING)
        code, out, err = self.close(entry(epic, state="failed", cause="agent stopped"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.comments(epic), ["[gin batch] spec: failed agent stopped"])
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        self.assertEqual(out.strip(), f"{epic}: failed agent stopped")

    def test_rejected_citation_appears_in_question_list(self):
        made = self.draft("Rejected")
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Which store?", klass="asked", rejected=True, options=("sqlite", "files"))]))
        self.assertIn("[gin question] spec-1: Which store? (citation rejected) | sqlite | files",
                      self.comments(epic))
        self.assertIn(f"{epic}-1: Which store? (citation rejected)", out.splitlines())
        code, shown, _ = run(self.root, "close", "--stage", "spec", "--epics", epic, "--json")
        payload = json.loads(shown)
        self.assertEqual(payload["questions"], [{"epic": epic, "key": "spec-1", "options": ["sqlite", "files"],
                                                 "text": "Which store? (citation rejected)", "rejected": True}])

    def test_commit_outside_branch_fails_the_epic(self):
        made = self.draft("Elsewhere")
        epic = made["epic"]
        git(self.root, "commit", "-q", "--allow-empty", "-m", "on main only")
        stray = git(self.root, "rev-parse", "HEAD")
        out = self.ok(entry(epic, made["file"], [made["sha"], stray], [question("q1", "Which?")]))
        cause = f"commit {stray} is not on {made['branch']}"
        self.assertEqual(self.comments(epic), [f"[gin batch] spec: failed {cause}"])
        self.assertEqual(out.strip(), f"{epic}: failed {cause}")
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_commit_reported_with_a_subject_is_accepted(self):
        made = self.draft("Subject")
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [f"{made['sha']} docs(spec): Subject ({epic})"],
                            [question("q1", "Which?")]))
        self.assertNotIn("failed", out)

    def test_commit_without_a_sha_fails_the_epic(self):
        made = self.draft("Nosha")
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], ["docs(spec): no sha here"], [question("q1", "Which?")]))
        self.assertEqual(out.strip(), f"{epic}: failed commit docs(spec): no sha here is not on {made['branch']}")

    def test_lint_failure_fails_the_epic(self):
        made = self.draft("Broken", text=lambda epic: f"# Broken\n\nEpic: {epic}\n")
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [question("q1", "Which?")]))
        [text] = self.comments(epic)
        self.assertTrue(text.startswith("[gin batch] spec: failed spec lint: "), text)
        self.assertEqual(out.strip(), f"{epic}: failed {text.removeprefix('[gin batch] spec: failed ')}")
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_too_large_labels_and_writes_no_questions(self):
        made = self.draft("Large")
        epic = made["epic"]
        questions = [question(f"q{n}", f"Q{n}?") for n in range(4)]
        out = self.ok(entry(epic, made["file"], [made["sha"]], questions))
        self.assertEqual(self.comments(epic), ["[gin batch] spec: too large, split"])
        self.assertEqual(self.labels(epic), sorted(["kind:capability", batch.TOO_LARGE]))
        self.assertEqual(out.strip(), f"{epic}: too large, split")
        payload = json.loads(self.ok(entry(epic, made["file"], [made["sha"]], questions), extra=("--json",)))
        self.assertEqual((payload["too_large"], payload["questions"], payload["review"]), ([epic], [], []))

    def test_review_table_when_no_questions(self):
        goal = "First line.\nSecond line.\n\nThird line.\nFourth line."
        made = self.draft("Reviewed", text=lambda epic: spec_text(epic).replace("A thing.", goal))
        epic = made["epic"]
        out = self.ok(entry(epic, made["file"], [made["sha"]], [
            question("q1", "Where?", klass="evidence"), question("q2", "There?", klass="evidence"),
            question("q4", "How?", klass="assumed")]))
        self.assertEqual(out.splitlines(), [
            "| Epic | Step | File | Summary | Assumptions | Citations |", "|---|---|---|---|---|---|",
            f"| {epic} | spec_review | {made['file']} | First line. Second line. Third line. | 1 | 2 |"])
        code, shown, _ = run(self.root, "close", "--stage", "spec", "--epics", epic, "--json")
        payload = json.loads(shown)
        self.assertEqual((payload["stage"], payload["view"], payload["questions"], payload["failed"]),
                         ("spec", "review", [], []))
        self.assertEqual(payload["review"], [{
            "epic": epic, "step": "spec_review", "file": made["file"],
            "summary": "First line. Second line. Third line.", "assumptions": 1, "citations": 2}])

    def test_review_table_lists_failed_epics_last(self):
        made = self.draft("Fine")
        failed = self.epic("Failing")
        out = self.ok(entry(failed, state="failed", cause="agent stopped"),
                      entry(made["epic"], made["file"], [made["sha"]], []))
        lines = out.splitlines()
        self.assertEqual(lines[-1], f"{failed}: failed agent stopped")
        self.assertIn(made["epic"], lines[2])

    def test_epics_flag_writes_nothing(self):
        asked = self.epic("Asked")
        self.comment(asked, "[gin question] spec-1: Which store? | sqlite | files")
        held = self.epic("Held", batch.DRAFTING)
        before = self.state()
        code, out, err = run(self.root, "close", "--stage", "spec", "--epics", asked, held)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines(), [asked, f"{asked}-1: Which store?", "  1. sqlite (recommended)",
                                            "  2. files"])
        self.assertEqual(self.state(), before)
        self.assertFalse((self.root / ".agent-workflow/runtime/batch.lock").exists())
        self.assertFalse((self.root / ".planning/worktrees").exists())

    def test_abandon_removes_only_the_label(self):
        epic = self.epic("Stuck", batch.DRAFTING, "roadmap")
        self.comment(epic, "keep me")
        code, out, err = run(self.root, "close", "--abandon", epic)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.strip(), f"{epic}: abandoned")
        self.assertEqual(self.labels(epic), ["kind:capability", "roadmap"])
        self.assertEqual(self.comments(epic), ["keep me"])
        code, out, _ = run(self.root, "close", "--abandon", epic)
        self.assertEqual((code, out.strip()), (0, f"{epic}: not held"))
        self.assertEqual(run(self.root, "close", "--abandon", "t-nope")[0], 1)

    def test_report_json_sums(self):
        first, second, silent = self.epic("One"), self.epic("Two"), self.epic("Silent")
        m = batch.measurement_comment
        self.comment(first, m("spec", {"evidence": 2, "assumed": 1, "asked": 1, "citations_rejected": 0}))
        self.comment(first, "[gin batch] spec review: corrected=1 answers_changed=2")
        self.comment(second, m("spec", {"evidence": 3, "assumed": 0, "asked": 2, "citations_rejected": 1}))
        self.comment(silent, "just a note")
        code, out, err = run(self.root, "report", "--json")
        self.assertEqual((code, err), (0, ""))
        report = json.loads(out)
        self.assertEqual(sorted(report["epics"]), sorted([first, second]))
        self.assertEqual(report["epics"][first]["spec"]["corrected"], 1)
        self.assertEqual((report["total"]["evidence"], report["total"]["asked"], report["total"]["runs"]), (5, 3, 3))
        self.assertEqual(report["stages"]["spec"]["citations_rejected"], 1)
        code, out, _ = run(self.root, "report", "--json", second)
        self.assertEqual(list(json.loads(out)["epics"]), [second])
        code, out, _ = run(self.root, "report")
        self.assertEqual(code, 0)
        self.assertIn(first, out)
        self.assertIn("Total", out)
        self.assertEqual(run(self.root, "report", "t-nope")[0], 1)

    def test_report_without_ids_reads_only_epics_with_comments(self):
        measure = batch.measurement_comment("spec", {"evidence": 1, "assumed": 0, "asked": 0, "citations_rejected": 0})
        measured, shipped, silent = self.epic("Measured"), self.epic("Shipped"), self.epic("Silent")
        self.comment(measured, measure)
        self.comment(shipped, measure)
        self.tracker("close", shipped)
        made = self.tracker("create", "Done task", "-t", "task", "-d", "Done.")
        task = (made[0] if isinstance(made, list) else made)["id"]
        self.comment(task, measure)
        self.tracker("close", task)
        with mock.patch.object(batch_cli, "_tracker", wraps=batch_cli._tracker) as spy:
            code, out, err = run(self.root, "report", "--json")
        self.assertEqual((code, err), (0, ""))
        shown = {bead for call in spy.call_args_list if call.args[1][0] == "show"
                 for bead in call.args[1][1:] if not bead.startswith("--")}
        self.assertEqual(shown, {measured, shipped}, f"{silent} has no comment, {task} is no epic")
        self.assertEqual(sorted(json.loads(out)["epics"]), sorted([measured, shipped]))


if __name__ == "__main__":
    unittest.main()
