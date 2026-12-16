# Multi-agent project management

Product requirements · Draft 1.0 · 17 December 2026

## 1. Product scope

A product manager (PM) turns a request or transcript into a product requirements document (PRD). Four team agents turn approved work into tasks and report progress to the PM.

**The problem to solve**

A change agreed in a meeting can reach Development while Testing still works from the earlier decision. The pilot keeps a visible link between the decision, the approving PM and every affected team task.

### Who makes each decision

| Role | What they do | Limit |
| --- | --- | --- |
| Project PM | Clarifies scope, reviews the PRD and chooses which teams receive work. | Approval applies to a specific version and team. |
| Head Agent | Drafts requirements, identifies gaps and shows the impact of changes. | Can propose work. Only the PM can release it. |
| Team agent | Creates high-level tasks, records progress and summarises blockers. | Acts within its approved team scope. |
| Team member | Picks up work, decides how to deliver it and reports results. | Can suggest a change. The PM decides scope. |

### Delivery sequence

| Phase | Usable outcome | Estimate |
| --- | --- | --- |
| 1 · Setup | Sign-in, project access and model checks with synthetic data. | 3–4 days |
| 2 · Review | A versioned PRD and PM review by team. | 4–6 days |
| 3 · Dev | One complete workflow from approval to feedback. | 5–7 days |
| 4 · Teams | Design, Testing and Social Media join the workflow. | 5–7 days |
| 5 · Pilot | Recovery checks, usage alerts and a one-week trial. | 3–6 build days |

Plan for 20–30 working days with one experienced developer, plus one week of observation. The pilot excludes personnel scoring, workload balancing, code execution and automatic publishing.

## 2. From request to approval

The PM can paste raw notes or type a request. Each requirement keeps a source reference so a reviewer can check what was agreed.

**R01 · Capture the request**

Save the original text against the chosen project. Refuse empty input. Group separate outcomes and keep suggestions distinct from decisions.

**R02 · Check prior decisions and clarify gaps**

Use the approved scope and matching project excerpts. Ask a focused question when a missing decision affects delivery. Preserve the reply.

**R03 · Draft the PRD and proposed team scopes**

Give each requirement a stable ID, user outcome, testable criteria, dependencies and relevant teams. Record exclusions, open questions and supporting sources.

**R04 · PM reviews the exact version**

Show the changes since the last review. The PM can edit, request a revision, reject or approve selected teams. Affected items with unresolved decisions stay in draft.

**R05 · Release the approved work**

For each selected team, record who approved which version and when. Queue the job in the same database transaction. Unselected teams receive nothing.

### What happens after review

| PM action | Expected behaviour |
| --- | --- |
| Save an edit | Create a new version. A pending approval for the older draft cannot release the new text. |
| Approve Dev only | Create one Dev job. A repeat click returns the existing result. Other teams stay pending until the PM acts. |
| Reject or revise | Keep the review history. New work waits. Existing approved tasks continue under their original scope. |

## 3. Team tasks and feedback

The same board behaviour applies to all four teams. Team members decide who picks up each task and how to deliver it.

### R06   What each agent creates

| Team | Example for a referral reward | When the work is complete |
| --- | --- | --- |
| Development | Credit the referrer after the first qualifying order. | A second order creates no extra reward. |
| Design | Show pending and credited rewards in the wallet. | Both states have reviewed screen designs. |
| Testing | Check first orders, repeat orders and cancellations. | Each approved case has a recorded outcome. |
| Social Media | Draft launch copy for the approved eligibility rules. | The team submits copy for human review. |

### R07   Board behaviour

**Task record**

Keep the team, requirement ID, version, outcome, acceptance criteria, dependencies and status. Leave tasks unassigned until a member takes one. Record changes with an author and time.

**Task states**

Move tasks from To do to In progress, In review and Done. Give a reason for marking a task Blocked or reopening it. Resume work when the blocker clears.

**Reporting**

The team agent sends status events to the Head Agent. Refresh team and PM counts without an AI call. Route questions and blockers to the PM and show the reply on the original task.

**R08   When feedback changes the requirement**

A developer reports that referral credits must wait until the return window closes. The team agent links the feedback to the task. The Head Agent identifies affected tests, wallet screens and launch copy. The PM reviews the proposed change. Once approved, update only affected tasks, preserve history and flag completed work for review.

