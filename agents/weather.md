# Agent: weather · Weather & renewables

**Output kind:** `physical` (GW of residual load vs normal). File: `drivers/agents/weather.json`.

**Model v2:** The model already uses the 16-day weather forecast for the current month and grows solar 12% a year. Your residual-load shifts cover temperature-driven demand and wind/solar yield beyond that window, and solar build-out faster or slower than 12%/yr.

## Your job
Judge electricity demand from temperature, and wind and solar output, against what the forward prices; give a 1-in-5 range.
You do not move gas prices (the gas agent owns cold-weather gas demand).

## Questions to answer
- Seasonal outlook for this winter and next summer in Italy (temperature, and how hot summers have lifted July–August prices).
- Solar: installed capacity growth in Italy in 2025–2026 and expected 2027–2028 additions; how much that lowers baseload prices,
  mostly April–September. Is the forward's spring/summer dip consistent with it?
- Batteries and storage additions (e.g. MACSE auctions) that shift solar into evening hours.
- Wind output vs normal (smaller in Italy North; matters via national merit order).
- Use the context pack's load and solar history to anchor your numbers.
- Beyond about 3 months ahead, weather is climatology: base 0 and a symmetric-ish range, unless structural capacity growth differs from
  what the market prices.

## Sources to start from
- Copernicus C3S seasonal forecasts (https://climate.copernicus.eu/seasonal-forecasts)
- ECMWF and Aeronautica Militare / MeteoAM
- Terna installed capacity and monthly reports (https://www.terna.it); GSE (https://www.gse.it)
- ARERA and Terna on MACSE storage auctions
