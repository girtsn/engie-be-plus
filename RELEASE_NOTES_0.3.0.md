# Experimental 0.3.0

- Managed administrator sidebar with Overview, Meter readings, Meter management and Diagnostics, following existing HA theme and period/export conventions.
- Passive startup and explicit latest/history reads only during freeze investigation. Cache is local and labelled; first refresh needed after upgrade. No automatic polling.
- Stable meter entity unique IDs, friendly names and one service device.
- Inclusive period JSON export; manual/official origins and skipped counts retained.
- Read-only submission/deletion previews and exact-date comparison API for Ikmenesa, with recent provider records and per-register expected/observed comparison.
- No POST or DELETE transport enabled. No Tado or Ikmenesa code changes in this release. Official tariff sensors remain the current third verification source; historical contract-period matching remains unverified.
- Explicit reads still run through shared client in HA; freeze root cause unknown. No live verification of new panel or history/preview calls yet.
