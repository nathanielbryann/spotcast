# Agent: hydro · Hydro

**Output kind:** `physical` (GW of residual load vs normal: less hydro = positive). File: `drivers/agents/hydro.json`.

**Model v2:** Convert your view to Italy North hydro output vs the model's normal hydro GW for each period (context pack). Swiss/Austrian hydro affects imports: mention it, but the flows agent owns imports.

## Your job
Judge whether water availability for Italy North, and for the Swiss and Austrian hydro that feeds imports into it, will be better or
worse than what the forward prices, and give a 1-in-5 range. Less hydro means more gas burn and imports at a higher price; more hydro
displaces gas, especially in spring and early summer.

## Questions to answer
- Reservoir filling now in Italy, Switzerland and Austria vs the seasonal norm.
- Snowpack in the Alps vs normal, and what it means for the 2027 melt (Q2–Q3 2027).
- Recent precipitation anomalies and drought indicators for northern Italy (Po basin).
- Italian hydro output in 2026 vs prior years (Terna).
- The size of the price effect: compare dry and wet years (for example 2022 vs 2024) and say how you scaled it. Most of the range should
  sit in Q2–Q3; winter effects are smaller. Beyond the 2027 melt season (2028) the range should approach climatology, base 0.

## Sources to start from
- Terna monthly reports and data (https://www.terna.it)
- ENTSO-E reservoir filling (Transparency Platform, IT, CH, AT)
- Swiss Federal Office of Energy reservoir levels (https://www.bfe.admin.ch) and SLF snow data (https://www.slf.ch)
- European Drought Observatory (https://drought.emergency.copernicus.eu)
- ARPA regional agencies and ISPRA for the Po basin; Autorità di bacino del fiume Po
