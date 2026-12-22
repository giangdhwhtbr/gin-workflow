# Track 10 rule inventory: documentation and one-off skills

Base commit: `9ad7f309`. A `Source` line number refers to the base commit. Paths are relative to `plugins/gin-workflow/src/skills/`.

## tech-doc/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| T1 | Runs only on `/tech-doc`; other stages look code up on demand | tech-doc/SKILL.md:9 | none | |
| T2 | Pick catalog routes from `gin state` `catalog`; models by position, never by name | tech-doc/SKILL.md:13 | text test (`test_no_concrete_model_names`) | |
| T3 | Scout: `gin:agent-researcher`, weakest or middle model, `low`, one per code area, notes with `file:line` tagged by topic, each file read once | tech-doc/SKILL.md:17 | text test (`test_scout_and_reviewer_routes`) | |
| T4 | Writer: `gin:docs-writer`, model by document in three groups | tech-doc/SKILL.md:18 | text test (`test_writer_routes_for_documents`) | |
| T5 | One writer per document, from scout notes and template, opens only cited lines | tech-doc/SKILL.md:18 | none | |
| T6 | `02-FEATURES.md` starts after `05-API.md`; `13-CAPABILITIES.md` after `02`, `05`, and `12` when written; the rest run in parallel | tech-doc/SKILL.md:18 | text test | |
| T7 | Reviewer: `gin:agent-researcher`, fresh session, claim-verification brief, middle model, `medium`, read-only | tech-doc/SKILL.md:19 | text test | |
| T8 | Writer fixes findings, bounded by `routing.review.max_cycles` | tech-doc/SKILL.md:19,32 | text test | |
| T9 | Scout notes live in `.agent-workflow/runtime/tech-doc/<run>/`, not committed | tech-doc/SKILL.md:21 | text test | |
| T10 | Ambiguity goes into `Inference And Uncertainty`, never guessed | tech-doc/SKILL.md:21 | text test | |
| T11 | Failed writer escalates as in execute: next model, then next effort, then ask the user | tech-doc/SKILL.md:21 | text test | |
| T12 | The main session coordinates: scope, areas, routes, cross-file check, report | tech-doc/SKILL.md:25 | none | |
| T13 | Agree scope (whole repo or one subsystem) and confirm target output before writing | tech-doc/SKILL.md:27 | none | |
| T14 | Workspace: `gin workspace status --json`; frozen and absent row prints `gin workspace clone <path>` and continues; a failing command is reported as unknown state and the run continues | tech-doc/SKILL.md:27 | text test (`test_skill_routing`) | |
| T15 | Index once with `codegraph files` (or a listing) and split into areas | tech-doc/SKILL.md:28 | none | |
| T16 | Pick catalog routes for each unit (repeats T2) | tech-doc/SKILL.md:28 | none | |
| T17 | One scout per area at its route; no native subagent means in the session, one item at a time (stated again at lines 31 and 32) | tech-doc/SKILL.md:29 | none | |
| T18 | Scouts write notes to the runtime folder (repeats T9) | tech-doc/SKILL.md:29 | none | |
| T19 | Scouts prefer code, lockfiles, config, migrations, schemas, tests, workflow files; index output is a hint until verified | tech-doc/SKILL.md:29 | none | |
| T20 | `05-API.md` scouting: `codegraph explore` first, then grep the frameworks present | tech-doc/SKILL.md:29 | none | |
| T21 | JVM code follows `jvm-routes.md`; Android or iOS follows `webview-shells.md` | tech-doc/SKILL.md:29 | text test | |
| T22 | `12-DATABASE.md` scouting: tag `data` notes for stores, tables, relations, statements per table, stored logic; JVM follows `jvm-data.md` | tech-doc/SKILL.md:29 | text test | |
| T23 | In a workspace each entry, frozen ones included, gets its own scout | tech-doc/SKILL.md:29 | text test | |
| T24 | `02-FEATURES.md` scouting: frontend routes, screens, calls; match each call to an endpoint by method and path | tech-doc/SKILL.md:29 | none | |
| T25 | An OpenAPI or GraphQL schema is linked from `05-API.md`, which still lists the compact table | tech-doc/SKILL.md:29 | none | |
| T26 | `11-GLOSSARY.md` scouting: tag `glossary` notes for non-English business terms from the listed sources, each with `file:line`; not every UI string is a term | tech-doc/SKILL.md:29 | none | |
| T27 | Default output is the split set under `.planning/codebase/`; with `project.layout: sdd` `artifacts.codebase` (default `docs/codebase/`); a subsystem gets `<scope-slug>/` | tech-doc/SKILL.md:30 | none | |
| T28 | Start each file from `gin specs template codebase/<FILE>.md` (honors overrides) | tech-doc/SKILL.md:30 | none | |
| T29 | Unnumbered files in the output folder or the template overrides are renamed with `git mv` before writing | tech-doc/SKILL.md:30 | text test | |
| T30 | A single combined document only when the user asks, the scope is very narrow, or an approved plan says so | tech-doc/SKILL.md:30 | smoke test | |
| T31 | No alternate file names when a canonical file covers the topic | tech-doc/SKILL.md:30 | none | |
| T32 | `11-GLOSSARY.md` and `13-CAPABILITIES.md` always at the root of the output folder | tech-doc/SKILL.md:30 | text test | |
| T33 | One writer per document at its route; no subagent means in the session | tech-doc/SKILL.md:31 | none | |
| T34 | Give each writer `gin rules --files <pages>` output and `docs-style.md` | tech-doc/SKILL.md:31 | text test (`test_rule_packs`) | |
| T35 | Prose with headings and short lists; Mermaid only where it clarifies; one topic per file, link siblings | tech-doc/SKILL.md:31 | none | |
| T36 | Writers separate verified facts from inference and name what is unknown and where the answer likely lives | tech-doc/SKILL.md:31 | none | |
| T37 | Every `05-API.md` and `02-FEATURES.md` row cites `file:line`; an uncited cell is marked inference | tech-doc/SKILL.md:31 | text test | |
| T38 | Glossary merge: one row per `Term` and `Lang`, sorted; new row `proposed`; `confirmed` keeps `English`, run adds only `Evidence` and `Legacy identifiers`; differing meaning goes to `Conflicts`; `Scope` lists every contributing scope | tech-doc/SKILL.md:31 | text test | |
| T39 | Only the user sets `confirmed` | tech-doc/SKILL.md:31 | text test | |
| T40 | Every `Tables`, `Access Matrix`, `Stored Logic` row of `12-DATABASE.md` cites `file:line` | tech-doc/SKILL.md:31 | text test | |
| T41 | Capabilities merge: group features by business purpose; every feature in a Capability Map row or `Unmapped`; new is `proposed`; `confirmed` keeps name and `Summary`, run adds features, services, scopes; differing grouping goes to `Conflicts`; `Migration Inventory` counts distinct screens, endpoints, tables | tech-doc/SKILL.md:31 | text test | |
| T42 | One reviewer per document at its route; no subagent means in the session | tech-doc/SKILL.md:32 | none | |
| T43 | Unresolved ambiguity goes into `Inference And Uncertainty` (repeats T10) | tech-doc/SKILL.md:32 | none | |
| T44 | Check cross-file consistency: terms, links, `02` against `05` | tech-doc/SKILL.md:33 | none | |
| T45 | `Completeness Check` of `05-API.md` records search method, route declaration count, table row count, and explains a difference | tech-doc/SKILL.md:33 | none | |
| T46 | `Coverage Gaps` of `02-FEATURES.md` lists endpoints without caller, calls without endpoint, features missing a side; serious gaps also go to `10-CONCERNS.md` | tech-doc/SKILL.md:33 | none | |
| T47 | Report files written and `gin setup refresh` for the `AGENTS.md` links | tech-doc/SKILL.md:33 | text test (`test_agents_block`) | |
| T48 | Report the glossary counts of new `proposed` and `Conflicts` rows; tell the user to add `glossary` to `rules.packs` when missing | tech-doc/SKILL.md:33 | none | |
| T49 | Report the capability counts of new `proposed`, `Conflicts`, and `Unmapped` | tech-doc/SKILL.md:33 | none | |
| T50 | Number prefix is the reading order; an unwritten file leaves its number unused | tech-doc/SKILL.md:37 | none | |
| T51 | The thirteen files and what each covers; `05` not written without an HTTP or RPC API, `11` only with non-English terms, `12` only with a datastore, `13` when the scope has a feature | tech-doc/SKILL.md:39-53 | text test (`test_split_set_table_lists_every_template_in_order`) | |
| T52 | Every file starts with `Analysis Date`, `Scope`, `Evidence`, `Index Use` and ends with `Inference And Uncertainty` and `Follow-up` | tech-doc/SKILL.md:55 | text test | |
| T53 | A column that cannot apply is said so once: CLI or library, backend-only, frontend-only cases | tech-doc/SKILL.md:57 | none | |
| T54 | The files are evidence, not runtime status; never replace Beads state | tech-doc/SKILL.md:59 | none | |
| T55 | Explain rather than enumerate; highlight top risks | tech-doc/SKILL.md:63 | none | |
| T56 | Back claims with files and line numbers | tech-doc/SKILL.md:64 | none | |
| T57 | Never present guesses, stale references, or index-only findings as verified | tech-doc/SKILL.md:65 | none | |
| T58 | Regrounding: on request, check the pages against the code instead of writing new ones; same roles, one writer per page | tech-doc/SKILL.md:69 | text test | |
| T59 | Regrounding step 1: rename unnumbered files; scouts inspect code at HEAD and record `file:line` in the runtime folder | tech-doc/SKILL.md:71 | none | |
| T60 | Regrounding step 2: writers fix wrong claims, remove unbacked ones, or call team practice a convention; an evidence-less glossary or capability row moves to `Follow-up`, never deleted | tech-doc/SKILL.md:72 | text test | |
| T61 | Regrounding step 3: reviewers flag unbacked or inferential changes, bounded by `max_cycles` | tech-doc/SKILL.md:73 | none | |
| T62 | Regrounding step 4: report per page claims checked, fixed, removed, open questions | tech-doc/SKILL.md:74 | none | |
| T63 | Regrounding writes only pages in scope and only the claims fixed; no new sections or restyle unless asked | tech-doc/SKILL.md:76 | none | |

