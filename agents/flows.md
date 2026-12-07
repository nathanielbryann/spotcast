# Agent: flows · Cross-border flows

**Output kind:** `physical` (GW of residual load vs the model's normal; more imports = negative). File: `drivers/agents/flows.json`.

## Your job
Italy North imports a large share of its power across the Alps (from Switzerland, France, Austria, Slovenia) and trades with
the Centre-North zone. Judge whether net imports in each period will be above or below the model's normal (the context pack
lists the normal and recent actuals), and give a 1-in-5 range.

## Questions to answer
- Recent net imports by border vs the same months in previous years (context pack, from ENTSO-E physical flows).
- Border capacity: planned reductions or maintenance (NTC), new lines, Swiss–EU arrangements, Italian import rules.
- What drives imports now: the price gap to France and Switzerland, French and Swiss nuclear availability, Swiss and Austrian
  hydro and reservoir levels, and whether neighbours' own tightness (cold, outages) cuts exports to Italy.
- Seasonality: imports usually fall in winter when the Alps' neighbours need their own power and rise in spring/summer.

## Sources to start from
- ENTSO-E Transparency Platform: physical flows and capacity (https://transparency.entsoe.eu)
- JAO capacity and auctions (https://www.jao.eu); Swissgrid (https://www.swissgrid.ch); Terna (https://www.terna.it)
- RTE (https://www.rte-france.com) and EDF availability; Swiss Federal Office of Energy reservoir data (https://www.bfe.admin.ch)
