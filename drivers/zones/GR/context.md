# Context pack · Greece (GR) · 2027-01-01 · daily fundamental model

Price region: **Greece + Bulgaria** (GR is coupled to BG most hours, so the price follows the region's supply and demand). Residual load (RL) = Σ over the region (load − solar − wind − hydro − nuclear − biomass), GW: the demand left for fossil plants and imports from outside the region. Model: price = f(gas, EUA, RL, gas×RL, solar share, weekday, holiday, gas×scarcity above RL 6.2 GW), fitted daily from 2023-01 with recent days weighted more (half-life 365 days). Each future month is simulated from the same month in 2024–2026 with solar and wind scaled by capacity growth (GR solar 20%/yr, wind 4%/yr, BG solar 20%/yr, wind 0%/yr). EEX forwards are only a benchmark. Your physical views shift **regional RL** against the **normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.

## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)

| Period | Model base | Opt–Cons | EEX fwd | TTF used (src) | TTF low–high | EUA | Region load | Region solar | Region wind | Region hydro | Nuclear+biomass | GR load | GR solar | GR wind | RL | €/MWh per GW |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2027-01 | **179.32** | 143.06–222.11 | 194.94 | 87.0 (user) | 70.0–105.0 | 80.86 | 11.53 | 1.65 | 2.04 | 0.97 | 1.99 | 5.97 | 1.16 | 1.82 | 5.08 | 34.95 |
| 2027-Q2 | **114.14** | 92.14–132.04 | 110.82 | 64.01 (user) | 47.54–72.96 | 87.17 | 9.0 | 3.42 | 1.32 | 1.02 | 1.5 | 5.35 | 2.17 | 1.2 | 1.95 | 21.88 |
| 2027-Q3 | **116.74** | 98.41–139.0 | 125.2 | 56.0 (user) | 47.0–64.47 | 87.17 | 10.5 | 4.23 | 1.43 | 0.83 | 1.84 | 6.7 | 2.74 | 1.31 | 2.47 | 19.42 |
| 2027-Q4 | **153.06** | 133.02–183.64 | 136.75 | 59.65 (user) | 53.63–73.32 | 87.17 | 10.22 | 2.28 | 1.79 | 0.64 | 1.54 | 5.49 | 1.51 | 1.58 | 4.14 | 22.64 |
| 2028-Q1 | **145.23** | 121.4–178.98 | 147.14 | 59.0 (user) | 51.92–76.79 | 90.51 | 10.82 | 2.58 | 1.81 | 1.04 | 2.0 | 5.71 | 1.79 | 1.61 | 3.64 | 21.97 |
| 2028-Q2 | **95.74** | 80.02–117.2 | 98.67 | 47.0 (user) | 43.36–64.13 | 90.51 | 9.0 | 4.1 | 1.36 | 1.02 | 1.5 | 5.35 | 2.61 | 1.24 | 1.36 | 15.26 |
| 2028-Q3 | **98.2** | 82.2–122.05 | 108.33 | 42.63 (user) | 39.33–58.17 | 90.51 | 10.5 | 5.08 | 1.48 | 0.83 | 1.84 | 6.7 | 3.29 | 1.37 | 1.78 | 14.28 |
| 2028-Q4 | **141.53** | 122.11–177.34 | 73.09 | 53.32 (user) | 49.19–72.75 | 90.51 | 10.22 | 2.73 | 1.85 | 0.64 | 1.54 | 5.49 | 1.8 | 1.65 | 3.77 | 19.66 |

Gas: from 2027-01 the model uses the user's own TTF forecast (`drivers/gas_input.csv`), shared with every zone.
No gas cap applies here (the Italian cap is Italy only).

## Recent actual monthly drivers (ENTSO-E via Spotrank, GW; price €/MWh)

| Month | GR price | GR load | GR solar | GR wind | GR hydro | GR nuclear+bio | BG load | BG solar | BG wind | BG hydro | BG nuclear+bio | RL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-12 | 129.84 | 5.72 | 0.8 | 1.48 | 0.3 | 0.0 | 5.21 | 0.24 | 0.22 | 0.14 | 2.0 | 5.75 |
| 2025-01 | 135.13 | 5.84 | 0.93 | 1.13 | 0.36 | 0.0 | 5.49 | 0.4 | 0.17 | 0.23 | 2.0 | 6.12 |
| 2025-02 | 154.09 | 6.27 | 1.02 | 1.18 | 0.32 | 0.0 | 5.9 | 0.52 | 0.22 | 0.32 | 2.0 | 6.6 |
| 2025-03 | 105.9 | 5.26 | 1.42 | 1.38 | 0.26 | 0.0 | 4.29 | 0.64 | 0.16 | 0.23 | 2.0 | 3.47 |
| 2025-04 | 89.05 | 4.99 | 1.23 | 0.96 | 0.27 | 0.0 | 3.98 | 0.72 | 0.13 | 0.38 | 1.98 | 3.31 |
| 2025-05 | 81.94 | 4.82 | 1.34 | 1.01 | 0.35 | 0.0 | 3.39 | 0.81 | 0.11 | 0.46 | 1.09 | 3.03 |
| 2025-06 | 85.42 | 6.21 | 1.73 | 1.09 | 0.5 | 0.0 | 3.57 | 1.11 | 0.1 | 0.39 | 1.53 | 3.33 |
| 2025-07 | 100.57 | 7.66 | 2.01 | 1.17 | 0.56 | 0.0 | 3.95 | 1.24 | 0.1 | 0.34 | 1.47 | 4.72 |
| 2025-08 | 73.15 | 6.34 | 1.79 | 1.56 | 0.45 | 0.0 | 3.74 | 0.96 | 0.1 | 0.33 | 1.77 | 3.12 |
| 2025-09 | 92.77 | 5.78 | 1.6 | 1.22 | 0.4 | 0.0 | 3.58 | 0.87 | 0.12 | 0.15 | 1.94 | 3.07 |
| 2025-10 | 112.32 | 5.13 | 1.06 | 0.99 | 0.33 | 0.0 | 4.3 | 0.58 | 0.15 | 0.23 | 1.75 | 4.34 |
| 2025-11 | 106.45 | 5.15 | 0.82 | 1.58 | 0.4 | 0.0 | 4.42 | 0.42 | 0.19 | 0.36 | 1.01 | 4.79 |
| 2025-12 | 110.03 | 5.68 | 0.78 | 1.13 | 0.49 | 0.0 | 5.12 | 0.42 | 0.19 | 0.46 | 1.7 | 5.62 |
| 2026-01 | 108.67 | 6.17 | 0.74 | 2.12 | 1.0 | 0.0 | 5.81 | 0.39 | 0.23 | 0.57 | 1.82 | 5.11 |
| 2026-02 | 78.35 | 5.77 | 0.97 | 1.67 | 1.62 | 0.0 | 5.53 | 0.43 | 0.21 | 0.8 | 1.91 | 3.69 |
| 2026-03 | 94.98 | 5.67 | 1.35 | 1.48 | 0.95 | 0.0 | 4.77 | 0.73 | 0.15 | 0.64 | 1.83 | 3.32 |
| 2026-04 | 88.72 | 5.02 | 1.24 | 1.12 | 0.47 | 0.0 | 4.13 | 0.82 | 0.12 | 0.66 | 1.94 | 2.79 |
| 2026-05 | 88.98 | 4.96 | 1.69 | 1.23 | 0.64 | 0.0 | 3.62 | 1.1 | 0.15 | 0.69 | 1.18 | 1.91 |
| 2026-06 | 92.93 | 6.0 | 2.02 | 1.31 | 0.59 | 0.0 | 3.5 | 1.29 | 0.06 | 0.77 | 1.42 | 2.03 |
| 2026-07 | 109.95 | 7.17 | 2.37 | 1.09 | 0.62 | 0.0 | 3.82 | 1.37 | 0.1 | 0.42 | 1.91 | 3.11 |
| 2026-08 | 133.41 | 6.94 | 2.29 | 1.47 | 0.67 | 0.0 | 3.92 | 1.57 | 0.11 | 0.32 | 1.87 | 2.58 |
| 2026-09 | 156.31 | 5.92 | 1.91 | 1.35 | 0.48 | 0.0 | 3.71 | 1.29 | 0.14 | 0.25 | 1.84 | 2.37 |
| 2026-10 | 197.03 | 5.14 | 1.41 | 1.35 | 0.48 | 0.0 | 4.08 | 0.98 | 0.2 | 0.25 | 1.12 | 3.43 |
| 2026-11 | 228.17 | 5.44 | 0.9 | 2.03 | 0.34 | 0.0 | 4.82 | 0.63 | 0.28 | 0.4 | 1.4 | 4.29 |
| 2026-12 | 238.7 | 6.53 | 1.13 | 1.88 | 0.4 | 0.0 | 5.95 | 0.58 | 0.26 | 0.41 | 1.96 | 5.91 |

Model fit: daily R² 0.773; monthly error ±10.55 €/MWh over the last 12 full months (in sample) and ±24.27 out of sample on 2026 (fit before 2026-01-01). Out-of-sample months: 2026-01 108.67/117.42, 2026-02 78.35/90.24, 2026-03 94.77/109.38, 2026-04 88.72/97.68, 2026-05 89.12/92.03, 2026-06 92.93/95.24, 2026-07 109.95/122.4, 2026-08 133.41/124.27, 2026-09 156.31/138.5, 2026-10 197.03/169.44, 2026-11 228.17/182.35, 2026-12 241.73/185.8 (actual/model).
Load is ENTSO-E's day-ahead load forecast (actual load is not in Spotrank); solar is grid-visible ENTSO-E generation.

Current month: actual days, ENTSO-E day-ahead for tomorrow, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON).
