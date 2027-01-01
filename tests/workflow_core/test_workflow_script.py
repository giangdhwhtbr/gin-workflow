"""The run-tracks workflow script: static checks, and its behaviour under node with stubbed agents."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from workflow_core import execute_schemas as es

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins/gin-workflow/src/workflows/run-tracks.js"
META_PREFIX = "export const meta = "
SHA = "bbba2fd"
SHA2 = "ccc1234"
NODE = shutil.which("node")

# Runs the script body as the workflow runtime does: an async function with the globals as parameters.
# A stub answers each agent() call from the queue of its label; it records every call and the order in
# which calls start and end.
RUNNER = r"""
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const body = fs.readFileSync(input.script, 'utf8').replace(/^export const meta/m, 'const meta');
const calls = [], order = [], missing = [], parallels = [];
const tick = () => new Promise(resolve => setTimeout(resolve, 0));
async function agent(prompt, opts) {
  calls.push({prompt, opts: {...opts, schema: opts.schema ? Object.keys(opts.schema.properties) : null}});
  order.push('start:' + opts.label);
  await tick();
  const queue = input.responses[opts.label] || [];
  order.push('end:' + opts.label);
  if (!queue.length) { missing.push(opts.label); throw new Error('no stub for ' + opts.label); }
  const answer = queue.shift();
  if (answer && answer.__throw) throw new Error(answer.__throw);
  return answer;
}
async function parallel(thunks) {
  parallels.push(thunks.length);
  return Promise.all(thunks.map(thunk => thunk().catch(() => null)));
}
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const run = new AsyncFunction('args', 'agent', 'parallel', 'phase', 'log', body);
run(input.args, agent, parallel, () => {}, () => {}).then(result => {
  process.stdout.write(JSON.stringify({result, calls, order, missing, parallels}));
}, error => { process.stderr.write(String(error && error.stack || error)); process.exit(1); });
"""


def source() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def literal(text: str, prefix: str) -> object:
    start = text.index(prefix) + len(prefix)
    return json.JSONDecoder().raw_decode(text, start)[0]


def track(bead="t.1", *, mode="independent", reason=None, cycle=1, max_cycles=3, model="sonnet",
          effort="medium", files=("a.py",), role="backend", base=None):
    return {"id": bead, "number": 1, "title": "Track", "plan": ".planning/plans/p.md",
            "text_file": f"/r/.agent-workflow/runtime/execute/{bead}.md", "files": list(files), "reads": [],
            "provider_role": role, "worktree": f"/w/{bead}",
            "branch": "feat/topic", "developer": {"model": model, "effort": effort, "actor": f"developer:claude:{bead}"},
            "review": {"mode": mode, "reason": reason, "model": model, "effort": effort,
                       "actor": "reviewer:claude:session-1", "cycle": cycle, "base": base},
            "max_cycles": max_cycles, "validation": ["pytest"], "run_at": "track", "answers": []}


def dev(bead="t.1", status="done", *, commits=(SHA,), changed=("a.py",), self_check="skipped", **changes):
    value = {"status": status, "task_id": bead, "summary": "did the work", "base": "aaa0000",
             "changed_files": list(changed), "commits": list(commits),
             "tests": [{"command": "pytest", "status": "passed"}], "evidence": [], "question": None,
             "blockers": [], "self_check": self_check}
    value.update(changes)
    return value


def rev(bead="t.1", spec="approved", code="approved", *, findings=(), recorded=True):
    return {"task_id": bead, "spec": spec, "code": code, "findings": list(findings), "notes": [],
            "recorded": recorded, "head": SHA}


FINDING = {"id": "F1", "severity": "IMPORTANT", "summary": "missing check", "location": "a.py:3", "fix": "add it"}


def run(tracks, responses, *, parallel=False):
    return run_raw({"workflow_id": "wf-1", "epic": "ep", "parallel": parallel, "tracks": tracks}, responses)


def run_raw(args, responses):
    with tempfile.TemporaryDirectory() as tmp:
        runner = Path(tmp) / "runner.cjs"
        runner.write_text(RUNNER, encoding="utf-8")
        done = subprocess.run([NODE, str(runner)], input=json.dumps(
            {"script": str(SCRIPT), "args": json.dumps(args), "responses": responses}),
            text=True, capture_output=True, check=False, timeout=60)
    if done.returncode:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout)


def entry(out, bead="t.1"):
    return next(item for item in out["result"]["tracks"] if item["id"] == bead)


class StaticTests(unittest.TestCase):
    def test_script_starts_with_the_meta_export(self):
        self.assertTrue(source().startswith(META_PREFIX))

    def test_meta_is_a_json_literal(self):
        meta = literal(source(), META_PREFIX)
        self.assertEqual("run-tracks", meta["name"])
        self.assertEqual(["Develop", "Review", "Fix"], [phase["title"] for phase in meta["phases"]])

    def test_phase_titles_match_meta(self):
        titles = {phase["title"] for phase in literal(source(), META_PREFIX)["phases"]}
        used = set()
        for expression in re.findall(r"\bphase: ([^,}\n]+)", source()):
            used.update(re.findall(r"'([^']*)'", expression))
        self.assertEqual(titles, used)

    def test_schemas_equal_the_python_schemas(self):
        text = source()
        for name, schema in (("DEVELOPER_SCHEMA", es.DEVELOPER_RESULT), ("REVIEWER_SCHEMA", es.REVIEWER_RESULT)):
            with self.subTest(name=name):
                line = next(line for line in text.splitlines() if line.startswith(f"const {name} = "))
                self.assertEqual(json.loads(json.dumps(schema)), json.loads(line[len(f"const {name} = "):]))

    def test_no_forbidden_call(self):
        text = source()
        for forbidden in ("Date.now", "Math.random", "new Date()", "require(", "process.", "isolation"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)
        self.assertIsNone(re.search(r"\bimport\b", text))

    def test_agent_types_are_the_gin_agents(self):
        self.assertEqual({"gin:developer", "gin:code-reviewer"}, set(re.findall(r"agentType: '([^']+)'", source())))

    @unittest.skipUnless(NODE, "node is not installed")
    def test_script_parses(self):
        body = source().replace(META_PREFIX, "const meta = ", 1)
        with tempfile.TemporaryDirectory() as tmp:
            wrapped = Path(tmp) / "wrapped.cjs"
            wrapped.write_text(f"async function main(args, agent, parallel, phase, log) {{\n{body}\n}}\n",
                               encoding="utf-8")
            done = subprocess.run([NODE, "--check", str(wrapped)], text=True, capture_output=True, check=False)
        self.assertEqual(0, done.returncode, done.stderr)


@unittest.skipUnless(NODE, "node is not installed")
class BehaviourTests(unittest.TestCase):
    def assert_valid(self, out):
        es.validate_summary(out["result"])
        self.assertEqual([], out["missing"])

    def test_independent_track_is_approved_after_one_review(self):
        out = run([track()], {"t.1 develop": [dev()], "t.1 review 1": [rev()]})
        self.assert_valid(out)
        item = entry(out)
        self.assertEqual("approved", item["state"])
        self.assertEqual([SHA], item["commits"])
        self.assertEqual({"mode": "independent", "spec": "approved", "code": "approved", "cycles": 1,
                          "actor": "reviewer:claude:session-1"}, item["review"])
        types = [call["opts"]["agentType"] for call in out["calls"]]
        self.assertEqual(["gin:developer", "gin:code-reviewer"], types)
        review_prompt = out["calls"][1]["prompt"]
        self.assertIn("git diff aaa0000..HEAD", review_prompt)
        self.assertIn("gin reviewer record --task-id t.1 --mode independent", review_prompt)
        self.assertIn("--actor reviewer:claude:session-1", review_prompt)
        self.assertIn("gin rules --files $(git diff --name-only aaa0000..HEAD)", review_prompt)
        self.assertIn("/w/t.1", out["calls"][0]["prompt"])
        self.assertIn("Track text: read the file /r/.agent-workflow/runtime/execute/t.1.md.", out["calls"][0]["prompt"])
        self.assertIn("Requirement: the track text in /r/.agent-workflow/runtime/execute/t.1.md.", review_prompt)

    def test_bad_input_throws(self):
        whole = track()
        whole["text"] = whole.pop("text_file")  # a track of the whole prepare JSON, not of its args
        for args in ({"workflow_id": "wf-1", "epic": "ep", "parallel": False, "tracks": [whole]},
                     {"workflow_id": "wf-1", "tracks": {}}, None):
            with self.subTest(args=args):
                with self.assertRaisesRegex(AssertionError, "run-tracks needs the args of gin execute prepare"):
                    run_raw(args, {})

    def test_resumed_track_reviews_from_the_recorded_base(self):
        out = run([track(base="bbb0000")], {"t.1 develop": [dev()], "t.1 review 1": [rev()]})
        self.assert_valid(out)
        prompt = out["calls"][1]["prompt"]
        self.assertIn("git diff bbb0000..HEAD", prompt)
        self.assertIn("gin rules --files $(git diff --name-only bbb0000..HEAD)", prompt)
        self.assertNotIn("aaa0000..HEAD", prompt)

    def test_review_after_a_recorded_self_check_starts_at_cycle_1(self):
        out = run([track(mode="self_check", reason="docs_only", cycle=2)],
                  {"t.1 develop": [dev(changed=("b.py",), self_check="recorded")], "t.1 review 1": [rev()]})
        self.assert_valid(out)
        self.assertEqual(1, entry(out)["review"]["cycles"])
        self.assertEqual("t.1 review 1", out["calls"][1]["opts"]["label"])

    def test_self_checked_track_runs_no_reviewer(self):
        out = run([track(mode="self_check", reason="docs_only", files=("docs/a.md",))],
                  {"t.1 develop": [dev(changed=("docs/a.md",), self_check="recorded")]})
        self.assert_valid(out)
        item = entry(out)
        self.assertEqual("approved", item["state"])
        self.assertEqual({"mode": "self_check", "spec": "approved", "code": "approved", "cycles": 1,
                          "actor": "developer:claude:t.1"}, item["review"])
        self.assertEqual(1, len(out["calls"]))
        self.assertIn("--mode self_check --spec approved --code approved --actor developer:claude:t.1",
                      out["calls"][0]["prompt"])

    def test_the_self_check_prompt_names_no_skill(self):
        out = run([track(mode="self_check", reason="docs_only", files=("docs/a.md",))],
                  {"t.1 develop": [dev(changed=("docs/a.md",), self_check="recorded")]})
        line = next(l for l in out["calls"][0]["prompt"].splitlines() if "--mode self_check" in l)
        self.assertNotIn("skill", line)
        for needle in ("re-read the diff", "debug leftovers", "secrets", "test coverage", "fix what you find"):
            with self.subTest(needle=needle):
                self.assertIn(needle, line)

    def test_self_check_with_a_file_outside_the_plan_runs_the_reviewer(self):
        cases = {"recorded outside the plan": dev(changed=("docs/a.md", "b.py"), self_check="recorded"),
                 "skipped": dev(changed=("docs/a.md", "b.py"), self_check="skipped")}
        for name, result in cases.items():
            with self.subTest(case=name):
                out = run([track(mode="self_check", reason="docs_only", files=("docs/a.md",))],
                          {"t.1 develop": [result], "t.1 review 1": [rev()]})
                self.assert_valid(out)
                self.assertEqual("approved", entry(out)["state"])
                self.assertEqual("independent", entry(out)["review"]["mode"])
                self.assertEqual("gin:code-reviewer", out["calls"][1]["opts"]["agentType"])

    def test_fix_loop_ends_at_the_cycle_cap_as_changes_requested(self):
        changes = rev(code="changes_requested", findings=[FINDING])
        out = run([track(cycle=1, max_cycles=2)],
                  {"t.1 develop": [dev()], "t.1 review 1": [changes], "t.1 fix 1": [dev(commits=(SHA2,))],
                   "t.1 review 2": [changes]})
        self.assert_valid(out)
        item = entry(out)
        self.assertEqual("changes_requested", item["state"])
        self.assertEqual([{"id": "F1", "summary": "missing check", "location": "a.py:3"}], item["open_findings"])
        self.assertEqual(2, item["review"]["cycles"])
        self.assertEqual([SHA, SHA2], item["commits"])
        self.assertEqual(4, len(out["calls"]))
        self.assertEqual("Fix", out["calls"][2]["opts"]["phase"])
        self.assertIn("a.py:3", out["calls"][2]["prompt"])

    def test_fix_loop_approves_in_the_second_cycle(self):
        out = run([track()],
                  {"t.1 develop": [dev()], "t.1 review 1": [rev(spec="changes_requested", findings=[FINDING])],
                   "t.1 fix 1": [dev(commits=(SHA2,), tests=[{"command": "pytest -k a", "status": "passed"}])],
                   "t.1 review 2": [rev()]})
        self.assert_valid(out)
        item = entry(out)
        self.assertEqual("approved", item["state"])
        self.assertEqual(2, item["review"]["cycles"])
        self.assertEqual([SHA, SHA2], item["commits"])
        self.assertEqual([{"command": "pytest -k a", "status": "passed"}], item["tests"])
        self.assertEqual([], item["open_findings"])

    def test_question_ends_only_its_track(self):
        out = run([track("t.1"), track("t.2")],
                  {"t.1 develop": [dev("t.1", "needs_clarification", commits=(), question="Which table?")],
                   "t.2 develop": [dev("t.2")], "t.2 review 1": [rev("t.2")]})
        self.assert_valid(out)
        self.assertEqual(("needs_clarification", "Which table?"),
                         (entry(out, "t.1")["state"], entry(out, "t.1")["question"]))
        self.assertEqual("approved", entry(out, "t.2")["state"])

    def test_schema_failure_becomes_failed_without_free_text(self):
        message = "schema failed: " + "agent prose " * 40
        out = run([track()], {"t.1 develop": [{"__throw": message}]})
        self.assert_valid(out)
        item = entry(out)
        self.assertEqual("failed", item["state"])
        self.assertEqual(f"invalid_result_contract: {message[:200]}", item["cause"])
        self.assertNotIn(message, json.dumps(out["result"]))

    def test_stopped_agent_becomes_failed(self):
        for label, responses in (("developer", {"t.1 develop": [None]}),
                                 ("reviewer", {"t.1 develop": [dev()], "t.1 review 1": [None]})):
            with self.subTest(agent=label):
                out = run([track()], responses)
                self.assert_valid(out)
                self.assertEqual(("failed", "agent stopped"), (entry(out)["state"], entry(out)["cause"]))

    def test_unrecorded_review_is_failed(self):
        out = run([track()], {"t.1 develop": [dev()], "t.1 review 1": [rev(recorded=False)]})
        self.assert_valid(out)
        self.assertEqual(("failed", "review not recorded"), (entry(out)["state"], entry(out)["cause"]))

    def test_sequential_run_awaits_each_track(self):
        out = run([track("t.1"), track("t.2")],
                  {"t.1 develop": [dev("t.1")], "t.1 review 1": [rev("t.1")],
                   "t.2 develop": [dev("t.2")], "t.2 review 1": [rev("t.2")]})
        self.assert_valid(out)
        self.assertEqual([], out["parallels"])
        self.assertLess(out["order"].index("end:t.1 review 1"), out["order"].index("start:t.2 develop"))
        self.assertEqual(["t.1", "t.2"], [item["id"] for item in out["result"]["tracks"]])

    def test_parallel_run_starts_every_track(self):
        out = run([track("t.1"), track("t.2")],
                  {"t.1 develop": [dev("t.1")], "t.1 review 1": [rev("t.1")],
                   "t.2 develop": [dev("t.2")], "t.2 review 1": [rev("t.2")]}, parallel=True)
        self.assert_valid(out)
        self.assertEqual([2], out["parallels"])
        self.assertLess(out["order"].index("start:t.2 develop"), out["order"].index("end:t.1 develop"))
        self.assertEqual(["approved", "approved"], [item["state"] for item in out["result"]["tracks"]])

    def test_null_route_omits_model_and_effort(self):
        out = run([track(model=None, effort=None)], {"t.1 develop": [dev()], "t.1 review 1": [rev()]})
        self.assert_valid(out)
        for call in out["calls"]:
            self.assertNotIn("model", call["opts"])
            self.assertNotIn("effort", call["opts"])
        routed = run([track()], {"t.1 develop": [dev()], "t.1 review 1": [rev()]})
        self.assertEqual(("sonnet", "medium"), (routed["calls"][0]["opts"]["model"],
                                                routed["calls"][0]["opts"]["effort"]))

    def test_summary_matches_the_summary_schema(self):
        out = run([track("t.1"), track("t.2"), track("t.3"), track("t.4", max_cycles=1), track("t.5")],
                  {"t.1 develop": [dev("t.1")], "t.1 review 1": [rev("t.1")],
                   "t.2 develop": [dev("t.2", "needs_clarification", question="Which?")],
                   "t.3 develop": [dev("t.3", "blocked", blockers=["no token", "no host"])],
                   "t.4 develop": [dev("t.4")], "t.4 review 1": [rev("t.4", code="changes_requested",
                                                                       findings=[FINDING])],
                   "t.5 develop": [dev("t.5", "failed", summary="tests fail")]})
        self.assert_valid(out)
        self.assertEqual({"workflow_id": "wf-1", "epic": "ep"},
                         {key: out["result"][key] for key in ("workflow_id", "epic")})
        states = {item["id"]: item["state"] for item in out["result"]["tracks"]}
        self.assertEqual({"t.1": "approved", "t.2": "needs_clarification", "t.3": "blocked",
                          "t.4": "changes_requested", "t.5": "failed"}, states)
        self.assertEqual("no token; no host", entry(out, "t.3")["blocker"])
        self.assertEqual("tests fail", entry(out, "t.5")["cause"])


if __name__ == "__main__":
    unittest.main()
