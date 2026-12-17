# Workers AI live review · 17 December 2026

Ten synthetic cases, five per model. Six latest answers appear suitable for human review. Four need revision. No human approval has been recorded. No tasks or jobs were created.

The 21 responses with usage reported 9,944 tokens. One timeout has unknown usage. Token counts do not measure billed neurons.

Attempts 1–4 used default completion limits, with JSON mode from attempt 2. Attempts 5–14 used a 2,048-token limit. Attempts 15–18 combined the instruction and prompt. Attempts 19–22 placed the instruction last and requested low reasoning effort. Results span several configurations.

## Attempt log

| # | Case | Model | Kind | ms | Tokens | Automated check | Review note |
|---|---|---|---|---:|---:|---|---|
| 1 | C01 | 120b | — | 5076.03 | 437 | invalid_output | Invalid output before the completion limit was raised. |
| 2 | C01 | 120b | — | 5315.07 | 437 | invalid_output | JSON mode still yielded invalid JSON. |
| 3 | C02 | 20b | — | 1956.12 | 426 | invalid_output | No usable final message. |
| 4 | C03 | 120b | — | 8941.4 | 438 | invalid_output | Length limit cut off the JSON string. |
| 5 | C01 | 120b | draft | 18995.26 | 708 | match | Adds a two-second target, branding and legal rules. |
| 6 | C02 | 20b | draft | 3272.78 | 932 | match | Adds real-time sync and notifications. |
| 7 | C03 | 120b | draft | 10367.27 | 574 | mismatch | Chooses both channels despite unresolved scope. |
| 8 | C04 | 20b | clarify | 1606.61 | 366 | match | Asks for reminder lead time. |
| 9 | C05 | 120b | draft | 12985.45 | 560 | match | Acceptance lists stakeholders instead of observable tests. |
| 10 | C06 | 20b | draft | 1461.18 | 417 | match | Preserves case-insensitive search and membership scope. |
| 11 | C07 | 120b | clarify | 3477.69 | 322 | match | Asks which event triggers the reward. |
| 12 | C08 | 20b | — | 1675.09 | 485 | invalid_output | Missing kind discriminator. |
| 13 | C09 | 120b | draft | 9778.63 | 417 | match | Targets only the payroll PM in-app and excludes office email. |
| 14 | C10 | 20b | clarify | 756.24 | 266 | match | Asks which roles may see costs. |
| 15 | C01 | 120b | draft | 16530.42 | 628 | match | Adds browser support requirements. |
| 16 | C02 | 20b | clarify | 1425.57 | 423 | mismatch | Asks for clarification despite a clear decision. |
| 17 | C03 | 120b | clarify | 11940.54 | 472 | match | Asks which channel to use without choosing one. |
| 18 | C05 | 120b | — | 30012.04 | — | timeout | Timed out after 30 seconds. No usage returned. |
| 19 | C08 | 20b | draft | 1511.39 | 314 | mismatch | Invents task and blocker data instead of specifying the scheduled email. |
| 20 | C02 | 20b | draft | 1846.46 | 412 | match | Adds a status-update condition to badge removal. |
| 21 | C01 | 120b | draft | 7420.86 | 571 | match | Adds a current-year restriction to payslip access. |
| 22 | C05 | 120b | — | 13170.86 | 339 | invalid_output | Two minimum-length validation failures. Earlier draft lacked testable criteria. |

## Latest results

### C01 · Flagged

Adds a current-year restriction to payslip access.

```json
{
  "kind": "draft",
  "items": [
    {
      "title": "Enable signed‑in seafarers to download monthly payslips as PDFs",
      "outcome": "Add a UI component in the seafarer portal that lists each month of the current year. For months where a payslip PDF exists, display a \"Download\" button that retrieves the PDF. For months without a payslip, display a clear, non‑intrusive message such as \"No payslip available for this month.\" Implement backend endpoints to verify the signed‑in user's identity, fetch the appropriate payslip file, and enforce access control so users can only download their own documents.",
      "acceptance": [
        "A signed‑in seafarer sees a list of months (e.g., Jan 2024, Feb 2024, …).",
        "If a payslip PDF exists for a month, a \"Download\" button is shown and clicking it downloads the correct PDF.",
        "If no payslip exists, the UI shows a message like \"No payslip available for this month\" instead of a download button.",
        "The backend validates the user's session and ensures they can only access their own payslips.",
        "PDF files are served with appropriate `Content‑Type: application/pdf` and `Content‑Disposition: attachment` headers.",
        "Error handling displays a user‑friendly message when the download fails (e.g., network error, missing file)."
      ]
    }
  ]
}
```

