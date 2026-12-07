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
VIEWS = os.environ.get("SPOTCAST_VIEWS", "drivers/views.json")
OUT_DIR = "forecast"
SITE_DATA = "site/data/forecast.json"
HORIZON = 24            # full months after the current one
FIT_FROM = "2023-01"    # regression window start (after the 2022 crisis)
SHAPE_YEARS = (2023, 2024, 2025)
SPREAD_MONTHS = 24
Z = 0.8416              # 80th percentile of a normal distribution
VOL = {"ttf": 0.45, "eua": 0.22}   # annualised volatility of monthly averages, 2023-2026 (see method page)
RHO = 0.3
ADDERS = ("hydro", "weather", "supply", "demand")
DEFAULT_CORR = {frozenset(k.split("|")): v for k, v in {
    "gas|carbon": 0.3,      # fuel switching and shared macro drivers
    "gas|weather": 0.3,     # cold or hot spells lift gas and power demand together
    "hydro|weather": 0.3,   # hot dry summers cut hydro and lift cooling demand
    "weather|supply": 0.3,  # heat limits French nuclear cooling
    "gas|hydro": 0.1,
}.items()}
RESID_WITH_PANEL = 0.5     # share of the model's residual error kept once all adder agents give ranges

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


def quarter_of(m):
    return f"{m[:4]}-Q{(int(m[5:7]) - 1) // 3 + 1}"


def period_key(agent, m):
    """The key in an agent's periods that covers month m (month beats quarter beats year)."""
    p = agent.get("periods", {})
    for k in (m, quarter_of(m), m[:4]):
        if k in p:
            return k
    return ""


def cap_passthrough(views, m):
    """Share of TTF above the Italian gas-for-power cap that the cap removes from power prices in month m (0 = no cap)."""
    cap = (views or {}).get("gas_cap") or {}
    p = cap.get("passthrough") or {}
    for k in (m, quarter_of(m), m[:4]):
        if k in p:
            return cap.get("level"), p[k]
    return None, 0.0


def gas_effective(t, level, p):
    """Gas cost that sets the power price: below the cap the market price, above it only (1 - p) of the excess."""
    if level is None or p <= 0:
        return t
    return min(t, level) + (1 - p) * max(t - level, 0.0)


GAS_INPUT = os.environ.get("SPOTCAST_GAS_INPUT", "drivers/gas_input.csv")   # the user's own TTF forecast (base, optimistic, conservative)
GAS_INPUT_PRIVATE = False   # True would keep the figures off the site


