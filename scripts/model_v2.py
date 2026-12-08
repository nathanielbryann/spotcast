"""Spotcast v2: daily fundamental model for Italy North (IT-NORD). The base case is the model; EEX forwards are a benchmark.

Daily price model, fitted on 2023 onwards:
    price = a + b·gas + c·EUA + d·gas·RL + e·RL + f·solar share + weekend/holiday terms
gas = TTF (from 2027 with Italy's gas cap: only part of TTF above 58.9 reaches power prices), RL = residual load in GW:
load − solar − wind − hydro − net imports (foreign borders and Centre-North). The gas×RL term lets the margin over fuel cost
grow when the zone is tight and when gas is expensive.

Monthly forecast: each future month is simulated day by day from the same calendar month in recent years (2024–2026):
their load, wind, hydro and imports, with solar scaled to today's capacity growth, then shifted by the driver panel's
physical views (GW of residual load) and priced with that month's gas and carbon. The month is the average of its days,
so tight and slack days both count.

Current month: actual prices for days already published; the next days covered by the Open-Meteo forecast use
weather-driven load and solar with recent hydro and imports; the rest of the month uses normal days.

Writes forecast/latest.json (same shape as v1 plus a benchmark block), forecast/IT-NORD.csv, vintages, site data, and
forecast/model_v2_fit.json (coefficients, fit, out-of-sample test).
"""
import calendar
import csv
import datetime as dt
import json
import math
import os
import shutil
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import adjust                # noqa: E402  (your own adjustment, drivers/adjustments.csv)
import build_history as bh   # noqa: E402
import model as v1           # noqa: E402  (forward curve helpers, views, gas cap, correlations)

FUND = "data/fundamentals/itnord_daily.csv"
WEATHER = "data/fundamentals/weather_daily.csv"
OUT_DIR = "forecast"
SITE_DATA = "site/data/forecast.json"
FIT_FROM = "2023-01-01"
TEST_FROM = "2026-01-01"          # out-of-sample check: fit before, test after
ANALOG_YEARS = (2024, 2025, 2026)
SOLAR_GROWTH = 0.12               # installed PV growth per year (Italy ~49 GW end-Oct 2026, +6-8 GW/yr; Terna via weather agent)
HORIZON = 24
Z = v1.Z


# ---------- data ----------
def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def is_holiday(d):
    fixed = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
    return (d.month, d.day) in fixed or d == easter(d.year) + dt.timedelta(days=1) or (d.month == 8 and 10 <= d.day <= 20)


def load_daily():
    prices = bh.daily_prices()
    fuels = bh.daily_fuels()
    f = pd.read_csv(FUND, parse_dates=["date"]).set_index("date")
    df = pd.DataFrame(index=f.index)
    df["price"] = [prices.get(d.strftime("%Y-%m-%d"), {}).get("IT-NORD") for d in df.index]
    df["ttf"] = [fuels.get(d.strftime("%Y-%m-%d"), {}).get("ttf") for d in df.index]
    df["eua"] = [fuels.get(d.strftime("%Y-%m-%d"), {}).get("eua") for d in df.index]
    df[["ttf", "eua"]] = df[["ttf", "eua"]].astype(float).ffill()
    for c in ("load", "solar", "wind", "hydro", "net_import_foreign", "net_import_cnor", "gas"):
        df[c] = f[c] if c in f else np.nan
    df["wind"] = df["wind"].fillna(0)
    df["rl"] = (df["load"] - df["solar"] - df["wind"] - df["hydro"] - df["net_import_foreign"] - df["net_import_cnor"]) / 1000
    df["solar_share"] = df["solar"] / df["load"]
    df["weekend"] = [1.0 if d.weekday() >= 5 else 0.0 for d in df.index]
    df["holiday"] = [1.0 if is_holiday(d.date()) else 0.0 for d in df.index]
    if os.path.exists(WEATHER):
        w = pd.read_csv(WEATHER, parse_dates=["date"]).set_index("date")
        df = df.join(w[["t_mean", "radiation_mj"]], how="left")
    return df


