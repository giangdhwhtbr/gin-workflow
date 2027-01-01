export const meta = {"name": "run-tracks", "description": "Run each ready gin track: developer, review, and a bounded fix loop", "phases": [{"title": "Develop"}, {"title": "Review"}, {"title": "Fix"}]}

// Input: the `args` of `gin execute prepare --workflow-id <id> --json`. Output: the summary that
// `gin execute close` reads (SUMMARY in workflow_core/execute_schemas.py). The script only coordinates
// agents: every agent works in the worktree path of its track and reads the track text from its `text_file`,
// and no free text of an agent enters the summary. The two schemas below equal DEVELOPER_RESULT and
// REVIEWER_RESULT of execute_schemas.py.
const DEVELOPER_SCHEMA = {"type": "object", "additionalProperties": false, "required": ["status", "task_id", "summary", "base", "changed_files", "commits", "tests", "evidence", "question", "blockers", "self_check"], "properties": {"status": {"enum": ["done", "needs_clarification", "failed", "blocked"]}, "task_id": {"type": "string"}, "summary": {"type": "string", "maxLength": 600}, "base": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}, "changed_files": {"type": "array", "items": {"type": "string"}}, "commits": {"type": "array", "items": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}}, "tests": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["command", "status"], "properties": {"command": {"type": "string"}, "status": {"enum": ["passed", "failed", "not_run"]}}}}, "evidence": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["command", "output"], "properties": {"command": {"type": "string"}, "output": {"type": "string", "maxLength": 400}}}}, "question": {"type": ["string", "null"]}, "blockers": {"type": "array", "items": {"type": "string"}}, "self_check": {"enum": ["recorded", "skipped"]}, "knowledge_candidates": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["fact", "evidence"], "properties": {"fact": {"type": "string"}, "evidence": {"type": "string"}}}}}}
const REVIEWER_SCHEMA = {"type": "object", "additionalProperties": false, "required": ["task_id", "spec", "code", "findings", "notes", "recorded", "head"], "properties": {"task_id": {"type": "string"}, "spec": {"enum": ["approved", "changes_requested"]}, "code": {"enum": ["approved", "changes_requested"]}, "findings": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["id", "severity", "summary", "location", "fix"], "properties": {"id": {"type": "string"}, "severity": {"enum": ["CRITICAL", "IMPORTANT"]}, "summary": {"type": "string"}, "location": {"type": "string"}, "fix": {"type": "string"}}}}, "notes": {"type": "array", "items": {"type": "string"}}, "recorded": {"type": "boolean"}, "head": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}}}

const input = typeof args === 'string' ? JSON.parse(args) : args
if (!input || typeof input !== 'object' || !Array.isArray(input.tracks)
    || !input.tracks.every(track => track && typeof track.id === 'string' && typeof track.text_file === 'string')) {
  throw new Error('run-tracks needs the args of gin execute prepare: {workflow_id, epic, parallel, tracks}')
}

function blankEntry(id) {
  return {id, state: 'failed', commits: [], tests: [],
          review: {mode: null, spec: null, code: null, cycles: 0, actor: null},
          question: null, blocker: null, cause: null, open_findings: [], learn: []}
}

function fail(entry, cause) {
  entry.state = 'failed'
  entry.cause = cause
  return entry
}

// Adds the model and effort of a route only when the route names them.
function routed(options, route) {
  if (route.model != null) options.model = route.model
  if (route.effort != null) options.effort = route.effort
  return options
}

// One agent call: {result}, or {cause} when the call threw or the agent stopped.
async function call(prompt, options) {
  try {
    const result = await agent(prompt, options)
    return result == null ? {cause: 'agent stopped'} : {result}
  } catch (error) {
    const message = String(error && error.message !== undefined ? error.message : error)
    return {cause: `invalid_result_contract: ${message.slice(0, 200)}`}
  }
}

function developerPrompt(track, extra) {
  const lines = [
    `Task: gin track ${track.id} of workflow ${input.workflow_id}.`,
    `Worktree: ${track.worktree}, branch ${track.branch}. Run every command and make every edit there, never in another checkout.`,
    `Track text: read the file ${track.text_file}.`,
    `Write boundary, the only files you may change: ${track.files.join(', ') || 'none named'}.`,
  ]
  if (track.reads.length) lines.push(`Read-only, never edit, commit, switch branch, or pull there: ${track.reads.join(', ')}.`)
  lines.push(track.validation.length
    ? `Validation (run_at ${track.run_at}): ${track.validation.join('; ')}.`
    : `Validation (run_at ${track.run_at}): the tests of what you changed, plus lint and typecheck when configured.`)
  for (const pair of track.answers) lines.push(`Answered question: ${pair.question}\nAnswer: ${pair.answer}`)
  lines.push('The worktree may hold earlier commits of this track; continue from them.')
  if (track.provider_role === 'qa') lines.push('Follow the `qa-track` skill.')
  lines.push(...extra)
  lines.push('Set `base` to the commit HEAD pointed at before your first edit.')
  return lines.join('\n')
}

