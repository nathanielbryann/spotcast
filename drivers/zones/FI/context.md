# Context pack · Finland (FI) · 2026-12-22 · daily fundamental model

Price region: **Finland** on its own. Residual load (RL) = Σ over the region (load − solar − wind − hydro − nuclear − biomass), GW: the demand left for fossil plants and imports from outside the region. Model: price = f(gas, EUA, RL, gas×RL, solar share, weekday, holiday, gas×scarcity above RL 3.1 GW, scarcity above RL 3.1 GW not tied to gas, surplus below RL -0.3 GW), fitted daily from 2023-01 with recent days weighted more (half-life 365 days). Each future month is simulated from the same month in 2024–2026 with solar and wind scaled by capacity growth (FI solar 20%/yr, wind 19%/yr). EEX forwards are only a benchmark. Your physical views shift **regional RL** against the **normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.

## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)

| Period | Model base | Opt–Cons | EEX fwd | TTF used (src) | TTF low–high | EUA | Region load | Region solar | Region wind | Region hydro | Nuclear+biomass | FI load | FI solar | FI wind | RL | €/MWh per GW |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12 | **64.75** | 59.31–73.38 | 82.19 | 67.95 (view) | 74.5–87.5 | 80.86 | 11.03 | 0.01 | 4.23 | 1.54 | 5.08 | 11.03 | 0.01 | 4.23 | -0.02 | 18.22 |
| 2027-Q1 | **87.31** | 58.74–128.18 | 97.33 | 82.0 (user) | 62.25–99.31 | 87.17 | 11.48 | 0.07 | 3.79 | 1.52 | 5.0 | 11.48 | 0.07 | 3.79 | 1.75 | 20.64 |
| 2027-Q2 | **47.65** | 25.2–74.36 | 49.18 | 64.01 (user) | 47.54–72.96 | 87.17 | 8.7 | 0.41 | 2.58 | 1.57 | 3.94 | 8.7 | 0.41 | 2.58 | 0.61 | 22.62 |
| 2027-Q3 | **45.31** | 22.68–71.91 | 37.29 | 56.0 (user) | 47.0–64.47 | 87.17 | 8.24 | 0.37 | 2.55 | 1.27 | 4.33 | 8.24 | 0.37 | 2.55 | 0.51 | 22.71 |
| 2027-Q4 | **57.95** | 27.79–91.31 | 64.82 | 59.65 (user) | 53.63–73.32 | 87.17 | 10.23 | 0.05 | 4.83 | 1.55 | 4.62 | 10.23 | 0.05 | 4.83 | 0.49 | 18.62 |
| 2028-Q1 | **88.5** | 56.16–128.15 | 84.34 | 59.0 (user) | 51.92–76.79 | 90.51 | 11.48 | 0.09 | 4.5 | 1.52 | 5.01 | 11.48 | 0.09 | 4.5 | 1.77 | 19.46 |
| 2028-Q2 | **59.21** | 29.35–89.12 | 44.2 | 47.0 (user) | 43.36–64.13 | 90.51 | 8.7 | 0.5 | 3.06 | 1.57 | 3.94 | 8.7 | 0.5 | 3.06 | 1.19 | 23.02 |
| 2028-Q3 | **45.82** | 18.75–74.68 | 36.33 | 42.63 (user) | 39.33–58.17 | 90.51 | 8.24 | 0.45 | 3.02 | 1.27 | 4.33 | 8.24 | 0.45 | 3.02 | 0.46 | 21.26 |
| 2028-Q4 | **59.45** | 25.24–93.34 | 56.36 | 53.32 (user) | 49.19–72.75 | 90.51 | 10.23 | 0.05 | 5.74 | 1.55 | 4.62 | 10.23 | 0.05 | 5.74 | 0.27 | 16.88 |

Gas: from 2027-01 the model uses the user's own TTF forecast (`drivers/gas_input.csv`), shared with every zone.
No gas cap applies here (the Italian cap is Italy only).

## Recent actual monthly drivers (ENTSO-E via Spotrank, GW; price €/MWh)

