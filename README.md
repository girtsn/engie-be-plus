# ENGIE BE Plus

Read-only companion to the official ENGIE Belgium integration. Experimental 0.4.0.

## Installation
Keep the official ENGIE Belgium integration enabled. Update ENGIE BE Plus through HACS, restart HA and open ENGIE BE Plus in the sidebar as administrator. Existing 0.2.0 entries need no reconfiguration. New installations: add https://github.com/girtsn/engie-be-plus as a custom Integration repository, install, restart, add ENGIE BE Plus in Devices & services, select existing agreement. No separate login. Legacy standalone 0.1.0 entry must be removed and re-added (only Plus).

Startup is passive: no automatic cloud requests or hourly polling. Select Refresh latest readings to populate sensors and save a local labelled cache. Explicit GET requests still use the shared official client and its timeouts. The previous transient HA unresponsiveness is not diagnosed. Do not retry repeatedly if HA is unresponsive.

## Dashboard
Overview, Meter readings, Meter management and Diagnostics tabs. Managed versioned sidebar; HA theme, shared period selection, inclusive Brussels dates, selected-period JSON export with progress and filename. History distinguishes manual/official origins and reports skipped entries. Meter management dashboard still shows previews only. Experimental confirmed POST is available to administrators via the checklist API below; deletion is not enabled. Meter entities grouped under one service device, stable unique IDs.

## Ikmenesa integration contract (admin WebSocket)
- `engie_be_plus/status`: local state, latest cached rows, timings, linked state, writes_enabled.
- `engie_be_plus/refresh_latest`: explicit live latest GET.
- `engie_be_plus/meter_history`: inclusive start_date/end_date YYYY-MM-DD, maximum 1096 days, no future dates.
- `engie_be_plus/compare_recordings`: date and values mapping stable register keys to whole indexes. Returns matching, missing, discrepancy or incomplete status, per-register observed vs expected, recent provider records. Use before and after future legitimate submission; identical manual recording means no duplicate submission. Official-only or conflicting values require reconciliation. No write permission implied.
- `engie_be_plus/preview`: operation submit/delete, date (today), values mapping. Full active register validation for submission; agreement/date-wide manual deletion preview. No mutation from this preview.

Target monthly tasks: Tado cumulative gas reading and ENGIE complete gas plus four electricity registers from confirmed Ikmenesa inspection snapshot. Show existing provider date/value and recent records before and after, block duplicates and mismatches, don't mark complete on HTTP acceptance alone, no blind retries. ENGIE assigns today's date. Tado historical read-back still needs investigation. Ikmenesa retains manual fallback until its guarded checklist is connected. Official ENGIE tariff sensors are the third comparison source alongside local formulas and pasted portal data. Current prices are not proof of previous-month finalized tariffs; match period, VAT, units and contract before verification.

Compatibility inspected against HA 2026.12.0. Official runtime layout is private API; fail closed if unavailable. Live latest GET verified in 0.2.0; new dashboard and historical calls not live verified. No persisted/copied refresh tokens, independent refresh, MFA or parser patches. Experimental submission uses the official current access token in request memory only. Earlier diagnostic retained for development only.

## Attribution
Uses the official [ENGIE Belgium](https://www.home-assistant.io/integrations/engie_be/) integration and [aioengiebelgium](https://github.com/DaanVervacke/aioengiebelgium) (MIT). Not an official ENGIE product. UI conventions follow House Climate Monitor and Tadox. See docs/agents/engie.md and issue #1.

## Experimental submission API

`engie_be_plus/prepare_submission` takes today's Brussels date and all five stable register keys with whole indexes. Returns previous/current comparison, recent records and a signature if eligible. `engie_be_plus/submit_recording` takes the same date/values/signature plus `confirm:true` and `checked_units:true`. Administrator only. Revalidates, saves a local date reservation, attempts one POST to the observed portal endpoint, then independently reads history. Exact match is verified; missing/uncertain results are never retried automatically. Existing exact matches do not submit. No mobile-token write permission has yet been confirmed live; no test with fabricated readings. Date-wide deletion remains preview only. Do not call these commands merely to test.
