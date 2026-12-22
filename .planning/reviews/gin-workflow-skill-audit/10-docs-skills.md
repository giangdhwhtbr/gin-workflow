# Track 10 rule inventory: documentation and one-off skills

Base commit: `9ad7f309`. A `Source` line number refers to the base commit. Paths are relative to `plugins/gin-workflow/src/skills/`.

## tech-doc/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| T1 | Runs only on the slash command | tech-doc/SKILL.md:3,9 | none | decision: Slash names; `/tech-doc` becomes `/gin:tech-doc`, now tech-doc/SKILL.md:3,9 |
| T1a | Other stages look code up on demand instead of reading these files | tech-doc/SKILL.md:9 | none | kept: tech-doc/SKILL.md:9 |
| T1b | The documentation serves onboarding, architecture review, and planning | tech-doc/SKILL.md:9 | none | kept: tech-doc/SKILL.md:9 |
| T2 | Pick catalog routes from `gin state` `catalog`; models by position, never by name | tech-doc/SKILL.md:13 | text test (`test_no_concrete_model_names`) | kept: tech-doc/SKILL.md:13 |
| T3 | Scout: `gin:agent-researcher`, weakest or middle model, `low`, one per code area, notes with `file:line` tagged by topic, each file read once | tech-doc/SKILL.md:17 | text test (`test_scout_and_reviewer_routes`) | kept: tech-doc/SKILL.md:17 |
| T4 | Writer: `gin:docs-writer`, model by document in three groups | tech-doc/SKILL.md:18 | text test (`test_writer_routes_for_documents`) | kept: tech-doc/SKILL.md:18 |
| T5 | One writer per document, from scout notes and template, opens only cited lines | tech-doc/SKILL.md:18 | none | kept: tech-doc/SKILL.md:18 |
| T6 | `02-FEATURES.md` starts after `05-API.md`; `13-CAPABILITIES.md` after `02`, `05`, and `12` when written; the rest run in parallel | tech-doc/SKILL.md:18 | text test | kept: tech-doc/SKILL.md:18 |
| T7 | Reviewer: `gin:agent-researcher`, fresh session, claim-verification brief, middle model, `medium`, read-only | tech-doc/SKILL.md:19 | text test | kept: tech-doc/SKILL.md:19 |
| T7a | The reviewer checks each claim against its citation and flags claims that are unbacked, wrong, or inference | tech-doc/SKILL.md:19 | none | kept: tech-doc/SKILL.md:19 |
| T8 | Writer fixes findings, bounded by `routing.review.max_cycles` | tech-doc/SKILL.md:19,32 | text test | kept: tech-doc/SKILL.md:38 (leaves the reviewer row, which repeated it) |
| T9 | Scout notes live in `.agent-workflow/runtime/tech-doc/<run>/`, not committed | tech-doc/SKILL.md:21 | text test | kept: tech-doc/SKILL.md:21 |
| T10 | Ambiguity goes into `Inference And Uncertainty`, never guessed | tech-doc/SKILL.md:21 | text test | kept: tech-doc/SKILL.md:21 |
| T11 | Failed writer escalates as in execute: next model, then next effort, then ask the user | tech-doc/SKILL.md:21 | text test | kept: tech-doc/SKILL.md:21 |
| T12 | The main session coordinates: scope, areas, routes, cross-file check, report | tech-doc/SKILL.md:25 | none | kept: tech-doc/SKILL.md:25 |
| T13 | Agree scope (whole repo or one subsystem) and confirm target output before writing | tech-doc/SKILL.md:27 | none | kept: tech-doc/SKILL.md:27 |
| T14 | Workspace: run `gin workspace status --json`; for each frozen and absent row print `gin workspace clone <path>` and continue without it | tech-doc/SKILL.md:27 | text test (`test_skill_routing`) | kept: tech-doc/SKILL.md:27 |
| T14a | The workspace command fails: say the state of the frozen entries is unknown, give the error, and continue | tech-doc/SKILL.md:27 | text test (`test_skill_routing`) | kept: tech-doc/SKILL.md:27 |
| T15 | Index once with `codegraph files` (or a listing) and split into areas | tech-doc/SKILL.md:28 | none | kept: tech-doc/SKILL.md:28 |
| T16 | Pick catalog routes for each unit (repeats T2) | tech-doc/SKILL.md:28 | none | kept: tech-doc/SKILL.md:13 (the repeat of T2 is gone; one home) |
| T17 | One scout per area at its route; no native subagent means in the session, one item at a time (stated again at lines 31 and 32) | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:13 (stated once for all three roles) |
| T18 | Scouts write notes to the runtime folder (repeats T9) | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:29 (the repeat of T9 at line 21 stays the home) |
| T19 | Scouts prefer code, lockfiles, config, migrations, schemas, tests, workflow files; index output is a hint until verified | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:29 |
| T20 | `05-API.md` scouting: `codegraph explore` first, then grep the frameworks present | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:30 |
| T21 | JVM code follows `jvm-routes.md`; Android or iOS follows `webview-shells.md` | tech-doc/SKILL.md:29 | text test | kept: tech-doc/SKILL.md:30 |
| T22 | `12-DATABASE.md` scouting: tag `data` notes for stores, tables, relations, statements per table, stored logic; JVM follows `jvm-data.md` | tech-doc/SKILL.md:29 | text test | kept: tech-doc/SKILL.md:31 |
| T22a | `data` notes come from migrations, ORM models, and schema files | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:31 |
| T23 | In a workspace each entry, frozen ones included, gets its own scout | tech-doc/SKILL.md:29 | text test | kept: tech-doc/SKILL.md:29 |
| T24 | `02-FEATURES.md` scouting: frontend routes, screens, calls; match each call to an endpoint by method and path | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:32 |
| T25 | An OpenAPI or GraphQL schema is linked from `05-API.md`, which still lists the compact table | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:30 |
| T26 | `11-GLOSSARY.md` scouting: tag `glossary` notes for non-English business terms from the listed sources, each with `file:line`; not every UI string is a term | tech-doc/SKILL.md:29 | none | kept: tech-doc/SKILL.md:33 |
| T27 | Default output is the split set under `.planning/codebase/`; with `project.layout: sdd` `artifacts.codebase` (default `docs/codebase/`); a subsystem gets `<scope-slug>/` | tech-doc/SKILL.md:30 | none | kept: tech-doc/SKILL.md:34 |
| T28 | Start each file from `gin specs template codebase/<FILE>.md` (honors overrides) | tech-doc/SKILL.md:30 | none | kept: tech-doc/SKILL.md:34 |
| T29 | Unnumbered files in the output folder or the template overrides are renamed with `git mv` before writing | tech-doc/SKILL.md:30 | text test | kept: tech-doc/SKILL.md:34 |
| T30 | A single combined document only when the user asks, the scope is very narrow, or an approved plan says so | tech-doc/SKILL.md:30 | smoke test | kept: tech-doc/SKILL.md:34 |
| T31 | No alternate file names when a canonical file covers the topic | tech-doc/SKILL.md:30 | none | kept: tech-doc/SKILL.md:34 |
| T32 | `11-GLOSSARY.md` and `13-CAPABILITIES.md` always at the root of the output folder | tech-doc/SKILL.md:30 | text test | kept: tech-doc/SKILL.md:34 |
| T33 | One writer per document at its route; no subagent means in the session | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:35 |
| T34 | Give each writer `gin rules --files <pages>` output and `docs-style.md` | tech-doc/SKILL.md:31 | text test (`test_rule_packs`) | kept: tech-doc/SKILL.md:35 |
| T35 | Clear prose with headings and short lists | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:35 |
| T35a | Mermaid only where it clarifies architecture, data flow, or ownership | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:35 |
| T35b | One topic per file, linking to siblings instead of repeating them | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:35 |
| T36 | Writers separate verified facts from inference and name what is unknown and where the answer likely lives | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:69 |
| T37 | Every `05-API.md` and `02-FEATURES.md` row cites `file:line`; an uncited cell is marked inference | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:35 |
| T38 | Glossary: merge into the existing file, one row per `Term` and `Lang`, sorted by `Lang`, then `Term`; a new row is `proposed` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:36 |
| T38a | A `confirmed` glossary row keeps its `English`; a run only adds `Evidence` and `Legacy identifiers` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:36 |
| T38b | A different meaning or translation goes to `Conflicts`, never into the row | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:36 |
| T38c | `Scope` lists every scope that contributed | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:36 |
| T39 | Only the user sets `confirmed` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:36 |
| T40 | Every `Tables`, `Access Matrix`, `Stored Logic` row of `12-DATABASE.md` cites `file:line` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:35 |
| T41 | Capabilities: group the features of `02-FEATURES.md` by business purpose and merge into the existing file; a new capability is `proposed` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:37 |
| T41a | Every feature is in one Capability Map row or in `Unmapped` | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:37 |
| T41b | A `confirmed` capability keeps its name and `Summary`; a run only adds features, services, and scopes | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:37 |
| T41c | A different grouping or meaning for a `confirmed` capability goes to `Conflicts`, never into the row | tech-doc/SKILL.md:31 | text test | kept: tech-doc/SKILL.md:37 |
| T41d | `Migration Inventory` counts the distinct screens, endpoints, and tables of the capability's map rows | tech-doc/SKILL.md:31 | none | kept: tech-doc/SKILL.md:37 |
| T42 | One reviewer per document at its route; no subagent means in the session | tech-doc/SKILL.md:32 | none | kept: tech-doc/SKILL.md:38 |
| T43 | Unresolved ambiguity goes into `Inference And Uncertainty` (repeats T10) | tech-doc/SKILL.md:32 | none | kept: tech-doc/SKILL.md:38 (the repeat at line 21 is the home) |
| T44 | Check cross-file consistency: terms, links, `02` against `05` | tech-doc/SKILL.md:33 | none | kept: tech-doc/SKILL.md:39 |
| T45 | `Completeness Check` of `05-API.md` records search method, route declaration count, table row count, and explains a difference | tech-doc/SKILL.md:33 | none | kept: tech-doc/SKILL.md:39 |
| T46 | `Coverage Gaps` of `02-FEATURES.md` lists endpoints without caller, calls without endpoint, features missing a side; serious gaps also go to `10-CONCERNS.md` | tech-doc/SKILL.md:33 | none | kept: tech-doc/SKILL.md:39 |
| T47 | Report files written and `gin setup refresh` for the `AGENTS.md` links | tech-doc/SKILL.md:33 | text test (`test_agents_block`) | kept: tech-doc/SKILL.md:39 |
| T48 | Report the glossary counts of new `proposed` and `Conflicts` rows; tell the user to add `glossary` to `rules.packs` when missing | tech-doc/SKILL.md:33 | none | kept: tech-doc/SKILL.md:39 |
| T49 | Report the capability counts of new `proposed`, `Conflicts`, and `Unmapped` | tech-doc/SKILL.md:33 | none | kept: tech-doc/SKILL.md:39 |
| T50 | Number prefix is the reading order; an unwritten file leaves its number unused | tech-doc/SKILL.md:37 | none | kept: tech-doc/SKILL.md:43 |
| T51 | The thirteen files and what each covers | tech-doc/SKILL.md:39-53 | text test (`test_split_set_table_lists_every_template_in_order`) | kept: tech-doc/SKILL.md:45-59 |
| T51a | `05-API.md` is not written when the repository exposes no HTTP or RPC API | tech-doc/SKILL.md:45 | none | kept: tech-doc/SKILL.md:51 |
| T51b | `06-INTEGRATIONS.md` names env vars, never their values | tech-doc/SKILL.md:46 | none | kept: tech-doc/SKILL.md:52 |
| T51c | `11-GLOSSARY.md` is written only when the scope has non-English business terms | tech-doc/SKILL.md:51 | none | kept: tech-doc/SKILL.md:57 |
| T51d | `12-DATABASE.md` is not written when the scope has no datastore | tech-doc/SKILL.md:52 | none | kept: tech-doc/SKILL.md:58 |
| T51e | `13-CAPABILITIES.md` is written when the scope has a feature | tech-doc/SKILL.md:53 | none | kept: tech-doc/SKILL.md:59 |
| T52 | Every file starts with `Analysis Date`, `Scope`, `Evidence`, `Index Use` and ends with `Inference And Uncertainty` and `Follow-up` | tech-doc/SKILL.md:55 | text test | kept: tech-doc/SKILL.md:61 |
| T53 | When a column cannot apply, say so once instead of filling it | tech-doc/SKILL.md:57 | none | kept: tech-doc/SKILL.md:63 |
| T53a | CLI or library: commands or public functions are the `02-FEATURES.md` entry point; drop the Frontend and API columns | tech-doc/SKILL.md:57 | none | kept: tech-doc/SKILL.md:63 |
| T53b | Backend only: write none for Frontend; list only feature-level gaps in `Coverage Gaps` | tech-doc/SKILL.md:57 | none | kept: tech-doc/SKILL.md:63 |
| T53c | Frontend only: no `05-API.md`; third-party APIs go in `06-INTEGRATIONS.md`; the API column names the external endpoint | tech-doc/SKILL.md:57 | none | kept: tech-doc/SKILL.md:63 |
| T54 | The files are evidence, not runtime status; never replace Beads state | tech-doc/SKILL.md:59 | none | kept: tech-doc/SKILL.md:65 |
| T55 | Explain rather than enumerate; highlight top risks | tech-doc/SKILL.md:63 | none | kept: tech-doc/SKILL.md:69 |
| T56 | Back claims with files and line numbers | tech-doc/SKILL.md:64 | none | kept: tech-doc/SKILL.md:69 |
| T57 | Never present guesses, stale references, or index-only findings as verified | tech-doc/SKILL.md:65 | none | kept: tech-doc/SKILL.md:69 |
| T58 | Regrounding: on request, check the pages against the code instead of writing new ones; same roles, one writer per page | tech-doc/SKILL.md:69 | text test | kept: tech-doc/SKILL.md:73 |
| T59 | Regrounding step 1: rename unnumbered files; scouts inspect code at HEAD and record `file:line` in the runtime folder | tech-doc/SKILL.md:71 | none | kept: tech-doc/SKILL.md:75 |
| T60 | Regrounding step 2: writers fix wrong claims, remove unbacked ones, or call team practice a convention; an evidence-less glossary or capability row moves to `Follow-up`, never deleted | tech-doc/SKILL.md:72 | text test | kept: tech-doc/SKILL.md:76 |
| T61 | Regrounding step 3: reviewers flag unbacked or inferential changes, bounded by `max_cycles` | tech-doc/SKILL.md:73 | none | kept: tech-doc/SKILL.md:77 |
| T62 | Regrounding step 4: report per page claims checked, fixed, removed, open questions | tech-doc/SKILL.md:74 | none | kept: tech-doc/SKILL.md:78 |
| T63 | Regrounding writes only pages in scope and only the claims fixed; no new sections or restyle unless asked | tech-doc/SKILL.md:76 | none | kept: tech-doc/SKILL.md:80 |

