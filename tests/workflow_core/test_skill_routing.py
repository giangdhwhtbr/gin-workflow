"""Tests for routing instructions across workflow skills and agents."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "plugins/gin-workflow/src"
sys.path.insert(0, str(SRC / "scripts"))

from workflow_core import plan_reader  # noqa: E402


class SkillRoutingTests(unittest.TestCase):
    def test_execute_skill_delegates_via_routes_dispatch(self):
        text = (SRC / "skills/execute/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("three or fewer", text)
        self.assertNotIn("Execute directly", text)
        self.assertIn("routes dispatch", text)
        self.assertIn("gin:developer", (SRC / "templates/stage/execute.native.md").read_text(encoding="utf-8"))
        self.assertIn("needs_clarification", text)
        self.assertIn("--escalate", text)
        self.assertIn("routes dispatch --workflow-id <w> --task-id <id> --escalate", text)
        self.assertNotIn("notify --event", text)

    def test_execute_skill_has_three_paths(self):
        para = line_with(read("templates/stage/execute.native.md"), "workflow.md")
        for needle in ("`claude`", "`Workflow`", "`workflow.md`", "a bead id", "another harness", "say why"):
            with self.subTest(needle=needle):
                self.assertIn(needle, para)
        desc = line_with(read("skills/execute/SKILL.md"), "description:")
        self.assertIn("one track in the session", desc)
        self.assertIn("workflow", desc)

    def test_workflow_path_calls_prepare_run_and_close_in_order(self):
        text = read("skills/execute/workflow.md")
        at = [text.index(n) for n in ("gin execute prepare", "gin:run-tracks", "gin execute close")]
        self.assertEqual(at, sorted(at))

    def test_workflow_path_names_the_permission_prompt(self):
        step = line_with(read("skills/execute/workflow.md"), "`Workflow`")
        self.assertIn("Claude Code asks to allow the workflow", step)
        self.assertIn("this prompt is expected", step)

    def test_workflow_path_copies_the_script_when_the_name_is_not_found(self):
        step = line_with(read("skills/execute/workflow.md"), "`Workflow`")
        for needle in ("not found", "workflows/run-tracks.js", ".agent-workflow/runtime/", "`scriptPath`", "under the session's working directory", "Delete the copy", "/reload-plugins"):
            self.assertIn(needle, step)

    def test_workflow_path_falls_back_on_in_session(self):
        step = line_with(read("skills/execute/workflow.md"), "`status: in_session`")
        self.assertIn("follow sections 1 to 4", step)

    def test_workflow_path_pushes_the_lane_and_opens_no_pull_request(self):
        text = read("skills/execute/workflow.md")
        self.assertTrue(line_with(text, "push", "command", "open no pull request"))
        self.assertTrue(line_with(text, "warning", "still run the push", "gin team sync"))

    def test_workflow_path_stops_on_a_refused_track(self):
        self.assertTrue(line_with(read("skills/execute/workflow.md"), "`refused`", "ends the loop", "`/gin:execute <id>`"))

    def test_workflow_path_repeats_until_nothing_is_ready(self):
        text = read("skills/execute/workflow.md")
        self.assertIn("Repeat steps 1 to 4", text)
        self.assertIn("nothing_ready", text)

    def test_in_session_loop_is_unchanged(self):
        text = read("skills/execute/SKILL.md")
        for needle in ("## 1. Select and review", "## 2. Implement", "## 3. Worker dispatch", "## 4. Complete",
                       "routes dispatch --workflow-id <w> --task-id <id> --escalate",
                       "Return `implementation_complete`. Do not invoke `ship`."):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_review_skill_uses_model_and_effort(self):
        text = (SRC / "skills/review/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("--model", text)
        self.assertIn("gin:code-reviewer", text)
        self.assertNotIn("--tier", text)

    def test_review_and_dispatch_skills_keep_their_rules(self):
        review = (SRC / "skills/review/SKILL.md").read_text(encoding="utf-8")
        ledger = (SRC / "skills/review/ledger.md").read_text(encoding="utf-8")
        receiving = (SRC / "skills/review-response/SKILL.md").read_text(encoding="utf-8")
        policy = (SRC / "skills/execute/references/delegation-policy.md").read_text(encoding="utf-8")
        execute = (SRC / "skills/execute/SKILL.md").read_text(encoding="utf-8")

        self.assertIn("After `project.max_cycles` cycles without approval, ask the user", review)
        self.assertIn("maximum review cycles", ledger)
        self.assertIn("original provider/model route", review)
        self.assertIn("transition-requested --to changes-requested --actor-role reviewer", ledger)
        self.assertIn("`reject` only invalidates an existing approval", ledger)
        self.assertIn("never in shell variables", ledger)
        self.assertIn("never stop a process you did not start", read("agents/code-reviewer.md"))
        self.assertIn("same-role fallback at that model and effort or higher", receiving)
        self.assertIn("must not close", receiving)
        self.assertIn("gin routes dispatch --workflow-id", execute)
        self.assertIn("A requested route is never lowered", policy)

    def test_plan_skill_and_schema_use_catalog_routes(self):
        for path in (SRC / "skills/plan/SKILL.md", SRC / "skills/plan/plan-schema.md"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertIn("Model:", text)
                self.assertIn("Effort:", text)
                self.assertIn("Why:", text)
                self.assertNotIn("Reasoning", text)
                self.assertNotIn("Model Guidance", text)
                self.assertNotIn("high_reasoning", text)
                self.assertNotIn("standard_impl", text)
                self.assertNotIn("cheap_simple", text)

    def test_child_beads_do_not_inherit_the_epic_labels(self):
        # A track that inherits the epic's export:<cap> label makes `bd ship <cap>` refuse (gin-workflow-oh6p).
        lanes = (SRC / "skills/team/references/lanes.md").read_text(encoding="utf-8")
        flagged = lanes.count("under the epic with `--no-inherit-labels`")
        self.assertEqual(2, flagged)  # lane beads and lane-plan track beads
        self.assertEqual(lanes.count("under the epic"), flagged)

    def test_discuss_and_plan_delegate_exploration_to_researcher(self):
        for path in (SRC / "skills/discuss/SKILL.md", SRC / "skills/plan/SKILL.md"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertIn("gin:agent-researcher", text)

    def test_discuss_and_plan_use_confirmed_glossary_terms(self):
        for path in (SRC / "skills/discuss/SKILL.md", SRC / "skills/plan/SKILL.md"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertIn("`11-GLOSSARY.md`", text)
                self.assertIn("`confirmed` English terms", text)

    def test_roadmap_names_capabilities_per_epic(self):
        text = (SRC / "skills/roadmap/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`Capabilities:`", text)
        self.assertIn("`(new)`", text)
        self.assertIn("02-FEATURES.md", text)
        self.assertLess(text.index("`Capabilities:`"), text.index("5. **Write**"))

    def test_roadmap_manager_view_and_milestone_plan(self):
        roadmap = SRC / "skills/roadmap"
        text = (roadmap / "SKILL.md").read_text(encoding="utf-8")
        for needle in ("[manager view](references/manager-view.md)", "[milestone plan](references/milestone-plan.md)",
                       "`Features:`", "`Legacy:`", "13-CAPABILITIES.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        present = text[text.index("4. **Present the roadmap**"):text.index("5. **Write**")]
        capabilities = present[present.index("`Capabilities:`"):present.index("`Depends on:`")]
        self.assertLess(capabilities.index("13-CAPABILITIES.md"), capabilities.index("02-FEATURES.md"))
        view = (roadmap / "references/manager-view.md").read_text(encoding="utf-8")
        for needle in ("## Legacy coverage", "`planned`", "`not migrated: <reason>`", "`unplanned`",
                       "no file paths", "never in Beads"):
            with self.subTest(needle=needle):
                self.assertIn(needle, view)
        self.assertIn("written by `/gin:milestone-close`", view)
        for needle in ("a name mapped to it", "the epics it set into each one"):
            with self.subTest(needle=needle):
                self.assertIn(needle, view)
        plan = (roadmap / "references/milestone-plan.md").read_text(encoding="utf-8")
        for needle in ("gin milestone create", "gin milestone move", "gin points", "Beads wins",
                       "## Unassigned", "Deadline:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, plan)
        write = plan[plan.index("## Write"):plan.index("## Re-run")]
        self.assertLess(write.index("gin milestone create"), write.index("gin milestone move"))
        self.assertLess(write.index("gin milestone move"), write.index("gin points"))
        self.assertIn("existed before this run", write)
        self.assertIn("`Depends on:` dependencies", write)
        milestone = text[text.index("## With --milestone <id>"):text.index("## Steps")]
        step2 = next(line for line in milestone.splitlines() if line.startswith("2. "))
        self.assertIn("Estimates block of [milestone plan](references/milestone-plan.md)", step2)
        self.assertIn("Before the adoption, ask the milestone's `Outcome:` and `Demo:`, or propose both", step2)
        step3 = next(line for line in milestone.splitlines() if line.startswith("3. "))
        self.assertIn("never a closed one", step3)
        estimates = plan[plan.index("## Estimates"):plan.index("## Plan")]
        for needle in ("[story points](story-points.md)", "`(assumed)`", "- Days per point:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, estimates)
        points = (roadmap / "references/story-points.md").read_text(encoding="utf-8")
        for needle in ("1, 2, 3, 5, 8, 13, 21", "`Legacy:`", "`Complexity:`", "`Risks:`", "propose a split",
                       "PM: ", "gin points", "--stage discuss", "/gin:milestone-close", "Points: <n> (<reason>)",
                       "gin task list --type epic --status closed --json", "Epic:",
                       "markdown task backend"):
            with self.subTest(needle=needle):
                self.assertIn(needle, points)
        self.assertNotIn("--label roadmap", points)
        present = text[text.index("4. **Present the roadmap**"):text.index("5. **Write**")]
        self.assertIn("[story points](references/story-points.md)", present)
        allocation = plan[plan.index("## Allocation"):plan.index("## Write")]
        self.assertIn("adoption rule of `--milestone` step 3", allocation)
        self.assertIn("`capacity` of `gin milestone show <id> --json`", allocation)
        for formula in ("lanes", "working days times", "Monday"):
            with self.subTest(formula=formula):
                self.assertNotIn(formula, allocation)

    def test_sdd_discuss_confirms_capabilities_before_ids(self):
        text = (SRC / "skills/sdd/SKILL.md").read_text(encoding="utf-8")
        discuss = text[text.index("## discuss"):text.index("## plan")]
        for needle in ("Capabilities affected", "`ui` holds only", "`(new)`", "renumbering",
                       "## Capabilities Affected", "`specs assets add <cap> <files...> [--date <YYYY-MM-DD>]`", "README.md",
                       "<specs>/<cap>/assets/<YYYY-MM-DD>/<file>", "`--legacy`",
                       "`legacy/`", "Never edit an older dated folder",
                       "`<specs>/<cap>/diagrams/<feature>-activity.md`", "`specs template activity.md`",
                       "`specs template state.md`", "three or more states", "`## Data Flow`",
                       "`## Diagrams`", "`<specs>/<cap>/use-cases/<slug>.md`", "`specs template use-case.md`",
                       "`## Use Cases`", "`Use case: <slug>`", "label on each decision branch",
                       "alternative or exception flow", "--labels kind:<kind>", "--kind <kind>",
                       "Unless the kind is `technical`",
                       "with evidence `<pr url>` (no team mode: `<pr url> <merge commit>`)"):
            with self.subTest(needle=needle):
                self.assertIn(needle, discuss)
        self.assertLess(discuss.index("Capabilities affected"), discuss.index("`specs new <slug> --epic <epic> --kind <kind>`"))
        self.assertLessEqual(len(text), 6_000)

    def test_discuss_settles_the_kind_of_every_epic(self):
        text = (SRC / "skills/discuss/SKILL.md").read_text(encoding="utf-8")
        clarify = text[text.index("2. **Clarify**"):text.index("3. **Propose")]
        for needle in ("Without a roadmap epic, settle the kind", "epic kinds", "`project.max_questions`", "refactor"):
            with self.subTest(needle=needle):
                self.assertIn(needle, clarify)

    def test_sdd_discuss_reads_and_cites_confirmed_inputs(self):
        text = (SRC / "skills/sdd/SKILL.md").read_text(encoding="utf-8")
        discuss = text[text.index("## discuss"):text.index("## plan")]
        for needle in ("`description.md`", "`mockup/index.html`", "`Confirmed: <date>`", "`Confirmed: no`",
                       "`## Open questions`", "`Source:`", "`#<screen-id>`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, discuss)
        self.assertLess(discuss.index("Never edit an older dated folder"), discuss.index("`Source:`"))
        self.assertLessEqual(len(text), 6_000)

    def test_sdd_names_the_srs_export(self):
        text = (SRC / "skills/sdd/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`specs export <cap>`", text)
        self.assertIn("`--all`", text)
        self.assertLessEqual(len(text), 6_000)

    def test_explain_skill_runs_the_cli_with_a_narrative(self):
        text = (SRC / "skills/explain/SKILL.md").read_text(encoding="utf-8")
        for needle in ("`gin specs explain <name> --narrative", "`project.layout: sdd`", "`/gin:migrate-specs`",
                       "<name>.md", "--legacy", "frozen", "CLAUDE.md", "Cite REQ-IDs", "Never commit"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertLessEqual(len(text), 6_000)

    def test_review_response_skill_routes_to_same_route(self):
        text = (SRC / "skills/review-response/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("same route", text)
        self.assertNotIn("same-reasoning", text)

    def test_developer_agent_reports_normalized_status(self):
        text = (SRC / "agents/developer.md").read_text(encoding="utf-8")
        self.assertNotIn("routes dispatch", text)
        self.assertIn("Rules never widen the scope", text)
        for status in ("done", "needs_clarification", "failed", "blocked"):
            with self.subTest(status=status):
                self.assertIn(status, text)

    def test_execute_references_use_dispatch_and_normalized_statuses(self):
        ref_dir = SRC / "skills/execute/references"
        contract = (ref_dir / "result-contract.md").read_text(encoding="utf-8")
        policy = (ref_dir / "delegation-policy.md").read_text(encoding="utf-8")
        for status in ("done", "needs_clarification", "failed", "blocked"):
            with self.subTest(status=status):
                self.assertIn(status, contract)
        self.assertIn("`question`", contract)
        for old in ("completed", "cancelled"):
            with self.subTest(old=old):
                self.assertNotIn(old, contract)
                self.assertNotIn(old, policy)
        self.assertIn("never lowered", policy)
        self.assertIn("one isolated worktree per worker", policy)

        self.assertIn("routes dispatch", policy)

    def test_skills_do_not_name_the_retired_extension(self):
        self.assertFalse((SRC / "skills/execute/references/worker-lifecycle.md").exists())
        for path in sorted((SRC / "skills").rglob("*.md")) + sorted((SRC / "references").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=str(path.relative_to(SRC))):
                for gone in ("gin-orchestrator", "worker-lifecycle", "project.independence", "--probe"):
                    self.assertNotIn(gone, text)

    def test_allocate_creates_prep_tasks_without_inherited_labels(self):
        text = (SRC / "skills/allocate/SKILL.md").read_text(encoding="utf-8")
        for needle in ("--no-inherit-labels --labels prep,prep:<type>", "team.beads_sync",
                       "gin milestone show <id> --json", "[gin answer] <prep-id>:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("gin-ba", text)

    def test_prep_catalog_lists_the_five_types(self):
        text = (SRC / "skills/allocate/references/prep-catalog.md").read_text(encoding="utf-8")
        for kind in ("capture", "mockup", "spike", "question", "other"):
            with self.subTest(kind=kind):
                self.assertIn(f"`{kind}`", text)

    def test_retro_records_one_comment_on_an_open_milestone(self):
        text = (SRC / "skills/retro/SKILL.md").read_text(encoding="utf-8")
        for needle in ("[gin retro] <milestone-id> <member>", "Went well:", "Slowed us:", "Change next:",
                       "gin task comment <milestone-id>", "gin milestone show <id> --json",
                       "`status` is `active`", "project.team.me", "gin team sync",
                       "Write nothing until the member confirms", "the newest one counts",
                       "its close already read the retros", "Never translate the labels",
                       "When its `status` is `closed`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertLess(text.index("Went well:"), text.index("Slowed us:"))
        self.assertLess(text.index("Slowed us:"), text.index("Change next:"))
        for banned in ("sonnet", "opus", "haiku"):
            self.assertNotIn(banned, text.lower())

    def test_the_setup_guard_is_the_cli(self):
        for name in ("roadmap", "allocate", "milestone-close", "retro"):
            with self.subTest(skill=name):
                text = read(f"skills/{name}/SKILL.md")
                self.assertNotIn("effective-config.yaml", text)
                self.assertTrue(line_with(text, "`gin milestone list --json`", "`gin setup is required`",
                                          "`/gin:setup` once and stop"))

    def test_discuss_names_the_quick_exception(self):
        gate = line_with(read("skills/discuss/SKILL.md"), "**Hard gate:**")
        self.assertIn("however simple the request", gate)
        self.assertIn("The one exception is a change that goes through the `quick` skill", gate)

    def test_discuss_scores_every_workflow(self):
        text = (SRC / "skills/discuss/SKILL.md").read_text(encoding="utf-8")
        for needle in ("../roadmap/references/story-points.md", "`Points:`", "--stage discuss", "gin points",
                       "every layout", "the `Points:` line per **Points** below"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("For a roadmap epic, re-score", text)

    def test_no_skill_collects_or_reports_ai_usage(self):
        self.assertFalse((SRC / "skills/report").exists())
        for path in sorted((SRC / "skills").rglob("*.md")):
            with self.subTest(path=path.relative_to(SRC).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("gin usage", text)
                self.assertNotIn("over_budget", text)

    def test_milestone_close_moves_spillover_and_records_the_result(self):
        text = (SRC / "skills/milestone-close/SKILL.md").read_text(encoding="utf-8")
        for needle in ("[gin close] <milestone-id>", "Delivered:", "Spillover:", "Outcome:", "Demo:", "Retros:",
                       "Action:", "earliest `start` after", "`status` is `closed`", "team.permissions.milestone",
                       "Write nothing until the person running the close confirms", "no retros",
                       "reason (retro|asked)", "Reconcile steps of the `learn` skill", "gin task remember",
                       "milestone-close/<milestone-id>", "Never translate the labels",
                       "## Metrics", "Metrics: completion <closed>/<total>; estimate_accuracy", "capacity_used",
                       "never per member", "no earlier metrics", "- Metrics:",
                       "`completion_percent`", "`capacity.days`", "before any epic moves",
                       "one `Action:` line per confirmed action", "lists only the epics it moved itself",
                       "--stage close", "say_do", "days_per_point", "velocity <completed>/<committed>"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("gin usage", text)
        for formula in ("Monday to Friday", "the sum of"):
            with self.subTest(formula=formula):
                self.assertNotIn(formula, text)
        metrics = text[text.index("Metrics: completion"):].split("\n", 1)[0]
        keys = [metrics.index(key) for key in ("completion", "estimate_accuracy", "capacity_used",
                                                        "velocity", "say_do", "days_per_point", "; accuracy")]
        self.assertEqual(sorted(keys), keys)
        write = text[text.index("## Write"):]
        order = [write.index(step) for step in ("gin milestone create", "gin milestone move", "gin milestone estimate",
                                                "gin task comment", "gin milestone close")]
        self.assertEqual(sorted(order), order)
        for banned in ("sonnet", "opus", "haiku"):
            self.assertNotIn(banned, text.lower())

    def test_execute_excludes_prep_tasks(self):
        text = (SRC / "skills/execute/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(line_with(text, "Resume first").count("--exclude-label prep"), 2)
        self.assertNotIn("project.team", text)
        self.assertIn("team ready --exclude-label prep", (SRC / "templates/stage/execute.team.md").read_text(encoding="utf-8"))

    def test_ship_handoff_lists_ready_tasks_without_prep(self):
        self.assertIn("gin task ready --exclude-label prep", line_with(read("skills/ship/SKILL.md"), "Handoff:"))

    def test_discuss_reads_prep_tasks(self):
        text = (SRC / "skills/discuss/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("--label prep --all --json", text)

    def test_ready_work_excludes_prep_tasks(self):
        text = (SRC / "skills/progress/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("gin task ready --exclude-label prep", text)

    def test_progress_reports_milestone_approvals_and_qa_state(self):
        text = (SRC / "skills/progress/SKILL.md").read_text(encoding="utf-8")
        team = (SRC / "templates/stage/progress.team.md").read_text(encoding="utf-8")
        for needle in ("--area <name>", "waiting on another area", "gin team pending", "approvals unknown:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, team)
        for needle in (
            "gin milestone show <id> --json",
            "plain-language",
            "QA state",
            "--exclude-label prep",
            "[gin question]",
            "waived(",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("gin-qa", text)

    def test_qa_track_defines_qa_state(self):
        text = read("skills/qa-track/session.md")
        for needle in (
            "## QA state",
            "gin-qa cases plan --change <epic> --format json",
            "QA state skipped:",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_qa_track_names_its_session_sections(self):
        worker, session = read("skills/qa-track/SKILL.md"), read("skills/qa-track/session.md")
        pointer = line_with(worker, "`session.md`")
        for section in ("Ship check", "Review coverage", "QA state", "Covering cases"):
            with self.subTest(section=section):
                self.assertIn(section, pointer)
                self.assertNotIn(f"## {section}", worker)
                self.assertIn(f"## {section}", session.splitlines())

    def test_roadmap_cadence_points_to_allocate(self):
        text = (SRC / "skills/roadmap/references/way-of-working.md").read_text(encoding="utf-8")
        self.assertIn("/gin:allocate --milestone <id>", text)

    def test_implementation_complete_ignores_prep_children(self):
        text = (SRC / "references/stage-contract.md").read_text(encoding="utf-8")
        self.assertIn("not labelled `prep`", text)

    def test_learn_comments_from_every_stage(self):
        read = lambda p: (SRC / p).read_text(encoding="utf-8")
        learn = read("skills/learn/SKILL.md")
        for needle in ("[gin learn] <stage> <track-id|->:", "## Learnings", "knowledge_candidates", "Reconcile (ship, before the options)"):
            with self.subTest(needle=needle):
                self.assertIn(needle, learn)
        self.assertIn("Write no comment except `[gin learn]`", read("skills/discuss/SKILL.md"))
        plan = read("skills/plan/SKILL.md")
        plan = plan[plan.index("1. Require"):plan.index("\n2. ")]
        self.assertIn("other than `[gin learn]`", plan)
        self.assertTrue(line_with(learn, "`gin execute close` posts", "unattended workflow run", "dispatching session"))
        self.assertIn("as `[gin learn]` per `learn`", read("skills/execute/SKILL.md"))
        self.assertIn("`Learnings`", read("agents/developer.md"))
        contract = read("skills/execute/references/result-contract.md")
        self.assertIn("fact", contract)
        self.assertIn("evidence", contract)

    def test_ship_writes_knowledge_before_the_options(self):
        lines = (SRC / "skills/ship/SKILL.md").read_text(encoding="utf-8").splitlines()
        allowed = next(l for l in lines if "may touch only" in l)
        self.assertIn(".planning/knowledge/", allowed)
        reconcile = next(i for i, l in enumerate(lines) if "reconcile knowledge per `learn`" in l)
        present = next(i for i, l in enumerate(lines) if l.startswith("4. "))
        self.assertLess(reconcile, present)

    def test_workspace_skills_use_child_aware_commands(self):
        def read(rel):
            return (SRC / rel).read_text(encoding="utf-8")

        setup = read("skills/setup/SKILL.md")
        self.assertIn("gin workspace add", setup)
        self.assertIn("gin team init --all-repos", setup)
        self.assertNotIn("gin hooks install --all-repos", setup)
        for path in ("skills/tech-doc/SKILL.md", "skills/explain/SKILL.md", "templates/stage/discuss.workspace.md"):
            with self.subTest(path=path):
                text = read(path)
                self.assertIn("gin workspace clone <path>", text)
                self.assertIn("gin workspace status --json", text)

    def test_team_branch_model_is_in_the_skills(self):
        def read(rel):
            return (SRC / rel).read_text(encoding="utf-8")

        self.assertIn("references/workspace.md", read("skills/team/SKILL.md"))
        self.assertIn("references/lanes.md", read("skills/team/SKILL.md"))
        lanes = read("skills/team/references/lanes.md")
        for needle in ("feat/<topic>-<lane>", "## Contracts", "external: <plan path>#<N>",
                       "gin team claim <bead>", "Tracks:", "## Lanes", "### Lane <name>",
                       "- TQ-<n> (lane <name>): <question>", "Plan: <plan path>, Lane <name>",
                       "<lead plan stem>.lane-<lane>.md", "Spec: <design doc path>",
                       "gin team check-plan <lane plan>", "external: <plan path>#lane-<name>",
                       "gin routes resolve", "Plan: <lane plan path>, Track <N>"):
            with self.subTest(lanes=needle):
                self.assertIn(needle, lanes)
        self.assertIn("leave `(lane <name>)` questions to them", read("skills/team/SKILL.md"))
        for stage in ("plan", "orchestrate"):
            with self.subTest(pointer=stage):
                self.assertIn("`references/lanes.md`", read(f"templates/stage/{stage}.team.md"))
        ref = read("skills/team/references/workspace.md")
        for needle in ("gin team claim <bead>", "gin team complete <epic>",
                       "git pull --rebase", "origin/<default_branch>"):
            with self.subTest(needle=needle):
                self.assertIn(needle, ref)
        self.assertIn("committed on `plan/<topic>`", read("templates/stage/plan.team.md"))
        review = next(l for l in read("skills/review/ledger.md").splitlines()
                      if "parent" in l and ".planning/reviews/" in l and "workspace" in l)
        self.assertIn("review-ledger.py", review)


def read(rel: str) -> str:
    return (SRC / rel).read_text(encoding="utf-8")


def line_with(text: str, *needles: str) -> str:
    return next((line for line in text.splitlines() if all(n in line for n in needles)), "")


class ScheduleSuggestionTests(unittest.TestCase):
    def test_ship_and_progress_suggest_the_schedule_and_start_nothing(self):
        for skill in ("ship", "progress"):
            with self.subTest(skill=skill):
                line = line_with(read(f"skills/{skill}/SKILL.md"), "gin schedule list --format json")
                for needle in ("`claude` with Beads", "`unattended`", "`/gin:schedule`", "`queued`",
                               "`gin schedule goal`", "never queue or start"):
                    self.assertIn(needle, line)


class BatchDiscussTests(unittest.TestCase):
    def test_batch_discuss_calls_prepare_workflow_and_close_in_order(self):
        text = read("skills/batch-discuss/SKILL.md")
        names = ("gin batch prepare --stage spec --suggest", "gin batch prepare --stage spec <ids>", "gin:batch-draft",
                 "gin batch close --stage spec --results")
        at = [text.index(n) for n in names]
        self.assertEqual(at, sorted(at))
        self.assertIn("gin batch close --stage spec --epics", text)
        self.assertIn("`in-session.md`", text)
        self.assertNotIn("](in-session.md)", text)

    def test_batch_discuss_records_from_the_worktree(self):
        line = line_with(read("skills/batch-discuss/SKILL.md"), "gin record requirement-confirmed")
        self.assertIn("--repository <worktree>", line)
        self.assertIn("--workflow-id <epic>", line)

    def test_batch_discuss_next_lines(self):
        text = read("skills/batch-discuss/SKILL.md")
        self.assertIn("Next: /clear, then /gin:batch-discuss", text)
        self.assertIn("else `Next: /clear, then /gin:batch-plan`", text)

    def test_discuss_and_plan_leave_out_batch_tags(self):
        for rel in ("skills/discuss/SKILL.md", "skills/plan/SKILL.md"):
            text = read(rel)
            for needle in ("[gin batch]", "[gin correction]", "spec-*"):
                with self.subTest(file=rel, needle=needle):
                    self.assertIn(needle, text)

    def test_discuss_resumes_from_a_draft(self):
        line = line_with(read("skills/discuss/SKILL.md"), ".planning/worktrees/<id>")
        self.assertIn("[gin answer] spec-*", line)
        self.assertIn("plan", line_with(read("skills/plan/SKILL.md"), ".planning/worktrees/<id>"))


class BatchPlanTests(unittest.TestCase):
    def test_batch_plan_records_then_orchestrates_from_the_worktree(self):
        text = read("skills/batch-plan/SKILL.md")
        names = ("gin batch prepare --stage plan --suggest", "gin batch prepare --stage plan <ids>", "gin:batch-draft",
                 "gin batch close --stage plan --results", "gin task update", "gin record plan-approved",
                 "gin orchestrate --plan")
        at = [text.index(n) for n in names]
        self.assertEqual(at, sorted(at))
        for needle in ("gin record plan-approved", "gin orchestrate --plan"):
            with self.subTest(needle=needle):
                line = line_with(text, needle)
                self.assertIn("--repository <worktree>", line)
                self.assertIn("--workflow-id <epic>", line)
        self.assertIn("--no-worktrees", text)

    def test_batch_plan_next_lines(self):
        text = read("skills/batch-plan/SKILL.md")
        self.assertIn("Next: /clear, then /gin:batch-plan", text)
        self.assertIn("else `Next: /clear, then /gin:schedule`", text)

    def test_batch_plan_names_the_shared_fallback(self):
        text = read("skills/batch-plan/SKILL.md")
        self.assertIn("`in-session.md`", text)
        self.assertIn("batch-discuss", line_with(text, "`in-session.md`"))
        self.assertNotIn("](in-session.md)", text)
        self.assertNotRegex(text, r"\]\([^)]*\.md\)")


class ScheduledRunTests(unittest.TestCase):
    def test_scheduled_flag_routes_to_the_scheduled_page(self):
        self.assertIn("--scheduled", line_with(read("templates/stage/execute.native.md"), "scheduled.md"))

    def test_scheduled_page_never_asks(self):
        text = read("skills/execute/scheduled.md")
        for needle in ("gin schedule block", "gin schedule remove", "[gin question]"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("ask the user", text.lower())

    def test_scheduled_run_reuses_the_epic_worktree(self):
        line = line_with(read("skills/execute/scheduled.md"), "gin worktree checkout")
        self.assertIn(".planning/worktrees/<epic>", line)

    def test_schedule_skill_prints_the_goal_verbatim(self):
        text = read("skills/schedule/SKILL.md")
        at = [text.index(n) for n in ("gin schedule list", "gin schedule add", "autoContinueAtUsageLimit", "gin schedule goal")]
        self.assertEqual(at, sorted(at))

    def test_schedule_invokes_the_execute_skill(self):
        text = read("skills/schedule/SKILL.md")
        self.assertTrue(line_with(text, "gin schedule show --format json",
                                  "invoke the `execute` skill with `--scheduled <workflow_id>`"))
        self.assertNotIn("run `/gin:execute", text)


class LeanLifecycleSkillTests(unittest.TestCase):
    """The skills follow project.run_at, review_ledger, review, and worktree (gin-workflow-ws-ship-records)."""

    def test_review_skill_names_the_ledger_only_when_it_is_on(self):
        review = read("skills/review/SKILL.md")
        for command in ("init --repo-id", "checkpoint --repo-id", "transition-requested"):
            with self.subTest(command=command):
                self.assertNotIn(command, review)
        self.assertTrue(line_with(review, "`ledger.md`", "`review_ledger=true`", "review-ledger.py", ".planning/reviews/"))
        self.assertTrue(line_with(review, "`project.review: self_check`", "secrets", "--mode self_check"))
        self.assertTrue(line_with(review, "Never skip", "`self_check`"))
        self.assertTrue(line_with(review, "`project.max_cycles`", "ask the user"))
        self.assertIn("Never manufacture approval", review)

    def test_ledger_reference_keeps_every_ledger_command(self):
        ledger = read("skills/review/ledger.md")
        for needle in ("python3 review-ledger.py <cmd> --bead-id <bead-id>", "init --repo-id", "--max-cycles",
                       "checkpoint --repo-id", "transition-requested --to review-requested --actor-role worker",
                       "transition-requested --to implementation-in-progress", "start-review --actor-id",
                       "--force-takeover", "resync-lease --lease-id", "validate", "add-finding --finding-id",
                       "verify-finding", "reopen-finding --reason", "approve --actor-id",
                       "transition-requested --to changes-requested --actor-role reviewer", "`reject`", "render",
                       "release-lease --actor-id", "literal flags", "max review cycles (N) reached",
                       "human_decision_required", "record-human-decision --question", "never hand-write"):
            with self.subTest(needle=needle):
                self.assertIn(needle, ledger)
        self.assertNotIn("gin evidence run", ledger)
        self.assertIn("Run steps 1 and 2 before the `review` skill's Requesting step 1, and step 3 "
                      "(`transition-requested`) after it.", ledger)
        requesting = ledger[ledger.index("## Requesting"):ledger.index("## Reviewing")]
        self.assertIn("3. `transition-requested --to review-requested", requesting)

    def test_review_tests_follow_run_at(self):
        review = read("skills/review/SKILL.md")
        self.assertTrue(line_with(review, "`project.run_at: track`", "gin evidence run"))
        self.assertTrue(line_with(review, "`push` or `host`", "tests of the changed code"))
        reviewer = read("agents/code-reviewer.md")
        self.assertTrue(line_with(reviewer, "`project.run_at: track`", "gin evidence check"))
        self.assertTrue(line_with(reviewer, "`push` or `host`", "tests of the changed code"))

    def test_review_response_and_reviewer_use_the_ledger_only_when_on(self):
        for rel in ("skills/review-response/SKILL.md", "agents/code-reviewer.md"):
            with self.subTest(path=rel):
                self.assertIn("`project.review_ledger: true`", read(rel))
        reviewer = read("agents/code-reviewer.md")
        self.assertIn("`spec: approved|changes requested`", reviewer)
        self.assertIn("`Id`", reviewer)

    def test_reviewer_brief_names_the_blocking_classes(self):
        brief = read("agents/code-reviewer.md")
        self.assertTrue(line_with(brief, "wrong behaviour", "acceptance criterion or requirement",
                                  "security defect", "data loss", "Everything else is a note"))

    def test_reviewer_report_starts_with_two_verdict_lines(self):
        text = read("agents/code-reviewer.md")
        self.assertIn("`spec: approved|changes requested`", text)
        self.assertIn("`code: approved|changes requested`", text)
        self.assertTrue(line_with(read("agents/code-reviewer.md"), "With notes only", "both say `approved`"))

    def test_notes_never_start_a_cycle(self):
        self.assertTrue(line_with(read("skills/review/SKILL.md"), "record each note", "without a new cycle"))
        self.assertTrue(line_with(read("skills/review-response/SKILL.md"), "note", "never starts another cycle"))

    def test_review_skill_records_each_review(self):
        self.assertTrue(line_with(read("skills/review/SKILL.md"), "gin reviewer record --task-id", "--spec",
                                  "--code", "approved when both"))

    def test_self_check_mode_runs_no_reviewer(self):
        self.assertTrue(line_with(read("skills/review/SKILL.md"), "mode: self_check", "spawn no reviewer"))
        self.assertTrue(line_with(read("skills/execute/SKILL.md"), "mode: self_check", "no reviewer agent",
                                  "gin reviewer record"))

    def test_close_reason_names_both_verdicts(self):
        self.assertTrue(line_with(read("skills/execute/SKILL.md"), "gin task close", "`spec` and `code` verdicts",
                                  "self_check", "cycle count"))

    def test_ship_skill_sends_a_failed_branch_review_to_the_reviewer(self):
        self.assertTrue(line_with(read("skills/ship/SKILL.md"), "branch review", "gin:code-reviewer",
                                  "gin reviewer record --branch", "step 3 first"))
        self.assertNotIn("`review` skill's reviewer", read("skills/ship/SKILL.md"))

    def test_ship_skill_points_to_the_ship_check_section(self):
        self.assertTrue(line_with(read("skills/ship/SKILL.md"), "\"Ship check\" section of the `qa-track` skill"))

    def test_execute_follows_worktree_ledger_and_run_at(self):
        execute = read("skills/execute/SKILL.md")
        self.assertTrue(line_with(execute, "`project.worktree: always`", "`parallel`", "`feat/<topic>`"))
        self.assertTrue(line_with(read("templates/stage/execute.ledger.md"), "push-refs", "`project.review_ledger: true`"))
        self.assertTrue(line_with(execute, "`gin rules` output", "`project.run_at`"))
        close = line_with(execute, "gin task close <id>")
        for needle in ("reviewer", "cycle", "finding"):
            with self.subTest(needle=needle):
                self.assertIn(needle, close)
        for command in ("`init`", "`checkpoint`", "transition-requested"):
            with self.subTest(command=command):
                self.assertNotIn(command, execute)

    def test_orchestrate_and_worktrees_follow_the_settings(self):
        orchestrate = read("skills/orchestrate/SKILL.md")
        self.assertTrue(line_with(orchestrate, "`project.worktree`", "worktree"))
        self.assertTrue(line_with(orchestrate, "`--no-worktrees`", "approved"))
        self.assertNotIn("Isolate by default", orchestrate)
        worktrees = read("skills/worktrees/SKILL.md")
        baseline = worktrees[worktrees.index("## 3. Baseline"):worktrees.index("## Cleanup")]
        self.assertIn("`project.run_at: track`", baseline)
        self.assertIn("`push` or `host`", baseline)

    def test_skills_and_developer_carry_the_reads_repositories(self):
        """R1, R5, R6, R7, R8, US-2, US-3 (gin-workflow-ws-track-env)."""
        schema = read("skills/plan/plan-schema.md")
        self.assertTrue(line_with(schema, "**Reads**", "workspace only", "never edits"))
        self.assertTrue(line_with(read("templates/stage/plan.workspace.md"), "In a workspace", "`Reads:"))
        worktrees = read("skills/worktrees/SKILL.md")
        workspace = worktrees[worktrees.index("## 4. Workspace"):]
        for needle in ("`Reads:", "`gin workspace status --json`", "`gin workspace clone <path>`",
                       "`checkout`", "`branch`", "`commit`", "`present`", "read-only", "Never switch or pull",
                       "In a workspace, a track with `Reads:`"):
            self.assertIn(needle, workspace)
        self.assertTrue(line_with(read("skills/execute/SKILL.md"), "bounded context", "`Reads:` checkouts"))
        self.assertNotIn("`Reads:` checkouts", read("skills/execute/references/delegation-policy.md"))
        self.assertTrue(line_with(read("agents/developer.md"), "`Reads:`", "read-only"))

    def test_tracks_push_only_in_team_mode(self):
        execute = read("skills/execute/SKILL.md")
        self.assertTrue(line_with(read("templates/stage/execute.team.md"), "In team mode a track pushes its lane branch and returns"))
        self.assertTrue(line_with(execute, "merged at ship and not pushed, so the suite runs once"))
        self.assertTrue(line_with(execute, "Commit any remaining changes (the brief's Git)."))
        self.assertTrue(line_with(execute, "`feat/<topic>`", "a standalone bead: `feat/<bead-id>` from the base"))
        self.assertTrue(line_with(read("references/stage-contract.md"), "`execute` pushes", "team mode"))

    def test_review_commits_before_requesting(self):
        review = read("skills/review/SKILL.md")
        step = line_with(review, "1. Commit the track's changes")
        self.assertLess(step.index("Commit"), step.index("gin evidence run"))
        ledger = read("templates/stage/review.ledger.md")
        self.assertTrue(line_with(ledger, "`checkpoint` in `ledger.md`", "Requesting step 1"))
        self.assertTrue(line_with(review, "its sections say where their commands go"))
        self.assertTrue(line_with(ledger, "absolute path of this skill's `ledger.md`"))
        self.assertIn("the `ledger.md` path", read("agents/code-reviewer.md"))
        self.assertIn("Without the ledger, answer each in your report", read("skills/review-response/SKILL.md"))

    def test_tracks_commit_in_their_worktrees(self):
        text = read("skills/worktrees/SKILL.md")
        self.assertIn("Commit in this worktree only, and push only in team mode.", text)
        self.assertNotIn("Commit and push in this worktree only", text)

    def test_worktrees_states_the_approval_rule_itself(self):
        text = read("skills/worktrees/SKILL.md")
        self.assertNotIn("stage-contract", text)
        self.assertTrue(line_with(text, "Skipping it needs the user's approval", "recorded in the bead notes"))
        self.assertTrue(line_with(text, "Work in place only with the user's approval", "recorded in the bead notes"))
        self.assertIn("`gin reviewer`", text)
        self.assertNotIn("`gin review`", text)

    def test_ship_skill_calls_the_cli(self):
        ship = read("skills/ship/SKILL.md")
        for command in ("gin ship check", "gin ship merge", "gin ship pr", "gin ship keep",
                        "gin ship discard --confirm discard", "gin ship close"):
            with self.subTest(command=command):
                self.assertIn(command, ship)
        for gone in ("git merge", "git branch -d", "review-ledger.py", "gin task close"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, ship)

    def test_ship_skill_keeps_the_review_confirmation(self):
        step = line_with(read("skills/ship/SKILL.md"), "review", "approved or waived")
        self.assertIn("each track", step)
        self.assertIn("`project.review_ledger` off", step)

    def test_ship_skill_passes_confirm_only_after_the_typed_word(self):
        ship = read("skills/ship/SKILL.md")
        step = line_with(ship, "--confirm discard", "typed")
        self.assertIn("`discard`", step)
        self.assertLess(step.index("typed"), step.index("--confirm discard"))
        self.assertEqual(1, ship.count("--confirm discard"))

    def test_ship_skill_runs_a_refused_discard_only_after_the_typed_word(self):
        step = line_with(read("templates/stage/ship.workspace.md"), "refused `discard`")
        self.assertIn("typed the word `discard`", step)
        self.assertIn("what they delete", step)

    def test_ship_skill_splits_exit_1_from_exit_2(self):
        ship = read("skills/ship/SKILL.md")
        exit1 = line_with(ship, "On exit 1")
        self.assertIn("do not retry", exit1)
        exit2 = line_with(ship, "On exit 2")
        for needle in ("`error:`", "`--base <branch>`", "`--actor <id>`", "never guess", "never run a refused command again",
                       "When `next:` names a missing flag", "keep `--base` on every later `gin ship` command"):
            with self.subTest(needle=needle):
                self.assertIn(needle, exit2)

    def test_ship_skill_passes_actor_only_to_merge_and_close(self):
        ship = read("skills/ship/SKILL.md")
        shared = line_with(ship, "as the check")
        self.assertIn("`--workflow-id` and `--base`", shared)
        self.assertIn("`--lane <name>` as the check", read("templates/stage/ship.team.md"))
        self.assertNotIn("`--actor`", shared)
        sentence = shared[shared.index("`--actor <id>`"):]
        self.assertIn("only on `merge` and `close`", sentence)
        self.assertNotIn("every later `gin ship` command", line_with(ship, "On exit 2").replace("keep `--base` on every later `gin ship` command", ""))

    def test_ship_skill_names_the_refusals_by_exit_code(self):
        self.assertIn("exit 1", line_with(read("templates/stage/ship.team.md"), "`choose the pr or keep option`"))
        self.assertIn("exit 2", line_with(read("templates/stage/ship.workspace.md"), "`discard`", "`next:`"))

    def test_ship_skill_says_how_close_differs_in_other_modes(self):
        close = line_with(read("templates/stage/ship.workspace.md"), "gin ship close")
        self.assertIn("`<repo>:<merge commit>`", close)
        self.assertIn("`parent:<merge commit>`", close)
        self.assertIn("`--lane <name>`", line_with(read("templates/stage/ship.team.md"), "gin ship close"))

    def test_ship_skill_claims_no_suite_run_and_has_no_bold_labels(self):
        ship = read("skills/ship/SKILL.md")
        self.assertNotIn("run the test suite", ship)
        self.assertNotIn("**", ship)
        self.assertNotIn(" PR", ship.replace("Create a PR", "").replace("a PR`", ""))

    def test_team_review_needs_no_pull_request(self):
        team = read("skills/team/SKILL.md")
        review = team[team.index("## review"):team.index("## ship")]
        self.assertIn("by the agent `gin reviewer` picks: no PR and no other member", review)
        self.assertNotIn("open its PR", review)

    def test_team_and_roadmap_handle_host_approvals(self):
        team = read("skills/team/SKILL.md")
        self.assertNotIn("lists roles", team)
        self.assertNotIn("(or roles)", team)
        self.assertTrue(line_with(team, "With `host`, ask no approver", "branch protection enforces approvals"))
        self.assertTrue(line_with(team, "(roles, `{all, any}`, `area_lead`, or `host`)"))
        review = team[team.index("## review"):team.index("## ship")]
        for needle in ("`gin reviewer`", "`review-response`", "`project.review_ledger: true`",
                       "reviews the lane's PR at ship"):
            with self.subTest(needle=needle):
                self.assertIn(needle, review)
        roadmap = read("skills/roadmap/SKILL.md")
        self.assertFalse(line_with(roadmap, "`team.approvals.roadmap`", "lists roles"))
        self.assertTrue(line_with(roadmap, "`team.approvals.roadmap`", "`host`"))
        self.assertNotIn("lists roles", read("skills/roadmap/references/milestone-plan.md"))

    def test_developer_tests_follow_run_at(self):
        developer = read("agents/developer.md")
        run = line_with(developer, "`project.run_at`", "`track`")
        self.assertIn("`push` or `host`", run)
        self.assertIn("tests of what you changed", run)

    def test_orchestrate_skill_is_thin(self):
        """REQ 12: the command holds the bookkeeping; the skill holds only the six items of the spec."""
        text = read("skills/orchestrate/SKILL.md")
        self.assertLessEqual(len(text), 2_500)
        for call in ("gin task create", "gin task dep add", "gin routes resolve", "gin worktree create"):
            with self.subTest(call=call):
                self.assertNotIn(call, text)
        self.assertIn("gin orchestrate --plan <path> --workflow-id <id> --actor <id>", text)

    def test_plan_skill_runs_orchestrate_outside_team_mode(self):
        """REQ 13: after plan-approved the plan skill runs the command, and never begins execution."""
        text = read("skills/plan/SKILL.md")
        step = line_with(text, "gin record plan-approved", "outside team mode", "gin orchestrate --plan <path> --workflow-id <id> --actor <id>")
        self.assertLess(step.index("gin record plan-approved"), step.index("gin orchestrate"))
        self.assertIn("`--no-worktrees`", step)
        self.assertNotIn("Do not orchestrate", text)
        self.assertIn("Do not begin execution", text)
        self.assertIn("outside team mode, plan then runs `gin orchestrate`", read("references/stage-contract.md"))

    def test_plan_skill_asks_the_three_approvals(self):
        """D-2: the three approvals are asked with plan approval, before the command runs."""
        step = line_with(read("skills/plan/SKILL.md"), "gin record plan-approved")
        before = step[:step.index("gin record plan-approved")]
        for needle in ("production-impacting parallel work", "a change of execution strategy",
                       "skipping a worktree `project.worktree` asks for"):
            with self.subTest(approval=needle):
                self.assertIn(needle, before)

    def test_plan_skill_checks_with_orchestrate(self):
        text = read("skills/plan/SKILL.md")
        self.assertTrue(line_with(text, "gin orchestrate --plan <path> --workflow-id <id> --check", "before asking for approval"))
        self.assertNotIn("Distinguish the Parent Bead", text)

    def test_progress_and_team_name_the_ledger_setting(self):
        progress = read("skills/progress/SKILL.md")
        self.assertTrue(line_with(read("templates/stage/progress.ledger.md"), "review-ledger.py status",
                                  "`project.review_ledger: true`"))
        self.assertTrue(line_with(progress, "close reason"))
        team = read("skills/team/SKILL.md")
        self.assertTrue(line_with(team, "`start-review`", "`project.review_ledger: true`"))
        self.assertTrue(line_with(team, "`start-review`", "`gin reviewer`", "refuses the owner"))

    def test_quick_scopes_tests_by_run_at(self):
        quick = read("skills/quick/SKILL.md")
        scope = line_with(quick, "`project.run_at`", "changed files")
        self.assertIn("`push`", scope)
        self.assertIn("`host`", scope)
        self.assertTrue(line_with(quick, "`allowed`", "`run_at`", "`review`"))
        self.assertIn("With `host` the entries are only lint and typecheck", scope)
        self.assertIn("the developer and the reviewer of a track", scope)

    def test_setup_team_setup_workflow_and_contract(self):
        self.assertIn("--set verify.run_at=host", read("skills/setup/SKILL.md"))
        self.assertTrue(line_with(read("skills/setup/SKILL.md"), "**Host CI**", "CI on pull requests"))
        team_setup = read("skills/team-setup/SKILL.md")
        member = team_setup.split("## Member: join", 1)[1]
        self.assertIn("`gin team join`", member)
        self.assertNotIn("gin team whoami", member)
        self.assertNotIn("bd init", member)
        self.assertTrue(line_with(team_setup, "`host`", "`requirement_confirmed`", "`plan_approved`", "`ship`",
                                  "`roadmap`"))
        self.assertTrue(line_with(team_setup, "branch protection", "required status checks"))
        self.assertNotIn("ttl_seconds", read("skills/workflow/SKILL.md"))
        contract = read("references/stage-contract.md")
        self.assertTrue(line_with(contract, "review ledger", "`project.review_ledger`"))
        self.assertTrue(line_with(contract, "`project.run_at: host`", "pre-push"))
        self.assertIn("`project.review_ledger: true`", read("skills/team/references/workspace.md"))

    def test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment(self):
        text = (SRC / "skills/quick/SKILL.md").read_text(encoding="utf-8")
        for needle in ("--epic <id> | --milestone <id>", "In solo mode", "existing feature branch"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        team = read("templates/stage/quick.team.md")
        for needle in ("project.team.enabled", "[gin quick] <branch> <pr-url>",
                       "Summary:", "Files:", "Author:", "Cases:", "Covering cases section of the `qa-track` skill", "body or description option", "Needs ship approval: run gin team check --gate ship <pr-url> before merging.",
                       "`references/hosts.md` in the `team` skill", "gin team sync"):
            with self.subTest(needle=needle):
                self.assertIn(needle, team)
        qa = read("skills/qa-track/session.md")
        self.assertIn("## Covering cases", qa)
        self.assertIn("gin-qa cases export --format json", qa)
        self.assertIn("`capability`", qa)
        self.assertNotIn("gin-qa cases plan <capability>", qa)
        self.assertIn("pushed only in team mode", (SRC / "references/stage-contract.md").read_text(encoding="utf-8"))
        self.assertIn("[gin quick]", (SRC / "skills/progress/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("[gin quick]", (SRC / "skills/milestone-close/SKILL.md").read_text(encoding="utf-8"))


class LeanPlanSkillTests(unittest.TestCase):
    """Plans record decisions, interfaces, and tests (gin-workflow-lean-plans)."""

    def test_plan_skill_asks_for_decisions_interfaces_and_tests(self):
        plan = read("skills/plan/SKILL.md")
        for needle in ("`Decisions`", "`Interfaces`", "`Tests`", "exact signature, schema, or migration"):
            with self.subTest(needle=needle):
                self.assertIn(needle, plan)
        self.assertNotIn("steps without code", plan)
        self.assertNotIn("code, commands, and expected output", plan)

    def test_plan_gives_case_work_to_a_qa_track(self):
        step = line_with(read("skills/plan/SKILL.md"), "Self-review against the spec")
        self.assertIn("`qa-track` skill", step)
        self.assertIn("Plan coverage", step)
        session = read("skills/qa-track/session.md")
        self.assertIn("## Plan coverage", session)
        self.assertIn("gin-qa cases plan --change <epic>", session.split("## Plan coverage", 1)[1].split("## Ship check", 1)[0])
        self.assertIn("Provider role: qa", step)
        line = line_with(read("skills/plan/plan-schema.md"), "- **Provider role**: ")
        self.assertIn("`qa` track", line)
        self.assertEqual("backend", plan_reader._plain(line.split(": ", 1)[1]))

    def test_plan_skill_requires_steps_on_the_first_model(self):
        self.assertTrue(line_with(read("skills/plan/SKILL.md"), "`Model:` is the catalog's first model", "`Steps`"))

    def test_plan_schema_shows_the_four_blocks(self):
        schema = read("skills/plan/plan-schema.md")
        for label in ("Decisions", "Interfaces", "Tests", "Steps"):
            with self.subTest(label=label):
                self.assertIn(f"- **{label}**: ", schema)
        track = schema.split("### Track 1", 1)[1].split("### Track 2", 1)[0]
        self.assertNotIn("```", track)

    def test_the_developer_follows_steps_or_derives_them(self):
        text = read("agents/developer.md")
        self.assertTrue(line_with(text, "`Steps`", "`Interfaces`", "`Tests`"))
        self.assertNotIn("Follow the plan steps exactly", text)
        self.assertIn("Test first: write the failing test", text)

    def test_execute_leaves_the_worker_rules_to_the_developer_agent(self):
        execute = read("skills/execute/SKILL.md")
        self.assertTrue(line_with(execute, "`agents/developer.md`", "mode rules have you implement", "follow it yourself"))
        self.assertNotIn("`Interfaces`", execute)
        self.assertNotIn("references/shape-", execute)
