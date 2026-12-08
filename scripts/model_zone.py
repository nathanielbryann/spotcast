"""Spotcast zone model: the same daily fundamental model as Italy North (scripts/model_v2.py), for the zones in
scripts/zones.py. The base case is the model; EEX forwards are a benchmark only.

Daily price model, fitted from 2023 with recent days weighted more (half-life one year):
    price = a + b·gas + c·EUA + d·gas·(RL − RL0) + e·(RL − RL0) + f·solar share + weekend + holiday
            + g·gas·max(RL − RL90, 0)      (scarcity: the merit order steepens on the tightest 10% of days)
RL = residual load of the zone's price region in GW: Σ (load − solar − wind − hydro − nuclear − biomass) over the zone and
its most tightly coupled neighbour (see zones.py). RL0 = the median of the fitted days, RL90 the 90th percentile.

Future months: each is simulated day by day from the same calendar month in 2024–2026, with solar and wind scaled to the
target month's capacity (growth from ENTSO-E installed capacity, 2024 → 2026), shifted by the driver panel's GW views,
and priced with that month's gas (the user's TTF forecast) and carbon.
Current month: actual prices so far; ENTSO-E day-ahead load / wind / solar for today and tomorrow; then the Open-Meteo
forecast (temperature-driven load per country, weather-index solar and wind); then normal days.

Usage: python scripts/model_zone.py [CZ GR ...]   (default: every zone in zones.py)
Writes forecast/zones/<Z>/{latest.json, <Z>.csv, fit.json, vintages/}, site/data/<Z>/{forecast.json, <Z>.csv}.
"""
import calendar
import csv
import datetime as dt
import json
import math
import os
import shutil
import sys
from functools import lru_cache

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import adjust                 # noqa: E402
import build_history as bh   # noqa: E402
import model as v1           # noqa: E402
from zones import ANALOG_YEARS, ZONES, is_holiday   # noqa: E402

FIT_FROM = "2023-01-01"
TEST_FROM = "2026-01-01"
HALF_LIFE = 365   # days: weight of a day in the fit halves every year back (2026 is a different gas regime from 2023-24)
HORIZON = 24
Z = v1.Z
COLS = ("load", "solar", "wind", "hydro", "mustrun")


# ---------- data ----------
@lru_cache(None)
def prices_all():
    return bh.daily_prices()


@lru_cache(None)
def fuels_all():
    return bh.daily_fuels()


@lru_cache(None)
def drivers_all():
    return bh.daily_drivers()


@lru_cache(None)
def gen_json(part):
    return bh.load(f"gen/{part}.json")


def gen_frame(part):
    d = gen_json(part)
    idx = pd.date_range(d["start"], periods=d["days"], freq="D")
    return pd.DataFrame({k: pd.Series(v, index=idx, dtype=float) for k, v in d["gen"].items()})


def growth(part, kind):
    """Yearly growth of installed solar or wind capacity, 2 years to the latest (ENTSO-E 14.1.A via Spotrank)."""
    cap = gen_json(part).get("cap") or {}
    ys = sorted(cap)
    if len(ys) < 3:
        return 0.0
    c1, c0 = cap[ys[-1]].get(kind), cap[ys[-3]].get(kind)
    if not c1 or not c0:
        return 0.0
    return float(min(max((c1 / c0) ** 0.5 - 1, 0.0), 0.2))


def combine(df, parts, shift=0.0):
    out = df.copy()
    for c in COLS:
        out[c] = sum(out[f"{p}:{c}"] for p in parts)
    out["rl"] = (out["load"] - out["solar"] - out["wind"] - out["hydro"] - out["mustrun"]) / 1000 + shift
    out["solar_share"] = out["solar"] / out["load"]
    return out


