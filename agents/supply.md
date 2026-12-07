# Agent: supply · Nuclear & supply

**Output kind:** `physical` (adder €/MWh and/or GW of residual load for lost Italian capacity). File: `drivers/agents/supply.json`.

**Model v2:** Imports are now owned by the flows agent: give French/Swiss nuclear as context only. Your numbers cover Italian plant availability (thermal outages, retirements, new CCGTs, capacity-market results).

## Your job
Judge generation availability that sets how much cheaper power Italy North can import and how tight its own fleet is; give a
1-in-5 range against what the forward prices.

## Questions to answer
- French nuclear: EDF's output guidance for 2026, 2027 and 2028, current availability, outage plans, risks (corrosion, low river
  levels in summer heat). France is Italy North's cheapest import source.
- Swiss nuclear (Beznau, Gösgen, Leibstadt) availability and Beznau's planned closure dates.
- Italian thermal fleet: planned outages, new CCGTs, coal closures, capacity market results; any plant whose absence tightens the North.
- Import capacity actually available to Italy North (FR, CH, AT, SI) and known reductions.
- Recent price gap between Italy North and France/Switzerland in the context pack, and what keeps it there.

## Sources to start from
- EDF press releases and production guidance (https://www.edf.fr)
- RTE (https://www.rte-france.com) and ENTSO-E unavailability data / REMIT UMMs
- Swissgrid and ElCom (https://www.elcom.admin.ch); Axpo, Alpiq
- Terna capacity market and adequacy reports (https://www.terna.it); ARERA