function selfCheckLines(track) {
  if (track.review.mode !== 'self_check') return ['Set `self_check` to `skipped`.']
  return [`When every changed file is in the write boundary, re-read the diff for debug leftovers, secrets, and test coverage, and fix what you find. Then run \`gin reviewer record --task-id ${track.id} --mode self_check --spec approved --code approved --actor ${track.developer.actor}\`, and set \`self_check\` to \`recorded\` when it exits 0. Otherwise record nothing and set \`self_check\` to \`skipped\`.`]
}

function fixLines(findings) {
  return ['Fix these blocking review findings:',
          ...findings.map(f => `- ${f.id} (${f.severity}) at ${f.location}: ${f.summary} Fix: ${f.fix}`),
          'Set `self_check` to `skipped`.']
}

function reviewerPrompt(track, base, tests) {
  return [
    `Review gin track ${track.id} in the worktree ${track.worktree}; run every command there.`,
    `The change: git diff ${base}..HEAD`,
    `Requirement: the track text in ${track.text_file}.`,
    `Tests the developer ran: ${tests.map(t => `${t.command} (${t.status})`).join('; ') || 'none'}.`,
    `Run \`gin rules --files $(git diff --name-only ${base}..HEAD)\` and follow its output.`,
    'Put only blocking findings (CRITICAL or IMPORTANT) in `findings` and the rest in `notes`. Set `head` to the commit you reviewed.',
    `Last step: run \`gin reviewer record --task-id ${track.id} --mode independent --spec <verdict> --code <verdict> --actor ${track.review.actor}\` and set \`recorded\` to whether it exited 0.`,
  ].join('\n')
}

function develop(track, extra, fixCycle) {
  return call(developerPrompt(track, extra), routed({
    agentType: 'gin:developer', schema: DEVELOPER_SCHEMA,
    label: fixCycle ? `${track.id} fix ${fixCycle}` : `${track.id} develop`,
    phase: fixCycle ? 'Fix' : 'Develop',
  }, track.developer))
}

async function runTrack(track) {
  const entry = blankEntry(track.id)
  // Folds a developer result into the entry; false when the result ends the track.
  const absorb = result => {
    entry.commits.push(...result.commits)
    entry.tests = result.tests.map(t => ({command: t.command, status: t.status}))
    for (const item of result.knowledge_candidates || []) entry.learn.push({fact: item.fact, evidence: item.evidence})
    if (result.status === 'done') return true
    entry.state = result.status
    if (result.status === 'needs_clarification') entry.question = result.question || 'no question given'
    else if (result.status === 'blocked') entry.blocker = result.blockers.join('; ') || null
    else entry.cause = result.summary
    return false
  }

  const first = await develop(track, selfCheckLines(track), 0)
  if (first.cause) return fail(entry, first.cause)
  if (!absorb(first.result)) return entry
  const review = track.review
  const base = review.base || first.result.base
  let cycle = review.cycle
  if (review.mode === 'self_check' && first.result.self_check === 'recorded'
      && (review.reason !== 'docs_only' || first.result.changed_files.every(file => track.files.includes(file)))) {
    entry.state = 'approved'
    entry.review = {mode: 'self_check', spec: 'approved', code: 'approved', cycles: cycle, actor: track.developer.actor}
    return entry
  }
  if (first.result.self_check === 'recorded') cycle = 1
  for (;;) {
    const reviewed = await call(reviewerPrompt(track, base, entry.tests), routed({
      agentType: 'gin:code-reviewer', schema: REVIEWER_SCHEMA, label: `${track.id} review ${cycle}`, phase: 'Review',
    }, review))
    if (reviewed.cause) return fail(entry, reviewed.cause)
    const verdict = reviewed.result
    entry.review = {mode: 'independent', spec: verdict.spec, code: verdict.code, cycles: cycle, actor: review.actor}
    if (!verdict.recorded) return fail(entry, 'review not recorded')
    if (verdict.spec === 'approved' && verdict.code === 'approved') {
      entry.state = 'approved'
      return entry
    }
    if (cycle >= track.max_cycles) {
      entry.state = 'changes_requested'
      entry.open_findings = verdict.findings.map(f => ({id: f.id, summary: f.summary, location: f.location}))
      return entry
    }
    const fixed = await develop(track, fixLines(verdict.findings), cycle)
    if (fixed.cause) return fail(entry, fixed.cause)
    if (!absorb(fixed.result)) return entry
    cycle += 1
  }
}

// A track whose pipeline threw or came back empty ends as failed; it never stops another track.
const stopped = track => fail(blankEntry(track.id), 'pipeline stopped')
const safeRun = track => runTrack(track).catch(() => null)
let ended
if (input.parallel) {
  const results = await parallel(input.tracks.map(track => () => safeRun(track)))
  ended = input.tracks.map((track, index) => results[index] || stopped(track))
} else {
  ended = []
  for (const track of input.tracks) ended.push((await safeRun(track)) || stopped(track))
}
for (const entry of ended) log(`${entry.id}: ${entry.state}`)
return {workflow_id: input.workflow_id, epic: input.epic, tracks: ended}
