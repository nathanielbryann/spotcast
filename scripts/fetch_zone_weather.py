"""Weather inputs for the zones in scripts/zones.py (Open-Meteo, no key needed).

Per zone and per part of its price region:
  data/zones/<Z>/weather.csv            daily mean temperature (average of the part's cities): ERA5 archive, then the
                                        ECMWF forecast for the next 16 days.  Columns: date, part, t_mean, source
  data/zones/<Z>/res_weather_daily.csv  daily solar and wind indices for the zone (region "zone") and its coupled
                                        neighbour ("ctx"): archive (150 days, to fit), ECMWF forecast (16 days),
                                        ECMWF ensemble 10/50/90% (15 days). Solar index = mean shortwave radiation, W/m²;
                                        wind index = mean of a simple turbine power curve on 100 m wind (0-1).
First run backfills temperatures from 2023-01-01; later runs refresh the last 30 days.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from zones import ZONES  # noqa: E402

START = "2023-01-01"


def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "spotcast"}), timeout=120) as r:
                return json.loads(r.read())
        except Exception as e:   # noqa: BLE001
            print(f"  retry {i}: {str(e)[:120]}", flush=True)
            time.sleep(6 * (i + 1))
    return None


def multi(pts):
    return f"latitude={','.join(str(p[0]) for p in pts)}&longitude={','.join(str(p[1]) for p in pts)}"


def temps(pts, tz, start, end):
    """Average daily mean temperature over the points: archive (start..end) and forecast (past 14 + 16 days)."""
    out = {}
    q = multi(pts)
    tzq = tz.replace("/", "%2F")
    for src, url in (("archive", f"https://archive-api.open-meteo.com/v1/archive?{q}&start_date={start}&end_date={end}"
                                  f"&daily=temperature_2m_mean&timezone={tzq}"),
                     ("forecast", f"https://api.open-meteo.com/v1/forecast?{q}&daily=temperature_2m_mean&past_days=14"
                                  f"&forecast_days=16&timezone={tzq}")):
        if src == "archive" and start > end:
            continue
        j = get(url)
        if not j:
            print(f"  {src} failed")
            continue
        j = j if isinstance(j, list) else [j]
        s = pd.concat([pd.Series(x["daily"]["temperature_2m_mean"], index=x["daily"]["time"], dtype=float) for x in j], axis=1)
        s = s.dropna(thresh=max(1, len(pts) - 1)).mean(axis=1)
        out[src] = s
    return out


def power_curve(v):
    v = np.asarray(v, dtype=float)
    return np.where(v >= 25, 0.0, np.clip((v - 3.0) / 9.0, 0, 1) ** 3)


def daily_index(times, values, kind):
    s = pd.Series(values, index=pd.to_datetime(times), dtype=float)
    if kind == "wind":
        s = pd.Series(power_curve(s.values), index=s.index)
    return s.resample("D").mean()


def res_points(pts, tz, base, params, kind, members=False):
    var = "shortwave_radiation" if kind == "solar" else "wind_speed_100m"
    j = get(f"{base}?{multi(pts)}&hourly={var}&wind_speed_unit=ms&timezone={tz.replace('/', '%2F')}&{params}")
    if j is None:
        return None
    j = j if isinstance(j, list) else [j]
    series = {}
    for loc in j:
        h = loc["hourly"]
        for k in ([k for k in h if k.startswith(var)] if members else [var]):
            series.setdefault(k, []).append(daily_index(h["time"], h[k], kind))
    return {k: pd.concat(v, axis=1).mean(axis=1) for k, v in series.items()}


def main():
    only = sys.argv[sys.argv.index("--zone") + 1] if "--zone" in sys.argv else None
    today = dt.date.today()
    for z, cfg in ZONES.items():
        if only and z != only:
            continue
        d = os.path.join("data", "zones", z)
        os.makedirs(d, exist_ok=True)
        tz = cfg["tz"]
        # temperatures per part
        path = os.path.join(d, "weather.csv")
        old = pd.read_csv(path, dtype={"date": str}) if os.path.exists(path) else pd.DataFrame(columns=["date", "part", "t_mean", "source"])
        start = START if old.empty else str(today - dt.timedelta(days=30))
        end = str(today - dt.timedelta(days=6))
        rows = []
        for part, pts in cfg["weather"].items():
            t = temps(pts, tz, start, end)
            arch = t.get("archive", pd.Series(dtype=float))
            fc = t.get("forecast", pd.Series(dtype=float))
            for day, v in arch.items():
                rows.append({"date": day, "part": part, "t_mean": round(float(v), 2), "source": "archive"})
            for day, v in fc.items():
                if day not in arch.index:
                    rows.append({"date": day, "part": part, "t_mean": round(float(v), 2), "source": "forecast" if day > str(today) else "forecast_past"})
            print(f"- {z} {part}: archive {len(arch)} d, forecast {len(fc)} d", flush=True)
        new = pd.DataFrame(rows)
        if len(new):
            keep = old[~old.set_index(["date", "part"]).index.isin(new.set_index(["date", "part"]).index)] if len(old) else old
            allw = pd.concat([keep, new]).sort_values(["part", "date"])
            allw.to_csv(path, index=False)
        # renewables indices
        rows = []
        for (region, kind), pts in cfg["res_points"].items():
            a0, a1 = today - dt.timedelta(days=150), today - dt.timedelta(days=6)
            arch = res_points(pts, tz, "https://archive-api.open-meteo.com/v1/archive", f"start_date={a0}&end_date={a1}", kind)
            fc = res_points(pts, tz, "https://api.open-meteo.com/v1/forecast", "past_days=10&forecast_days=16&models=ecmwf_ifs025", kind)
            ens = res_points(pts, tz, "https://ensemble-api.open-meteo.com/v1/ensemble", "forecast_days=15&models=ecmwf_ifs025", kind, members=True)
            for src, dd in (("archive", arch), ("forecast", fc)):
                if dd:
                    for day, v in list(dd.values())[0].dropna().items():
                        rows.append({"date": day.date().isoformat(), "region": region, "kind": kind, "source": src, "value": round(float(v), 4)})
            if ens:
                df = pd.concat(ens.values(), axis=1)
                for q, name in ((0.1, "ens_p10"), (0.5, "ens_p50"), (0.9, "ens_p90")):
                    for day, v in df.quantile(q, axis=1).dropna().items():
                        rows.append({"date": day.date().isoformat(), "region": region, "kind": kind, "source": name, "value": round(float(v), 4)})
            print(f"- {z} {region} {kind}: archive {'ok' if arch else 'failed'}, forecast {'ok' if fc else 'failed'}, "
                  f"ensemble {len(ens) if ens else 0} members", flush=True)
        if rows:
            with open(os.path.join(d, "res_weather_daily.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["date", "region", "kind", "source", "value"])
                w.writeheader()
                w.writerows(sorted(rows, key=lambda r: (r["region"], r["kind"], r["source"], r["date"])))


if __name__ == "__main__":
    main()
