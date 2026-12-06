# ENGIE BE Plus

Read-only companion to the official ENGIE Belgium integration for Home Assistant. **Experimental 0.2.0.** Domain: `engie_be_plus`.

## Installation

Keep the official **ENGIE Belgium** (`engie_be`) integration configured and enabled. In HACS, add `https://github.com/girtsn/engie-be-plus` as a custom Integration repository, install/update to 0.2.0, restart HA, then Settings → Devices & services → Add integration → ENGIE BE Plus. Select the existing official agreement. No password, MFA, token copy or separate session is required. If a standalone 0.1.0 entry was configured, remove **only ENGIE BE Plus** and add it again. The official integration is unchanged.

This companion uses the official integration's live client and token lifecycle. It creates latest-meter sensors, not duplicate tariff sensors. Read-only historical meter data is available to HA administrators through the WebSocket command `engie_be_plus/meter_history` with inclusive `start_date` and `end_date` (YYYY-MM-DD, maximum 1096 days, no future dates). Records retain origin, date, meter/register identity and parsed numeric values, including official vs manual readings, aliases and incomplete-data counts. Never treat missing data as zero. UI and selected-period JSON export are planned; no write actions are available.

Compatibility inspected against HA 2026.12.0. The official runtime layout is not a stable public API; if unavailable or changed, the companion fails closed. Source read requests use the official client's existing timeout and token refresh; no MFA calls or parser patches run in HA. The root cause of the earlier HA freeze is unconfirmed. Live read testing is still needed. Report only sanitized status and durations.

## Standalone authentication diagnostic (development only)

The earlier isolated diagnostic remains in the repository for investigation, not used by the companion. Use only in a disposable local Python 3.14 environment, and avoid competing with an active ENGIE session. See [development handover](docs/agents/engie.md). Run offline tests with `python -m unittest discover -s tests -v`.

## Intended UI

Follow existing Tadox Heating, House Climate Monitor and SMA Energy Details managed panel conventions; shared period selection, native HA theme, inclusive civil dates, loading/retry/error and no-data states, admin-only private data, versioned assets and selected-period JSON export with progress and integration/period filename. No manual YAML setup. Keep HA Energy dashboard unchanged.

## Attribution

Uses the official [ENGIE Belgium](https://www.home-assistant.io/integrations/engie_be/) integration and its [aioengiebelgium](https://github.com/DaanVervacke/aioengiebelgium) client (MIT). This is not an official ENGIE product; no affiliation implied.