def load_daily(z, cfg, today):
    parts = cfg["parts"]
    idx = pd.date_range("2021-01-01", today + dt.timedelta(days=20), freq="D")   # future rows carry the weather forecast
    ds = [d.strftime("%Y-%m-%d") for d in idx]
    drv, pr, fu = drivers_all(), prices_all(), fuels_all()
    df = pd.DataFrame(index=idx)
    for p in parts:
        g = gen_frame(p).reindex(idx)
        have = g.notna().any(axis=1)
        df[f"{p}:load"] = pd.Series([drv.get(x, {}).get((p, "load")) for x in ds], index=idx, dtype=float)
        df[f"{p}:solar_da"] = pd.Series([drv.get(x, {}).get((p, "solar")) for x in ds], index=idx, dtype=float)
        df[f"{p}:wind_da"] = pd.Series([drv.get(x, {}).get((p, "wind")) for x in ds], index=idx, dtype=float)
        for c, groups in (("solar", ["solar"]), ("wind", ["wind"]), ("hydro", ["hydro_ror", "hydro_storage"]),
                          ("mustrun", ["nuclear", "biomass"])):
            s = sum(g[k].fillna(0) if k in g else 0 for k in groups)
            df[f"{p}:{c}"] = pd.Series(np.where(have, s, np.nan), index=idx)
    df["price"] = pd.Series([pr.get(x, {}).get(cfg["price"]) for x in ds], index=idx, dtype=float)
    df["ttf"] = pd.Series([fu.get(x, {}).get("ttf") for x in ds], index=idx, dtype=float).ffill()
    df["eua"] = pd.Series([fu.get(x, {}).get("eua") for x in ds], index=idx, dtype=float).ffill()
    df["weekend"] = [1.0 if d.weekday() >= 5 else 0.0 for d in idx]
    df["holiday"] = [1.0 if is_holiday(d.date(), cfg["holidays"]) else 0.0 for d in idx]
    wpath = os.path.join("data", "zones", z, "weather.csv")
    if os.path.exists(wpath):
        w = pd.read_csv(wpath, parse_dates=["date"])
        for p in parts:
            s = w[w.part == p].set_index("date")["t_mean"]
            df[f"{p}:t"] = s.reindex(idx)
    return combine(df, parts)


# ---------- price model ----------
def design(df, gas, k):
    """k = (RL0, RL90, RL15, extra terms): centring point, the 90th percentile of residual load (scarcity above it), the 15th
    percentile (surplus below it) and the zone's extra terms (zones.py)."""
    rl0, rl_hi = k[0], k[1]
    rl = df["rl"].clip(k[4], k[5]) if len(k) > 5 else df["rl"]   # never extrapolate beyond the residual load seen in the fit
    X = pd.DataFrame(index=df.index)
    X["const"] = 1.0
    X["gas"] = gas
    X["eua"] = df["eua"]
    X["gas_rl"] = gas * (rl - rl0)
    X["rl"] = rl - rl0
    X["solar_share"] = df["solar_share"]
    X["weekend"] = df["weekend"]
    X["holiday"] = df["holiday"]
    X["gas_scarcity"] = gas * np.maximum(rl - rl_hi, 0)   # the merit order steepens on the tightest days
    extra = k[3] if len(k) > 3 else ()
    if "scarcity" in extra:      # scarcity that does not scale with gas (hydro/nuclear systems)
        X["scarcity"] = np.maximum(rl - rl_hi, 0)
    if "surplus" in extra:       # prices flatten towards zero when wind and nuclear exceed demand
        X["surplus"] = np.minimum(rl - k[2], 0)
    if "no_gas_rl" in extra:     # gas is rarely marginal: keep gas as a level, not as the slope of the merit order
        X = X.drop(columns=["gas_rl", "gas_scarcity"])
    return X


def fit_price(df, rl0, until=None):
    d = df.dropna(subset=["price", "ttf", "eua", "rl", "solar_share"])
    d = d[d.index >= FIT_FROM]
    if until:
        d = d[d.index < until]
    X = design(d, d["ttf"], rl0)
    w = np.sqrt(0.5 ** (np.asarray((d.index[-1] - d.index).days, dtype=float) / HALF_LIFE))   # recent days count more
    beta, *_ = np.linalg.lstsq(X.values * w[:, None], d["price"].values * w, rcond=None)
    return dict(zip(X.columns, beta)), d["price"].values - X.values @ beta, d


def predict(beta, df, gas, rl0):
    X = design(df, gas, rl0)
    return X.values @ np.array([beta[c] for c in X.columns])


def monthly_error(df, beta, rl0):
    d = df.dropna(subset=["price", "ttf", "eua", "rl", "solar_share"]).copy()
    d["pred"] = predict(beta, d, d["ttf"], rl0)
    m = d.groupby(d.index.to_period("M")).agg(actual=("price", "mean"), pred=("pred", "mean"), n=("price", "size"))
    return m[m["n"] >= 25]