| Month | FI price | FI load | FI solar | FI wind | FI hydro | FI nuclear+bio | RL |
|---|---|---|---|---|---|---|---|
| 2024-12 | 38.81 | 10.69 | 0.0 | 3.62 | 1.37 | 5.22 | 0.46 |
| 2025-01 | 52.82 | 11.15 | 0.01 | 2.87 | 1.58 | 5.45 | 1.25 |
| 2025-02 | 47.29 | 11.4 | 0.04 | 3.03 | 1.42 | 5.45 | 1.47 |
| 2025-03 | 47.54 | 10.52 | 0.12 | 3.12 | 1.33 | 3.89 | 2.06 |
| 2025-04 | 47.75 | 9.58 | 0.21 | 2.36 | 1.53 | 3.44 | 2.05 |
| 2025-05 | 18.14 | 8.92 | 0.28 | 2.05 | 1.52 | 4.13 | 0.93 |
| 2025-06 | 18.58 | 8.13 | 0.3 | 1.62 | 1.56 | 3.99 | 0.66 |
| 2025-07 | 24.16 | 8.08 | 0.34 | 1.19 | 1.18 | 4.89 | 0.49 |
| 2025-08 | 55.34 | 8.4 | 0.25 | 1.68 | 0.93 | 4.65 | 0.9 |
| 2025-09 | 41.72 | 8.4 | 0.16 | 2.39 | 1.04 | 4.1 | 0.71 |
| 2025-10 | 49.0 | 9.35 | 0.06 | 3.08 | 1.3 | 4.83 | 0.08 |
| 2025-11 | 47.94 | 10.45 | 0.02 | 2.95 | 1.46 | 5.24 | 0.79 |
| 2025-12 | 36.03 | 11.0 | 0.0 | 3.16 | 1.55 | 5.04 | 1.25 |
| 2026-01 | 117.27 | 12.82 | 0.01 | 2.15 | 1.76 | 5.76 | 3.14 |
| 2026-02 | 137.16 | 12.96 | 0.05 | 1.8 | 1.68 | 5.94 | 3.5 |
| 2026-03 | 27.77 | 10.95 | 0.12 | 3.95 | 1.1 | 5.21 | 0.58 |
| 2026-04 | 49.46 | 9.9 | 0.27 | 2.22 | 1.3 | 4.65 | 1.47 |
| 2026-05 | 52.93 | 8.72 | 0.35 | 2.14 | 1.27 | 4.24 | 0.7 |
| 2026-06 | 45.27 | 8.32 | 0.41 | 1.81 | 1.36 | 4.46 | 0.29 |
| 2026-07 | 15.37 | 8.35 | 0.39 | 1.42 | 1.04 | 4.84 | 0.65 |
| 2026-08 | 41.3 | 8.63 | 0.34 | 2.04 | 1.52 | 4.23 | 0.49 |
| 2026-09 | 56.98 | 8.54 | 0.22 | 2.33 | 1.79 | 3.17 | 1.02 |
| 2026-10 | 38.05 | 9.52 | 0.09 | 3.8 | 1.93 | 2.89 | 0.8 |
| 2026-11 | 82.43 | 10.84 | 0.02 | 4.21 | 1.83 | 4.03 | 0.75 |
| 2026-12 | 74.16 | 11.61 | 0.01 | 3.62 | 1.78 | 4.91 | 1.31 |

Model fit: daily R² 0.472; monthly error ±17.06 €/MWh over the last 12 full months (in sample) and ±21.46 out of sample on 2026 (fit before 2026-01-01). Out-of-sample months: 2026-01 117.27/92.22, 2026-02 137.16/93.55, 2026-03 27.77/37.05, 2026-04 49.46/51.2, 2026-05 52.93/31.95, 2026-06 45.27/25.3, 2026-07 15.37/34.71, 2026-08 41.3/32.79, 2026-09 56.99/50.48, 2026-10 38.05/49.77, 2026-11 82.43/51.07 (actual/model).
Load is ENTSO-E's day-ahead load forecast (actual load is not in Spotrank); solar is grid-visible ENTSO-E generation.

Current month: actual days, ENTSO-E day-ahead for tomorrow, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON).
