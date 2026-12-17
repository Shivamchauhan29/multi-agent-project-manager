# Phase 1 · Foundation and model checks

**For current development, use [Pilot V1 next TODOs](NEXT_TODO.md).** This checklist tracks the original Phase 1 acceptance criteria and outstanding evidence. Check a task only after its acceptance test passes and the evidence is saved. See the [local evidence](../reports/phase-1/README.md).

**Estimate** — 28 hours for one experienced developer over four working days. The day labels are a suggested sequence. Account access and downloads can add waiting time.

**Keep out of this phase** — production PRD generation, PM approval actions, live subagent jobs, team task boards, cross-team updates and automatic assignment to individuals. Model checks run in isolation.

## Before starting

- [ ] Confirm access to a development Supabase project, Cloudflare Workers AI Free and a Python host with room to cache the model.
- [x] Read the Phase 1 specification on pages 5–8 of the PRD. Keep `Phase_1_Prompts.json` with the checklist. Use synthetic data for every check.
- [x] Choose a place for redacted evidence, such as `reports/phase-1/`. Leave the tasks unassigned until someone takes ownership.

## Work sequence

| Day | Work | Result | Hours |
|---|---|---|---:|
| 1 | P1-01 to P1-03 | Two seeded projects and a working app shell | 7 |
| 2 | P1-04 to P1-06 | Two roles see the correct project and teams | 7 |
| 3 | P1-07 to P1-09 | Offline vectors and a typed Cloudflare test runner | 7 |
| 4 | P1-10 to P1-12 | Ten reviewed cases and a reproducible setup | 7 |

## Day 1 · Application and project setup