## tech-doc/references/jvm-data.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| D1 | Use for Java, Kotlin, Groovy; tag notes `data` and `features` when a table belongs to a feature; every note has `file:line` | references/jvm-data.md:3 | none | |
| D2 | Schema files: search `*.sql`, Flyway `V*__*.sql`, Liquibase changelogs | references/jvm-data.md:9 | text test | |
| D3 | Search Flyway `R__*.sql`; they rerun on checksum change and hold views, procedures, functions; latest wins | references/jvm-data.md:10 | text test | |
| D4 | Record each table, key, index, view, procedure, trigger | references/jvm-data.md:11 | none | |
| D5 | Resolve migration versions in order; latest wins | references/jvm-data.md:12 | none | |
| D6 | JPA: search the entity annotations | references/jvm-data.md:18 | text test | |
| D7 | Read `*.hbm.xml` for class, property, many-to-one, set | references/jvm-data.md:19 | text test | |
| D8 | Read `persistence.xml` and `hibernate.cfg.xml` for unit and dialect | references/jvm-data.md:20 | none | |
| D9 | An entity without `@Table` maps to its class name, marked inference | references/jvm-data.md:21 | none | |
| D10 | MyBatis: read mapper XML for namespace and statements | references/jvm-data.md:27 | text test | |
| D11 | MyBatis: search statement annotations on mapper interfaces | references/jvm-data.md:28 | none | |
| D12 | Record the tables each statement reads and writes | references/jvm-data.md:29 | none | |
| D13 | JDBC: search the template and statement classes | references/jvm-data.md:35 | text test | |
| D14 | Read the SQL string for its tables | references/jvm-data.md:36 | none | |
| D15 | Record `CallableStatement` or `{call ...}` as a stored procedure invocation | references/jvm-data.md:37 | none | |
| D16 | Runtime-built SQL is recorded with its pattern, marked inference | references/jvm-data.md:38 | none | |
| D17 | Datasources: read `spring.datasource.*`, `context.xml`/`server.xml` `<Resource>`, `web.xml` `<resource-ref>`, JNDI lookups | references/jvm-data.md:44-46 | none | |
| D18 | Record the engine from driver class or URL; never a password or a URL with credentials | references/jvm-data.md:47 | none | |
| D19 | Batch jobs: search `@Scheduled`, Quartz, Spring Batch, cron entries; record tables each job reads and writes | references/jvm-data.md:53-57 | none | |
| D20 | Access matrix cell from a statement or entity use in that service: `R` or `W` | references/jvm-data.md:63 | none | |
| D21 | An unreferenced schema table and a table written by two services go to `Migration Notes` | references/jvm-data.md:64-65 | none | |