# ---------- future months ----------
def analog_days(df, cfg, month):
    y, mo = int(month[:4]), int(month[5:7])
    parts, rows = cfg["parts"], []
    need = [f"{p}:{c}" for p in parts for c in COLS]
    for ay in ANALOG_YEARS:
        part = df[(df.index.year == ay) & (df.index.month == mo)].dropna(subset=need)
        if len(part) < 20:
            continue
        years = (dt.date(y, mo, 15) - dt.date(ay, mo, 15)).days / 365.25
        p = part.copy()
        for q in parts:
            for k in ("solar", "wind"):
                p[f"{q}:{k}"] = p[f"{q}:{k}"] * (1 + growth(q, k)) ** years
        p["analog_year"] = ay
        rows.append(p)
    a = pd.concat(rows)
    a["weekend"] = [1.0 if d.weekday() >= 5 else 0.0 for d in a.index]
    a["holiday"] = [1.0 if is_holiday(d.date(), cfg["holidays"]) else 0.0 for d in a.index]
    return combine(a, parts)


def month_price(beta, rl0, cfg, days, ttf, eua, rl_shift=0.0):
    d = combine(days, cfg["parts"], rl_shift)
    d["eua"] = eua
    return float(np.mean(predict(beta, d, pd.Series(ttf, index=d.index), rl0)))


# ---------- renewables for the current month ----------
# (one tab per country of the price region; "ctx" only when the region has a second country)
def renewables(z, cfg, df, today, days):
    path = os.path.join("data", "zones", z, "res_weather_daily.csv")
    if not os.path.exists(path):
        return {}, {}
    w = pd.read_csv(path, parse_dates=["date"])
    regions = {"zone": cfg["parts"][0]}
    if len(cfg["parts"]) > 1:
        regions["ctx"] = cfg["parts"][1]
    out, fit = {}, {}
    for region, p in regions.items():
        for kind in ("solar", "wind"):
            act = df[f"{p}:{kind}"].dropna()
            official = df[f"{p}:{kind}_da"]
            sub = w[(w.region == region) & (w.kind == kind)]
            idx_hist = sub[sub.source == "archive"].set_index("date")["value"].combine_first(sub[sub.source == "forecast"].set_index("date")["value"])
            fc = sub[sub.source == "forecast"].set_index("date")["value"]
            p10 = sub[sub.source == "ens_p10"].set_index("date")["value"]
            p90 = sub[sub.source == "ens_p90"].set_index("date")["value"]
            both = pd.concat([act.rename("g"), idx_hist.rename("x")], axis=1).dropna()
            both = both[both.index < pd.Timestamp(today)].tail(45)
            f = None
            if len(both) >= 15:
                if kind == "solar":
                    k, a = float((both.g * both.x).sum() / (both.x ** 2).sum()), 0.0
                else:
                    k, a = np.polyfit(both.x, both.g, 1)
                f = (lambda x, k=k, a=a: max(a + k * x, 0.0))
                err = float(np.sqrt(np.mean((both.g - [f(x) for x in both.x]) ** 2)))
                fit[f"{region}_{kind}"] = {"slope": round(float(k), 2), "intercept": round(float(a), 1), "days": len(both), "rmse_mw": round(err, 1)}
            for d in days:
                rec = None
                if d in act.index and d < pd.Timestamp(today):
                    rec = {"v": float(act[d]), "src": "actual"}
                elif pd.notna(official.get(d)) and d <= pd.Timestamp(today) + pd.Timedelta(days=1):
                    rec = {"v": float(official[d]), "src": "official"}
                elif f is not None and d in fc.index:
                    rec = {"v": f(fc[d]), "src": "forecast"}
                if rec and rec["src"] != "actual" and f is not None and d in p10.index and d in p90.index:
                    lo, hi = sorted((f(p10[d]), f(p90[d])))
                    rec.update(lo=min(lo, rec["v"]), hi=max(hi, rec["v"]))
                if rec is None:
                    hist = act[(act.index.month == d.month) & (act.index.day == d.day) & (act.index.year.isin(ANALOG_YEARS)) & (act.index.year < d.year)]
                    if len(hist):
                        v = hist * [(1 + growth(p, kind)) ** ((d - i).days / 365.25) for i in hist.index]
                        rec = {"v": float(v.mean()), "src": "normal"}
                if rec:
                    out.setdefault(d.strftime("%Y-%m-%d"), {})[f"{region}_{kind}"] = {
                        k2: (round(v2 / 1000, 3) if isinstance(v2, float) else v2) for k2, v2 in rec.items()}
    return out, fit


