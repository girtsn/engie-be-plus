# ENGIE BE Plus handover — 2026-12-06

Issue #1; branch feature/foundation-20261206; base d7986894cfda4947d402ac53c88e2dae8dbb047c. Foundation only: no installed HA component or release. No live mutation.

## Observations

Official HA 2026.12.0 with aioengiebelgium 0.14.0: reported repeated MFA hang, HTTP localhost timeout and Python CPU near one core. Root cause unknown. Upstream synchronous HTML regex scanning is one hypothesis; isolated comparison diagnostic avoids risking household automations. Bounded structured parser is a prototype, not proof of fix. Do not patch shared library inside HA. Future integration must own isolated worker lifecycle with a hard timeout and use safe IPC; never pass secrets as process arguments or persist them outside HA's protected configuration. Test read-only login, token refresh and API before HACS release.

## Observed portal API

Base https://www.engie.be/api/engie/be/ms/energy-insights/customer/v1/business-agreements/{agreementId}
- GET /meter-reads?latest=true
- GET /meter-reads?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD (observed inclusive endpoints)
- POST /manual-meter-reads with array of EAN/registers; fields meterNumber, registerType, direction, indexRead, registerNumber. Server assigns current date; accepted invalid test values, so client validation required. Gas-only compatibility unknown.
- DELETE /manual-meter-reads?meterReadDate=YYYY-MM-DD observed HTTP 200; no meter identifier in URL, treat as agreement/date-wide manual deletion. No repeat deletion for testing.
- Bearer token observed. aioengiebelgium uses mobile OAuth client and https://api.engie.be/engie/ms/energy-insights/customer/v1; write permission and host equivalence not proven.
- History includes MANUAL and OFFICIAL records, unsorted, missing registers, official fractions, NOT_USED aliases and overlapping dates. Preserve identity, origin, precision, and raw distinction. Do not overwrite local confirmations. No real data in fixtures.

## UI references

Read actual frontend sources before implementing. README review: girtsn/tado-x managed Heating panel uses shared Energy-style picker, versioned assets, loading/retry, local selected-period JSON; girtsn/ha-house-climate-monitor admin-only sidebar and shared presets/custom date ranges; girtsn/ha-sma-energy-details managed sidebar, inclusive dates, no YAML, coverage checks and current-main validated tag publication. Follow those patterns, not a bespoke dashboard. Planned tabs Overview, Tariffs, Meter readings, Diagnostics; visible date range and origin, explicit write preview and confirmation only after authorization proven; export includes schema, source, inclusive start/end, local observation time and actual available records, with progress and descriptive filename. Review current code before choosing exact controls.

## Next steps

Run standalone diagnostic locally, compare parser variants only if necessary, inspect stage/stack output without secrets. Implement actual HA component with separate domain and safe isolated auth process, config flow, refresh lifecycle, tariff/read-only meter APIs, tests. Later verified write services and UI. Ikmenesa #47 retains manual fallback until safe service discovery, exact date guard and verification are tested. Do not claim release or production support until HACS validation and actual tag publication.

## Experimental 0.1.0 candidate
Separate HA domain, config flow, isolated worker via async pipes; timeout/lease, masked agreement selection, hourly refresh, latest meter and supplier €/kWh sensors. No write methods. No dashboard or historical export in this build. User requested installable test release before live validation; release notes mark experimental. Live authentication/refresh, actual sensor data and root cause remain unverified. HA worker uses structured parser only in child process. Do not infer publication from merge.

## Companion pivot — 2026-12-06

Owner observed official tariff and capacity sensors populated after restart. This is evidence of a working configuration, not proof of when the earlier freeze occurred. User approved reusing official client. Branch feature/companion-20261206 from 65a0245130bf8cbc0f6a2975e4def549a4c7cc5a. HA 2026.12.0 runtime inspected: relations.client shares token lifecycle and persistence with all official coordinators. 0.2.0 replaces standalone login with selection of a loaded official entry and active agreement. Does not read/copy tokens, create/close client, initiate login/refresh or poll prices. Read-only GET latest and admin history, source resolved before/after each read, serialized companion calls, upstream HTTP timeout (not hard isolated process; no auth HTML parsing in HA). Historical output uses parsed numeric precision, not raw decimal representation. Legacy configured 0.1.0 entry must be removed and re-added; never remove official entry. UI/JSON file export and write APIs remain future work; no live writes or automatic Ikmenesa changes. Validate and publish actual tag before recommending HACS update.

## 0.3.0 — managed panel and checklist verification
Branch feature/managed-meter-panel-20261206, base b8310b7c53b5d5c373d9b1a8e84ecf33bb931951. User verified three live meter indexes, five entities registered; earlier apparent setup freeze unconfirmed. Passive startup, no automatic GET/poll, local labelled cache after explicit refresh, stage timings, service device and friendly names preserving unique IDs. Actual House Climate Monitor loader, theme, period and export conventions inspected. Admin sidebar and history export. Preview full active register submission and date-wide manual deletion, plus exact-date comparison of all expected values and recent provider records. No write transport. Goal: Ikmenesa checklist submits confirmed cumulative gas to Tado and all five energy registers to ENGIE, compares existing records first, shows recent records before/after, distinguishes accepted vs independently verified, never blindly retries. Tado read-back and ENGIE mobile token mutation permissions still unknown. Current official ENGIE tariffs already provide third comparison source; historical finalized period matching unresolved. No changes to Ikmenesa in this release. Explicit shared-client calls are not process-isolated. New UI/API offline validation only.

## 0.4.0 candidate
Experimental admin-only prepare/submit WebSocket commands for five household registers, exact current date, confirmed units and snapshot signature, persistent date reservation before sole POST, independent readback and no automatic retry. Uses current official access token in request memory with explicit expiry check; no new OAuth session or credential storage; exact observed portal URL, no redirects or fallback. Dashboard remains preview only, Ikmenesa still needs UI wiring, no live write compatibility claim. Earlier transient freeze unresolved.