## tech-doc/references/jvm-routes.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| R1 | Use for JVM; find routes by stack; tag `routes` and `features`; every note `file:line`; scout each stack present | references/jvm-routes.md:3 | none | |
| R2 | Spring: search the mapping annotations; join class prefix to method path | references/jvm-routes.md:74 | text test | |
| R3 | `@Controller` returns a view name; resolve through the view resolver to the template | references/jvm-routes.md:75 | none | |
| R4 | Spring: search `RouterFunction` for functional routes | references/jvm-routes.md:76 | none | |
| R5 | Spring `05` and `02` row contents | references/jvm-routes.md:77-78 | none | |
| R6 | JAX-RS: `@Path`, verb annotations, `@Produces`/`@Consumes`, `@ApplicationPath` base or `web.xml` mapping; row contents | references/jvm-routes.md:82-86 | text test | |
| R7 | Struts 1: `struts-config.xml` actions, forwards, `ActionServlet` mapping; row contents | references/jvm-routes.md:90-94 | text test | |
| R8 | Struts 2: `struts.xml` actions, results, `@Action`/`@Result`, filter pattern; row contents | references/jvm-routes.md:98-103 | none | |
| R9 | Servlet and JSP: `web.xml` mappings, `@WebServlet`/`@WebFilter`, reachable JSP outside `WEB-INF`, follow forwards and redirects; row contents | references/jvm-routes.md:107-112 | text test | |
| R10 | Velocity is the only engine in scope; others are noted as uncertain, not scouted | references/jvm-routes.md:116 | none | |
| R11 | Velocity: servlet mapping, resolver `prefix` and `suffix` for Spring 4 and earlier (removed in Spring 5, look for a project resolver), Struts 2 velocity results, `#parse`/`#include`, form `action` and `href` values; row contents | references/jvm-routes.md:118-124 | text test | |
| R12 | Matching: each route row names handler and template with `file:line`; an unmatched action or link goes to coverage gaps; a declaration with no caller stays in `05-API.md` | references/jvm-routes.md:128 | none | |