# ---------- price model ----------
FEATS = ["gas", "eua", "gas_rl", "rl", "solar_share", "weekend", "holiday"]


def design(df, gas):
    X = pd.DataFrame(index=df.index)
    X["const"] = 1.0
    X["gas"] = gas
    X["eua"] = df["eua"]
    X["gas_rl"] = gas * (df["rl"] - RL0)
    X["rl"] = df["rl"] - RL0
    X["solar_share"] = df["solar_share"]
    X["weekend"] = df["weekend"]
    X["holiday"] = df["holiday"]
    return X


RL0 = 15.0   # GW, centring point for the residual-load terms


def fit_price(df, until=None):
    d = df.dropna(subset=["price", "ttf", "eua", "rl", "solar_share"])
    d = d[d.index >= FIT_FROM]
    if until:
        d = d[d.index < until]
    X = design(d, d["ttf"])
    beta, *_ = np.linalg.lstsq(X.values, d["price"].values, rcond=None)
    res = d["price"].values - X.values @ beta
    return dict(zip(X.columns, beta)), res, d


def predict(beta, df, gas):
    X = design(df, gas)
    return X.values @ np.array([beta[c] for c in X.columns])


def monthly_error(df, beta):
    """Monthly mean error of the daily model (used for the residual band and the out-of-sample check)."""
    d = df.dropna(subset=["price", "ttf", "eua", "rl", "solar_share"]).copy()
    d["pred"] = predict(beta, d, d["ttf"])
    m = d.groupby(d.index.to_period("M")).agg(actual=("price", "mean"), pred=("pred", "mean"), n=("price", "size"))
    m = m[m["n"] >= 25]
    return m


# ---------- drivers for a future month ----------
def analog_days(df, month, today):
    """Recent years' days of the same calendar month, with solar scaled to the target month's capacity."""
    y, mo = int(month[:4]), int(month[5:7])
    rows = []
    for ay in ANALOG_YEARS:
        part = df[(df.index.year == ay) & (df.index.month == mo)].dropna(subset=["load", "solar", "hydro", "net_import_foreign", "net_import_cnor"])
        if len(part) < 20:
            continue
        years = (dt.date(y, mo, 15) - dt.date(ay, mo, 15)).days / 365.25
        p = part.copy()
        p["solar"] = p["solar"] * (1 + SOLAR_GROWTH) ** years
        p["analog_year"] = ay
        rows.append(p)
    a = pd.concat(rows)
    a["weekend"] = [1.0 if d.weekday() >= 5 else 0.0 for d in a.index]
    a["holiday"] = [1.0 if is_holiday(d.date()) else 0.0 for d in a.index]
    return a


def with_rl(a, shift_gw=0.0):
    b = a.copy()
    b["rl"] = (b["load"] - b["solar"] - b["wind"] - b["hydro"] - b["net_import_foreign"] - b["net_import_cnor"]) / 1000 + shift_gw
    b["solar_share"] = b["solar"] / b["load"]
    return b


def month_price(beta, days, ttf, eua, cap_level, cap_p, rl_shift=0.0):
    d = with_rl(days, rl_shift)
    d["eua"] = eua
    gas = v1.gas_effective(ttf, cap_level, cap_p)
    return float(np.mean(predict(beta, d, pd.Series(gas, index=d.index))))


# ---------- renewables for the current month ----------
RES_W = "data/fundamentals/res_weather_daily.csv"
RES_E = "data/fundamentals/res_daily.csv"