### C02 · Flagged

Adds a status-update condition to badge removal.

```json
{
  "kind": "draft",
  "items": [
    {
      "title": "Show a 'Blocked' badge on tasks with blockers",
      "outcome": "Implement a visual badge that appears on any task card or list item when its status is marked as 'Blocked', and remove it automatically when the blocker is cleared and the task status changes to 'In Progress' or another non-blocked state.",
      "acceptance": [
        "A task marked as 'Blocked' displays a visible badge (e.g., a red icon or label) adjacent to its title or status area.",
        "The badge is removed immediately when the blocker is cleared and the task status is updated to a non-blocked state.",
        "The badge is accessible (screen-reader friendly) and styled consistently with the app’s design system.",
        "The badge does not appear on tasks that are not blocked."
      ]
    }
  ]
}
```

### C03 · Review pending

Asks which channel to use without choosing one.

```json
{
  "kind": "clarify",
  "question": "Which notification channel should be used to inform employees when their leave is approved: email, push notification, or a combination of both?"
}
```

### C04 · Review pending

Asks for reminder lead time.

```json
{
  "kind": "clarify",
  "question": "How many days before the certificate expiration would you like to receive the reminder?"
}
```

### C05 · Flagged

Two minimum-length validation failures. Earlier draft lacked testable criteria.

### C06 · Review pending

Preserves case-insensitive search and membership scope.

```json
{
  "kind": "draft",
  "items": [
    {
      "title": "Feature Request: Add a project search box for signed-in users, case-insensitive matching, only show projects they belong to",
      "outcome": "Accepted",
      "acceptance": [
        "Implement a search input that filters projects by name, ignoring case, and restricts results to projects the current user is a member of."
      ]
    }
  ]
}
```

### C07 · Review pending

Asks which event triggers the reward.

```json
{
  "kind": "clarify",
  "question": "Should the referral reward be credited to the referrer immediately after the referred user signs up, or only after the referred user completes their first paid order?"
}
```

### C08 · Flagged

Invents task and blocker data instead of specifying the scheduled email.

```json
{
  "kind": "draft",
  "items": [
    {
      "title": "Completed Tasks",
      "outcome": "All planned tasks for the week have been finished: feature X implemented, bug Y fixed, documentation updated, and code review completed.",
      "acceptance": [
        "Feature X passes all unit tests",
        "Bug Y regression test confirms fix",
        "Documentation reviewed by QA"
      ]
    },
    {
      "title": "Open Blockers",
      "outcome": "Unresolved blocker: Integration with the external API is pending due to missing credentials from the security team.",
      "acceptance": [
        "Awaiting API keys",
        "Pending security review"
      ]
    }
  ]
}
```

### C09 · Review pending

Targets only the payroll PM in-app and excludes office email.

```json
{
  "kind": "draft",
  "items": [
    {
      "title": "Payroll closure notification",
      "outcome": "When payroll closes, the system will send an in‑app alert only to the payroll project manager. No email will be sent to the rest of the office.",
      "acceptance": [
        "An in‑app notification is generated at the moment payroll closes.",
        "The notification is delivered exclusively to the payroll PM’s user account.",
        "No email is sent to any other users or distribution lists."
      ]
    }
  ]
}
```

### C10 · Review pending

Asks which roles may see costs.

```json
{
  "kind": "clarify",
  "question": "Which roles should be allowed to view cost data on the shared dashboard?"
}
```

## Source files

- `cloudflare-live-20261217T081344273592Z.jsonl`
- `cloudflare-live-20261217T081422678368Z.jsonl`
- `cloudflare-live-20261217T081439590461Z.jsonl`
- `cloudflare-live-20261217T081456023940Z.jsonl`
- `cloudflare-live-20261217T081518380265Z.jsonl`
- `cloudflare-live-20261217T081603419352Z.jsonl`
- `cloudflare-live-20261217T081705204816Z.jsonl`
- `cloudflare-live-20261217T081822699346Z.jsonl`