## tech-doc/references/webview-shells.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| W1 | Use for an Android or iOS app loading server pages in a WebView; its screens are server routes; tag `features` and `routes`; every note `file:line` | references/webview-shells.md:3 | none | |
| V1 | Android: record loaded URL per screen, variant base URLs, JavaScript interface name and methods, app-to-web calls, intercepted URL schemes | references/webview-shells.md:7-11 | text test | |
| V2 | iOS: record loaded URL per screen, variant base URLs, message handler names, app-to-web calls, intercepted URL schemes | references/webview-shells.md:15-19 | text test | |
| V3 | `02-FEATURES.md` row: screen, server URL, link to the `05-API.md` route, `file:line` | references/webview-shells.md:23 | none | |
| V4 | `05-API.md` row per bridge method as app-side API: name, direction, payload fields, `file:line` | references/webview-shells.md:24 | none | |
| V5 | A loaded URL with no route declaration goes to coverage gaps | references/webview-shells.md:25 | none | |
| V6 | A runtime-built URL is recorded with its pattern, marked inference | references/webview-shells.md:26 | none | |

## explain/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| E1 | Only on `/explain <capability\|change> [--legacy [APP...]] [--lang LANGUAGE]` | explain/SKILL.md:9 | none | |
| E2 | Pages go under `artifacts.explain` (default `.agent-workflow/runtime/explain`, ignored by `gin setup`) at `<name>/<name>.html` and `legacy/<APP>/<cap>/<cap>.html` | explain/SKILL.md:9 | none | |
| E3 | Without `project.layout: sdd`, stop and name `/gin:migrate-specs` | explain/SKILL.md:11 | text test | |
| E4 | Language: `--lang`, else the user's request, else the repository's response language, else English; code, paths, REQ-IDs verbatim | explain/SKILL.md:12 | none | |
| E5 | Read a capability's `spec.md`, `diagrams/`, and `assets/` descriptions, or a change's three files | explain/SKILL.md:13 | none | |
| E6 | Write the 150 to 300 word narrative with the four parts; cite REQ-IDs; state nothing the files do not say | explain/SKILL.md:13 | text test | |
| E7 | Run `gin specs explain <name> --narrative <file>` | explain/SKILL.md:13 | text test | |
| E8 | `--legacy` applies to capabilities only; apps are frozen `workspace.repos` entries by last path component, or the named APPs; no living spec is needed | explain/SKILL.md:14 | text test | |
| E9 | No workspace or no frozen entry: stop and say so | explain/SKILL.md:14 | none | |
| E10 | `gin workspace status --json`; skip an absent app naming `gin workspace clone <path>`; a failing command is unknown state and the run continues | explain/SKILL.md:14 | text test | |
| E11 | Read the app's code for the capability, starting from paths cited by confirmed `Kind: legacy` dated folders, then search the terms | explain/SKILL.md:14 | none | |
| E12 | Create the legacy folder before writing; 150 to 300 words with `file:line`; state nothing the code does not show | explain/SKILL.md:14 | none | |
| E13 | Run `gin specs explain <cap> --legacy <APP> --narrative <file>`; skip an app with no related code and name it | explain/SKILL.md:14 | none | |
| E14 | Report each printed page path and each `missing image:` line; name each legacy page whose capability has no living spec | explain/SKILL.md:15 | none | |
| E15 | Exit 2: report the error and stop for that page | explain/SKILL.md:15 | none | |
| E16 | Never commit; never edit specs, dated folders, or legacy code | explain/SKILL.md:16 | text test | |

