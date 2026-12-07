"""Monthly spot forecast, version 1: Italy North (IT-NORD).

Method (details in site/method.html):
1. Market anchor. EEX Italian base futures settle on the PUN Index GME. Month contracts are used as they are;
   quarter and year contracts are split into months with a seasonal shape from history, keeping each block's
   hour-weighted average equal to its settlement price.
2. North zone. IT-NORD = PUN forward + the Nord-PUN spread for that calendar month (average of the last 24 months).
3. Drivers. A monthly regression of IT-NORD on TTF and EUA (2023 onwards) gives the sensitivities used to move the
   price when a driver view differs from its forward, and a fundamentals cross-check at forward fuel prices.
4. Scenarios. Where the driver panel (drivers/views.json) has views for a month, the three scenarios follow them.
   Otherwise a market-based default band: the 20th and 80th percentile outcomes ("1 in 5") of TTF and EUA around
   their forwards, plus the model's residual error, combined with a 0.3 correlation.

Writes forecast/latest.json, forecast/IT-NORD.csv, forecast/vintages/<date>.json and site/data/forecast.json.
"""
import calendar
import csv
import datetime as dt
import json
import math
import os
import shutil

import numpy as np

HIST = "data/history_monthly.csv"
FWD = "data/forwards/latest.json"
VIEWS = "drivers/views.json"
OUT_DIR = "forecast"
SITE_DATA = "site/data/forecast.json"
HORIZON = 24            # full months after the current one
FIT_FROM = "2023-01"    # regression window start (after the 2022 crisis)
SHAPE_YEARS = (2023, 2024, 2025)
SPREAD_MONTHS = 24
Z = 0.8416              # 80th percentile of a normal distribution
VOL = {"ttf": 0.45, "eua": 0.22}   # annualised volatility of monthly averages, 2023-2026 (see method page)
RHO = 0.3

ZONE = {"key": "IT-NORD", "label": "Italy North (IT-NORD)", "forward_market": "IT",
        "forward_label": "EEX Italian Power Base futures (settle on PUN Index GME)",
        "actual_col": "IT-NORD", "ref_col": "PUN-proxy"}


# ---------- helpers ----------
def month_add(ym, k):
    y, m = int(ym[:4]), int(ym[5:7])
    m0 = y * 12 + (m - 1) + k
    return f"{m0 // 12}-{m0 % 12 + 1:02d}"


