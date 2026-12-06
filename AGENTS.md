# Development rules

Read current main, this file, docs/agents/engie.md, active issues and PRs before editing. Create a uniquely named feature branch from current main, document scope and base on the workstream issue, use small PRs, preserve concurrent work, test exact candidate, coordinate releases. No force pushes or feature changes directly to main. Report separately planned, PR, merged, released, deployed and live verified states.

Public repository: synthetic fixtures only. Never commit real readings, EANs, agreements, addresses, tokens, cookies, credentials, raw HTML, HARs, private screenshots, logs or exports. Do not send such data to GitHub. Authentication uses explicit local MFA; avoid interfering with official integration or other sessions. No global patch of installed dependencies in HA. CPU-bound or untrusted authentication parsing must not block HA; isolated worker with hard timeout and cleanup. No plaintext secrets in logs or diagnostics. Test upstream compatibility rather than guessing.

Read-only by default. Write actions require explicit preview, confirmed current-day values (Brussels civil date), register identity/units and ranges, no decreases without manual reconciliation, duplicate protection, and readback. Never auto-retry a potentially applied write. Deletion date-scoped, manual-only, latest-day guard, display all affected registers, explicit confirmation and compare history. Never delete official reads. No live write tests with fabricated values.

UI: follow actual managed panels of the owner's Tadox, House Climate Monitor, SMA Energy Details and other integrations; see handover. Use HA theme variables, shared date picker, loading/progress and retry states, period JSON export with schema/integration/period and descriptive filename, admin authorization for private data. No separate manually maintained YAML. Do not copy private configurations.

Release only after validation on exact current main, manifest version and matching release notes, HACS/hassfest and tests. Real GitHub tag/release must be checked, not inferred from merge. No release for foundation-only code.

Current architecture (0.2.0 onward): companion links existing official engie_be entry and agreement. Do not copy tokens or create separate ENGIE sessions. Reuse shared live client, do not close, refresh independently or mutate its state. Validate runtime before and after read, fail closed on missing source. Isolated MFA diagnostics retained for development only. No raw provider data in logs. Historical precision is limited to provider library's parsed numeric values.
