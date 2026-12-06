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