# ---------- current month ----------
def nowcast(z, cfg, df, beta, rl0, today, ttf_now, eua_now):
    parts = cfg["parts"]
    cur = f"{today.year}-{today.month:02d}"
    days = pd.date_range(f"{cur}-01", periods=calendar.monthrange(today.year, today.month)[1], freq="D")
    allp = prices_all()
    known = {d: allp[d.strftime("%Y-%m-%d")][cfg["price"]] for d in days
             if cfg["price"] in allp.get(d.strftime("%Y-%m-%d"), {})}
    res, res_fit = renewables(z, cfg, df, today, days)
    region_of = {p: r for p, r in zip(parts, ("zone", "ctx", "ctx2", "ctx3", "ctx4"))}
    lm = {}
    for p in parts:   # load vs temperature per country (heating/cooling degree days, weekday, holiday)
        tcol = f"{p}:t"
        hist = df.dropna(subset=[f"{p}:load", tcol]) if tcol in df else pd.DataFrame()
        hist = hist[(hist.index >= "2024-01-01") & (hist.index < pd.Timestamp(today))] if len(hist) else hist
        if len(hist) < 200:
            continue
        lx = lambda d, tcol=tcol: np.column_stack([np.ones(len(d)), np.maximum(15.5 - d[tcol], 0), np.maximum(d[tcol] - 22, 0),
                                                   [1.0 if x.weekday() == 5 else 0.0 for x in d.index], [1.0 if x.weekday() == 6 else 0.0 for x in d.index],
                                                   [1.0 if is_holiday(x.date(), cfg["holidays"]) else 0.0 for x in d.index]])
        b, *_ = np.linalg.lstsq(lx(hist), hist[f"{p}:load"].values, rcond=None)
        level = float(np.mean((hist[f"{p}:load"].values - lx(hist) @ b)[-30:]))
        lm[p] = (lx, b, level)
    recent = {p: df[df.index < pd.Timestamp(today)].dropna(subset=[f"{p}:hydro"]).tail(14) for p in parts}

    def est(d):
        """Drivers for a day without full ENTSO-E actuals: day-ahead load where published, else the temperature model;
        solar/wind from actuals, the official day-ahead or the weather forecast; hydro and nuclear at their last 2 weeks."""
        row = {"weekend": 1.0 if d.weekday() >= 5 else 0.0, "holiday": 1.0 if is_holiday(d.date(), cfg["holidays"]) else 0.0}
        rr = res.get(d.strftime("%Y-%m-%d"), {})
        for p in parts:
            load = df[f"{p}:load"].get(d)
            if pd.isna(load):
                t = df[f"{p}:t"].get(d) if f"{p}:t" in df else None
                if p not in lm or t is None or pd.isna(t):
                    return None
                lx, b, level = lm[p]
                load = float((lx(pd.DataFrame({f"{p}:t": [t]}, index=[d])) @ b)[0]) + level
            row[f"{p}:load"] = float(load)
            for k in ("solar", "wind"):
                v = df[f"{p}:{k}"].get(d)
                if pd.isna(v):
                    rec = rr.get(f"{region_of[p]}_{k}")
                    v = rec["v"] * 1000 if rec else float(recent[p][f"{p}:{k}"].mean())
                row[f"{p}:{k}"] = float(v)
            for k in ("hydro", "mustrun"):
                v = df[f"{p}:{k}"].get(d)
                row[f"{p}:{k}"] = float(v) if pd.notna(v) else float(recent[p][f"{p}:{k}"].mean())
        return combine(pd.DataFrame([row], index=[d]), parts)

    analog = analog_days(df, cfg, cur)
    tcol = f"{parts[0]}:t"
    out = []
    for d in days:
        t = df[tcol].get(d) if tcol in df else None
        tt = round(float(t), 1) if t is not None and pd.notna(t) else None
        if d in known:
            rlv = df["rl"].get(d)
            if pd.isna(rlv):
                x = est(d)
                rlv = float(x["rl"].iloc[0]) if x is not None else None
            out.append({"date": d.date().isoformat(), "price": round(float(known[d]), 2), "source": "actual", "t_mean": tt,
                        "rl_gw": round(float(rlv), 2) if rlv is not None and pd.notna(rlv) else None})
            continue
        x = est(d) if d >= pd.Timestamp(today) else None
        if x is not None:
            x["eua"] = eua_now
            p = float(predict(beta, x, pd.Series([ttf_now], index=[d]), rl0)[0])
            out.append({"date": d.date().isoformat(), "price": round(p, 2), "source": "weather forecast", "t_mean": tt,
                        "rl_gw": round(float(x["rl"].iloc[0]), 2)})
        else:
            same = analog[analog.index.day == d.day]
            same = same if len(same) else analog
            p = month_price(beta, rl0, cfg, same, ttf_now, eua_now)
            clim = df[(df.index.month == d.month) & (df.index.day == d.day) & (df.index.year.isin(ANALOG_YEARS))][tcol] if tcol in df else pd.Series(dtype=float)
            out.append({"date": d.date().isoformat(), "price": round(p, 2), "source": "normal",
                        "rl_gw": round(float(same["rl"].mean()), 2),
                        "t_mean": round(float(clim.mean()), 1) if clim.notna().any() else None})
    for o in out:
        o["res"] = res.get(o["date"], {})
    return out, res_fit


