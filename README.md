# ENGIE BE Plus

Independent enhanced ENGIE Belgium integration for Home Assistant. **Experimental read-only HACS test build.** Domain: `engie_be_plus`, separate from built-in `engie_be`.

The first build tests isolated MFA and reads latest meter readings and available current supplier tariffs. No write services, historical dashboard or export yet. Live authentication is not yet verified.

## Installation

HACS → Integrations → Custom repositories → add `https://github.com/girtsn/engie-be-plus` as Integration, download the published 0.1.0 release, restart HA, then Settings → Devices & services → Add integration → ENGIE BE Plus. Disable the official ENGIE Belgium integration before testing. Use a separate ENGIE login if possible; sign-in may invalidate other ENGIE sessions. Enter credentials and MFA locally. Report only sanitized error/status, never credentials. If authentication fails, the isolated worker is killed after its timeout. Remove and add this experimental integration again if reauthentication is required. See [development handover](docs/agents/engie.md) and [issue #1](https://github.com/girtsn/engie-be-plus/issues/1).

## Standalone authentication diagnostic (not in Home Assistant)

Use a disposable local Python 3.14 environment, not the production HA container:
```sh
python3.14 -m venv .venv
. .venv/bin/activate
pip install aioengiebelgium==0.14.0
python -m diagnostics.probe --parser structured
```
The diagnostic asks locally for credentials and MFA, masks account selection labels, reports stage names and counts only, and uses a hard watchdog per network stage. No token storage or writes. `--parser upstream` is the comparison mode; use it only in an isolated process. A failure is not proof of the suspected parser defect. Never publish raw HTML, stack traces with locals, credentials, or meter exports.

Run offline tests with `python -m unittest discover -s tests -v`.

## Intended UI

Use the existing Tadox Heating, House Climate Monitor and SMA Energy Details managed panel conventions; shared period selection, native HA theme, inclusive civil dates, loading/retry/error and no-data states, admin-only private data, versioned assets and selected-period JSON export with progress and integration/period filename. No manual YAML setup. Keep HA Energy dashboard unchanged.

## Attribution

The diagnostic reuses [aioengiebelgium](https://github.com/DaanVervacke/aioengiebelgium) (MIT) and investigates the official [ENGIE Belgium](https://www.home-assistant.io/integrations/engie_be/) integration. This is not an official ENGIE product. No affiliation implied.