def renewables(df, today, days):
    """Daily solar and wind (MW) for Italy North and all of Italy: actual, forecast (weather index fitted to recent
    actuals; ENTSO-E's official day-ahead where published) with the ensemble 10-90% range, or normal."""
    if not os.path.exists(RES_W):
        return {}, {}
    w = pd.read_csv(RES_W, parse_dates=["date"])
    e = pd.read_csv(RES_E, parse_dates=["date"]).set_index("date") if os.path.exists(RES_E) else pd.DataFrame()
    try:
        ex = bh.load("spotrank_drivers_extra.json")
        it_hist = pd.DataFrame({k: ex["series"]["IT-ALL"].get(k) for k in ("solar", "wind")}, index=pd.to_datetime(ex["dates"]))
    except Exception:   # noqa: BLE001
        it_hist = pd.DataFrame()
    actual = {("nord", "solar"): df["solar"], ("nord", "wind"): df["wind"],
              ("it", "solar"): e.get("it_solar_act", pd.Series(dtype=float)), ("it", "wind"): e.get("it_wind_act", pd.Series(dtype=float))}
    official = {k: e.get(f"{k[0]}_{k[1]}_da", pd.Series(dtype=float)) for k in actual}
    out, fit = {}, {}
    for key, act in actual.items():
        region, kind = key
        sub = w[(w.region == region) & (w.kind == kind)]
        idx_hist = sub[sub.source == "archive"].set_index("date")["value"].combine_first(sub[sub.source == "forecast"].set_index("date")["value"])
        fc = sub[sub.source == "forecast"].set_index("date")["value"]
        p10 = sub[sub.source == "ens_p10"].set_index("date")["value"]
        p90 = sub[sub.source == "ens_p90"].set_index("date")["value"]
        act = act.dropna()
        both = pd.concat([act.rename("g"), idx_hist.rename("x")], axis=1).dropna()
        both = both[both.index < pd.Timestamp(today)].tail(45)
        if len(both) < 15:
            continue
        if kind == "solar":
            k = float((both.g * both.x).sum() / (both.x ** 2).sum())
            a = 0.0
        else:
            k, a = np.polyfit(both.x, both.g, 1)
        f = lambda x: max(a + k * x, 0.0)
        err = float(np.sqrt(np.mean((both.g - [f(x) for x in both.x]) ** 2)))
        fit[f"{region}_{kind}"] = {"slope": round(float(k), 2), "intercept": round(float(a), 1), "days": len(both), "rmse_mw": round(err, 1)}
        for d in days:
            ds = d.strftime("%Y-%m-%d")
            rec = None
            if d in act.index and d < pd.Timestamp(today):
                rec = {"v": float(act[d]), "src": "actual"}
            elif d in official[key].index and pd.notna(official[key].get(d)) and d <= pd.Timestamp(today) + pd.Timedelta(days=1) and official[key][d] > 0:
                rec = {"v": float(official[key][d]), "src": "official"}
            elif d in fc.index:
                rec = {"v": f(fc[d]), "src": "forecast"}
            if rec and rec["src"] != "actual" and d in p10.index and d in p90.index:
                lo, hi = sorted((f(p10[d]), f(p90[d])))
                rec.update(lo=min(lo, rec["v"]), hi=max(hi, rec["v"]))
            if rec is None:   # normal: same calendar day in recent years
                if region == "nord":
                    hist = df[(df.index.month == d.month) & (df.index.day == d.day) & (df.index.year.isin(ANALOG_YEARS)) & (df.index.year < d.year)]
                    v = hist[kind].dropna()
                    if kind == "solar":
                        v = v * [(1 + SOLAR_GROWTH) ** ((d - i).days / 365.25) for i in v.index]
                else:
                    h = it_hist[(it_hist.index.month == d.month) & (it_hist.index.day == d.day) & (it_hist.index.year >= 2024)] if len(it_hist) else pd.DataFrame()
                    v = h[kind].dropna() if kind in h else pd.Series(dtype=float)
                rec = {"v": float(v.mean()), "src": "normal"} if len(v) else None
            if rec:
                out.setdefault(ds, {})[f"{region}_{kind}"] = {k2: (round(v2 / 1000, 3) if isinstance(v2, float) else v2) for k2, v2 in rec.items()}
    return out, fit