## tech-doc/references/jvm-data.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| D1 | Use for Java, Kotlin, Groovy; tag notes `data` and `features` when a table belongs to a feature; every note has `file:line` | references/jvm-data.md:3 | none | kept: tech-doc/references/jvm-data.md:3 |
| D2 | Schema files: search `*.sql`, Flyway `V*__*.sql`, Liquibase changelogs | references/jvm-data.md:9 | text test | kept: tech-doc/references/jvm-data.md:7 |
| D3 | Search Flyway `R__*.sql`; they rerun on checksum change and usually hold views, procedures, and functions | references/jvm-data.md:10 | text test | kept: tech-doc/references/jvm-data.md:8 |
| D3a | The latest version of each repeatable file wins | references/jvm-data.md:10 | none | kept: tech-doc/references/jvm-data.md:8 |
| D4 | Record each table, key, index, view, procedure, trigger | references/jvm-data.md:11 | none | kept: tech-doc/references/jvm-data.md:9 |
| D5 | Resolve migration versions in order; latest wins | references/jvm-data.md:12 | none | kept: tech-doc/references/jvm-data.md:10 |
| D6 | JPA: search the entity annotations | references/jvm-data.md:18 | text test | kept: tech-doc/references/jvm-data.md:14 |
| D7 | Read `*.hbm.xml` for class, property, many-to-one, set | references/jvm-data.md:19 | text test | kept: tech-doc/references/jvm-data.md:15 |
| D8 | Read `persistence.xml` and `hibernate.cfg.xml` for unit and dialect | references/jvm-data.md:20 | none | kept: tech-doc/references/jvm-data.md:16 |
| D9 | An entity without `@Table` maps to its class name, marked inference | references/jvm-data.md:21 | none | kept: tech-doc/references/jvm-data.md:17 |
| D10 | MyBatis: read mapper XML for namespace and statements | references/jvm-data.md:27 | text test | kept: tech-doc/references/jvm-data.md:21 |
| D11 | MyBatis: search statement annotations on mapper interfaces | references/jvm-data.md:28 | none | kept: tech-doc/references/jvm-data.md:22 |
| D12 | Record the tables each statement reads and writes | references/jvm-data.md:29 | none | kept: tech-doc/references/jvm-data.md:23 |
| D13 | JDBC: search the template and statement classes | references/jvm-data.md:35 | text test | kept: tech-doc/references/jvm-data.md:27 |
| D14 | Read the SQL string for its tables | references/jvm-data.md:36 | none | kept: tech-doc/references/jvm-data.md:28 |
| D15 | Record `CallableStatement` or `{call ...}` as a stored procedure invocation | references/jvm-data.md:37 | none | kept: tech-doc/references/jvm-data.md:29 |
| D16 | Runtime-built SQL is recorded with its pattern, marked inference | references/jvm-data.md:38 | none | kept: tech-doc/references/jvm-data.md:30 |
| D17 | Datasources: read `spring.datasource.*`, `context.xml`/`server.xml` `<Resource>`, `web.xml` `<resource-ref>`, JNDI lookups | references/jvm-data.md:44-46 | none | kept: tech-doc/references/jvm-data.md:34-36 |
| D18 | Record the engine from driver class or URL; never a password or a URL with credentials | references/jvm-data.md:47 | none | kept: tech-doc/references/jvm-data.md:37 |
| D19 | Batch jobs: search `@Scheduled`, Quartz, Spring Batch, cron entries; record tables each job reads and writes | references/jvm-data.md:53-57 | none | kept: tech-doc/references/jvm-data.md:41-45 |
| D20 | Access matrix cell from a statement or entity use in that service: `R` or `W` | references/jvm-data.md:63 | none | kept: tech-doc/references/jvm-data.md:49 |
| D21 | An unreferenced schema table and a table written by two services go to `Migration Notes` | references/jvm-data.md:64-65 | none | kept: tech-doc/references/jvm-data.md:50-51 |

