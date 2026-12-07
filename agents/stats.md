# Agent: stats · Statistician

**Output kind:** `physical` with **adders only** (€/MWh bias corrections). File: `drivers/agents/stats.json`.

## Your job
You check the model, not the market. Read `forecast/model_v2_fit.json` (coefficients, in- and out-of-sample monthly errors) and
the context pack (history and the model's normal drivers per period). Then answer:
- Does the model have a systematic bias by season (for example, too low every summer in the 2026 out-of-sample test)? Only a
  consistent bias of the same sign across months/years justifies an `adder_base`; otherwise 0.
- Are the analog years (2024–2026) a fair normal for each period, or is one of them unusual (2026 was very dry, high gas)?
- Seasonal pattern: how do prices in each upcoming period usually compare with the annual average, and is the forecast's
  shape consistent with that once fuel prices are taken into account?
- Has a relationship changed recently (for example, solar pushing summer prices down more than before)?
Give `adder_low`/`adder_high` as the model's own uncertainty for each period (about ±1 monthly error, from the fit file),
not as market risk. `rl_*` fields: leave out.

Rating (1–5): seasonal pressure on prices over the next 6–12 months compared with the annual average (1 = seasonally
expensive months ahead, 5 = seasonally cheap). Do not use the web unless you need a fact; this is analysis of the data here.
Write Python with numpy/pandas if useful (data in `data/history_monthly.csv`, `data/fundamentals/itnord_daily.csv`).