# ---------- current month ----------
def nowcast(df, beta, today, ttf_now, eua_now):
    """Days so far: actual. Next days with a weather forecast: weather-driven load and solar, recent hydro and imports.
    Remaining days: normal (analog) days."""
    cur = f"{today.year}-{today.month:02d}"
    dim = calendar.monthrange(today.year, today.month)[1]
    days = pd.date_range(f"{cur}-01", periods=dim, freq="D")
    allp = bh.daily_prices()   # Spotrank has today's and, after the auction, tomorrow's prices
    known = pd.Series({d: allp[d.strftime("%Y-%m-%d")]["IT-NORD"] for d in days
                       if d.strftime("%Y-%m-%d") in allp and "IT-NORD" in allp[d.strftime("%Y-%m-%d")]})
    recent = df[df.index < pd.Timestamp(today)].dropna(subset=["hydro", "net_import_foreign", "net_import_cnor"]).tail(14)
    hist = df.dropna(subset=["load", "t_mean", "solar", "radiation_mj"])
    hist = hist[hist.index >= "2024-01-01"]
    # load vs temperature: heating and cooling degree days, weekday, holiday, month
    def lx(d):
        t = d["t_mean"]
        return np.column_stack([np.ones(len(d)), np.maximum(15.5 - t, 0), np.maximum(t - 22, 0),
                                [1.0 if x.weekday() == 5 else 0.0 for x in d.index], [1.0 if x.weekday() == 6 else 0.0 for x in d.index],
                                [1.0 if is_holiday(x.date()) else 0.0 for x in d.index]])
    lb, *_ = np.linalg.lstsq(lx(hist), hist["load"].values, rcond=None)
    lres = hist["load"].values - lx(hist) @ lb
    level = float(np.mean(lres[-30:]))   # recent level shift (demand trend, industry)
    solar_ratio = float((df["solar"] / df["radiation_mj"]).dropna().tail(21).median())
    wf = pd.read_csv(WEATHER, parse_dates=["date"]).set_index("date") if os.path.exists(WEATHER) else pd.DataFrame(columns=["t_mean", "radiation_mj"])
    w = wf[["t_mean", "radiation_mj"]].reindex(days)
    analog = analog_days(df, cur, today)
    res, res_fit = renewables(df, today, days)
    def est(d):   # residual-load row for a day with a weather forecast but no ENTSO-E actuals yet
        row = pd.DataFrame(index=[d])
        row["t_mean"] = w.loc[d, "t_mean"]
        load = float((lx(row) @ lb)[0]) + level
        rr = res.get(d.strftime("%Y-%m-%d"), {})
        solar = rr["nord_solar"]["v"] * 1000 if "nord_solar" in rr else solar_ratio * float(w.loc[d, "radiation_mj"])
        wind = rr["nord_wind"]["v"] * 1000 if "nord_wind" in rr else float(recent["wind"].mean())
        r = {"load": load, "solar": solar, "wind": wind, "hydro": float(recent["hydro"].mean()),
             "net_import_foreign": float(recent["net_import_foreign"].mean()), "net_import_cnor": float(recent["net_import_cnor"].mean()),
             "weekend": 1.0 if d.weekday() >= 5 else 0.0, "holiday": 1.0 if is_holiday(d.date()) else 0.0}
        return with_rl(pd.DataFrame([r], index=[d]))
    out = []
    for d in days:
        if d in known.index:
            t = w.loc[d, "t_mean"] if d in w.index else None
            rlv = df["rl"].get(d) if d in df.index else None
            if (rlv is None or pd.isna(rlv)) and t is not None and pd.notna(t):
                rlv = float(est(d)["rl"].iloc[0])
            out.append({"date": d.date().isoformat(), "price": round(float(known[d]), 2), "source": "actual",
                        "t_mean": round(float(t), 1) if t is not None and pd.notna(t) else None,
                        "rl_gw": round(float(rlv), 2) if rlv is not None and pd.notna(rlv) else None})
            continue
        if pd.notna(w.loc[d, "t_mean"]) and d >= pd.Timestamp(today):
            x = est(d)
            x["eua"] = eua_now
            p = float(predict(beta, x, pd.Series([ttf_now], index=[d]))[0])
            out.append({"date": d.date().isoformat(), "price": round(p, 2), "source": "weather forecast", "t_mean": round(float(w.loc[d, "t_mean"]), 1),
                        "rl_gw": round(float(x["rl"].iloc[0]), 2)})
        else:
            same = analog[(analog.index.day == d.day)]
            p = month_price(beta, same if len(same) else analog, ttf_now, eua_now, None, 0)
            clim = wf[(wf.index.month == d.month) & (wf.index.day == d.day) & (wf.index.year.isin(ANALOG_YEARS))]["t_mean"]
            rln = with_rl(same if len(same) else analog)["rl"].mean()
            out.append({"date": d.date().isoformat(), "price": round(p, 2), "source": "normal", "rl_gw": round(float(rln), 2),
                        "t_mean": round(float(clim.mean()), 1) if len(clim) else None})
    for o in out:
        o["res"] = res.get(o["date"], {})
    nowcast.res_fit = res_fit
    return out