## tech-doc/references/jvm-routes.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| R1 | Use for JVM; find routes by stack; tag `routes` and `features`; every note `file:line`; scout each stack present | references/jvm-routes.md:3 | none | kept: tech-doc/references/jvm-routes.md:3 |
| R2 | Spring: search the mapping annotations; join class prefix to method path | references/jvm-routes.md:9 | text test | kept: tech-doc/references/jvm-routes.md:7 |
| R3 | `@Controller` returns a view name; resolve through the view resolver to the template | references/jvm-routes.md:10 | none | kept: tech-doc/references/jvm-routes.md:8 |
| R3a | `@RestController` methods return a body | references/jvm-routes.md:10 | none | kept: tech-doc/references/jvm-routes.md:8 |
| R4 | Spring: search `RouterFunction` for functional routes | references/jvm-routes.md:11 | none | kept: tech-doc/references/jvm-routes.md:9 |
| R5 | Spring `05` and `02` row contents | references/jvm-routes.md:12-13 | none | kept: tech-doc/references/jvm-routes.md:10-11 |
| R6 | JAX-RS: `@Path`, verb annotations, `@Produces`/`@Consumes`, `@ApplicationPath` base or `web.xml` mapping; row contents | references/jvm-routes.md:17-21 | text test | kept: tech-doc/references/jvm-routes.md:15-19 |
| R7 | Struts 1: `struts-config.xml` actions, forwards, `ActionServlet` mapping; row contents | references/jvm-routes.md:25-29 | text test | kept: tech-doc/references/jvm-routes.md:23-27 |
| R8 | Struts 2: `struts.xml` actions, results, `@Action`/`@Result`, filter pattern; row contents | references/jvm-routes.md:33-38 | none | kept: tech-doc/references/jvm-routes.md:31-36 |
| R8a | A Struts 2 result with `type="velocity"` points to a `.vm` template | references/jvm-routes.md:34 | none | kept: tech-doc/references/jvm-routes.md:32 |
| R9 | Servlet and JSP: `web.xml` mappings, `@WebServlet`/`@WebFilter`, reachable JSP outside `WEB-INF`, follow forwards and redirects; row contents | references/jvm-routes.md:42-47 | text test | kept: tech-doc/references/jvm-routes.md:40-45 |
| R9a | List each JSP page under the web root as reachable, unless under `WEB-INF` | references/jvm-routes.md:44 | none | kept: tech-doc/references/jvm-routes.md:42 |
| R10 | Velocity is the only engine in scope; others are noted as uncertain, not scouted | references/jvm-routes.md:51 | none | kept: tech-doc/references/jvm-routes.md:49 |
| R11 | Velocity: servlet mapping, resolver `prefix` and `suffix` for Spring 4 and earlier (removed in Spring 5, look for a project resolver), Struts 2 velocity results, `#parse`/`#include`, form `action` and `href` values; row contents | references/jvm-routes.md:53-59 | text test | kept: tech-doc/references/jvm-routes.md:51-57 |
| R11a | A template mapped by `VelocityViewServlet` is reachable by URL | references/jvm-routes.md:53 | none | kept: tech-doc/references/jvm-routes.md:51 |
| R12 | Matching: each route row names handler and template with `file:line`; an unmatched action or link goes to coverage gaps; a declaration with no caller stays in `05-API.md` | references/jvm-routes.md:63 | none | kept: tech-doc/references/jvm-routes.md:61 |

