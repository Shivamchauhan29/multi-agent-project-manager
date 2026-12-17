# Pilot V1 · Next TODOs

Updated 18 December 2026 · Baseline [17fabc7](https://github.com/Shivamchauhan29/multi-agent-project-manager/commit/17fabc79323dd4283da7f92853a6e68de53561fd)

**Start with V1-01.** Work through the first unchecked engineering item whose dependencies are met. If a manual check is pending, record it separately and continue independent local work. For each completed item, tick its box, link the test or redacted result, and update [the checkpoint](../PROJECT_STATUS.md). Preserve existing work and check current Git status before editing.

## What already works

The Head Agent proposes tasks directly from a PM request. The PM edits and publishes selected tasks. Supabase stores team tasks, ownership, revisions and activity. The existing team queues are views of published tasks. Background agent jobs still need their own delivery and retry logic.

Keep direct publication available, with PRDs optional. The proposed agent path below is opt-in. The PM chooses the scope a team agent may see and confirms the final tasks before members see them. Agents may suggest work. People pick up tasks and the PM controls completion.

## First milestone · Prove the existing handoff

- [ ] **V1-01 · Test one complete request across two accounts.** Extend [UI tests](../web/tests/ui.test.mjs), [database tests](../web/tests/schema.test.mjs) and [API tests](../backend/tests/test_api.py) where coverage is missing. Use the [sample request](#manual-check) with exactly one synthetic task per named team. Publish Development and Testing only. Retry the same publication, then repeat with changed content under the same request ID.

  **Pass when** the first two submissions produce one batch, two tasks and two creation events. Changed content conflicts. The Development member sees only its task, with no private brief or Project B data. After a claim, blocker, PM reply, resume, submission, changes, resubmission and completion, both roles see the same final status. A stale action cannot overwrite a newer revision. Sign-out clears the previous view.

- [ ] **V1-02 · Verify the signed-in browser handoff with Shivam.** Use the [manual check](#manual-check) below. Record the outcome separately from the automated tests. Fix confirmed defects and add regression tests. This check can run alongside V1-03 onward.

## Second milestone · One Development agent end to end

- [ ] **V1-03 · Save PM plans and revisions.** After V1-01, extend [task planning](../backend/app/tasks.py) and [the review screen](../web/app/tasks.tsx) with PM-only saved drafts. Keep a stable request ID, immutable versions, stable item IDs and the source of each item. Track selections, edits and unresolved questions. Preserve existing batches through additive migrations.

  **Pass when** refresh restores the PM draft, a stale save conflicts, and members cannot read drafts through either FastAPI or direct database queries. Editing a draft leaves published tasks intact.

- [ ] **V1-04 · Approve a specific team scope and queue one job.** After V1-03, store the PM, project, plan version, team and approved items. Write the decision and enqueue the job in one transaction. Use a stable key for each approved team scope. Keep publication through the existing [batch function](../supabase/migrations/202612170002_team_tasks.sql) separate.

  **Pass when** selecting only Development produces one job and zero published tasks. Double-clicks and concurrent retries return the same job. Stale versions, unresolved scope, unauthorized callers, unselected teams and rolled-back transactions produce no new job.

- [ ] **V1-05 · Implement the Development worker.** After V1-04, first use a simulated model. Read only the approved team scope and allowed context. Validate the response with Pydantic. Recheck approval, version and access before saving the result. Acknowledge only after the result is durable.

  **Pass when** a crash after save and a duplicate delivery leave one proposal. A superseded or revoked job cannot save work. A wrong team, invalid response or unrelated project reference produces no proposal or task.

- [ ] **V1-06 · Review agent proposals and publish the selection.** After V1-05, show changes, source links and the approving version in the PM dashboard. Allow edit, reject, revise and publish. Reuse the existing publication and [task activity](../supabase/migrations/20261217102302_task_workflow.sql) behavior.

  **Pass when** only the final PM selection becomes visible to the team, exactly once. Rejection leaves the team queue unchanged. Direct prompt-to-task creation still works without a PRD or a worker.

## Third milestone · Recovery, four teams and changes

- [ ] **V1-07 · Handle failures and usage limits.** After V1-05, distinguish invalid output, timeout, temporary rate limit, exhausted quota and a lost worker. Bound retries and show retry eligibility to the PM. Reuse [provider diagnostics](../backend/check_cloudflare.py). Log job ID, model, latency, outcome and available usage without prompts or credentials.

  **Pass when** simulated failures and recovery produce no duplicate tasks or paid fallback. Simulate the PRD thresholds. Warn at 8,000 daily neurons, pause generation at 10,000 and verify recovery at 05:30 IST. Sign-in, manual work and task updates remain available while generation is paused.

- [ ] **V1-08 · Extend to Design, Testing and Social Media.** After V1-06 and V1-07, reuse the worker with team-specific instructions and fixtures. Keep GPT-OSS 120B for the Head Agent and GPT-OSS 20B for team proposals. Show each team's progress and failures independently.

  **Pass when** a four-team request runs only the approved scopes. One failed team can retry without repeating successful work. Each agent sees only its own approved context. Team progress counts come from stored records.

- [ ] **V1-09 · Route feedback into a reviewed change.** After V1-08, link a member's question or blocker to its source item. Show the PM which teams and tasks a revision would affect. Use the referral reward return-window scenario in [R08](Pilot_PRD.md).

  **Pass when** feedback alone changes no scope. PM approval updates only affected work, preserves history and flags completed tasks for review. Unaffected tasks retain their revisions and owners.

- [ ] **V1-10 · Prepare a pilot readiness report.** After V1-02 and V1-09, rerun the regression suite, document setup and recovery, link hosted and local evidence separately, and list outstanding decisions for the PM. Keep live execution and deployment disabled until the PM chooses to enable them.

## Manual check

Use the [local start guide](../README.md#start-locally) and synthetic data in the development project. Shivam handles the browser steps. Use a uniquely named test batch and leave existing project tasks untouched.

> Design the password reset screen. Development should implement a reset link that expires after 15 minutes. Testing should verify both valid and expired links. No social campaign.

1. As PM in Project A, plan the sample request. Edit the draft to one task per named team if needed. Deselect Design. Confirm that only the two selected tasks appear after publication and refresh.
2. As the Development member in a separate browser profile, verify that only the new Development task is visible from this batch. Claim it and block it with a reason.
3. As PM, reply. As member, resume and submit. As PM, request changes, then complete the resubmitted task. Check actor names, event order and final counts after refresh.
4. Sign out and switch accounts. Confirm no PM-only content remains and Project B stays hidden. Record the outcome and any failing step. Keep private screenshots outside Git.

## Remaining Phase 1 evidence

Keep the [original checklist](Phase_1_TODO.md) for diagnostics. BGE-M3 stays deferred by user choice. [C05 and C08](../reports/phase-1/retest-v2.md) still need correction and human review. C05 must avoid inventing CSV fields or redefining open tasks. C08 must include older unresolved blockers. Keep prior attempts and record actual reviewer decisions. No new live calls are needed to plan or test the worker locally.

## Verification

Run the affected checks per item and the full set before handoff. Use synthetic fixtures for local runs. Keep credentials, private reports and raw user requests out of Git.

```sh
.venv/bin/python -m unittest discover -s backend/tests -v
.venv-cloudflare/bin/python -m unittest backend.cloudflare_tests
npm --prefix web run test:db
npm --prefix web run test:ui
npm --prefix web run typecheck
npm --prefix web run build
```

For hosted evidence use the [access guide](../README.md#verify-hosted-access) and the manual check above. Record any skipped check and why it is pending.