## write-doc/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| X1 | Sits outside the lifecycle: no gate, no Beads task, no `/setup` stop; commits only when asked | write-doc/SKILL.md:8 | text test | |
| X2 | Document types with template and default target (five rows) | write-doc/SKILL.md:12-18 | text test | |
| X3 | Classify type, target, new or update; ask one question only when type or target cannot be inferred; a shape outside the table is written without a template | write-doc/SKILL.md:22 | none | |
| X4 | Gather evidence with `codegraph explore` or grep; check every command, path, flag, default against the repository | write-doc/SKILL.md:23 | none | |
| X5 | Load the template, the rules, and `docs-style.md` | write-doc/SKILL.md:24 | text test | |
| X6 | New file starts from the template, every placeholder filled | write-doc/SKILL.md:25 | none | |
| X7 | Existing file: change only named sections, every other line unchanged; restructure only on request | write-doc/SKILL.md:25 | text test | |
| X8 | Run `gin docs check <target>` (`--template <name>` for a new file) until exit 0 | write-doc/SKILL.md:26 | none | |
| X9 | Read the page against `docs-style.md`, first that each claim matches the code | write-doc/SKILL.md:26 | none | |
| X10 | Report: file, sections, evidence files, commands checked and not, `docs check` output | write-doc/SKILL.md:27 | none | |
| X11 | An unknown template makes `docs check` exit 2: stop and name the template | write-doc/SKILL.md:29 | none | |

## beads-migration/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| B1 | Load only when the user invokes it | beads-migration/SKILL.md:9 | none | |
| B2 | Inputs: `<root>`, `<name>`, `<target>` default `~/gin-beads/<name>` | beads-migration/SKILL.md:13-15 | text test | |
| B3 | Never place the target under a directory that has its own `.beads`; bd would open that one | beads-migration/SKILL.md:15 | none | |
| B4 | Step 1: `bd count`, `bd context` in `<root>`; note count, database name, project id | beads-migration/SKILL.md:19-23 | text test | |
| B5 | Step 2: `lsof +D <root>/.beads`; stop if anything holds the database; no output means free | beads-migration/SKILL.md:25-28 | none | |
| B6 | Step 3: stop if `<target>` or today's backup path exists; otherwise `mkdir -p` and `cp -a` backup | beads-migration/SKILL.md:30-33 | text test | |
| B7 | Step 4: `mkdir`, `mv`, `ln -s`; `git status` may show odd states until step 5 | beads-migration/SKILL.md:35-39 | none | |
| B8 | Step 5: if `git ls-files .beads` lists files, `git rm -r --cached .beads` and ignore `.beads` without trailing slash; same change; commit on a feature branch after step 8, never on main or master | beads-migration/SKILL.md:41-45 | text test | |
| B9 | Step 6: `core.hooksPath` may point into `.beads/hooks`; `mkdir -p` if missing; `gin hooks install` | beads-migration/SKILL.md:47 | text test | |
| B10 | Step 7: `external_projects` map in `<target>/config.yaml` with absolute paths; YAML does not expand `~` | beads-migration/SKILL.md:49-54 | text test | |
| B11 | `export:<capability>` label, `bd ship`, `bd dep add ... external:`; `gin task ready` holds the bead because bd 1.0.5 reports external dependencies resolved | beads-migration/SKILL.md:55 | none | |
| B12 | Step 8: verify `bd count` and `bd context` match step 1; `gin task ready` and `gin state` run in the checkout and a new worktree; on a difference run Rollback and stop | beads-migration/SKILL.md:57 | none | |
| B13 | The harness database follows the same rule: symlink to `~/gin-beads/gin-harness`; its `.gitignore` ignores `.beads` and `backup/` | beads-migration/SKILL.md:59 | none | |
| B14 | Rollback: `rm <root>/.beads && mv <target> <root>/.beads`, or restore the backup; undo step 5 and step 6 if they ran | beads-migration/SKILL.md:61-67 | none | |
