# Execute through the workflow

Every track ends closed or with its next command. One run covers the tracks that are ready when it starts. Repeat steps 1 to 4 until step 1 or a refused track ends the loop.

1. Run `gin execute prepare --workflow-id <id> --json`. On exit 1 or 2, report the message and stop. On `status: in_session`, say the `reason` and follow sections 1 to 4 of the skill. On `status: nothing_ready`, go to step 5.
2. Tell the user that Claude Code asks to allow the workflow and that this prompt is expected. Call the `Workflow` tool with the name `gin:run-tracks` and `args` set to the JSON of step 1, unchanged. If the answer is that `gin:run-tracks` is not found, copy `workflows/run-tracks.js` of the installed gin plugin (the plugin root is two folders above this skill's folder) into `.agent-workflow/runtime/` of the main checkout, overwriting an older copy, and call `Workflow` with `scriptPath` set to the absolute path of the copy and the same `args`; `scriptPath` refuses the installed path. Tell the user in one line that `/reload-plugins` or a restart makes the name known. The run takes no input: wait for its result. If it is declined or stops, say so and stop; the next `/gin:execute` selects the claimed tracks again.
3. Write the returned summary, unchanged, to the `results_file` of step 1. Run `gin execute close --workflow-id <id> --results <results_file> --json`. On exit 2, report the message and stop; exit 1 with JSON output (a refusal or a `warning`) goes on to step 4.
4. Report one line per track from that output: the action and its detail. When `push` is set, run its `command` and open no pull request. When `warning` is set, still run the push, then report the warning and tell the user to run `gin team sync`. A track with action `refused` ends the loop: report it and go to step 5; it is finished with `/gin:execute <id>`.
5. Report `reason` and each `left` track with its `next`. Ask the user each question that `close` posted; record an answer with `gin task comment <epic> "[gin answer] <track>: <answer>"`. When every track is closed, return `implementation_complete`. Do not invoke `ship`.

Do not run tracks in parallel when their failures are related, when the work is exploratory debugging or needs the whole system, or when agents would edit the same files.

The summary is the only result of a run: never read a developer or reviewer hand-off. A track that `close` left `in_progress` is finished with `/gin:execute <id>`, not by another run.
