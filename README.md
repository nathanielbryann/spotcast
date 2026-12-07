# spotcast

Monthly day-ahead power price forecast, 24 months ahead, in three scenarios (optimistic / base / conservative).
Version 1 covers Italy North (IT-NORD); Germany and Finland follow. Site: https://nathanielbryann.github.io/spotcast/

## How it runs

`.github/workflows/daily.yml`, every evening after EEX settlements (plus a morning catch-up):

1. `scripts/fetch_forwards.py`: EEX settlement prices for DE, IT (PUN), FI and Nordic power base futures, TTF and PSV gas, EUA.
   Archive in `data/forwards/settlements_<year>.csv`; newest curves in `data/forwards/latest.json`.
2. `scripts/build_history.py`: monthly history from Spotrank's published data (ENTSO-E day-ahead prices, load / wind / solar
   forecasts, TTF / EUA / coal), including a PUN proxy (load-weighted Italian zones). Output `data/history_monthly.csv`.
3. `scripts/model.py`: forward-anchored forecast with scenarios; driver views from `drivers/views.json` when present.
   Output `forecast/latest.json`, `forecast/IT-NORD.csv`, dated vintages in `forecast/vintages/`, and the site data.

Push a change to `.github/run.txt` to run it by hand (write `backfill` in it to re-read EEX's last ~45 days).

Method: `site/method.html`. Personal use.
