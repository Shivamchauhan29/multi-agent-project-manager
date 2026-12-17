# Pilot development

- When resuming project work, read PROJECT_STATUS.md first. Check git status and recent commits for newer changes. Use the current files and the user's latest instructions to resolve differences.
- Use docs/Pilot_PRD.md for scope, docs/Phase_1_TODO.md for acceptance, and README.md for commands. Keep hosted checks separate from local simulations.
- At a meaningful checkpoint or before handing off unfinished work, update PROJECT_STATUS.md with the decisions, evidence, remaining blocker and next concrete action. Keep it short. Never record credentials, tokens, passwords or raw environment contents.
- Keep updates concise. Use terminal checks. Leave manual browser and Finder checks to the user unless requested.
- Keep context small. Reuse running services, existing builds and relevant verified results. Read targeted sections and run affected tests. Rebuild only when needed.
- Apply the global `$agy-delegate` workflow to eligible substantial Pilot implementation in a clean checkout. Codex owns design, review, independent verification and delivery. Keep dirty targets and sensitive work local. Exclude secrets, private reports and user data. Respect direct-Codex overrides.
