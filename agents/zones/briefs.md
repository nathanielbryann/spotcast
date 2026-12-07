# Driver briefs · Czechia and Greece

## hydro · Hydro
Kind `physical` (GW of regional RL; less hydro = positive). Title "Hydro".
- CZ region: Czech hydro is small (Vltava cascade, pumped storage Dlouhé Stráně); German run-of-river (Rhine, Danube, Alpine
  rivers) and pumped storage matter more. Judge river flows and reservoir levels vs normal (ČHMÚ, German hydrology, ENTSO-E
  reservoir filling), and the spring 2027 melt.
- GR region: Greek reservoirs (PPC: Achelous, Aliakmon, Nestos) and Bulgarian hydro (NEK) are seasonal and rainfall-driven;
  drought years (2024–2025) cut output. Check reservoir levels and rainfall anomalies (ADMIE/IPTO data, HEnEx, ESO, NOA/meteo.gr,
  European Drought Observatory).
- Most of the range sits in spring (Q2); beyond 2027 approach climatology, base 0.
- Rating: water availability vs normal for each zone's region.

## weather · Weather & renewables
Kind `physical`. Title "Weather & renewables".
- Temperature outlook beyond the 16-day forecast (ECMWF extended/seasonal, Copernicus C3S) for the rest of winter 2026/27 and
  summer 2027: heating demand in Germany/Czechia; cooling demand in Greece/Bulgaria.
- Wind: German wind is the biggest swing factor for the CZ price (winter 2026/27 "Dunkelflaute" risk); seasonal wind outlooks.
- Solar build-out vs the model's growth assumption (context pack: capacity growth by country, from ENTSO-E capacity 2024→2026,
  capped at 20%/yr). Germany (Bundesnetzagentur Marktstammdatenregister), Czechia (ERÚ, Solární asociace), Greece (HELAPCO,
  RAAEY), Bulgaria (ESO). Greek solar curtailment matters for spring/summer.
- Rating: weather and renewables pressure on each zone's prices vs a normal year.

## supply · Nuclear & supply
Kind `physical`. Title "Nuclear & supply".
- CZ region: Czech nuclear (Dukovany 4 units, Temelín 2 units: ČEZ outage schedule, REMIT/UMM on EEX Transparency), Czech lignite
  fleet and closures (Počerady, Chvaletice, Ledvice), German coal/lignite closures and reserve rules, new German gas plants
  (Kraftwerksstrategie), German plant availability this winter.
- GR region: Greek lignite phase-out schedule (PPC), new CCGTs (e.g. Mytilineos/Metlen, PPC Ptolemaida V conversion), Bulgarian
  Kozloduy units 5–6 availability and outage plans, Bulgarian coal (Maritsa East).
- Express outages and closures as GW of RL (lost non-fossil generation = positive; extra must-run = negative); fossil plant
  availability that tightens the merit order can go in as a small €/MWh adder if it is not a quantity of energy.
- Rating: supply-side pressure on each zone's prices.

## flows · Cross-border flows
Kind `physical`. Title "Cross-border flows".
- The model leaves imports from **outside** the region out of RL, so judge whether net imports into the region will be higher
  (negative RL shift) or lower (positive) than in the 2024–2026 normal.
- CZ region (CZ+DE): imports from France (nuclear availability), Nordics, Netherlands, Poland, Austria/Switzerland; flow-based
  capacity (JAO, Core region), new lines and grid congestion; Czech exports to Austria/Slovakia/Hungary.
- GR region (GR+BG): imports from Romania, Türkiye, North Macedonia, Albania, Italy (GR–IT cable, ~0.5 GW), new interconnectors
  (e.g. GR–Cyprus GSI, Bulgaria–Romania upgrades), SEE price coupling, Ukraine/Moldova demand pulling power north-east.
- Rating: flow pressure on each zone's prices.

## demand · Demand & policy
Kind `physical` (GW) and optional `adder_*` (€/MWh). Title "Demand & policy".
- Structural demand: German and Czech industry (chemicals, steel), heat pumps and EVs; Greek and Bulgarian demand growth, data
  centres, desalination, tourism season.
- Policy and market rules: German grid-fee subsidies or industrial power price, capacity mechanisms, Czech energy price
  measures, Greek interventions (windfall levies, retail support, the Greek "mechanism" for wholesale caps), SEE market
  coupling changes, 15-minute products.
- Rating: demand and policy pressure on each zone's prices.

## stats · Statistician
Kind `physical` with **adders only** (€/MWh bias corrections); leave `rl_*` out. Title "Statistician".
- Read `forecast/zones/<Z>/fit.json` (coefficients, out-of-sample 2026 months, recent in-sample months) and the context packs.
  Use Python on `data/history_monthly.csv` and the model's daily inputs if useful (`python3 -c "import sys; sys.path.insert(0,
  'scripts'); import model_zone as mz; ..."` with `SPOTRANK_DATA_DIR=/home/claude/nathanielbryann/spotrank/site/data`).
- Is there a consistent bias by season (same sign across months)? Only then an `adder_base`; otherwise 0. The model under-predicted
  the late-2026 high-gas months out of sample; check whether the recency-weighted in-sample fit still leaves a bias.
- Are 2024–2026 a fair normal for each period? Is the scarcity term reasonable?
- `adder_low`/`adder_high` = the model's own monthly uncertainty (about ±1 monthly error).
- Rating: seasonal pressure on each zone's prices over the next 6–12 months vs the annual average. No web needed.

## market · Market & positioning
Kind `context` (no periods; never moves the base). Title "Market & positioning".
- Compare the model base with the EEX forward per period for each zone (context packs; `data/forwards/settlements_*.csv` for
  history: markets `CZ`, `GR`, `DE`). Explain the gaps (the user's gas forecast vs the TTF forward, model bias, liquidity).
- EEX Czech and Greek futures are thinly traded: say how much weight the curve deserves (e.g. the Greek Cal-28 vs quarters is
  inconsistent, implying a Q4-28 near 66 €/MWh). For CZ, compare with German futures (CZ–DE spread).
- Rating: market sentiment for each zone over the next 6–12 months (1 = pricing strong upside, 5 = strong downside).
- Add a key point per year with "model − forward" in €/MWh and a one-line explanation. Leave `periods` out.
