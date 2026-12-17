# Workers AI · Four-case retest

Prompt v2 · 17 December 2026 · Four requests · 1,907 reported tokens

All four passed schema, kind and item-count validation. Two remain flagged after automated content review. Human approval is pending.

Source file — `cloudflare-live-20261217T082445119834Z.jsonl`

## C01 · Review pending

Own monthly PDF and missing-month message preserved.

@cf/openai/gpt-oss-120b · 5715.75 ms · 454 tokens

### Download monthly payslip PDF

Signed‑in seafarer can download their own payslip for a selected month

- When a signed‑in seafarer selects a month that has an associated payslip, the system provides a downloadable PDF file of that payslip.
- When a signed‑in seafarer selects a month that has no associated payslip, the system displays a clear message such as “No payslip available for the selected month.”

## C02 · Review pending

Badge follows the blocker without an extra task status transition.

@cf/openai/gpt-oss-20b · 1223.93 ms · 397 tokens

### Block Badge Display

When a task is blocked, a badge is shown to indicate its status; when the blocker is cleared, the badge is removed.

- The system displays a visible badge on the task UI when the task is marked as blocked.
- The badge disappears immediately after the task's blocker status changes from blocked to cleared.

## C05 · Flagged

Adds required CSV fields and treats every incomplete task as open.

@cf/openai/gpt-oss-120b · 6969.17 ms · 564 tokens

### Export open tasks CSV

Project PMs can download a CSV file containing all open tasks

- When a Project PM selects the export option, a CSV file is generated and downloaded.
- The CSV includes only tasks whose status is not marked as completed.
- All columns required for task identification (e.g., ID, title, assignee, due date, status) are present in the file.

### Board status filter

Team members can view a subset of their board limited to selected task statuses

- When a team member selects one or more status filters, the board updates to show only tasks matching those statuses.
- The filter UI is accessible from the board view and does not affect other users' boards.
- Clearing the filter returns the board to display all tasks.

## C08 · Flagged

Restricts open blockers to those identified in the past week, excluding older unresolved blockers.

@cf/openai/gpt-oss-20b · 1210.38 ms · 492 tokens

### Weekly Summary Email

The system can generate and send a weekly summary email to the PM each Monday at 09:00 IST

- The email contains a list of all tasks completed in the past week
- The email contains a list of all open blockers identified in the past week
- The email is sent automatically at 09:00 IST on Monday
- The email is delivered via the configured email channel
