# Capability epics: tracks, areas, contract, integration

Read when presenting epics (step 4).

## One epic per capability
An epic delivers one capability. In a workspace it holds at least one track in each repository the capability changes, with QA work as tracks in the `qa` repository of the same epic. With team areas and no workspace, it holds at least one track per area. A track never spans two repositories or two areas.

## Tracks line
With a workspace or team areas, and only then, add one item per track that names the repository or area, what it builds, and its `Area:`: `Tracks: services/catalog-api: browse endpoints (Area: backend); apps/web-shop: catalog pages (Area: frontend)`. The `plan` skill starts its tracks from this line and may split one further.

## Contract
The confirmed spec of the epic is the API contract of the capability; no separate contract epic is created. `requirement_confirmed` freezes the business part. Contract details that discuss left as technical questions (team mode, a runner without a technical role) are frozen by `plan_approved`. The service and app tracks build against that spec, and the app track generates its mocks from it.

## Integration epic
With `--milestone`, propose one epic titled `<capability> integration` for each capability in `Integrates:` of the milestone block. It depends on the capability's build epics, belongs to the milestone of that integration point, and has the scope "turn the flag on and run the E2E suite against the real API". It carries `Tracks:` only when the flag flip or the E2E run belongs to a specific repository.
