# Context pack · Czechia (CZ) · 2026-12-08 · daily fundamental model

Price region: **Czechia + Germany** (CZ is coupled to DE-LU most hours, so the price follows the region's supply and demand). Residual load (RL) = Σ over both countries (load − solar − wind − hydro − nuclear − biomass), GW: the demand left for fossil plants and imports from outside the region. Model: price = f(gas, EUA, RL, gas×RL, solar share, weekday, holiday, gas×scarcity above RL 38.6 GW), fitted daily from 2023-01 with recent days weighted more (half-life 365 days). Each future month is simulated from the same month in 2024–2026 with solar and wind scaled by capacity growth (CZ solar 20%/yr, wind 6%/yr, DE-LU solar 16%/yr, wind 6%/yr). EEX forwards are only a benchmark. Your physical views shift **regional RL** against the **normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.

## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)

| Period | Model base | Opt–Cons | EEX fwd | TTF used (src) | TTF low–high | EUA | Region load | Region solar | Region wind | Region hydro | Nuclear+biomass | CZ load | CZ solar | CZ wind | RL | €/MWh per GW |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12 | **230.23** | 214.28–252.21 | None | 76.56 (view) | 74.5–87.5 | 84.19 | 63.26 | 2.28 | 23.75 | 2.92 | 9.47 | 7.57 | 0.16 | 0.09 | 24.84 | 3.82 |
| 2027-Q1 | **194.87** | 151.13–234.35 | None | 82.0 (user) | 62.25–99.31 | 87.17 | 65.56 | 7.02 | 21.76 | 3.16 | 9.13 | 7.96 | 0.47 | 0.1 | 24.49 | 4.26 |
| 2027-Q2 | **127.58** | 92.22–156.34 | None | 64.01 (user) | 47.54–72.96 | 87.17 | 58.31 | 19.0 | 13.67 | 3.4 | 8.57 | 6.64 | 1.12 | 0.07 | 13.67 | 2.26 |
| 2027-Q3 | **117.85** | 87.09–147.57 | None | 56.0 (user) | 47.0–64.47 | 87.17 | 57.2 | 17.57 | 14.1 | 3.21 | 8.57 | 6.34 | 1.08 | 0.07 | 13.75 | 1.98 |
| 2027-Q4 | **155.51** | 123.9–195.11 | None | 59.65 (user) | 53.63–73.32 | 87.17 | 62.78 | 4.92 | 22.19 | 2.86 | 9.14 | 7.48 | 0.35 | 0.11 | 23.67 | 3.02 |
| 2028-Q1 | **151.79** | 117.55–196.79 | None | 59.0 (user) | 51.92–76.79 | 90.51 | 65.57 | 8.16 | 23.1 | 3.16 | 9.13 | 7.96 | 0.56 | 0.11 | 22.02 | 2.84 |
| 2028-Q2 | **100.79** | 69.46–139.96 | None | 47.0 (user) | 43.36–64.13 | 90.51 | 58.31 | 22.14 | 14.51 | 3.4 | 8.57 | 6.64 | 1.35 | 0.07 | 9.71 | 1.68 |
| 2028-Q3 | **96.81** | 65.16–135.57 | None | 42.63 (user) | 39.33–58.17 | 90.51 | 57.2 | 20.46 | 14.97 | 3.21 | 8.57 | 6.34 | 1.29 | 0.08 | 9.98 | 1.53 |
| 2028-Q4 | **143.28** | 110.06–192.93 | None | 53.32 (user) | 49.19–72.75 | 90.51 | 62.78 | 5.73 | 23.56 | 2.86 | 9.14 | 7.48 | 0.42 | 0.11 | 21.5 | 2.59 |

Gas: from 2027-01 the model uses the user's own TTF forecast (`drivers/gas_input.csv`), shared with every zone.
No gas cap applies here (the Italian cap is Italy only).

## Recent actual monthly drivers (ENTSO-E via Spotrank, GW; price €/MWh)

| Month | CZ price | CZ load | CZ solar | CZ wind | CZ hydro | CZ nuclear+bio | DE-LU load | DE-LU solar | DE-LU wind | DE-LU hydro | DE-LU nuclear+bio | RL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-12 | 132.41 | 7.48 | 0.12 | 0.08 | 0.46 | 4.22 | 53.92 | 1.4 | 21.81 | 2.73 | 5.23 | 25.36 |
| 2025-01 | 128.39 | 8.13 | 0.14 | 0.1 | 0.38 | 4.04 | 57.85 | 2.2 | 21.23 | 2.9 | 5.05 | 29.94 |
| 2025-02 | 132.64 | 8.38 | 0.38 | 0.05 | 0.37 | 4.13 | 58.74 | 4.51 | 14.17 | 2.75 | 5.2 | 35.55 |
| 2025-03 | 99.79 | 7.53 | 0.61 | 0.05 | 0.33 | 4.12 | 55.99 | 9.35 | 11.35 | 2.52 | 4.99 | 30.18 |
| 2025-04 | 79.65 | 6.87 | 0.75 | 0.06 | 0.33 | 3.94 | 53.19 | 12.5 | 9.66 | 2.73 | 4.92 | 25.18 |
| 2025-05 | 73.15 | 6.52 | 0.79 | 0.05 | 0.28 | 4.1 | 51.27 | 13.81 | 13.11 | 2.91 | 4.75 | 17.99 |
| 2025-06 | 77.05 | 6.54 | 0.91 | 0.06 | 0.27 | 3.57 | 49.99 | 14.72 | 14.66 | 3.14 | 4.66 | 14.55 |
| 2025-07 | 90.32 | 6.29 | 0.75 | 0.04 | 0.25 | 3.49 | 51.39 | 12.26 | 10.42 | 2.98 | 4.56 | 22.93 |
| 2025-08 | 77.05 | 6.26 | 0.84 | 0.04 | 0.29 | 4.49 | 49.53 | 13.08 | 9.65 | 3.1 | 4.52 | 19.78 |
| 2025-09 | 92.22 | 6.56 | 0.59 | 0.07 | 0.24 | 4.09 | 52.18 | 8.99 | 16.91 | 2.7 | 4.52 | 20.62 |
| 2025-10 | 95.69 | 7.14 | 0.36 | 0.11 | 0.29 | 4.12 | 54.66 | 4.92 | 22.32 | 2.52 | 5.03 | 22.14 |
| 2025-11 | 111.5 | 7.81 | 0.22 | 0.1 | 0.32 | 4.57 | 57.55 | 3.09 | 17.66 | 2.45 | 5.21 | 31.76 |
| 2025-12 | 107.02 | 7.65 | 0.11 | 0.09 | 0.3 | 4.27 | 57.48 | 2.04 | 21.45 | 2.35 | 5.21 | 29.3 |
| 2026-01 | 130.92 | 8.75 | 0.14 | 0.1 | 0.27 | 4.11 | 60.57 | 2.21 | 22.59 | 2.26 | 5.18 | 32.48 |
| 2026-02 | 107.4 | 8.38 | 0.24 | 0.08 | 0.31 | 3.8 | 61.0 | 3.79 | 22.16 | 2.4 | 5.17 | 31.41 |
| 2026-03 | 109.88 | 7.58 | 0.62 | 0.08 | 0.4 | 3.58 | 55.64 | 9.88 | 15.45 | 2.7 | 4.98 | 25.53 |
| 2026-04 | 81.82 | 7.12 | 0.85 | 0.09 | 0.38 | 3.97 | 53.58 | 14.04 | 13.52 | 2.76 | 4.99 | 20.1 |
| 2026-05 | 97.88 | 6.6 | 0.94 | 0.06 | 0.29 | 4.07 | 50.41 | 15.61 | 9.48 | 2.8 | 4.75 | 18.99 |
| 2026-06 | 108.11 | 6.71 | 0.94 | 0.06 | 0.26 | 4.08 | 51.86 | 16.26 | 10.97 | 3.08 | 4.31 | 18.6 |
| 2026-07 | 109.93 | 6.34 | 0.95 | 0.08 | 0.29 | 4.25 | 51.62 | 16.26 | 13.63 | 2.67 | 4.61 | 15.21 |
| 2026-08 | 138.21 | 6.38 | 0.91 | 0.07 | 0.3 | 3.61 | 49.01 | 14.41 | 12.68 | 2.39 | 4.55 | 16.46 |
| 2026-09 | 150.12 | 6.66 | 0.74 | 0.08 | 0.29 | 4.14 | 51.31 | 11.97 | 16.04 | 2.17 | 4.71 | 17.84 |
| 2026-10 | 181.09 | 7.08 | 0.5 | 0.09 | 0.24 | 4.01 | 53.1 | 6.91 | 19.48 | 2.14 | 4.99 | 21.82 |
| 2026-11 | 252.64 | 8.02 | 0.22 | 0.11 | 0.24 | 3.47 | 57.9 | 3.33 | 18.56 | 2.17 | 5.25 | 32.58 |
| 2026-12 | 362.66 | 9.09 | 0.08 | 0.05 | 0.24 | 3.52 | 61.33 | 1.75 | 8.81 | 2.55 | 5.52 | 47.12 |

Model fit: daily R² 0.794; monthly error ±8.48 €/MWh over the last 12 full months (in sample) and ±24.46 out of sample on 2026 (fit before 2026-01-01). Out-of-sample months: 2026-01 130.92/118.59, 2026-02 107.4/105.81, 2026-03 109.88/108.9, 2026-04 81.82/94.23, 2026-05 97.88/93.61, 2026-06 108.11/93.96, 2026-07 109.93/103.09, 2026-08 138.21/116.78, 2026-09 150.12/141.34, 2026-10 181.09/163.26, 2026-11 252.64/180.84 (actual/model).
Load is ENTSO-E's day-ahead load forecast (actual load is not in Spotrank); solar is grid-visible ENTSO-E generation.

Current month: actual days, ENTSO-E day-ahead for tomorrow, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON).