def load_gas_input():
    if not os.path.exists(GAS_INPUT):
        return {}
    with open(GAS_INPUT, newline="", encoding="utf-8") as f:
        return {r["month"].strip(): {"low": float(r["optimistic"]), "base": float(r["base"]), "high": float(r["conservative"])}
                for r in csv.DictReader(f) if r.get("month")}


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
    agents = (views or {}).get("agents", {})
    corr = dict(DEFAULT_CORR)
    for k, v in ((views or {}).get("correlations") or {}).items():
        a, b = k.split("|")
        corr[frozenset((a, b))] = v
    expanded = {name: expand_views(a.get("periods")) for name, a in agents.items()}
    adder_agents = [n for n in ADDERS if n in agents]
    gas_private = load_gas_input()
    if gas_private:   # the user's own gas forecast replaces the gas agent's base and range for its months
        expanded.setdefault("gas", {}).update(gas_private)
        agents.setdefault("gas", {"title": "Gas & geopolitics", "kind": "ttf", "periods": {}})

    rows = []
    for m in months:
        if pun[m] is None:
            continue
        cm = int(m[5:7])
        anchor = pun[m] + spread[cm]
        mid = dt.date(int(m[:4]), cm, 15)
        t = max((mid - today).days / 365.25, 0)
        left = 1.0
        if m == cur:   # only the rest of the current month is still uncertain
            dim = calendar.monthrange(today.year, today.month)[1]
            left = (dim - today.day + 1) / dim
        cap_level, cap_p = cap_passthrough(views, m)
        g = lambda x: gas_effective(x, cap_level, cap_p)
        fair = sens["intercept"] + sens["ttf"] * g(ttf[m]) + sens["eua"] * eua[m] + sens["seasonal_residual"][cm]
        row = {"month": m, "forward_pun": round(pun[m], 2), "forward_source": pun_src[m], "nord_spread": round(spread[cm], 2),
               "anchor": round(anchor, 2), "ttf_fwd": round(ttf[m], 2), "eua_fwd": round(eua[m], 2), "fair_value": round(fair, 2),
               "gas_cap": {"level": cap_level, "passthrough": cap_p} if cap_p else None}

        contrib = {}   # agent -> (base deviation, upside, downside) in EUR/MWh on the zone price
        levels = {}    # driver -> [low, base, high, source] in its own unit
        st, se = sigma_at(VOL["ttf"], t), sigma_at(VOL["eua"], t)
        for name, kind, fwd_level, sens_k, sig in (("gas", "ttf", ttf[m], sens["ttf"], st), ("carbon", "eua", eua[m], sens["eua"], se)):
            v = expanded.get(name, {}).get(m)
            if v:
                pk = m if (name == "gas" and m in gas_private) else period_key(agents[name], m)
                blk = [x for x in block_months(pk) if ttf.get(x) is not None] if kind == "ttf" else []
                ref = hw_mean([ttf[x] for x in blk], blk) if len(blk) > 1 else fwd_level
                scale = fwd_level / ref if ref else 1.0     # keep the forward's month shape inside a quarter or year view
                lo, ba, hi = (v["low"] * scale, v["base"] * scale, v["high"] * scale) if kind == "ttf" else (v["low"], v["base"], v["high"])
                f = g if kind == "ttf" else (lambda x: x)
                contrib[name] = (sens_k * (f(ba) - f(fwd_level)), sens_k * max(f(hi) - f(ba), 0), sens_k * max(f(ba) - f(lo), 0))
                levels[kind] = [lo, ba, hi, "view"]
            else:   # market default: 1-in-5 moves around the forward
                f = g if kind == "ttf" else (lambda x: x)
                hi, lo = fwd_level * math.exp(Z * sig), fwd_level * math.exp(-Z * sig)
                contrib[name] = (0.0, sens_k * (f(hi) - f(fwd_level)), sens_k * (f(fwd_level) - f(lo)))
                levels[kind] = [lo, fwd_level, hi, "default"]
        for name in ADDERS:
            v = expanded.get(name, {}).get(m)
            if v:
                contrib[name] = (v["base"], max(v["high"] - v["base"], 0), max(v["base"] - v["low"], 0))
        resid = Z * sens["rmse"] * min(1.0, 0.5 + t) * (RESID_WITH_PANEL if len(adder_agents) == len(ADDERS) else 1.0)
        contrib["model"] = (0.0, resid, resid)
        contrib = {k: (b * left, u * left, d * left) for k, (b, u, d) in contrib.items()}

        names = list(contrib)
        def combine(i):
            tot = 0.0
            for a in names:
                for b in names:
                    r = 1.0 if a == b else corr.get(frozenset((a, b)), 0.0)
                    tot += r * contrib[a][i] * contrib[b][i]
            return math.sqrt(max(tot, 0.0))
        base = anchor + sum(c[0] for c in contrib.values())
        row.update(base=base, optimistic=max(base - combine(2), 0.0), conservative=base + combine(1),
                   band="driver panel" if agents else "market default",
                   contributions={k: [round(b, 2), round(u, 2), round(d, 2)] for k, (b, u, d) in contrib.items()},
                   ttf_scen=[round(x, 2) for x in levels["ttf"][:3]] + [levels["ttf"][3]],
                   eua_scen=[round(x, 2) for x in levels["eua"][:3]] + [levels["eua"][3]])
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
        "views": {"as_of": (views or {}).get("as_of"), "present": bool(agents), "note": (views or {}).get("composer_note"),
                  "gas_cap": (views or {}).get("gas_cap"),
                  "correlations": {"|".join(sorted(k)): v for k, v in corr.items()},
                  "agents": {n: {k: a.get(k) for k in ("title", "kind", "unit", "as_of", "rating", "rating_reason", "summary",
                                                        "changes", "previous", "direction", "skew", "confidence", "headline",
                                                        "base_reason", "key_points", "risks_up", "risks_down", "watch", "sources",
                                                        "periods", "composer_edit")} for n, a in agents.items()}},
        "tiles": tiles, "history": history, "forecast": rows,
    }

    out["gas_input"] = {"present": bool(gas_private), "private": bool(gas_private) and GAS_INPUT_PRIVATE,
                        "months": len(gas_private), "first": min(gas_private) if gas_private else None}
    if gas_private:
        for r in rows:
            if r["month"] in gas_private and r.get("ttf_scen"):
                r["ttf_scen"][3] = "user"
    if gas_private and GAS_INPUT_PRIVATE:   # keep the user's gas path out of everything that gets published
        for r in rows:
            if r["month"] in gas_private:
                r["ttf_scen"] = None
                c = r["contributions"].pop("gas", None)
                if c:
                    r["contributions"]["fuel_gas_private"] = None
        if "gas" in out["views"]["agents"]:
            out["views"]["agents"]["gas"]["periods"] = None
            out["views"]["agents"]["gas"]["input_note"] = "The model uses your private gas forecast as the base and range for these months; the agent's own numbers are not used there."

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
        w.writerow(["month", "base", "optimistic", "conservative", "forward_pun", "nord_spread", "ttf_fwd", "eua_fwd",
                    "fair_value", "band", "forward_source"])
        for r in rows:
            w.writerow([r["month"], r["base"], r["optimistic"], r["conservative"], r["forward_pun"], r["nord_spread"],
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
                      "by_agent": {k: round(v[0] - (o.get("contributions", {}).get(k, [0])[0]), 2)
                                   for k, v in r.get("contributions", {}).items()
                                   if v is not None and k in o.get("contributions", {}) and o["contributions"][k] is not None and abs(v[0] - (o.get("contributions", {}).get(k, [0])[0])) >= 0.05},
                      "ttf_change": round(r["ttf_fwd"] - o["ttf_fwd"], 2)})
    return {"since": prev.get("vintage"), "items": items}


if __name__ == "__main__":
    main()