## tech-doc/references/webview-shells.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| W1 | Use for an Android or iOS app loading server pages in a WebView; its screens are server routes; tag `features` and `routes`; every note `file:line` | references/webview-shells.md:3 | none | kept: tech-doc/references/webview-shells.md:3 |
| V1 | Android: record loaded URL per screen, variant base URLs, JavaScript interface name and methods, app-to-web calls, intercepted URL schemes | references/webview-shells.md:7-11 | text test | kept: tech-doc/references/webview-shells.md:7-11 |
| V1a | Android: each `@JavascriptInterface` method is a bridge method | references/webview-shells.md:9 | none | kept: tech-doc/references/webview-shells.md:9 |
| V2 | iOS: record loaded URL per screen, variant base URLs, message handler names, app-to-web calls, intercepted URL schemes | references/webview-shells.md:15-19 | text test | kept: tech-doc/references/webview-shells.md:15-19 |
| V2a | iOS: each message handler name is a bridge method | references/webview-shells.md:17 | none | kept: tech-doc/references/webview-shells.md:17 |
| V3 | `02-FEATURES.md` row: screen, server URL, link to the `05-API.md` route, `file:line` | references/webview-shells.md:23 | none | kept: tech-doc/references/webview-shells.md:23 |
| V4 | `05-API.md` row per bridge method as app-side API: name, direction, payload fields, `file:line` | references/webview-shells.md:24 | none | kept: tech-doc/references/webview-shells.md:24 |
| V5 | A loaded URL with no route declaration goes to coverage gaps | references/webview-shells.md:25 | none | kept: tech-doc/references/webview-shells.md:25 |
| V6 | A runtime-built URL is recorded with its pattern, marked inference | references/webview-shells.md:26 | none | kept: tech-doc/references/webview-shells.md:26 |