def hours(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    return calendar.monthrange(y, m)[1] * 24


def block_months(label):
    if "-Q" in label:
        y, q = int(label[:4]), int(label[-1])
        return [f"{y}-{3 * (q - 1) + i:02d}" for i in (1, 2, 3)]
    if len(label) == 4:
        return [f"{label}-{i:02d}" for i in range(1, 13)]
    return [label]


def hw_mean(vals, months):
    h = [hours(m) for m in months]
    return sum(v * x for v, x in zip(vals, h)) / sum(h)


def read_history():
    with open(HIST, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for r in rows:
        out[r["month"]] = {k: (float(v) if v not in ("", None) and k != "month" else v) for k, v in r.items()}
    return out


def seasonal_shape(hist, col):
    """Average ratio of each calendar month to its year's mean, over SHAPE_YEARS."""
    ratios = {m: [] for m in range(1, 13)}
    for y in SHAPE_YEARS:
        vals = [hist.get(f"{y}-{m:02d}", {}).get(col) for m in range(1, 13)]
        if any(v in (None, "") for v in vals):
            continue
        mean = sum(vals) / 12
        for m, v in enumerate(vals, 1):
            ratios[m].append(v / mean)
    shape = {m: (sum(r) / len(r) if r else 1.0) for m, r in ratios.items()}
    k = sum(shape.values()) / 12
    return {m: v / k for m, v in shape.items()}


def monthly_curve(contracts, months, shape):
    """Months from month contracts; quarter, then year blocks split by shape, arbitrage-consistent."""
    val, src = {}, {}
    for c in contracts:
        if c["type"] == "M":
            val[c["delivery"]] = c["settle"]
            src[c["delivery"]] = "month contract"
    for t, name in (("Q", "quarter"), ("Y", "year")):
        for c in contracts:
            if c["type"] != t:
                continue
            bm = block_months(c["delivery"])
            unknown = [m for m in bm if m not in val]
            if not unknown:
                continue
            total = c["settle"] * sum(hours(m) for m in bm)
            rest = total - sum(val[m] * hours(m) for m in bm if m in val)
            denom = sum(hours(m) * shape[int(m[5:7])] for m in unknown)
            k = rest / denom
            for m in unknown:
                val[m] = k * shape[int(m[5:7])]
                src[m] = f"{name} {c['delivery']}, shaped"
    return {m: val.get(m) for m in months}, {m: src.get(m, "no contract") for m in months}


def eua_curve(contracts, months):
    dec = {c["delivery"][:4]: c["settle"] for c in contracts}
    out = {}
    for m in months:
        y = m[:4]
        out[m] = dec.get(y) or (dec[max(dec)] if dec else None)
    return out


def fit(hist, actual_col, months_full):
    rows = [(hist[m][actual_col], hist[m]["ttf"], hist[m]["eua"], int(m[5:7])) for m in months_full
            if m >= FIT_FROM and all(hist[m].get(k) not in (None, "") for k in (actual_col, "ttf", "eua"))]
    y = np.array([r[0] for r in rows])
    X = np.column_stack([np.ones(len(rows)), [r[1] for r in rows], [r[2] for r in rows]])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    res = y - pred
    rmse = float(np.sqrt(np.mean(res ** 2)))
    r2 = float(1 - np.sum(res ** 2) / np.sum((y - y.mean()) ** 2))
    seas = {m: [] for m in range(1, 13)}
    for r, e in zip(rows, res):
        seas[r[3]].append(e)
    seas = {m: (float(np.mean(v)) if v else 0.0) for m, v in seas.items()}
    return {"intercept": float(beta[0]), "ttf": float(beta[1]), "eua": float(beta[2]), "rmse": rmse, "r2": r2,
            "n": len(rows), "window": f"{FIT_FROM} to {months_full[-1]}", "seasonal_residual": seas}


def sigma_at(vol, t):
    # volatility grows with the square root of time for a year, then more slowly (commodity prices mean-revert)
    eff = t if t <= 1 else 1 + 0.5 * (t - 1)
    return vol * math.sqrt(max(eff, 1 / 24))


def expand_views(block):
    """{'2027-01': {...}, '2027-Q2': {...}, '2028': {...}} -> per month; month keys win over quarters over years."""
    out = {}
    for rank in (3, 2, 1):
        for k, v in (block or {}).items():
            r = 1 if len(k) == 4 else 2 if "-Q" in k else 3
            if r == rank:
                for m in block_months(k):
                    if m not in out:
                        out[m] = v
    return out


def load_views():
    if not os.path.exists(VIEWS):
        return None
    with open(VIEWS, encoding="utf-8") as f:
        return json.load(f)


# ---------- main ----------
def main():
    today = dt.date.today()
    hist = read_history()
    with open(FWD, encoding="utf-8") as f:
        fwd = json.load(f)["markets"]
    cur = f"{today.year}-{today.month:02d}"
    months = [month_add(cur, k) for k in range(0, HORIZON + 1)]
    full = sorted(m for m in hist if m < cur and hist[m]["days"] >= 28)

    shape = seasonal_shape(hist, ZONE["ref_col"])
    pun, pun_src = monthly_curve(fwd[ZONE["forward_market"]]["contracts"], months, shape)
    ttf_shape = seasonal_shape(hist, "ttf")
    ttf, _ = monthly_curve(fwd["TTF"]["contracts"], months, ttf_shape)
    if ttf.get(cur) is None and hist.get(cur, {}).get("ttf") not in (None, ""):
        ttf[cur] = hist[cur]["ttf"]   # the month contract has expired: use the month-to-date day-ahead average
    eua = eua_curve(fwd["EUA"]["contracts"], months)

    spread = {}
    recent = full[-SPREAD_MONTHS:]
    for cm in range(1, 13):
        v = [hist[m][ZONE["actual_col"]] - hist[m][ZONE["ref_col"]] for m in recent if int(m[5:7]) == cm]
        spread[cm] = sum(v) / len(v) if v else 0.0

    sens = fit(hist, ZONE["actual_col"], full)
    views = load_views()
    v_ttf = expand_views((views or {}).get("drivers", {}).get("ttf"))
    v_eua = expand_views((views or {}).get("drivers", {}).get("eua"))
    v_add = expand_views((views or {}).get("adders", {}).get(ZONE["key"]))

    rows = []
    for m in months:
        if pun[m] is None:
            continue
        cm = int(m[5:7])
        anchor = pun[m] + spread[cm]
        mid = dt.date(int(m[:4]), cm, 15)
        t = max((mid - today).days / 365.25, 0)
        fair = sens["intercept"] + sens["ttf"] * ttf[m] + sens["eua"] * eua[m] + sens["seasonal_residual"][cm]
        row = {"month": m, "forward_pun": round(pun[m], 2), "forward_source": pun_src[m], "nord_spread": round(spread[cm], 2),
               "anchor": round(anchor, 2), "ttf_fwd": round(ttf[m], 2), "eua_fwd": round(eua[m], 2), "fair_value": round(fair, 2)}
        if m in v_ttf or m in v_eua or m in v_add:
            out = {}
            for s in ("low", "base", "high"):
                ts = (v_ttf.get(m) or {}).get(s, ttf[m])
                es = (v_eua.get(m) or {}).get(s, eua[m])
                ad = (v_add.get(m) or {}).get(s, 0.0)
                out[s] = anchor + sens["ttf"] * (ts - ttf[m]) + sens["eua"] * (es - eua[m]) + ad
            row.update(base=out["base"], optimistic=min(out["low"], out["base"]), conservative=max(out["high"], out["base"]),
                       band="driver panel views", ttf_view=v_ttf.get(m), eua_view=v_eua.get(m), adder=v_add.get(m))
        else:
            st, se = sigma_at(VOL["ttf"], t), sigma_at(VOL["eua"], t)
            up_t = sens["ttf"] * ttf[m] * (math.exp(Z * st) - 1)
            dn_t = sens["ttf"] * ttf[m] * (1 - math.exp(-Z * st))
            up_e = sens["eua"] * eua[m] * (math.exp(Z * se) - 1)
            dn_e = sens["eua"] * eua[m] * (1 - math.exp(-Z * se))
            resid = Z * sens["rmse"] * min(1.0, 0.5 + t)    # the current month is mostly known already
            up = math.sqrt(up_t ** 2 + up_e ** 2 + 2 * RHO * up_t * up_e + resid ** 2)
            dn = math.sqrt(dn_t ** 2 + dn_e ** 2 + 2 * RHO * dn_t * dn_e + resid ** 2)
            if m == cur:   # scale by the share of the month still to come
                left = (calendar.monthrange(today.year, today.month)[1] - today.day + 1) / calendar.monthrange(today.year, today.month)[1]
                up, dn = up * left, dn * left
            row.update(base=anchor, optimistic=max(anchor - dn, 0.0), conservative=anchor + up, band="market default")
        for k in ("base", "optimistic", "conservative"):
            row[k] = round(row[k], 2)
        rows.append(row)

    def avg(key, ms):
        ms = [m for m in ms if any(r["month"] == m for r in rows)]
        if not ms:
            return None
        vals = [next(r[key] for r in rows if r["month"] == m) for m in ms]
        return round(hw_mean(vals, ms), 2)

    nxt = month_add(cur, 1)
    q_start = month_add(cur, (3 - (today.month - 1) % 3))
    nq = [q_start, month_add(q_start, 1), month_add(q_start, 2)]
    tiles = []
    for label, ms in ((f"Next month · {nxt}", [nxt]),
                      (f"Next quarter · {q_start[:4]}-Q{(int(q_start[5:7]) - 1) // 3 + 1}", nq),
                      (f"Cal-{str(today.year + 1)[2:]}", block_months(str(today.year + 1))),
                      (f"Cal-{str(today.year + 2)[2:]}", block_months(str(today.year + 2)))):
        tiles.append({"label": label, "base": avg("base", ms), "optimistic": avg("optimistic", ms),
                      "conservative": avg("conservative", ms), "forward_pun": avg("forward_pun", ms)})

    history = [{"month": m, "actual": round(hist[m][ZONE["actual_col"]], 2), "pun": round(hist[m][ZONE["ref_col"]], 2),
                "ttf": round(hist[m]["ttf"], 2), "eua": round(hist[m]["eua"], 2), "days": int(hist[m]["days"])}
               for m in sorted(hist) if m >= month_add(cur, -36)]

    trade_date = fwd[ZONE["forward_market"]]["trade_date"]
    out = {
        "generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vintage": trade_date,
        "zone": ZONE["key"], "label": ZONE["label"], "unit": "EUR/MWh",
        "anchor": {"market": ZONE["forward_label"], "trade_date": trade_date,
                   "ttf_trade_date": fwd["TTF"]["trade_date"], "eua_trade_date": fwd["EUA"]["trade_date"]},
        "sensitivities": {k: v for k, v in sens.items() if k != "seasonal_residual"},
        "settings": {"horizon_months": HORIZON, "spread_months": SPREAD_MONTHS, "shape_years": list(SHAPE_YEARS),
                     "vol": VOL, "rho": RHO, "percentiles": "20th / 80th"},
        "views": {"as_of": (views or {}).get("as_of"), "present": bool(views)},
        "tiles": tiles, "history": history, "forecast": rows,
    }

    os.makedirs(os.path.join(OUT_DIR, "vintages"), exist_ok=True)
    prev = None
    olds = sorted(f for f in os.listdir(os.path.join(OUT_DIR, "vintages")) if f.endswith(".json") and f[:-5] < trade_date)
    if olds:
        with open(os.path.join(OUT_DIR, "vintages", olds[-1]), encoding="utf-8") as f:
            prev = json.load(f)
    out["changes"] = changes(prev, out)
    for path in (os.path.join(OUT_DIR, "latest.json"), os.path.join(OUT_DIR, "vintages", f"{trade_date}.json")):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    with open(os.path.join(OUT_DIR, f"{ZONE['key']}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "optimistic", "base", "conservative", "forward_pun", "nord_spread", "ttf_fwd", "eua_fwd",
                    "fair_value", "band", "forward_source"])
        for r in rows:
            w.writerow([r["month"], r["optimistic"], r["base"], r["conservative"], r["forward_pun"], r["nord_spread"],
                        r["ttf_fwd"], r["eua_fwd"], r["fair_value"], r["band"], r["forward_source"]])
    os.makedirs(os.path.dirname(SITE_DATA), exist_ok=True)
    shutil.copyfile(os.path.join(OUT_DIR, "latest.json"), SITE_DATA)
    shutil.copyfile(os.path.join(OUT_DIR, f"{ZONE['key']}.csv"), os.path.join(os.path.dirname(SITE_DATA), f"{ZONE['key']}.csv"))
    print(f"IT-NORD forecast, forwards of {trade_date}: " + ", ".join(f"{t['label']} {t['base']}" for t in tiles))


def changes(prev, cur):
    if not prev:
        return {"since": None, "items": []}
    p = {r["month"]: r for r in prev["forecast"]}
    items = []
    for r in cur["forecast"]:
        o = p.get(r["month"])
        if not o:
            continue
        d = r["base"] - o["base"]
        items.append({"month": r["month"], "base_change": round(d, 2),
                      "from_forward": round((r["forward_pun"] - o["forward_pun"]), 2),
                      "from_spread": round(r["nord_spread"] - o["nord_spread"], 2),
                      "from_views": round(d - (r["anchor"] - o["anchor"]), 2),
                      "ttf_change": round(r["ttf_fwd"] - o["ttf_fwd"], 2)})
    return {"since": prev.get("vintage"), "items": items}


if __name__ == "__main__":
    main()
