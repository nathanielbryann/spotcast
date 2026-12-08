"""Context pack for a zone's driver panel: the model's normal drivers per period, the price effect of 1 GW of residual
load, fuels used, the EEX benchmark, recent actual drivers per country of the price region, and the model's fit.
Writes drivers/zones/<Z>/context.md and context.json.   Usage: python scripts/build_context_zone.py [CZ GR ...]
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import model as v1        # noqa: E402
import model_zone as mz   # noqa: E402
from zones import ZONES   # noqa: E402

KEYS = ("load_gw", "solar_gw", "wind_gw", "hydro_gw", "mustrun_gw", "zone_load_gw", "zone_solar_gw", "zone_wind_gw", "rl_gw", "eur_per_gw")


def periods(months):
    out = {}
    for i, m in enumerate(months):
        key = m if i == 0 else f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3 + 1}"
        out.setdefault(key, []).append(m)
    return {k: v for k, v in out.items() if k == months[0] or len(v) == 3}


def build(z):
    cfg = ZONES[z]
    path = os.path.join("forecast", "zones", z, "latest.json")
    if not os.path.exists(path):
        print(f"{z}: no forecast yet")
        return
    with open(path, encoding="utf-8") as f:
        fc = json.load(f)
    rows = {r["month"]: r for r in fc["forecast"]}
    hw = lambda ms, fn: round(v1.hw_mean([fn(rows[m]) for m in ms], ms), 2)
    table = []
    for p, ms in periods([r["month"] for r in fc["forecast"]]).items():
        table.append({"period": p, "model_base": hw(ms, lambda r: r["base"]), "optimistic": hw(ms, lambda r: r["optimistic"]),
                      "conservative": hw(ms, lambda r: r["conservative"]),
                      "eex_forward": hw(ms, lambda r: r["forward"] if r["forward"] is not None else r["base"]) if all(rows[m]["forward"] is not None for m in ms) else None,
                      "ttf_used": hw(ms, lambda r: r["ttf_scen"][1]), "ttf_source": rows[ms[-1]]["ttf_scen"][3],
                      "ttf_low": hw(ms, lambda r: r["ttf_scen"][0]), "ttf_high": hw(ms, lambda r: r["ttf_scen"][2]),
                      "eua_used": hw(ms, lambda r: r["eua_scen"][1]),
                      **{k: hw(ms, lambda r, k=k: r["drivers"][k]) for k in KEYS}})
    df = mz.load_daily(z, cfg, dt.date.today())
    df = df[df.index < str(dt.date.today())]
    cols = [f"{p}:{c}" for p in cfg["parts"] for c in mz.COLS] + ["rl", "price"]
    m = df[cols].resample("MS").mean().tail(25)
    recent = {}
    for i, r in m.iterrows():
        recent[str(i.date())[:7]] = {c: round(float(r[c]) / (1 if c in ("rl", "price") else 1000), 2) for c in cols if r[c] == r[c]}
    fit = fc.get("fit", {})
    ctx = {"zone": z, "label": cfg["label"], "as_of": fc["vintage"], "model": "daily fundamental (zone model)", "region": cfg["parts"],
           "periods": table, "recent_actuals_gw": recent, "fit": fit, "gas_input": fc.get("gas_input"), "nowcast": fc.get("nowcast")}
    zdir = os.path.join("drivers", "zones", z)
    os.makedirs(zdir, exist_ok=True)
    with open(os.path.join(zdir, "context.json"), "w", encoding="utf-8") as f:
        json.dump(ctx, f, indent=1)
    p0 = cfg["parts"][0]
    p1 = cfg["parts"][1] if len(cfg["parts"]) > 1 else None
    region_txt = (f"Price region: **{cfg['region_label']}** ({p0} is coupled to {p1} most hours, so the price follows the region's supply and demand). "
                  if p1 else f"Price region: **{cfg['region_label']}** on its own. ")
    L = [f"# Context pack · {cfg['label']} · {fc['vintage']} · daily fundamental model", "",
         region_txt +
         "Residual load (RL) = Σ over the region (load − solar − wind − hydro − nuclear − biomass), GW: the demand left for "
         "fossil plants and imports from outside the region. "
         f"Model: price = f(gas, EUA, RL, gas×RL, solar share, weekday, holiday, gas×scarcity above RL {fit.get('rl_scarcity_gw')} GW"
         + (f", scarcity above RL {fit.get('rl_scarcity_gw')} GW not tied to gas" if "scarcity" in fit.get("extra_terms", []) else "")
         + (f", surplus below RL {fit.get('rl_surplus_gw')} GW" if "surplus" in fit.get("extra_terms", []) else "") + "), "
         f"fitted daily from {fit.get('fit_from', '')[:7]} with recent days weighted more (half-life {fit.get('half_life_days')} days). "
         "Each future month is simulated from the same month in 2024–2026 with solar and wind scaled by capacity growth "
         f"({', '.join(f'{p} solar {g['solar']:.0%}/yr, wind {g['wind']:.0%}/yr' for p, g in fit.get('capacity_growth', {}).items())}). "
         "EEX forwards are only a benchmark. Your physical views shift **regional RL** against the **normal** below; `€/MWh per GW` "
         "tells you what 1 GW does to the price in that period.", "",
         "## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)", "",
         f"| Period | Model base | Opt–Cons | EEX fwd | TTF used (src) | TTF low–high | EUA | Region load | Region solar | Region wind | "
         f"Region hydro | Nuclear+biomass | {p0} load | {p0} solar | {p0} wind | RL | €/MWh per GW |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in table:
        L.append(f"| {r['period']} | **{r['model_base']}** | {r['optimistic']}–{r['conservative']} | {r['eex_forward']} | {r['ttf_used']} ({r['ttf_source']}) | "
                 f"{r['ttf_low']}–{r['ttf_high']} | {r['eua_used']} | {r['load_gw']} | {r['solar_gw']} | {r['wind_gw']} | {r['hydro_gw']} | "
                 f"{r['mustrun_gw']} | {r['zone_load_gw']} | {r['zone_solar_gw']} | {r['zone_wind_gw']} | {r['rl_gw']} | {r['eur_per_gw']} |")
    gi = fc.get("gas_input") or {}
    L += ["", f"Gas: from {gi.get('first')} the model uses the user's own TTF forecast (`drivers/gas_input.csv`), shared with every zone." if gi.get("present") else "",
          "No gas cap applies here (the Italian cap is Italy only).", "",
          f"## Recent actual monthly drivers (ENTSO-E via Spotrank, GW; price €/MWh)", ""]
    parts = cfg["parts"]
    hdr = f"| Month | {p0} price | " + " | ".join(f"{p} {c}" for p in parts for c in ("load", "solar", "wind", "hydro", "nuclear+bio")) + " | RL |"
    L += [hdr, "|" + "---|" * (3 + 5 * len(parts))]
    for k, r in recent.items():
        g = lambda c: r.get(c, "–")
        L.append(f"| {k} | {g('price')} | " + " | ".join(str(g(f'{p}:{c}')) for p in parts for c in ("load", "solar", "wind", "hydro", "mustrun")) + f" | {g('rl')} |")
    L += ["", f"Model fit: daily R² {fit.get('daily_r2')}; monthly error ±{fit.get('monthly_rmse_in_sample')} €/MWh over the last 12 full months "
          f"(in sample) and ±{fit.get('monthly_rmse_out_of_sample')} out of sample on 2026 (fit before {fit.get('test_from')}). "
          f"Out-of-sample months: {', '.join(f"{x['month']} {x['actual']}/{x['model']}" for x in fit.get('out_of_sample', []))} (actual/model).",
          "Load is ENTSO-E's day-ahead load forecast (actual load is not in Spotrank); solar is grid-visible ENTSO-E generation.", "",
          "Current month: actual days, ENTSO-E day-ahead for tomorrow, then the 16-day Open-Meteo forecast through the model, then normal days "
          "(`nowcast` in the JSON)."]
    with open(os.path.join(zdir, "context.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"wrote {zdir}/context.md, {len(table)} periods")


if __name__ == "__main__":
    for z in [a for a in sys.argv[1:] if a in ZONES] or list(ZONES):
        try:
            build(z)
        except Exception as e:   # noqa: BLE001
            print(f"{z}: context failed {type(e).__name__}: {e}")