## explain/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| E1 | Runs only on the slash command, with its target, `--legacy`, and `--lang` arguments | explain/SKILL.md:9 | none | decision: Slash names; `/explain` becomes `/gin:explain`, now explain/SKILL.md:9 |
| E2 | Pages go under `artifacts.explain` (default `.agent-workflow/runtime/explain`, ignored by `gin setup`) at `<name>/<name>.html` and `legacy/<APP>/<cap>/<cap>.html` | explain/SKILL.md:9 | none | kept: explain/SKILL.md:9 |
| E3 | Without `project.layout: sdd`, stop and name `/gin:migrate-specs` | explain/SKILL.md:11 | text test | kept: explain/SKILL.md:11 |
| E4 | Language: `--lang`, else the user's request, else the repository's response language, else English; code, paths, REQ-IDs verbatim | explain/SKILL.md:12 | none | kept: explain/SKILL.md:12 |
| E5 | Read a capability's `spec.md`, `diagrams/`, and `assets/` descriptions, or a change's three files | explain/SKILL.md:13 | none | kept: explain/SKILL.md:13 |
| E6 | Write the 150 to 300 word narrative with the four parts; cite REQ-IDs; state nothing the files do not say | explain/SKILL.md:13 | text test | kept: explain/SKILL.md:13 |
| E7 | Run `gin specs explain <name> --narrative <file>` | explain/SKILL.md:13 | text test | kept: explain/SKILL.md:13 |
| E8 | `--legacy` applies to capabilities only; apps are frozen `workspace.repos` entries by last path component, or the named APPs | explain/SKILL.md:14 | text test | kept: explain/SKILL.md:14 |
| E8a | With `--legacy` the capability needs no living spec yet | explain/SKILL.md:14 | CLI test (`test_legacy_page_for_a_capability_without_a_living_spec`) | kept: explain/SKILL.md:14 |
| E8b | Without a living spec, the page holds the narrative and any diagrams and dated folders | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E9 | No workspace or no frozen entry: stop and say so | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E10 | `gin workspace status --json`; skip an absent app naming `gin workspace clone <path>`; a failing command is unknown state and the run continues | explain/SKILL.md:14 | text test | kept: explain/SKILL.md:14 |
| E11 | Read the app's code for the capability, starting from paths cited by confirmed `Kind: legacy` dated folders, then search the terms | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E12 | Create the legacy folder before writing its narrative | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E12a | Legacy narrative: 150 to 300 words; the behaviour, rules, and fields the code shows, each with `file:line`, and what the code leaves unclear | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E12b | State nothing the code does not show | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E13 | Run `gin specs explain <cap> --legacy <APP> --narrative <file>`; skip an app with no related code and name it | explain/SKILL.md:14 | none | kept: explain/SKILL.md:14 |
| E14 | Report each printed page path and each `missing image:` line; name each legacy page whose capability has no living spec | explain/SKILL.md:15 | none | kept: explain/SKILL.md:15 |
| E15 | Exit 2: report the error and stop for that page | explain/SKILL.md:15 | none | kept: explain/SKILL.md:15 |
| E16 | Never commit; never edit specs, dated folders, or legacy code | explain/SKILL.md:16 | text test | kept: explain/SKILL.md:16 |