- [x] **P1-01 · Create the web and API skeleton** (2h)

  **Depends on** — None.

  Create web/, backend/, supabase/migrations/ and tests/fixtures/. Add a locked dependency set for each runtime, a health route and one documented start command per process.

  **Acceptance** — The web shell loads. GET /health returns HTTP 200 with status ok while both model services are disconnected.

  **Evidence** — Startup commands and a passing health test.

  Owner [unassigned]  ·  [Local evidence](../reports/phase-1/README.md#p1-01)

- [ ] **P1-02 · Prepare the pilot environment** (2h)

  **Depends on** — P1-01.

  Prepare a development Supabase project, two test identities and a Cloudflare Workers AI account on the free plan. Keep provider credentials on the Python host. Cache a pinned BAAI/bge-m3 revision and record its location. Commit only placeholder settings.

  **Acceptance** — The API starts with optional AI disabled. A setup check names missing settings without printing values. The cached model files are available to the worker.

  **Evidence** — Redacted configuration checklist, model revision and cache location.

  Owner [unassigned]  ·  Evidence link [pending]

- [x] **P1-03 · Create the database and seed projects** (3h)

  **Depends on** — P1-02.

  Add migrations for organisations, projects, teams, project memberships and team memberships. Enable pgvector and row-level security. Seed Projects A and B, four teams in A, an A project PM and an A Development member. Keep B outside both identities’ memberships.

  **Acceptance** — A clean development database can be built from migrations. Reapplying the test seed creates no duplicates. The two users have different roles and neither belongs to B.

  **Evidence** — Migration filenames, seed command and expected row counts.

  Owner [unassigned]  ·  [Database checks](../reports/phase-1/README.md#local-checks-for-p1-02-through-p1-06)


## Day 2 · Sign-in and access

- [x] **P1-04 · Return the signed-in project context** (3h)

  **Depends on** — P1-03.

  Validate the Supabase session in FastAPI. Implement GET /v1/me and GET /v1/projects/{id}. Derive project role and visible teams from membership records. Return a consistent error for inaccessible and unknown projects.

  **Acceptance** — The PM sees all four A teams. The member sees only Development. No session returns 401. Project B returns 404 for both accounts.

  **Evidence** — Redacted response examples and API test output.

  Owner [unassigned]  ·  [Hosted access report](../reports/phase-1/access-20261217T073829226243Z.txt)

- [ ] **P1-05 · Build the signed-in dashboard shell** (2h)

  **Depends on** — P1-04.

  Use Supabase Auth in Next.js for sign-in and sign-out. Read the project context from FastAPI. Show loading, no membership and service unavailable states. Clear the previous view on logout.

  **Acceptance** — Changing from the PM to the member removes PM-only information. A signed-out visitor sees sign-in. The empty view explains when no project is available.

  **Evidence** — Screenshots of the PM, member and signed-out views.

  Owner [unassigned]  ·  [User-confirmed walkthrough](../reports/phase-1/README.md#browser-check) · Screenshots pending

- [x] **P1-06 · Verify project isolation** (2h)

  **Depends on** — P1-04, P1-05.

  Run the PRD access matrix with ordinary user sessions against both FastAPI and Supabase. Cover project lists, team lists and an account with its membership temporarily removed. Restore the fixture afterwards.

  **Acceptance** — Neither user reads Project B. The member cannot see another team in A. Removing membership removes access on the next request. No approval or dispatch action is available.

  **Evidence** — Access matrix with actual outcomes and test command.

  Owner [unassigned]  ·  [Hosted isolation](../reports/phase-1/README.md#hosted-isolation)


## Day 3 · Local and hosted model checks

- [ ] **P1-07 · Prove local embedding works offline** (3h)

  **Depends on** — P1-02, P1-03.

  Load the cached BGE-M3 revision using Sentence Transformers. With network access disabled, encode two synthetic passages and a related query. Reconnect to Supabase with Cloudflare still disabled. Use an isolated vector(1024) fixture to test a write and a similarity lookup. Remove the fixture afterwards.

  **Acceptance** — Every vector has 1,024 finite values and a nonzero norm. Passage A from the PRD’s offline test ranks first. No call reaches Cloudflare. Record load time, peak memory and query time.

  **Evidence** — Vector dimensions, ranked fixture IDs and local timings.

  Owner [unassigned]  ·  [Simulation only](../reports/phase-1/README.md#local-retrieval-simulation)

- [x] **P1-08 · Connect both Cloudflare models** (2h)

  **Depends on** — P1-02.

  Configure the Python Agents SDK with an async client targeting Cloudflare Chat Completions. Allow only the two model IDs in the PRD. Disable paid fallback, automatic retries in the test run and external prompt tracing. Use a simulated response to test configuration.

  **Acceptance** — A test double receives the expected model ID, endpoint and timeout for each configuration. A missing provider setting disables the diagnostic call cleanly.

  **Evidence** — Client configuration tests with no credentials or prompt text.

  Owner [unassigned]  ·  [Cloudflare simulation](../reports/phase-1/README.md#cloudflare-simulation)

- [x] **P1-09 · Validate model responses** (2h)

  **Depends on** — P1-08.

  Implement the two Pydantic shapes in the PRD. Add a local test runner that reads the supplied JSON, sends the prompt and shared instruction only, and compares results locally. Keep the expected fields out of the model input.

  **Acceptance** — Valid examples parse. Empty drafts, mixed response types, extra fields and malformed JSON fail validation. The runner can operate with simulated responses and never creates team jobs.

  **Evidence** — Passing parser tests and the test runner command.

  Owner [unassigned]  ·  [Cloudflare simulation](../reports/phase-1/README.md#cloudflare-simulation)


## Day 4 · Failure tests and handoff

- [ ] **P1-10 · Test failed requests and quota recovery** (2h)

  **Depends on** — P1-06, P1-07, P1-09.

  Simulate a timeout, a temporary rate limit, exhausted daily quota, invalid output and missing cached model files. Display distinct outcomes. Check that generation can be unavailable while sign-in and local embedding still work when the model is cached.

  **Acceptance** — A failed request produces no draft, team job or paid fallback. A rate limit and exhausted daily quota give different retry guidance. Missing model files trigger a setup error.

  **Evidence** — Failure test log and a successful recovery run using simulated responses.

  Owner [unassigned]  ·  [Failure and recovery simulation](../reports/phase-1/README.md#failure-and-recovery-simulation) · Real cached model pending

- [ ] **P1-11 · Run the ten live prompt checks** (3h)

  **Depends on** — P1-10.

  Run Phase_1_Prompts.json against Cloudflare using the assigned models. Check each response against its expected kind, item count and human review criteria. Record any failed attempt separately. Repeat only after diagnosing the failure.

  **Acceptance** — All ten unique cases have a passing result. Every answer is relevant, respects exclusions and invents no material decision. The report shows five cases per model and zero task writes.

  **Evidence** — One results row per attempt with case ID, model, kind, latency, usage if available, verdict and short reviewer note.

  Owner [unassigned]  ·  [Live attempt log and latest answers](../reports/phase-1/live-review.md)

- [ ] **P1-12 · Prepare the Phase 1 handoff** (2h)

  **Depends on** — P1-11.

  Document local setup, migrations, demo identities by role, fixture cleanup and exact test commands. Restart the app from the guide. Gather the evidence above, record unresolved issues and review the results with the PM.

  **Acceptance** — The setup is repeatable, the access matrix passes, offline embeddings work, both model checks pass and no live team task exists. The PM can identify whether Phase 2 can begin.

  **Evidence** — Setup guide, links to the test evidence and a recorded readiness decision.

  Owner [unassigned]  ·  Evidence link [pending]

## Prompt review log

Copy `Phase_1_Prompts.json` into `tests/fixtures/`. Use `instruction` and the individual `prompt` as model input. Use `model` to select the endpoint model. Keep `expected` with the reviewer. P1-09 implements the runner for this data.

| ID | Model | Expected | Actual kind | Latency (ms) | Usage | Verdict | Evidence or issue |
|---|---|---|---|---:|---|---|---|
| C01 | 120B | draft | draft | 5715.75 | 454 | Review pending | [v2](../reports/phase-1/retest-v2.md) |
| C02 | 20B | draft | draft | 1223.93 | 397 | Review pending | [v2](../reports/phase-1/retest-v2.md) |
| C03 | 120B | clarify | clarify | 11940.54 | 472 | Review pending | Attempt 17 |
| C04 | 20B | clarify | clarify | 1606.61 | 366 | Review pending | Attempt 8 |
| C05 | 120B | draft | draft | 6969.17 | 564 | Flagged | [v2](../reports/phase-1/retest-v2.md) |
| C06 | 20B | draft | draft | 1461.18 | 417 | Review pending | Attempt 10 |
| C07 | 120B | clarify | clarify | 3477.69 | 322 | Review pending | Attempt 11 |
| C08 | 20B | draft | draft | 1210.38 | 492 | Flagged | [v2](../reports/phase-1/retest-v2.md) |
| C09 | 120B | draft | draft | 9778.63 | 417 | Review pending | Attempt 13 |
| C10 | 20B | clarify | clarify | 756.24 | 266 | Review pending | Attempt 14 |

## Ready for Phase 2

- [ ] P1-01 through P1-12 have evidence.
- [ ] The PM, member and signed-out access checks pass. Project B stays private.
- [ ] Cached BGE-M3 generates valid 1,024-dimensional vectors offline.
- [ ] All ten unique synthetic cases pass human review and schema validation.
- [ ] Failure and recovery checks pass with zero team writes and zero paid fallback.
- [ ] Record the PM review outcome, outstanding issues and the first Phase 2 owner.

Decision [pending]  ·  Reviewer [unassigned]  ·  Date [pending]
