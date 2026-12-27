# Context pack · Germany (DE-LU) · 2026-12-27 · daily fundamental model

Price region: **Germany** on its own. Residual load (RL) = Σ over the region (load − solar − wind − hydro − nuclear − biomass), GW: the demand left for fossil plants and imports from outside the region. Model: price = f(gas, EUA, RL, gas×RL, solar share, weekday, holiday, gas×scarcity above RL 35.5 GW), fitted daily from 2023-01 with recent days weighted more (half-life 365 days). Each future month is simulated from the same month in 2024–2026 with solar and wind scaled by capacity growth (DE-LU solar 16%/yr, wind 6%/yr). EEX forwards are only a benchmark. Your physical views shift **regional RL** against the **normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.

## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)

| Period | Model base | Opt–Cons | EEX fwd | TTF used (src) | TTF low–high | EUA | Region load | Region solar | Region wind | Region hydro | Nuclear+biomass | DE-LU load | DE-LU solar | DE-LU wind | RL | €/MWh per GW |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12 | **190.82** | 188.75–198.13 | 192.46 | 63.47 (view) | 74.5–87.5 | 80.86 | 56.72 | 1.94 | 22.67 | 2.45 | 5.28 | 56.72 | 1.94 | 22.67 | 24.72 | 4.47 |
| 2027-Q1 | **183.19** | 131.61–234.32 | 163.06 | 82.0 (user) | 62.25–99.31 | 87.17 | 57.6 | 6.56 | 21.65 | 2.75 | 5.14 | 57.6 | 6.56 | 21.65 | 22.09 | 5.39 |
| 2027-Q2 | **120.69** | 89.58–143.45 | 117.67 | 64.01 (user) | 47.54–72.96 | 87.17 | 51.67 | 17.88 | 13.6 | 3.08 | 4.78 | 51.67 | 17.88 | 13.6 | 12.68 | 3.37 |
| 2027-Q3 | **112.39** | 87.98–136.11 | 124.57 | 56.0 (user) | 47.0–64.47 | 87.17 | 50.86 | 16.49 | 14.04 | 2.92 | 4.64 | 50.86 | 16.49 | 14.04 | 13.22 | 3.0 |
| 2027-Q4 | **147.37** | 117.07–188.13 | 137.94 | 59.65 (user) | 53.63–73.32 | 87.17 | 55.65 | 4.49 | 21.74 | 2.49 | 5.18 | 55.65 | 4.49 | 21.74 | 21.8 | 3.95 |
| 2028-Q1 | **137.51** | 102.15–186.28 | 128.8 | 59.0 (user) | 51.92–76.79 | 90.51 | 57.61 | 7.6 | 22.99 | 2.75 | 5.14 | 57.61 | 7.6 | 22.99 | 19.07 | 3.7 |
| 2028-Q2 | **95.23** | 70.56–128.0 | 91.42 | 47.0 (user) | 43.36–64.13 | 90.51 | 51.67 | 20.79 | 14.44 | 3.08 | 4.78 | 51.67 | 20.79 | 14.44 | 8.88 | 2.57 |
| 2028-Q3 | **92.25** | 68.12–124.7 | 97.52 | 42.63 (user) | 39.33–58.17 | 90.51 | 50.86 | 19.17 | 14.9 | 2.92 | 4.64 | 50.86 | 19.17 | 14.9 | 9.63 | 2.39 |
| 2028-Q4 | **134.32** | 104.06–183.34 | 111.85 | 53.32 (user) | 49.19–72.75 | 90.51 | 55.65 | 5.22 | 23.07 | 2.49 | 5.18 | 55.65 | 5.22 | 23.07 | 19.38 | 3.45 |

Gas: from 2027-01 the model uses the user's own TTF forecast (`drivers/gas_input.csv`), shared with every zone.
No gas cap applies here (the Italian cap is Italy only).

## Recent actual monthly drivers (ENTSO-E via Spotrank, GW; price €/MWh)