## write-doc/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| X0 | Use for a standalone document of the listed kinds; not for specs or plans, codebase docs, issues, or docs edits inside a lifecycle track | write-doc/SKILL.md:3 | none | decision: Slash names; `/tech-doc` becomes `/gin:tech-doc`, now write-doc/SKILL.md:3 |
| X1 | Sits outside the lifecycle: no gate, no Beads task, no `/setup` stop; commits only when asked | write-doc/SKILL.md:8 | text test | decision: Slash names; `/setup` becomes `/gin:setup`, now write-doc/SKILL.md:8 |
| X2 | Document types with template and default target (five rows) | write-doc/SKILL.md:12-18 | text test | kept: write-doc/SKILL.md:12-18 |
| X2a | An ADR goes under `artifacts.adr` (default `docs/adr`) as `NNNN-<slug>.md` with the next free number | write-doc/SKILL.md:16 | none | kept: write-doc/SKILL.md:16 |
| X2b | A new changelog entry goes above the previous ones | write-doc/SKILL.md:17 | none | kept: write-doc/SKILL.md:17 |
| X3 | Classify type, target, new or update; ask one question only when type or target cannot be inferred; a shape outside the table is written without a template | write-doc/SKILL.md:22 | none | kept: write-doc/SKILL.md:22 |
| X4 | Gather evidence with `codegraph explore` or grep; check every command, path, flag, default against the repository | write-doc/SKILL.md:23 | none | kept: write-doc/SKILL.md:23 |
| X5 | Load the template, the rules, and `docs-style.md` | write-doc/SKILL.md:24 | text test | kept: write-doc/SKILL.md:24 |
| X6 | New file starts from the template, every placeholder filled | write-doc/SKILL.md:25 | none | kept: write-doc/SKILL.md:25 |
| X7 | Existing file: change only named sections, every other line unchanged; restructure only on request | write-doc/SKILL.md:25 | text test | kept: write-doc/SKILL.md:25 |
| X8 | Run `gin docs check <target>` (`--template <name>` for a new file) until exit 0 | write-doc/SKILL.md:26 | none | kept: write-doc/SKILL.md:26 |
| X9 | Read the page against `docs-style.md`, first that each claim matches the code | write-doc/SKILL.md:26 | none | kept: write-doc/SKILL.md:26 |
| X10 | Report: file, sections, evidence files, commands checked and not, `docs check` output | write-doc/SKILL.md:27 | none | kept: write-doc/SKILL.md:27 |
| X11 | An unknown template makes `docs check` exit 2: stop and name the template | write-doc/SKILL.md:29 | none | kept: write-doc/SKILL.md:29 |