# ---------- views ----------
def load_views(z):
    p = os.path.join("drivers", "zones", z, "views.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# ---------- main ----------
def run(z, today):
    cfg = ZONES[z]
    df = load_daily(z, cfg, today)
    fitd = df.dropna(subset=["price", "rl"])
    rlf = fitd[fitd.index >= FIT_FROM]["rl"]
    rl0 = (round(float(rlf.median()), 1), round(float(rlf.quantile(0.9)), 1), round(float(rlf.quantile(0.15)), 1), tuple(cfg.get("terms", ())),
           round(float(rlf.min()), 1), round(float(rlf.max()), 1))
    beta_test, _, _ = fit_price(df, rl0, until=TEST_FROM)
    oos = monthly_error(df[df.index >= TEST_FROM], beta_test, rl0)
    beta, resid, fitted = fit_price(df, rl0)
    ins = monthly_error(df, beta, rl0)
    month_rmse = float(np.sqrt(np.mean((ins.tail(12)["actual"] - ins.tail(12)["pred"]) ** 2)))   # last 12 full months
    oos_rmse = float(np.sqrt(np.mean((oos["actual"] - oos["pred"]) ** 2))) if len(oos) else None
    r2 = 1 - np.var(resid) / np.var(fitted["price"])

    with open(v1.FWD, encoding="utf-8") as f:
        fwd = json.load(f)["markets"]
    hist = v1.read_history()
    cur = f"{today.year}-{today.month:02d}"
    months = [v1.month_add(cur, k) for k in range(0, HORIZON + 1)]
    pc = cfg["price"]
    fmk = fwd.get(cfg["forward"])
    if fmk and fmk.get("contracts"):
        fwd_z, fwd_src = v1.monthly_curve(fmk["contracts"], months, v1.seasonal_shape(hist, pc))
    else:
        fwd_z, fwd_src = {m: None for m in months}, {m: "no contract" for m in months}
    ttf_fwd, _ = v1.monthly_curve(fwd["TTF"]["contracts"], months, v1.seasonal_shape(hist, "ttf"))
    eua = v1.eua_curve(fwd["EUA"]["contracts"], months)
    ttf_now = float(df["ttf"].dropna().iloc[-1])
    eua_now = float(df["eua"].dropna().iloc[-1])
    ttf_fwd[cur] = ttf_fwd.get(cur) or hist.get(cur, {}).get("ttf") or ttf_now

    views = load_views(z)
    agents = (views or {}).get("agents", {})
    expanded = {n: v1.expand_views(a.get("periods")) for n, a in agents.items()}
    gas_user = v1.load_gas_input()
    corr = dict(v1.DEFAULT_CORR)
    for k, v in ((views or {}).get("correlations") or {}).items():
        a, b = k.split("|")
        corr[frozenset((a, b))] = v
    model_sd = oos_rmse or month_rmse
    now, res_fit = nowcast(z, cfg, df, beta, rl0, today, ttf_now, eua_now)
    now_mean = float(np.mean([d["price"] for d in now]))
    left = sum(1 for d in now if d["source"] != "actual") / len(now)

    rows = []
    for m in months:
        days = analog_days(df, cfg, m)
        if m in gas_user:
            g_lo, g_ba, g_hi, g_src = gas_user[m]["low"], gas_user[m]["base"], gas_user[m]["high"], "user"
        elif expanded.get("gas", {}).get(m):
            v = expanded["gas"][m]
            g_lo, g_ba, g_hi, g_src = v["low"], v["base"], v["high"], "view"
        else:
            st = v1.sigma_at(v1.VOL["ttf"], 0.1)
            g_ba = ttf_fwd[m]
            g_lo, g_hi, g_src = g_ba * math.exp(-Z * st), g_ba * math.exp(Z * st), "default"
        if m == cur and m not in gas_user:
            g_ba = ttf_now
        ev = expanded.get("carbon", {}).get(m)
        e_lo, e_ba, e_hi = (ev["low"], ev["base"], ev["high"]) if ev else (eua[m] * 0.9, eua[m], eua[m] * 1.1)
        if m == cur:
            e_ba = eua_now
        rl_b = sum((expanded.get(n, {}).get(m) or {}).get("rl_base", 0.0) for n in agents)
        adder = sum((expanded.get(n, {}).get(m) or {}).get("adder_base", 0.0) for n in agents)
        pr = lambda **kw: month_price(beta, rl0, cfg, days, kw.get("g", g_ba), kw.get("e", e_ba), kw.get("rl", rl_b))
        b0 = pr()
        # current month: the panel's GW views and adders apply to the days not yet published (the nowcast holds nuclear,
        # hydro and imports at their last two weeks, so e.g. a reactor returning from outage only enters through the panel)
        base = (now_mean + (adder + b0 - pr(rl=0.0)) * left) if m == cur else b0 + adder
        per_gw = pr(rl=rl_b + 1.0) - b0
        contrib = {"gas": (0.0, max(pr(g=g_hi) - b0, 0), max(b0 - pr(g=g_lo), 0)),
                   "carbon": (0.0, max(pr(e=e_hi) - b0, 0), max(b0 - pr(e=e_lo), 0))}
        for n in agents:
            if n in ("gas", "carbon"):
                continue
            v = expanded.get(n, {}).get(m) or {}
            up = dn = 0.0
            if "rl_high" in v:
                up += max(pr(rl=rl_b + v["rl_high"] - v.get("rl_base", 0)) - b0, 0)
                dn += max(b0 - pr(rl=rl_b + v["rl_low"] - v.get("rl_base", 0)), 0)
            if "adder_high" in v:
                up = math.hypot(up, max(v["adder_high"] - v.get("adder_base", 0), 0))
                dn = math.hypot(dn, max(v.get("adder_base", 0) - v["adder_low"], 0))
            b_eff = (b0 - pr(rl=rl_b - v.get("rl_base", 0.0))) + v.get("adder_base", 0.0)
            contrib[n] = (b_eff, up, dn)
        sv = expanded.get("stats", {}).get(m) or {}
        if "adder_high" not in sv:   # the statistician's range already is the model's own error; don't count it twice
            contrib["model"] = (0.0, Z * model_sd, Z * model_sd)
        if m == cur:
            contrib = {k: (b * left, u * left, d * left) for k, (b, u, d) in contrib.items()}
        names = list(contrib)
        comb = lambda i: math.sqrt(max(sum((1.0 if a == b else corr.get(frozenset((a, b)), 0.0)) * contrib[a][i] * contrib[b][i]
                                           for a in names for b in names), 0))
        dd = combine(days, cfg["parts"], rl_b)
        rows.append({"month": m, "base": round(base, 2), "optimistic": round(max(base - comb(2), 0), 2), "conservative": round(base + comb(1), 2),
                     "forward": round(fwd_z[m], 2) if fwd_z.get(m) is not None else None, "forward_source": fwd_src.get(m),
                     "ttf_fwd": round(ttf_fwd[m], 2), "eua_fwd": round(eua[m], 2), "fair_value": round(b0, 2),
                     "ttf_scen": [round(g_lo, 2), round(g_ba, 2), round(g_hi, 2), g_src],
                     "eua_scen": [round(e_lo, 2), round(e_ba, 2), round(e_hi, 2), "view" if ev else "default"],
                     "drivers": {"load_gw": round(dd["load"].mean() / 1000, 2), "solar_gw": round(dd["solar"].mean() / 1000, 2),
                                 "wind_gw": round(dd["wind"].mean() / 1000, 2), "hydro_gw": round(dd["hydro"].mean() / 1000, 2),
                                 "mustrun_gw": round(dd["mustrun"].mean() / 1000, 2),
                                 "zone_load_gw": round(dd[f"{cfg['parts'][0]}:load"].mean() / 1000, 2),
                                 "zone_solar_gw": round(dd[f"{cfg['parts'][0]}:solar"].mean() / 1000, 2),
                                 "zone_wind_gw": round(dd[f"{cfg['parts'][0]}:wind"].mean() / 1000, 2),
                                 "rl_gw": round(dd["rl"].mean(), 2), "rl_shift_gw": round(rl_b, 2),
                                 "eur_per_gw": round(per_gw, 2), "adder": round(adder, 2)},
                     "gas_cap": None, "band": "driver panel" if agents else "market default",
                     "contributions": {k: [round(b, 2), round(u, 2), round(d, 2)] for k, (b, u, d) in contrib.items()}})

    act = [d["price"] for d in now if d["source"] == "actual"]
    adj = adjust.apply(rows, adjust.load(z), cur, left, float(np.mean(act)) if act else None)

    def avg(key, ms):
        vals = [next(r[key] for r in rows if r["month"] == m) for m in ms if any(r["month"] == m for r in rows)]
        vals = [v for v in vals if v is not None]
        return round(v1.hw_mean(vals, ms), 2) if vals and len(vals) == len(ms) else None
    nxt = v1.month_add(cur, 1)
    q_start = v1.month_add(cur, (3 - (today.month - 1) % 3))
    nq = [q_start, v1.month_add(q_start, 1), v1.month_add(q_start, 2)]
    tiles = []
    for label, ms in ((f"This month · {cur}", [cur]), (f"Next month · {nxt}", [nxt]),
                      (f"Next quarter · {q_start[:4]}-Q{(int(q_start[5:7]) - 1) // 3 + 1}", nq),
                      (f"Cal-{str(today.year + 1)[2:]}", v1.block_months(str(today.year + 1))),
                      (f"Cal-{str(today.year + 2)[2:]}", v1.block_months(str(today.year + 2)))):
        tiles.append({"label": label, "months": ms, "base": avg("base", ms), "optimistic": avg("optimistic", ms),
                      "conservative": avg("conservative", ms), "forward": avg("forward", ms)})
    history = [{"month": m, "actual": round(hist[m][pc], 2), "ttf": round(hist[m]["ttf"], 2), "eua": round(hist[m]["eua"], 2),
                "days": int(hist[m]["days"])} for m in sorted(hist) if m >= v1.month_add(cur, -36) and hist[m].get(pc) not in (None, "")]
    gr = {p: {k: round(growth(p, k), 3) for k in ("solar", "wind")} for p in cfg["parts"]}
    fitinfo = {"coefficients": {k: round(float(v), 4) for k, v in beta.items()}, "rl0_gw": rl0[0], "rl_scarcity_gw": rl0[1], "rl_surplus_gw": rl0[2] if "surplus" in rl0[3] else None, "extra_terms": list(rl0[3]), "rl_range_gw": [rl0[4], rl0[5]], "daily_r2": round(float(r2), 3),
               "monthly_rmse_in_sample": round(month_rmse, 2), "in_sample_window": "last 12 full months", "monthly_rmse_out_of_sample": round(oos_rmse, 2) if oos_rmse else None,
               "band_model_sd": round(model_sd, 2), "test_from": TEST_FROM, "fit_from": FIT_FROM, "half_life_days": HALF_LIFE, "n_days": int(len(fitted)),
               "out_of_sample": [{"month": str(i), "actual": round(r.actual, 2), "model": round(r.pred, 2)} for i, r in oos.iterrows()],
               "in_sample_recent": [{"month": str(i), "actual": round(r.actual, 2), "model": round(r.pred, 2)} for i, r in ins.tail(12).iterrows()],
               "capacity_growth": gr, "analog_years": list(ANALOG_YEARS), "region": cfg["parts"]}
    cities = ", ".join(c for *_, c in cfg["weather"][cfg["parts"][0]])
    s_ttf = beta["gas"] + beta.get("gas_rl", 0.0) * (float(np.mean([r["drivers"]["rl_gw"] for r in rows[1:13]])) - rl0[0])
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "vintage": today.isoformat(),
           "model_version": 2, "zone": z, "label": cfg["label"], "unit": "EUR/MWh",
           "anchor": {"market": f"EEX {cfg['short']} Power Base futures (benchmark only)",
                      "trade_date": (fmk or {}).get("trade_date"), "ttf_trade_date": fwd["TTF"]["trade_date"],
                      "eua_trade_date": fwd["EUA"]["trade_date"]},
           "labels": {"zone": cfg["short"], "forward": f"EEX forward, {cfg['short']} base", "temp_cities": cities,
                      "region": cfg["region_label"],
                      "rl_def": f"residual load of {cfg['region_label']}: load − solar − wind − hydro − nuclear − biomass",
                      "res_regions": [{"key": k2, "label": cfg["res_labels"][k2], "rl": True} for k2 in ("zone", "ctx") if k2 in cfg["res_labels"]],
                      "agent_desc": cfg.get("agent_desc", {})},
           "fit": fitinfo, "nowcast": now, "renewables_fit": res_fit,
           "sensitivities": {"ttf": round(s_ttf, 3), "eua": round(beta["eua"], 3), "rmse": round(model_sd, 2), "r2": round(float(r2), 3),
                             "n": int(len(fitted)), "window": f"{FIT_FROM[:7]} to {fitted.index[-1]:%Y-%m}"},
           "settings": {"horizon_months": HORIZON, "analog_years": list(ANALOG_YEARS), "capacity_growth": gr},
           "views": {"as_of": (views or {}).get("as_of"), "present": bool(agents), "note": None, "gas_cap": None,
                     "agents": {n: {k: a.get(k) for k in ("title", "kind", "unit", "as_of", "rating", "rating_reason", "summary", "changes",
                                                         "previous", "direction", "skew", "confidence", "headline", "base_reason", "key_points",
                                                         "risks_up", "risks_down", "watch", "sources", "periods", "composer_edit", "shared")}
                                for n, a in agents.items()}},
           "gas_input": {"present": bool(gas_user), "private": False, "months": len(gas_user), "first": min(gas_user) if gas_user else None},
           "adjustment": adj, "tiles": tiles, "history": history, "forecast": rows}
    od = os.path.join("forecast", "zones", z)
    os.makedirs(os.path.join(od, "vintages"), exist_ok=True)
    olds = sorted(f for f in os.listdir(os.path.join(od, "vintages")) if f.endswith(".json") and f[:-5] < out["vintage"])
    prev = None
    if olds:
        with open(os.path.join(od, "vintages", olds[-1]), encoding="utf-8") as f:
            prev = json.load(f)
    out["changes"] = changes(prev, out)
    for path in (os.path.join(od, "latest.json"), os.path.join(od, "vintages", f"{out['vintage']}.json")):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    with open(os.path.join(od, "fit.json"), "w", encoding="utf-8") as f:
        json.dump(fitinfo, f, indent=1)
    with open(os.path.join(od, f"{z}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "base", "optimistic", "conservative", "forward_benchmark", "ttf_used", "eua_used",
                    "region_load_gw", "region_solar_gw", "region_wind_gw", "region_hydro_gw", "region_nuclear_biomass_gw", "residual_load_gw",
                    "model_base", "model_optimistic", "model_conservative"])
        for r in rows:
            dr = r["drivers"]
            w.writerow([r["month"], r["base"], r["optimistic"], r["conservative"], r["forward"], r["ttf_scen"][1], r["eua_scen"][1],
                        dr["load_gw"], dr["solar_gw"], dr["wind_gw"], dr["hydro_gw"], dr["mustrun_gw"], dr["rl_gw"],
                        r["model"]["base"], r["model"]["optimistic"], r["model"]["conservative"]])
    sd = os.path.join("site", "data", z)
    os.makedirs(sd, exist_ok=True)
    shutil.copyfile(os.path.join(od, "latest.json"), os.path.join(sd, "forecast.json"))
    shutil.copyfile(os.path.join(od, f"{z}.csv"), os.path.join(sd, f"{z}.csv"))
    print(f"{z}: RL0/RL90 {rl0[:2]} GW, daily R² {r2:.2f}, monthly error in/out of sample {month_rmse:.1f}/{oos_rmse and round(oos_rmse, 1)}; "
          + ", ".join(f"{t['label']} {t['base']} (fwd {t['forward']})" for t in tiles))
    return out


def changes(prev, cur):
    if not prev:
        return {"since": None, "items": []}
    p = {r["month"]: r for r in prev["forecast"]}
    items = []
    for r in cur["forecast"]:
        o = p.get(r["month"])
        if o:
            adj_now = r["base"] - (r.get("model") or r)["base"]
            adj_old = o["base"] - (o.get("model") or o)["base"]
            items.append({"month": r["month"], "base_change": round(r["base"] - o["base"], 2), "from_adjustment": round(adj_now - adj_old, 2),
                          "from_forward": round((r.get("forward") or 0) - (o.get("forward") or 0), 2), "from_spread": 0.0,
                          "from_views": 0.0, "ttf_change": round(r["ttf_scen"][1] - o["ttf_scen"][1], 2), "by_agent": {}})
    return {"since": prev.get("vintage"), "items": items}


def main():
    today = dt.date.today()
    zs = [a for a in sys.argv[1:] if a in ZONES] or list(ZONES)
    for z in zs:
        try:
            run(z, today)
        except Exception as e:   # noqa: BLE001  one zone failing must not stop the others
            import traceback
            traceback.print_exc()
            print(f"{z}: failed {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