| Month | DE-LU price | DE-LU load | DE-LU solar | DE-LU wind | DE-LU hydro | DE-LU nuclear+bio | RL |
|---|---|---|---|---|---|---|---|
| 2024-12 | 108.33 | 53.92 | 1.4 | 21.81 | 2.73 | 5.23 | 22.75 |
| 2025-01 | 114.14 | 57.85 | 2.2 | 21.23 | 2.9 | 5.05 | 26.47 |
| 2025-02 | 128.52 | 58.74 | 4.51 | 14.17 | 2.75 | 5.2 | 32.11 |
| 2025-03 | 94.62 | 55.99 | 9.35 | 11.35 | 2.52 | 4.99 | 27.77 |
| 2025-04 | 77.94 | 53.19 | 12.5 | 9.66 | 2.73 | 4.92 | 23.39 |
| 2025-05 | 67.34 | 51.27 | 13.81 | 13.11 | 2.91 | 4.75 | 16.69 |
| 2025-06 | 63.99 | 49.99 | 14.72 | 14.66 | 3.14 | 4.66 | 12.81 |
| 2025-07 | 87.79 | 51.39 | 12.26 | 10.42 | 2.98 | 4.56 | 21.17 |
| 2025-08 | 76.99 | 49.53 | 13.08 | 9.65 | 3.1 | 4.52 | 19.17 |
| 2025-09 | 83.51 | 52.18 | 8.99 | 16.91 | 2.7 | 4.52 | 19.06 |
| 2025-10 | 84.51 | 54.66 | 4.92 | 22.32 | 2.52 | 5.03 | 19.88 |
| 2025-11 | 101.88 | 57.55 | 3.09 | 17.66 | 2.45 | 5.21 | 29.15 |
| 2025-12 | 93.46 | 57.48 | 2.04 | 21.45 | 2.35 | 5.21 | 26.43 |
| 2026-01 | 110.09 | 60.57 | 2.21 | 22.59 | 2.26 | 5.18 | 28.34 |
| 2026-02 | 96.58 | 61.0 | 3.79 | 22.16 | 2.4 | 5.17 | 27.48 |
| 2026-03 | 99.25 | 55.64 | 9.88 | 15.45 | 2.7 | 4.98 | 22.63 |
| 2026-04 | 78.52 | 53.58 | 14.04 | 13.52 | 2.76 | 4.99 | 18.27 |
| 2026-05 | 97.54 | 50.41 | 15.61 | 9.48 | 2.8 | 4.75 | 17.77 |
| 2026-06 | 109.52 | 51.86 | 16.26 | 10.97 | 3.08 | 4.31 | 17.23 |
| 2026-07 | 105.45 | 51.62 | 16.26 | 13.63 | 2.67 | 4.61 | 14.45 |
| 2026-08 | 126.89 | 49.01 | 14.41 | 12.68 | 2.39 | 4.55 | 14.98 |
| 2026-09 | 144.82 | 51.31 | 11.97 | 16.04 | 2.17 | 4.71 | 16.43 |
| 2026-10 | 169.48 | 53.1 | 6.91 | 19.48 | 2.14 | 4.99 | 19.58 |
| 2026-11 | 238.87 | 57.9 | 3.33 | 18.56 | 2.17 | 5.25 | 28.59 |
| 2026-12 | 212.59 | 58.69 | 1.46 | 20.23 | 2.22 | 5.44 | 29.89 |

Model fit: daily R² 0.834; monthly error ±8.21 €/MWh over the last 12 full months (in sample) and ±32.83 out of sample on 2026 (fit before 2026-01-01). Out-of-sample months: 2026-01 110.09/109.04, 2026-02 96.58/96.76, 2026-03 99.25/98.4, 2026-04 78.52/82.87, 2026-05 97.54/84.41, 2026-06 109.52/84.25, 2026-07 105.45/85.1, 2026-08 126.89/92.4, 2026-09 144.82/110.02, 2026-10 169.48/130.47, 2026-11 238.87/171.86, 2026-12 217.83/160.61 (actual/model).
Load is ENTSO-E's day-ahead load forecast (actual load is not in Spotrank); solar is grid-visible ENTSO-E generation.

Current month: actual days, ENTSO-E day-ahead for tomorrow, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON).
