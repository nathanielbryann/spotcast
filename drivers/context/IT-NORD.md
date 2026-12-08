# Context pack · Italy North (IT-NORD) · 2026-12-08 · model v2 (fundamental)

The forecast is a daily fundamental model: price = f(gas, EUA, residual load, solar share, weekday). Residual load (RL) = load − solar − wind − hydro − net imports (foreign borders + Centre-North), GW. Each future month is simulated from the same month in 2024–2026 (solar grown 12%/yr). EEX forwards are only a benchmark. Your physical views shift RL against the **normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.

## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)

| Period | Model base | Opt–Cons | EEX fwd Nord | TTF used (src) | TTF low–high | EUA | Load | Solar | Hydro | Net imports | RL | €/MWh per GW |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12 | **238.27** | 229.32–259.45 | 224.84 | 76.56 (view) | 74.5–87.5 | 84.19 | 17.57 | 0.61 | 2.11 | 4.04 | 12.53 | 5.92 |
| 2027-Q1 | **208.53** | 177.27–237.91 | 192.85 | 82.0 (user) | 62.25–99.31 | 87.17 | 18.55 | 1.01 | 2.42 | 5.22 | 10.99 | 5.7 |
| 2027-Q2 | **160.69** | 129.12–177.44 | 141.03 | 64.01 (user) | 47.54–72.96 | 87.17 | 16.89 | 2.34 | 4.79 | 3.72 | 6.41 | 5.08 |
| 2027-Q3 | **163.73** | 140.13–184.04 | 148.81 | 56.0 (user) | 47.0–64.47 | 87.17 | 18.34 | 2.43 | 4.15 | 3.35 | 8.64 | 4.74 |
| 2027-Q4 | **177.69** | 158.89–204.28 | 154.57 | 59.65 (user) | 53.63–73.32 | 87.17 | 17.86 | 0.93 | 2.82 | 3.97 | 10.44 | 4.94 |
| 2028-Q1 | **176.05** | 154.1–212.38 | 152.48 | 59.0 (user) | 51.92–76.79 | 90.51 | 18.56 | 1.13 | 2.42 | 5.23 | 10.07 | 4.89 |
| 2028-Q2 | **132.61** | 116.14–167.35 | 104.28 | 47.0 (user) | 43.36–64.13 | 90.51 | 16.89 | 2.62 | 4.79 | 3.72 | 5.98 | 4.22 |
| 2028-Q3 | **137.42** | 120.82–174.05 | 112.87 | 42.63 (user) | 39.33–58.17 | 90.51 | 18.34 | 2.72 | 4.15 | 3.35 | 8.3 | 3.97 |
| 2028-Q4 | **166.29** | 148.36–212.76 | 116.88 | 53.32 (user) | 49.19–72.75 | 90.51 | 17.86 | 1.04 | 2.82 | 3.97 | 10.38 | 4.59 |

Gas: from 2027-01 the model uses the user's own TTF forecast (`drivers/gas_input.csv`; base, optimistic, conservative).
Gas cap: Italy's 58.9 €/MWh cap on gas for power from Jan-27 is applied (share of TTF above it kept out of prices per drivers/composer.json).

## Recent actual monthly drivers, Italy North (ENTSO-E, GW)

| Month | Load | Solar | Hydro | Imports foreign | Imports Centre-North | Net imports |
|---|---|---|---|---|---|---|
| 2024-12 | 17.29 | 0.5 | 2.41 | 5.8 | -1.49 | 4.31 |
| 2025-01 | 18.76 | 0.45 | 2.42 | 6.15 | -1.14 | 5.02 |
| 2025-02 | 19.19 | 0.75 | 2.12 | 5.99 | -0.76 | 5.23 |
| 2025-03 | 17.48 | 1.39 | 1.98 | 5.13 | -0.55 | 4.57 |
| 2025-04 | 16.0 | 1.86 | 3.26 | 4.63 | -0.83 | 3.81 |
| 2025-05 | 16.17 | 2.04 | 4.98 | 4.34 | -1.2 | 3.14 |
| 2025-06 | 19.24 | 2.35 | 4.95 | 5.8 | -1.69 | 4.11 |
| 2025-07 | 19.55 | 2.19 | 4.06 | 6.32 | -1.79 | 4.53 |
| 2025-08 | 15.4 | 2.11 | 3.49 | 4.48 | -1.61 | 2.87 |
| 2025-09 | 17.88 | 1.56 | 3.52 | 5.42 | -1.82 | 3.6 |
| 2025-10 | 17.37 | 1.18 | 2.51 | 5.52 | -1.06 | 4.46 |
| 2025-11 | 18.34 | 0.79 | 2.36 | 5.5 | -0.55 | 4.95 |
| 2025-12 | 17.86 | 0.54 | 1.8 | 4.99 | -1.22 | 3.77 |
| 2026-01 | 19.58 | 0.54 | 1.66 | 4.13 | -0.35 | 3.78 |
| 2026-02 | 19.6 | 1.01 | 1.56 | 5.74 | 0.17 | 5.9 |
| 2026-03 | 18.0 | 1.53 | 1.72 | 6.75 | -0.67 | 6.08 |
| 2026-04 | 16.08 | 1.86 | 2.52 | 6.03 | -0.16 | 5.87 |
| 2026-05 | 16.12 | 2.02 | 3.02 | 5.22 | 0.13 | 5.29 |
| 2026-06 | 19.01 | 2.22 | 3.72 | 5.71 | -0.97 | 4.75 |
| 2026-07 | 21.01 | 2.46 | 3.07 | 6.48 | -1.72 | 4.76 |
| 2026-08 | 17.45 | 2.27 | 2.84 | 4.95 | -1.69 | 3.26 |
| 2026-09 | 18.54 | 1.71 | 2.52 | 5.44 | -0.97 | 4.46 |
| 2026-10 | 17.48 | 1.17 | 1.99 | 5.01 | -0.6 | 4.42 |
| 2026-11 | 19.12 | 0.62 | 1.77 | 3.4 | 0.35 | 3.75 |
| 2026-12 | 19.44 | 1.01 | 1.83 | -1.17 | 1.27 | 0.11 |

Model fit: daily R² 0.943, monthly error ±3.94 in sample and ±13.81 €/MWh out of sample (fit before 2026-01-01, tested after). Details: `forecast/model_v2_fit.json`.
Note: ENTSO-E solar for Italy North covers only part of the fleet (small rooftop PV shows up as lower load), so its GW look low; the model is consistent with that definition.

Current month: actual days, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON).
