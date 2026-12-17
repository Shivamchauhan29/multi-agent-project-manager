# Pilot | Project checkpoint

Updated 18 December 2026 · Pilot V1 team workflow

**Resume with [V1-01 in the active TODOs](docs/NEXT_TODO.md).** Verify the two-account task handoff in local tests, then start versioned PM plans. Shivam handles the signed-in browser check in V1-02. Record that result separately and continue independent work while it is pending.

**Current behavior.** The PM requested task creation directly from prompts. [Team tasks](README.md#team-tasks) is the default. A separate PRD remains optional. Head Agent proposes tasks and the PM confirms selected tasks for immediate team visibility. Supabase stores batches and tasks and checks team membership on reads. Optional PRD history remains local. No autonomous execution.

- Live synthetic password reset test initially missed Design. After instruction and sample clarification the plan had Design, Development and Testing with two acceptance checks each. No example tasks were published. The UI flags named teams without selected work and supports manual additions.
- The hosted import returned one request and three tasks. Both task tables and the publishing function denied anonymous access. The user ran the transactional verification SQL in Supabase and reported PASS for PM save and retry, member visibility and blocked member writes. The script rolls back synthetic rows. The signed-in browser task creation flow still needs confirmation.
- Applied the task_workflow migration on hosted Supabase. A rolled-back authenticated-role test verified publish, pickup, blocking, PM reply, resume, requested changes, review, completion and reopening. Member self-approval failed as expected. Three original tasks and three creation events remain. Local database and UI checks passed. Next verify the signed-in browser handoff between the PM and member.
- The Head Agent currently plans every task. The proposed next path starts with a Development agent, then adds recovery, the other teams and reviewed scope changes. Keep final task publication under PM control.
- BGE-M3 remains deferred. The earlier [PRD diagnostic review](reports/phase-1/retest-v2.md) has two outstanding cases.

| Test account | Project A | Project B |
| --- | --- | --- |
| pm@example.test | pm · Design, Development, Social Media, Testing | Hidden |
| member@example.test | member · Development only | Hidden |

## What is verified

- Repository [Shivamchauhan29/multi-agent-project-manager](https://github.com/Shivamchauhan29/multi-agent-project-manager), branch main.
- Working code includes Next.js sign-in and dashboard, FastAPI health, profile and project reads, Supabase user-scoped queries, row policies, pgvector, seed data and an offline demo. The two local environment files are populated and ignored by Git. A fresh clone needs its own settings.
- 18 backend tests, 5 simulated Cloudflare tests, 10 database tests and 7 UI tests passed locally. TypeScript passed. The combined SQL was tested in PGlite with simulated Auth users. It returned four teams for the PM and one for the member. It stopped for missing users or a partial schema and preserved revoked access on rerun.
- [Hosted membership removal and restoration](reports/phase-1/access-20261217T075123239593Z.txt) passed in the same member session.

## Decisions to retain

The Head Agent organizes PM prompts into tasks for relevant teams. The PM controls publication. PRDs are optional. People pick up their own work. Keep local development free of paid fallback and deployment.

Use Next.js, Python FastAPI, Supabase Auth and Postgres with pgvector. Embeddings stay local with BGE-M3. Cloudflare Workers AI serves GPT-OSS 120B for the Head Agent. GPT-OSS 20B has been tested for future team agents. Read the current PRD and checklist before changing scope.

## References

[Setup](README.md) · [Requirements](docs/Pilot_PRD.md) · [Next TODOs](docs/NEXT_TODO.md) · [Phase 1 evidence checklist](docs/Phase_1_TODO.md) · [Evidence](reports/phase-1/README.md) · [Prompt cases](tests/fixtures/Phase_1_Prompts.json)
