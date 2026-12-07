"""Context pack for the driver panel: what every agent needs to know about the market before forming a view.

Reads forecast/latest.json (market anchor, sensitivities), data/forwards/latest.json (PSV) and data/history_monthly.csv.
Writes drivers/context/IT-NORD.md and drivers/context/IT-NORD.json.
"""
import csv
import datetime as dt
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import model  # noqa: E402

OUT_DIR = "drivers/context"


def periods(months):
    """Current month on its own, then calendar quarters."""
    out = {}
    for i, m in enumerate(months):
        if i == 0:
            out.setdefault(m, []).append(m)
        else:
            q = f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3 + 1}"
            out.setdefault(q, []).append(m)
    return {k: v for k, v in out.items() if len(v) == len(model.block_months(k)) or k == months[0]}


def main():
    with open("forecast/latest.json", encoding="utf-8") as f:
        fc = json.load(f)
    with open(model.FWD, encoding="utf-8") as f:
        fwd = json.load(f)["markets"]
    hist = model.read_history()
    rows = {r["month"]: r for r in fc["forecast"]}
    months = [r["month"] for r in fc["forecast"]]
    psv, _ = model.monthly_curve(fwd["PSV"]["contracts"], months, model.seasonal_shape(hist, "ttf"))
    today = dt.date.fromisoformat(fc["generated"][:10])
    s = fc["sensitivities"]

    table = []
    for p, ms in periods(months).items():
        hw = lambda key: model.hw_mean([rows[m][key] for m in ms], ms)
        mid = dt.date(int(ms[len(ms) // 2][:4]), int(ms[len(ms) // 2][5:7]), 15)
        t = max((mid - today).days / 365.25, 0)
        st, se = model.sigma_at(model.VOL["ttf"], t), model.sigma_at(model.VOL["eua"], t)
        ttf, eua = hw("ttf_fwd"), hw("eua_fwd")
        ps = [psv[m] for m in ms if psv.get(m) is not None]
        table.append({
            "period": p, "months": ms,
            "pun_fwd": round(hw("forward_pun"), 2), "nord_spread": round(hw("nord_spread"), 2), "itnord_anchor": round(hw("anchor"), 2),
            "ttf_fwd": round(ttf, 2), "psv_fwd": round(model.hw_mean(ps, ms[-len(ps):]), 2) if ps else None,
            "eua_fwd": round(eua, 2),
            "ttf_p20": round(ttf * math.exp(-model.Z * st), 1), "ttf_p80": round(ttf * math.exp(model.Z * st), 1),
            "eua_p20": round(eua * math.exp(-model.Z * se), 1), "eua_p80": round(eua * math.exp(model.Z * se), 1),
            "default_optimistic": round(hw("optimistic"), 1), "default_conservative": round(hw("conservative"), 1),
            "fundamentals_at_fwd_fuels": round(hw("fair_value"), 1),
        })

    recent = sorted(m for m in hist if hist[m]["days"] >= 28)[-24:]
    hist_rows = [{"month": m, "it_nord": round(hist[m]["IT-NORD"], 1), "pun": round(hist[m]["PUN-proxy"], 1),
                  "fr": round(hist[m]["FR"], 1), "ch": round(hist[m]["CH"], 1), "de": round(hist[m]["DE-LU"], 1),
                  "ttf": round(hist[m]["ttf"], 1), "eua": round(hist[m]["eua"], 1),
                  "itnord_load_gw": round(hist[m]["IT-NORD:load"] / 1000, 1), "itnord_solar_gw": round(hist[m]["IT-NORD:solar"] / 1000, 2),
                  "itall_load_gw": round(hist[m]["IT-ALL:load"] / 1000, 1), "itall_solar_gw": round(hist[m]["IT-ALL:solar"] / 1000, 2),
                  "itall_wind_gw": round(hist[m]["IT-ALL:wind"] / 1000, 2)} for m in recent]
    cur = fc["history"][-1]

    ctx = {"zone": "IT-NORD", "as_of": today.isoformat(), "forwards_trade_date": fc["anchor"]["trade_date"],
           "sensitivities": {"ttf": round(s["ttf"], 3), "eua": round(s["eua"], 3), "rmse": round(s["rmse"], 2), "window": s["window"]},
           "periods": table, "history": hist_rows,
           "month_to_date": cur}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "IT-NORD.json"), "w", encoding="utf-8") as f:
        json.dump(ctx, f, indent=1)

    L = [f"# Context pack · Italy North (IT-NORD) · {today}",
         "",
         f"Forward settlements of {fc['anchor']['trade_date']} (EEX). Prices €/MWh, EUA €/t. Periods are hour-weighted averages.",
         "",
         "## Market anchor and default 1-in-5 band per period",
         "",
         "| Period | PUN fwd | Nord–PUN spread | IT-NORD anchor | TTF fwd | PSV fwd | EUA fwd | TTF P20–P80 | EUA P20–P80 | Default opt–cons IT-NORD | Fundamentals at fwd fuels |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in table:
        L.append(f"| {r['period']} | {r['pun_fwd']} | {r['nord_spread']:+} | **{r['itnord_anchor']}** | {r['ttf_fwd']} | {r['psv_fwd']} | {r['eua_fwd']} | "
                 f"{r['ttf_p20']}–{r['ttf_p80']} | {r['eua_p20']}–{r['eua_p80']} | {r['default_optimistic']}–{r['default_conservative']} | {r['fundamentals_at_fwd_fuels']} |")
    L += ["",
          "## How a view becomes a price",
          "",
          f"- IT-NORD moves **{s['ttf']:.2f} €/MWh per 1 €/MWh of TTF** and **{s['eua']:.2f} €/MWh per 1 €/t of EUA** "
          f"(monthly regression {s['window']}, error ±{s['rmse']:.1f} €/MWh).",
          "- Gas and carbon agents give TTF and EUA levels; the model converts them.",
          "- Other agents give an **adder in €/MWh on the IT-NORD price**, relative to what the forward already prices.",
          "- 'Fundamentals at fwd fuels' is the regression at forward TTF/EUA plus the usual seasonal residual: "
          "a gap to the anchor means the market prices something fuels alone don't explain.",
          "",
          f"Month to date ({cur['month']}, {cur['days']} days): IT-NORD {cur['actual']}, PUN {cur['pun']}, TTF {cur['ttf']}, EUA {cur['eua']}.",
          "",
          "## Last 24 full months",
          "",
          "| Month | IT-NORD | PUN | FR | CH | DE | TTF | EUA | IT-NORD load GW | IT-NORD solar GW | Italy load GW | Italy solar GW | Italy wind GW |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in hist_rows:
        L.append(f"| {r['month']} | {r['it_nord']} | {r['pun']} | {r['fr']} | {r['ch']} | {r['de']} | {r['ttf']} | {r['eua']} | "
                 f"{r['itnord_load_gw']} | {r['itnord_solar_gw']} | {r['itall_load_gw']} | {r['itall_solar_gw']} | {r['itall_wind_gw']} |")
    L += ["", "Load, solar and wind are monthly averages of ENTSO-E day-ahead forecasts (GW). Prices: ENTSO-E day-ahead, monthly baseload average; PUN rebuilt from zonal prices and load (matches GME within ~0.1 €/MWh)."]
    with open(os.path.join(OUT_DIR, "IT-NORD.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"wrote {OUT_DIR}/IT-NORD.md with {len(table)} periods")


if __name__ == "__main__":
    main()
