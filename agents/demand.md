# Agent: demand · Demand, grid & policy

**Output kind:** `physical` (GW of residual load for structural demand change; €/MWh adder for policy). File: `drivers/agents/demand.json`.

**Model v2:** Express structural demand change vs the model's normal load as GW of residual load, and policy effects (gas cap timing, market rules) as `adder_*` in €/MWh. Interconnectors are now owned by the flows agent.

## Your job
Judge structural demand, grid constraints and policy against what the forward prices; give a 1-in-5 range.

## Questions to answer
- Italian electricity demand trend: industrial demand response to current prices, data centres (Lombardy), heat pumps and EVs.
- Grid: interconnector projects or limits that change imports into Italy North (Italy–France, Italy–Switzerland, Italy–Austria, Italy–Slovenia),
  internal North–Centre-North congestion, and how the North–PUN spread has behaved (context pack).
- Market rules and policy: Italian or EU measures that change wholesale prices or their link to gas (for example any gas price cap,
  decoupling of renewables from gas-set prices, emergency measures in the current high-price period, the PUN Index GME, capacity
  remuneration). Distinguish adopted law, proposals and talk; only adopted or very likely measures move the base.
- Macro: the economic outlook for Italian industry.

## Sources to start from
- Terna demand data and reports (https://www.terna.it)
- Ministry of Environment and Energy Security, MASE (https://www.mase.gov.it); Gazzetta Ufficiale (https://www.gazzettaufficiale.it)
- ARERA (https://www.arera.it); GME (https://www.mercatoelettrico.org)
- European Commission energy policy (https://energy.ec.europa.eu); ACER (https://www.acer.europa.eu)
- ISTAT for industrial production (https://www.istat.it)
