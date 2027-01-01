---
name: deliver
description: 'Build the customer delivery of a capability from the living specs: draft translations, screenshot annotations, links, and diagrams, let the BA approve them, then render the page and decks.'
---

# Deliver

Ends with `delivery.html` (and, on request, a release) built from the specs on `main`, in which every translated text, annotation, and diagram was approved by a person. `/gin-ba:deliver <capability|--all> [--lang L]`: `--all` covers every capability, `--lang` limits the drafting to one language of `delivery.languages`.

1. When `gin` is not on `PATH`, stop and name the install command in step 1 of [capture](../capture/SKILL.md). When `gin specs delivery collect` exits 2, report its message and stop: the layout is not `sdd`, or `delivery` in the config is wrong.
2. Run `gin specs delivery collect`. It reads the committed specs, never the working tree, so tell the BA that an unmerged spec edit is not in the delivery. On a leak finding (exit 1) stop: name each unit and pattern, say which spec unit the BA must fix (a bead id, a `TQ-` question, an `Epic:` line, a code citation, an email), and never edit the spec yourself. Resume after the fix is merged.
3. Run `gin specs delivery items check`. Each `missing`, `stale`, and `draft` line is work; `invalid` is an item to rewrite. Limit the work to the capability named (unit ids start with `<capability>/`) and to `--lang` when given.
4. Draft each missing or stale item into a scratch file under `.agent-workflow/runtime/delivery/`, then write it with `gin specs delivery items set <unit> --kind <kind> [--lang <L>] --file <file>`. Never write into the items folder by hand.
   - `translation` of each purpose, requirement, use case, and screen, once per target language. Keep every REQ-ID, number, and product name as it is, and translate only what the source says.
   - `annotation` of a screen in the source language: read the screenshot and write JSON boxes `{n, x, y, w, h, label}` (percent of the image, `n` from 1). Then each other language: copy the boxes and translate the labels only.
   - `link` of a screen: the use case it belongs to, one line.
   - `diagram` per target language: translate the labels and keep the Mermaid diagram type and every node id.
5. Run `gin specs delivery items check` again until it prints only `draft:` lines. Then run `gin specs delivery review` and give the BA the page path. Say that every draft is a machine translation until the BA reads it, and ask for corrections; revise a draft with `items set` again.
6. Run `gin specs delivery items approve <id>... --by <BA>` only when the BA explicitly approves the named items, with `<BA>` the name or email the BA gives. Never approve on your own, in bulk "to be done", or items the BA has not seen. A refusal (`stale:` or `invalid:`) means redraft it.
7. Run `gin specs delivery render`, and add `--decks` when the BA wants slide decks (they need `python3 -m pip install python-pptx`). Give the BA the path. A `not translated` line means that text shows its source language under that label; say which ones. A translation no person approved never reaches a customer.
8. Run `gin specs delivery release [--note TEXT]` only on the BA's request. It refuses on any leak, unapproved item, or untranslated text; report each line. Name the manifest it wrote and tell the BA to commit it.
9. Never edit a spec. Do not commit; the exception is a BA who wants the delivery files saved: on their yes, run `gin commit <paths> -m "<capability>: delivery"`.
