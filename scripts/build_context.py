"""Context pack for the driver panel (model v2): the model's normal drivers per period, the price effect of 1 GW of
residual load, fuels used, the EEX benchmark, recent actual drivers, and the model's fit.
Writes drivers/context/IT-NORD.md and drivers/context/IT-NORD.json.
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import model as v1  # noqa: E402

OUT_DIR = "drivers/context"


def periods(months):
    out = {}
    for i, m in enumerate(months):
        key = m if i == 0 else f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3 + 1}"
        out.setdefault(key, []).append(m)
    return {k: v for k, v in out.items() if k == months[0] or len(v) == 3}


def main():
    with open("forecast/latest.json", encoding="utf-8") as f:
        fc = json.load(f)
    rows = {r["month"]: r for r in fc["forecast"]}
    hw = lambda ms, fn: round(v1.hw_mean([fn(rows[m]) for m in ms], ms), 2)
    table = []
    for p, ms in periods([r["month"] for r in fc["forecast"]]).items():
        table.append({"period": p, "model_base": hw(ms, lambda r: r["base"]), "optimistic": hw(ms, lambda r: r["optimistic"]),
                      "conservative": hw(ms, lambda r: r["conservative"]),
                      "eex_forward_nord": hw(ms, lambda r: r["forward_nord"] if r["forward_nord"] is not None else r["base"]),
                      "ttf_used": hw(ms, lambda r: r["ttf_scen"][1]), "ttf_source": rows[ms[-1]]["ttf_scen"][3],
                      "ttf_low": hw(ms, lambda r: r["ttf_scen"][0]), "ttf_high": hw(ms, lambda r: r["ttf_scen"][2]),
                      "eua_used": hw(ms, lambda r: r["eua_scen"][1]),
                      **{k: hw(ms, lambda r, k=k: r["drivers"][k]) for k in ("load_gw", "solar_gw", "wind_gw", "hydro_gw", "imports_gw", "rl_gw", "eur_per_gw")}})
    d = pd.read_csv("data/fundamentals/itnord_daily.csv", parse_dates=["date"]).set_index("date")
    d["imports"] = d["net_import_foreign"] + d["net_import_cnor"]
    m = d[["load", "solar", "hydro", "net_import_foreign", "net_import_cnor", "imports"]].resample("MS").mean() / 1000
    recent = m.tail(25).round(2)
    fit = fc.get("fit", {})
    ctx = {"zone": "IT-NORD", "as_of": fc["vintage"], "model": "v2 daily fundamental", "periods": table,
           "recent_actuals_gw": {str(i.date())[:7]: r.to_dict() for i, r in recent.iterrows()},
           "fit": fit, "gas_input": fc.get("gas_input"), "nowcast": fc.get("nowcast")}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "IT-NORD.json"), "w", encoding="utf-8") as f:
        json.dump(ctx, f, indent=1)
    L = [f"# Context pack · Italy North (IT-NORD) · {fc['vintage']} · model v2 (fundamental)", "",
         "The forecast is a daily fundamental model: price = f(gas, EUA, residual load, solar share, weekday). Residual load (RL) = "
         "load − solar − wind − hydro − net imports (foreign borders + Centre-North), GW. Each future month is simulated from the same "
         "month in 2024–2026 (solar grown 12%/yr). EEX forwards are only a benchmark. Your physical views shift RL against the "
         "**normal** below; `€/MWh per GW` tells you what 1 GW does to the price in that period.", "",
         "## Model normal and outputs per period (hour-weighted; GW, €/MWh, €/t)", "",
         "| Period | Model base | Opt–Cons | EEX fwd Nord | TTF used (src) | TTF low–high | EUA | Load | Solar | Hydro | Net imports | RL | €/MWh per GW |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in table:
        L.append(f"| {r['period']} | **{r['model_base']}** | {r['optimistic']}–{r['conservative']} | {r['eex_forward_nord']} | {r['ttf_used']} ({r['ttf_source']}) | "
                 f"{r['ttf_low']}–{r['ttf_high']} | {r['eua_used']} | {r['load_gw']} | {r['solar_gw']} | {r['hydro_gw']} | {r['imports_gw']} | {r['rl_gw']} | {r['eur_per_gw']} |")
    gi = fc.get("gas_input") or {}
    L += ["", f"Gas: from {gi.get('first')} the model uses the user's own TTF forecast (`drivers/gas_input.csv`; base, optimistic, conservative)." if gi.get("present") else "",
          "Gas cap: Italy's 58.9 €/MWh cap on gas for power from Jan-27 is applied (share of TTF above it kept out of prices per drivers/composer.json).", "",
          "## Recent actual monthly drivers, Italy North (ENTSO-E, GW)", "", "| Month | Load | Solar | Hydro | Imports foreign | Imports Centre-North | Net imports |", "|---|---|---|---|---|---|---|"]
    for k, r in ctx["recent_actuals_gw"].items():
        L.append(f"| {k} | {r['load']} | {r['solar']} | {r['hydro']} | {r['net_import_foreign']} | {r['net_import_cnor']} | {r['imports']} |")
    L += ["", f"Model fit: daily R² {fit.get('daily_r2')}, monthly error ±{fit.get('monthly_rmse_in_sample')} in sample and ±{fit.get('monthly_rmse_out_of_sample')} €/MWh "
          f"out of sample (fit before {fit.get('test_from')}, tested after). Details: `forecast/model_v2_fit.json`.",
          "Note: ENTSO-E solar for Italy North covers only part of the fleet (small rooftop PV shows up as lower load), so its GW look low; "
          "the model is consistent with that definition.", "",
          "Current month: actual days, then the 16-day Open-Meteo forecast through the model, then normal days (`nowcast` in the JSON)."]
    with open(os.path.join(OUT_DIR, "IT-NORD.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"wrote {OUT_DIR}/IT-NORD.md, {len(table)} periods")


if __name__ == "__main__":
    main()