## beads-migration/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| B1 | Load only when the user invokes it | beads-migration/SKILL.md:9 | none | kept: beads-migration/SKILL.md:9 |
| B2 | Inputs: `<root>`, `<name>`, `<target>` default `~/gin-beads/<name>` | beads-migration/SKILL.md:13-15 | text test | kept: beads-migration/SKILL.md:13-15 (the default is `~/gin-beads/<name>`, the input the text defines; `test_beads_migration_targets_the_harness` pins it) |
| B3 | Never place the target under a directory that has its own `.beads`; bd would open that one | beads-migration/SKILL.md:15 | none | kept: beads-migration/SKILL.md:15 |
| B4 | Step 1: `bd count`, `bd context` in `<root>`; note count, database name, project id | beads-migration/SKILL.md:19-23 | text test | kept: beads-migration/SKILL.md:19-23 |
| B5 | Step 2: `lsof +D <root>/.beads`; stop if anything holds the database; no output means free | beads-migration/SKILL.md:25-28 | none | kept: beads-migration/SKILL.md:25-28 |
| B6 | Step 3: stop if `<target>` or today's backup path exists; otherwise `mkdir -p` and `cp -a` backup | beads-migration/SKILL.md:30-33 | text test | kept: beads-migration/SKILL.md:30-33 |
| B7 | Step 4: `mkdir`, `mv`, `ln -s`; `git status` may show odd states until step 5 | beads-migration/SKILL.md:35-39 | none | kept: beads-migration/SKILL.md:35-39 |
| B8 | Step 5: if `git ls-files .beads` lists files, `git rm -r --cached .beads` and ignore `.beads` without trailing slash; same change; commit on a feature branch after step 8, never on main or master | beads-migration/SKILL.md:41-45 | text test | kept: beads-migration/SKILL.md:41-45 |
| B9 | Step 6: `core.hooksPath` may point into `.beads/hooks`; `mkdir -p` if missing; `gin hooks install` | beads-migration/SKILL.md:47 | text test | kept: beads-migration/SKILL.md:47 |
| B10 | Step 7: `external_projects` map in `<target>/config.yaml` with absolute paths; YAML does not expand `~` | beads-migration/SKILL.md:49-54 | text test | kept: beads-migration/SKILL.md:49-54 |
| B11 | `export:<capability>` label, `bd ship`, `bd dep add ... external:`; `gin task ready` holds the bead because bd 1.0.5 reports external dependencies resolved | beads-migration/SKILL.md:55 | none | kept: beads-migration/SKILL.md:55 |
| B12 | Step 8: verify `bd count` and `bd context` match step 1; `gin task ready` and `gin state` run in the checkout and a new worktree; on a difference run Rollback and stop | beads-migration/SKILL.md:57 | none | kept: beads-migration/SKILL.md:57 |
| B13 | The harness database follows the same rule: symlink to `~/gin-beads/gin-harness`; its `.gitignore` ignores `.beads` and `backup/` | beads-migration/SKILL.md:59 | none | kept: beads-migration/SKILL.md:59 |
| B14 | Rollback: `rm <root>/.beads && mv <target> <root>/.beads`, or restore the backup; undo step 5 and step 6 if they ran | beads-migration/SKILL.md:61-67 | none | kept: beads-migration/SKILL.md:61-67 |

## Sizes

Characters, base commit to this tree:

| File | Before | After |
|---|---|---|
| `tech-doc/SKILL.md` | 13,130 | 12,547 |
| `tech-doc/references/jvm-data.md` | 3,065 | 2,522 |
| `tech-doc/references/jvm-routes.md` | 4,742 | 4,574 |
| `tech-doc/references/webview-shells.md` | 2,074 | 2,017 |
| `explain/SKILL.md` | 2,854 | 2,837 |
| `write-doc/SKILL.md` | 2,605 | 2,497 |
| `beads-migration/SKILL.md` | 3,105 | 3,096 |

The `tech-doc` table of files and every `file:line` row of the references are lookup data and stay whole; only the prose around them is cut. `tests/workflow_core/test_token_budget.py` changes one pinned path, `~/gin-beads/<repo>` to `~/gin-beads/<name>`, which the skill and `docs/reference/skills*.md` now state the same way.