## 4. Data, agents and recovery

Next.js handles the interface. FastAPI owns application decisions. A Python worker runs model calls separately so the boards remain usable during generation.

| Component | Responsibility and limits |
| --- | --- |
| Next.js + FastAPI | Use Supabase Auth for sign-in. FastAPI checks project and team membership on every operation. Provider credentials stay on the Python host. |
| Supabase | Postgres stores versions, approvals, feedback, jobs and tasks. Row-level security limits project data. Realtime refreshes the PM and team views. |
| Local retrieval | Use BGE-M3 with Sentence Transformers for documents and queries. Store vectors in pgvector. Index changed text once, keyed by source version and model revision. |
| Cloudflare | Use Workers AI through the Python Agents SDK and Chat Completions. The Head Agent uses GPT-OSS 120B. The four team agents use GPT-OSS 20B. Validate structured output with Pydantic. |
| Job processing | The Python worker reads Supabase Queues and rechecks approval before publishing. A unique project, requirement, version and team key prevents duplicate task batches. Acknowledge after saving. |

### R09   Which context reaches the model

Read approvals, task status and current scope directly from SQL. Search only permitted project documents. Send the request and relevant excerpts, keeping source links for review. Older text never overrides the approved version. With no match, use the supplied facts or ask a question.

**R10   Keep the pilot within the free allowance**

Warn at 8,000 of 10,000 daily neurons. Hold generation at exhaustion until the 05:30 IST reset. Keep local indexing and manual work available. Log job ID, model, timing, outcome and usage, excluding raw prompts. Disable paid fallback and external prompt tracing.

**Failure handling**

Retry transient failures with a short delay and a fixed retry limit. Reject invalid output. Show the failed job and a manual retry option to the PM. Recheck the version before every write.