# ---------- main ----------
def main():
    today = dt.date.today()
    df = load_daily()
    beta_test, _, _ = fit_price(df, until=TEST_FROM)
    oos = monthly_error(df[df.index >= TEST_FROM], beta_test)
    beta, res, fitted = fit_price(df)
    ins = monthly_error(df, beta)
    month_rmse = float(np.sqrt(np.mean((ins["actual"] - ins["pred"]) ** 2)))
    oos_rmse = float(np.sqrt(np.mean((oos["actual"] - oos["pred"]) ** 2))) if len(oos) else None
    r2 = 1 - np.var(res) / np.var(fitted["price"])

    with open(v1.FWD, encoding="utf-8") as f:
        fwd = json.load(f)["markets"]
    hist = v1.read_history()
    cur = f"{today.year}-{today.month:02d}"
    months = [v1.month_add(cur, k) for k in range(0, HORIZON + 1)]
    full = sorted(m for m in hist if m < cur and hist[m]["days"] >= 28)
    pun, pun_src = v1.monthly_curve(fwd["IT"]["contracts"], months, v1.seasonal_shape(hist, "PUN-proxy"))
    ttf_fwd, _ = v1.monthly_curve(fwd["TTF"]["contracts"], months, v1.seasonal_shape(hist, "ttf"))
    eua = v1.eua_curve(fwd["EUA"]["contracts"], months)
    ttf_now = float(df["ttf"].dropna().iloc[-1])
    eua_now = float(df["eua"].dropna().iloc[-1])
    ttf_fwd[cur] = ttf_fwd.get(cur) or hist.get(cur, {}).get("ttf") or ttf_now
    spread = {}
    for cm in range(1, 13):
        v = [hist[m]["IT-NORD"] - hist[m]["PUN-proxy"] for m in full[-24:] if int(m[5:7]) == cm]
        spread[cm] = sum(v) / len(v) if v else 0.0

    views = v1.load_views()
    agents = (views or {}).get("agents", {})
    expanded = {n: v1.expand_views(a.get("periods")) for n, a in agents.items()}
    gas_user = v1.load_gas_input()
    corr = dict(v1.DEFAULT_CORR)
    for k, v in ((views or {}).get("correlations") or {}).items():
        a, b = k.split("|")
        corr[frozenset((a, b))] = v

    # month error of the daily model, out of sample, sets the model's own uncertainty
    model_sd = oos_rmse or month_rmse
    now = nowcast(df, beta, today, ttf_now, eua_now)
    now_mean = float(np.mean([d["price"] for d in now]))
    left = sum(1 for d in now if d["source"] != "actual") / len(now)

    rows = []
    for m in months:
        cm = int(m[5:7])
        cap_level, cap_p = v1.cap_passthrough(views, m)
        days = analog_days(df, m, today)
        # gas level: user forecast > gas agent view > forward
        if m in gas_user:
            g_lo, g_ba, g_hi, g_src = gas_user[m]["low"], gas_user[m]["base"], gas_user[m]["high"], "user"
        elif expanded.get("gas", {}).get(m):
            v = expanded["gas"][m]
            g_lo, g_ba, g_hi, g_src = v["low"], v["base"], v["high"], "view"
        else:
            st = v1.sigma_at(v1.VOL["ttf"], 0.1)
            g_ba = ttf_fwd[m]
            g_lo, g_hi, g_src = g_ba * math.exp(-Z * st), g_ba * math.exp(Z * st), "default"
        if m == cur:
            g_ba = ttf_now if m not in gas_user else g_ba
        ev = expanded.get("carbon", {}).get(m)
        e_lo, e_ba, e_hi = (ev["low"], ev["base"], ev["high"]) if ev else (eua[m] * 0.9, eua[m], eua[m] * 1.1)
        if m == cur:
            e_ba = eua_now
        # physical views: residual-load shifts in GW (agents) and direct €/MWh adders (policy)
        rl_b = sum((expanded.get(n, {}).get(m) or {}).get("rl_base", 0.0) for n in agents)
        base = month_price(beta, days, g_ba, e_ba, cap_level, cap_p, rl_b)
        adder = sum((expanded.get(n, {}).get(m) or {}).get("adder_base", 0.0) for n in agents)
        if m == cur:
            base = now_mean
        base += adder * (left if m == cur else 1)
        contrib = {}
        pr = lambda **kw: month_price(beta, days, kw.get("g", g_ba), kw.get("e", e_ba), cap_level, cap_p, kw.get("rl", rl_b))
        b0 = pr()
        per_gw = pr(rl=rl_b + 1.0) - b0
        contrib["gas"] = (0.0, max(pr(g=g_hi) - b0, 0), max(b0 - pr(g=g_lo), 0))
        contrib["carbon"] = (0.0, max(pr(e=e_hi) - b0, 0), max(b0 - pr(e=e_lo), 0))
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
            b_eff = (b0 - pr(rl=rl_b - v.get("rl_base", 0.0))) + v.get("adder_base", 0.0)   # this agent's share of the base shift
            contrib[n] = (0.0 if m == cur else b_eff, up, dn)   # the current month is the nowcast, not shifted by views
        t = max((dt.date(int(m[:4]), cm, 15) - today).days / 365.25, 0)
        sv = expanded.get("stats", {}).get(m) or {}
        if "adder_high" not in sv:   # the statistician's range already is the model's own error; don't count it twice
            contrib["model"] = (0.0, Z * model_sd, Z * model_sd)
        if m == cur:
            contrib = {k: (b * left, u * left, d * left) for k, (b, u, d) in contrib.items()}
        names = list(contrib)
        def comb(i):
            return math.sqrt(max(sum((1.0 if a == b else corr.get(frozenset((a, b)), 0.0)) * contrib[a][i] * contrib[b][i]
                                     for a in names for b in names), 0))
        fwd_nord = pun[m] + spread[cm] if pun.get(m) is not None else None
        rows.append({"month": m, "base": round(base, 2), "optimistic": round(max(base - comb(2), 0), 2), "conservative": round(base + comb(1), 2),
                     "forward_pun": round(pun[m], 2) if pun.get(m) is not None else None, "forward_source": pun_src.get(m),
                     "nord_spread": round(spread[cm], 2), "forward_nord": round(fwd_nord, 2) if fwd_nord is not None else None,
                     "anchor": round(fwd_nord, 2) if fwd_nord is not None else None,
                     "ttf_fwd": round(ttf_fwd[m], 2), "eua_fwd": round(eua[m], 2), "fair_value": round(b0, 2),
                     "ttf_scen": [round(g_lo, 2), round(g_ba, 2), round(g_hi, 2), g_src], "eua_scen": [round(e_lo, 2), round(e_ba, 2), round(e_hi, 2), "view" if ev else "default"],
                     "drivers": {"load_gw": round(days["load"].mean() / 1000, 2), "solar_gw": round(days["solar"].mean() / 1000, 2),
                                 "wind_gw": round(days["wind"].mean() / 1000, 2), "hydro_gw": round(days["hydro"].mean() / 1000, 2),
                                 "imports_gw": round((days["net_import_foreign"].mean() + days["net_import_cnor"].mean()) / 1000, 2),
                                 "rl_gw": round(with_rl(days, rl_b)["rl"].mean(), 2), "rl_shift_gw": round(rl_b, 2),
                                 "eur_per_gw": round(per_gw, 2), "adder": round(adder, 2)},
                     "gas_cap": {"level": cap_level, "passthrough": cap_p} if cap_p else None,
                     "band": "driver panel" if agents else "market default",
                     "contributions": {k: [round(b, 2), round(u, 2), round(d, 2)] for k, (b, u, d) in contrib.items()}})

    act = [d["price"] for d in now if d["source"] == "actual"]
    adj = adjust.apply(rows, adjust.load("IT-NORD"), cur, left, float(np.mean(act)) if act else None)

    def avg(key, ms):
        ms = [m for m in ms if any(r["month"] == m for r in rows)]
        vals = [next(r[key] for r in rows if r["month"] == m) for m in ms]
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
        tiles.append({"label": label, "months": ms, "base": avg("base", ms), "optimistic": avg("optimistic", ms), "conservative": avg("conservative", ms),
                      "forward_pun": avg("forward_pun", ms), "forward_nord": avg("forward_nord", ms)})

    history = [{"month": m, "actual": round(hist[m]["IT-NORD"], 2), "pun": round(hist[m]["PUN-proxy"], 2),
                "ttf": round(hist[m]["ttf"], 2), "eua": round(hist[m]["eua"], 2), "days": int(hist[m]["days"])}
               for m in sorted(hist) if m >= v1.month_add(cur, -36)]
    fitinfo = {"coefficients": {k: round(float(v), 4) for k, v in beta.items()}, "rl0_gw": RL0, "daily_r2": round(float(r2), 3),
               "monthly_rmse_in_sample": round(month_rmse, 2), "monthly_rmse_out_of_sample": round(oos_rmse, 2) if oos_rmse else None,
               "test_from": TEST_FROM, "fit_from": FIT_FROM, "n_days": int(len(fitted)),
               "out_of_sample": [{"month": str(i), "actual": round(r.actual, 2), "model": round(r.pred, 2)} for i, r in oos.iterrows()],
               "solar_growth": SOLAR_GROWTH, "analog_years": list(ANALOG_YEARS)}
    trade_date = fwd["IT"]["trade_date"]
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "vintage": today.isoformat(),
           "model_version": 2, "zone": "IT-NORD", "label": "Italy North (IT-NORD)", "unit": "EUR/MWh",
           "anchor": {"market": "EEX Italian Power Base futures (benchmark only)", "trade_date": trade_date,
                      "ttf_trade_date": fwd["TTF"]["trade_date"], "eua_trade_date": fwd["EUA"]["trade_date"]},
           "fit": fitinfo, "nowcast": now, "renewables_fit": getattr(nowcast, "res_fit", {}),
           "sensitivities": {"ttf": round(beta["gas"] + beta["gas_rl"] * (float(np.mean([r["drivers"]["rl_gw"] for r in rows[1:13]])) - RL0), 3),
                             "eua": round(beta["eua"], 3), "rmse": round(model_sd, 2), "r2": round(float(r2), 3), "n": int(len(fitted)),
                             "window": f"{FIT_FROM[:7]} to {fitted.index[-1]:%Y-%m}"},
           "settings": {"horizon_months": HORIZON, "spread_months": 24, "solar_growth": SOLAR_GROWTH, "analog_years": list(ANALOG_YEARS)},
           "views": {"as_of": (views or {}).get("as_of"), "present": bool(agents), "note": (views or {}).get("composer_note"),
                     "gas_cap": (views or {}).get("gas_cap"),
                     "agents": {n: {k: a.get(k) for k in ("title", "kind", "unit", "as_of", "rating", "rating_reason", "summary", "changes",
                                                         "previous", "direction", "skew", "confidence", "headline", "base_reason", "key_points",
                                                         "risks_up", "risks_down", "watch", "sources", "periods", "composer_edit")}
                                for n, a in agents.items()}},
           "gas_input": {"present": bool(gas_user), "private": False, "months": len(gas_user), "first": min(gas_user) if gas_user else None},
           "adjustment": adj, "tiles": tiles, "history": history, "forecast": rows}
    os.makedirs(os.path.join(OUT_DIR, "vintages"), exist_ok=True)
    olds = sorted(f for f in os.listdir(os.path.join(OUT_DIR, "vintages")) if f.endswith(".json") and f[:-5] < out["vintage"])
    prev = None
    if olds:
        with open(os.path.join(OUT_DIR, "vintages", olds[-1]), encoding="utf-8") as f:
            prev = json.load(f)
    out["changes"] = changes(prev, out)
    for path in (os.path.join(OUT_DIR, "latest.json"), os.path.join(OUT_DIR, "vintages", f"{out['vintage']}.json")):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    with open(os.path.join(OUT_DIR, "model_v2_fit.json"), "w", encoding="utf-8") as f:
        json.dump(fitinfo, f, indent=1)
    with open(os.path.join(OUT_DIR, "IT-NORD.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month", "base", "optimistic", "conservative", "forward_nord_benchmark", "forward_pun", "ttf_used", "eua_used",
                    "load_gw", "solar_gw", "hydro_gw", "imports_gw", "residual_load_gw", "model_base", "model_optimistic", "model_conservative"])
        for r in rows:
            dr = r["drivers"]
            w.writerow([r["month"], r["base"], r["optimistic"], r["conservative"], r["forward_nord"], r["forward_pun"], r["ttf_scen"][1],
                        r["eua_scen"][1], dr["load_gw"], dr["solar_gw"], dr["hydro_gw"], dr["imports_gw"], dr["rl_gw"],
                        r["model"]["base"], r["model"]["optimistic"], r["model"]["conservative"]])
    os.makedirs(os.path.dirname(SITE_DATA), exist_ok=True)
    shutil.copyfile(os.path.join(OUT_DIR, "latest.json"), SITE_DATA)
    shutil.copyfile(os.path.join(OUT_DIR, "IT-NORD.csv"), os.path.join(os.path.dirname(SITE_DATA), "IT-NORD.csv"))
    print(f"v2 IT-NORD: daily R² {r2:.2f}, monthly error in/out of sample {month_rmse:.1f}/{oos_rmse}; "
          + ", ".join(f"{t['label']} {t['base']} (fwd {t['forward_nord']})" for t in tiles))


def changes(prev, cur):
    if not prev:
        return {"since": None, "items": []}
    p = {r["month"]: r for r in prev["forecast"]}
    items = []
    for r in cur["forecast"]:
        o = p.get(r["month"])
        if not o:
            continue
        adj_now = r["base"] - (r.get("model") or r)["base"]
        adj_old = o["base"] - (o.get("model") or o)["base"]
        items.append({"month": r["month"], "base_change": round(r["base"] - o["base"], 2), "from_adjustment": round(adj_now - adj_old, 2),
                      "from_forward": round((r.get("forward_pun") or 0) - (o.get("forward_pun") or 0), 2), "from_spread": 0.0,
                      "from_views": 0.0, "ttf_change": round(r["ttf_scen"][1] - (o.get("ttf_scen") or [0, o.get("ttf_fwd", 0)])[1], 2),
                      "by_agent": {}})
    return {"since": prev.get("vintage"), "items": items}


if __name__ == "__main__":
    main()
