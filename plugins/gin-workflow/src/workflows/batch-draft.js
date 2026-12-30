export const meta = {"name": "batch-draft", "description": "Draft the spec or plan of each epic and check its citations", "phases": [{"title": "Draft"}, {"title": "Check"}]}

// Input: the `args` of `gin batch prepare --json`. Output: the summary of SUMMARY in workflow_core/batch_schemas.py.
// The script only coordinates agents: every agent works in the worktree of its epic and reads the rule texts and
// the drafter input from the epic's `input_file`, and no free text of an agent enters the summary. The two schemas
// below equal DRAFT_RESULT and CHECK_RESULT of batch_schemas.py.
const DRAFT_SCHEMA = {"type": "object", "additionalProperties": false, "required": ["status", "epic", "file", "commits", "points", "check", "questions", "cause"], "properties": {"status": {"enum": ["done", "failed"]}, "epic": {"type": "string"}, "file": {"type": ["string", "null"]}, "commits": {"type": "array", "items": {"type": "string"}}, "points": {"type": ["string", "null"]}, "check": {"type": "object", "additionalProperties": false, "required": ["command", "passed"], "properties": {"command": {"type": "string"}, "passed": {"type": "boolean"}}}, "questions": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["id", "text", "class", "answer", "citation", "options", "tq"], "properties": {"id": {"type": "string"}, "text": {"type": "string"}, "class": {"enum": ["evidence", "assumed", "asked"]}, "answer": {"type": ["string", "null"]}, "citation": {"type": ["string", "null"]}, "options": {"type": "array", "minItems": 2, "items": {"type": "string"}}, "tq": {"type": ["string", "null"]}}}}, "cause": {"type": ["string", "null"]}}}
const CHECK_SCHEMA = {"type": "object", "additionalProperties": false, "required": ["epic", "verdicts"], "properties": {"epic": {"type": "string"}, "verdicts": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["id", "supported"], "properties": {"id": {"type": "string"}, "supported": {"type": "boolean"}}}}}}

const input = typeof args === 'string' ? JSON.parse(args) : args
const usable = input && typeof input === 'object' && typeof input.stage === 'string' && Array.isArray(input.draft)
  && Array.isArray(input.pending) && input.pending.every(epic => typeof epic === 'string')
  && input.draft.every(item => item && typeof item.epic === 'string' && typeof item.input_file === 'string')
if (!usable) {
  throw new Error('batch-draft needs the args of gin batch prepare: {stage, draft, pending}')
}

// Adds the model and effort of a route only when the route names them.
function routed(options, route) {
  if (route && route.model != null) options.model = route.model
  if (route && route.effort != null) options.effort = route.effort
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

function blankEntry(epic) {
  return {epic, state: 'failed', cause: null, file: null, commits: [], points: null, questions: []}
}

function fail(entry, cause) {
  entry.state = 'failed'
  entry.cause = cause
  return entry
}

async function draftEpic(item) {
  const entry = blankEntry(item.epic)
  const drafted = await call(`Read the JSON file ${item.input_file}. Follow its \`rules.drafter\` with its \`input\` as the input.`, routed({
    agentType: 'gin:developer', schema: DRAFT_SCHEMA, label: `${item.epic} draft`, phase: 'Draft',
  }, item.drafter))
  if (drafted.cause) return fail(entry, drafted.cause)
  const draft = drafted.result
  if (draft.status === 'failed') return fail(entry, draft.cause || 'draft failed')
  if (draft.epic !== item.epic) return fail(entry, `result names ${draft.epic}`)
  if (!draft.check.passed) return fail(entry, `check failed: ${draft.check.command}`)
  entry.file = draft.file
  entry.commits = draft.commits
  entry.points = draft.points
  const evidence = draft.questions.filter(q => q.class === 'evidence')
  let supported = new Set()
  if (evidence.length) {
    const checked = await call(`Read the JSON file ${item.input_file} and follow its \`rules.checker\`.\n\nInput:\n${JSON.stringify({epic: item.epic, worktree: item.worktree, questions: evidence})}`,
      routed({agentType: 'gin:code-reviewer', schema: CHECK_SCHEMA, label: `${item.epic} check`, phase: 'Check'}, item.checker))
    if (checked.cause) return fail(entry, `checker: ${checked.cause}`)
    supported = new Set(checked.result.verdicts.filter(v => v.supported).map(v => v.id))
  }
  entry.questions = draft.questions.map(q => {
    const rejected = q.class === 'evidence' && !supported.has(q.id)
    return {...q, class: rejected ? 'asked' : q.class, rejected}
  })
  entry.state = 'drafted'
  return entry
}

// An epic whose pipeline threw or came back empty ends as failed; it never stops another epic.
const stopped = item => fail(blankEntry(item.epic), 'pipeline stopped')
const safeRun = item => draftEpic(item).catch(() => null)
const results = await parallel(input.draft.map(item => () => safeRun(item)))
const epics = input.draft.map((item, index) => results[index] || stopped(item))
for (const entry of epics) log(`${entry.epic}: ${entry.state}`)
return {stage: input.stage, epics, pending: input.pending}