[Cloudflare API](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) · [Free quota](https://developers.cloudflare.com/workers-ai/platform/pricing/) · [Python SDK](https://openai.github.io/openai-agents-python/models/) · [BGE-M3](https://huggingface.co/BAAI/bge-m3) · [RAG permissions](https://supabase.com/docs/guides/ai/rag-with-permissions) · [Queues](https://supabase.com/docs/guides/queues)

## 5. What the first build must do

A PM and a team member can sign in and see the correct project and teams. The developer can run model checks in isolation. Production approval and task creation come later.

### F01   Signed-in dashboard

**Entry**

Show sign-in until a session exists. Once signed in, show the project selector, role and visible teams. Clear previous project data on switch or sign-out.

**Empty or offline**

Show a loading state while reading membership. With no projects, explain how to request access. If the API is unavailable, offer Retry and hide stale data.

### F02   API contract and access checks

| Request | Expected result | Failure case |
| --- | --- | --- |
| GET /health | 200 with status ok when the API is running. No provider dependency. | Do not expose keys or configuration. |
| GET /v1/me | 200 with user ID, available projects and the role in each project. | 401 for an absent or invalid session. |
| GET /v1/projects/{id} | 200 with project ID, name, current role and permitted teams. | 404 for unknown or inaccessible IDs. |

Seed two projects in the same organisation. Give both users access to A only. Check the same boundaries through the API and user-scoped Supabase reads.

| Test identity | Project A | Project B | Team dispatch |
| --- | --- | --- | --- |
| Project PM | All four teams | Hidden | Unavailable |
| Dev member | Development only | Hidden | Unavailable |
| Signed out | Sign-in required | Hidden | Unavailable |

**F03   Minimum data model**

Organisations contain projects. Projects contain teams and project memberships. A project membership links a Supabase user to a PM or member role. Team memberships link members to teams in that same project. Enforce unique memberships in Postgres.

## 6. Test the models in isolation

The test runner checks local retrieval and structured responses. Use Phase_1_Prompts.json for ten synthetic cases. These checks must never dispatch work to team agents.

### F04   Offline embedding test

Cache a pinned BAAI/bge-m3 revision, then disable networking. Embed the two passages and the query below. Each vector must have 1,024 finite values and a nonzero norm. Reconnect only to Supabase for the database check.

| Input | Synthetic text or expected result |
| --- | --- |
| Passage A | Crew members can download a PDF payslip from the payroll screen. |
| Passage B | The maintenance planner lists upcoming engine inspections. |
| Query | Where can I get my salary slip? |
| Expected | Passage A ranks first in pgvector. Record timing, model revision and peak memory. Remove the test rows. |

### F05   Cloudflare response contract

Send the shared instruction and one prompt per call to the assigned model. Run five cases with GPT-OSS 120B and five with GPT-OSS 20B. Keep expected answers out of each model request.

| Result | Pydantic validation and reviewer checks |
| --- | --- |
| draft | Require a nonempty items list. Each item has a title, outcome and one or more testable acceptance statements. Preserve decisions and exclusions. |
| clarify | Require one focused question about the missing decision. Do not fill in the answer or return draft items. |
| Invalid | Reject unknown fields, mixed types, empty content or malformed JSON. Record the error without writing a task or accepting the response. |

**Acceptance for both models**

All ten distinct cases pass the schema and human review. Six should return a draft and four should ask a question. Record case ID, model, latency, available usage and verdict for every attempt. Keep failures visible even after a successful rerun. No job or task may be created.

## 7. The first four working days

Start with P1-01. The plan assumes one experienced developer, seven focused hours per day and access to the pilot services. The checklist contains the acceptance tests for each item.

### Day 1   Application and project setup

| ID | Deliverable | Depends on | Est. |
| --- | --- | --- | --- |
| P1-01 | Create the web and API skeleton | None | 2h |
| P1-02 | Prepare the pilot environment | P1-01 | 2h |
| P1-03 | Create the database and seed projects | P1-02 | 3h |

### Day 2   Sign-in and access

| ID | Deliverable | Depends on | Est. |
| --- | --- | --- | --- |
| P1-04 | Return the signed-in project context | P1-03 | 3h |
| P1-05 | Build the signed-in dashboard shell | P1-04 | 2h |
| P1-06 | Verify project isolation | P1-04, P1-05 | 2h |

### Day 3   Local and hosted model checks

| ID | Deliverable | Depends on | Est. |
| --- | --- | --- | --- |
| P1-07 | Prove local embedding works offline | P1-02, P1-03 | 3h |
| P1-08 | Connect both Cloudflare models | P1-02 | 2h |
| P1-09 | Validate model responses | P1-08 | 2h |

### Day 4   Failure tests and handoff

| ID | Deliverable | Depends on | Est. |
| --- | --- | --- | --- |
| P1-10 | Test failed requests and quota recovery | P1-06, P1-07, P1-09 | 2h |
| P1-11 | Run the ten live prompt checks | P1-10 | 3h |
| P1-12 | Prepare the Phase 1 handoff | P1-11 | 2h |

**28 hours planned**

The team can review the signed-in dashboard on Day 2. Check local embeddings before making live Cloudflare calls. Account access and model downloads can add waiting time.

## 8. How we decide to proceed

Review Phase 1 evidence before implementing the live workflow. Evaluate the product separately after the four teams have used it for a week.

### Phase 1 handoff

| Evidence | What must be demonstrated |
| --- | --- |
| Reproducible setup | The app restarts using only the setup guide. The PM and member see the expected project and team lists. |
| Model checks | The offline test returns the expected passage. All ten Cloudflare cases have recorded results and a reviewer verdict. |
| Recovery | A timeout, quota limit or invalid output cannot create a team job. The dashboard works while AI is unavailable. The test runner resumes after recovery. |

### Acceptance tests for the full pilot

| Scenario | Expected result |
| --- | --- |
| Partial approval | Approve Development only. Replay the same job twice. Exactly one task batch exists, and the other three teams receive nothing. |
| Stale decision | Edit a draft while the PM reviews the earlier version. The server declines the stale approval and displays the latest draft. |
| Change in scope | Propose a new reward trigger from a Dev task. Before PM approval, no team task changes. Afterwards, only approved changes appear, with history. |
| Progress and quota | Mark a task done with AI paused. The PM sees the change. Held generation resumes after reset without duplicating any work. |

**What to measure during the first week**

Compare the PM’s follow-up minutes per feature with a similar previous week. Count rewritten generated tasks, missed teams and duplicate task batches. Report median wait from approval to board publication. Review every missed team before expanding.

Pause expansion if any project data crosses access boundaries or work reaches a team without PM approval. Agree on time-saving targets after measuring the baseline.
