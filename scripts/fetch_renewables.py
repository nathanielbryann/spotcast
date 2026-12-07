"""Inputs for the current-month renewables forecast (Italy North and all of Italy).

ENTSO-E (entsoe-py): actual solar and wind generation for Italy (country) over the last ~150 days, and the TSO's official
day-ahead solar and wind forecast for Italy North and Italy (today and tomorrow). Italy North actuals are already in
data/fundamentals/raw/generation.csv.
Open-Meteo: hourly solar radiation and 100 m wind speed for solar and wind areas, from the ERA5 archive (to fit), the ECMWF
forecast (16 days) and the ECMWF ensemble (51 members, 15 days), turned into daily indices:
  solar index = mean shortwave radiation, W/m²;  wind index = mean of a simple turbine power curve (0-1).

Writes data/fundamentals/res_daily.csv (ENTSO-E) and data/fundamentals/res_weather_daily.csv (indices).
"""
import csv
import datetime as dt
import json
import os
import time
import urllib.request

import numpy as np
import pandas as pd

OUT = "data/fundamentals"
TZ = "Europe/Rome"
POINTS = {   # (lat, lon): solar areas weighted by where PV sits, wind areas where turbines sit
    ("nord", "solar"): [(45.46, 9.19), (45.54, 10.22), (45.07, 7.69), (45.44, 10.99), (44.49, 11.34), (45.41, 11.88)],
    ("nord", "wind"): [(44.30, 10.90), (44.60, 8.90), (45.70, 12.30)],
    ("it", "solar"): [(45.46, 9.19), (45.44, 10.99), (44.49, 11.34), (41.90, 12.50), (41.46, 15.55), (41.12, 16.87),
                      (40.35, 18.17), (37.50, 15.08), (38.10, 13.36), (39.22, 9.12)],
    ("it", "wind"): [(41.46, 15.55), (41.13, 14.78), (40.64, 15.80), (38.90, 16.60), (37.95, 12.50), (40.72, 8.56), (37.60, 14.30)],
}


def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "spotcast"}), timeout=90) as r:
                return json.loads(r.read())
        except Exception as e:   # noqa: BLE001
            print(f"  retry {i}: {e}")
            time.sleep(5 * (i + 1))
    return None


def power_curve(v):
    v = np.asarray(v, dtype=float)
    out = np.clip((v - 3.0) / 9.0, 0, 1) ** 3
    return np.where(v >= 25, 0.0, out)


def daily_index(times, values, kind):
    s = pd.Series(values, index=pd.to_datetime(times), dtype=float)
    if kind == "wind":
        s = pd.Series(power_curve(s.values), index=s.index)
    return s.resample("D").mean()


def fetch_points(base, params, region, kind, members=False):
    pts = POINTS[(region, kind)]
    var = "shortwave_radiation" if kind == "solar" else "wind_speed_100m"
    url = (f"{base}?latitude={','.join(str(p[0]) for p in pts)}&longitude={','.join(str(p[1]) for p in pts)}"
           f"&hourly={var}&wind_speed_unit=ms&timezone=Europe%2FRome&{params}")
    j = get(url)
    if j is None:
        return None
    j = j if isinstance(j, list) else [j]
    series = {}   # member -> list of daily series (one per point)
    for loc in j:
        h = loc["hourly"]
        keys = [k for k in h if k.startswith(var)] if members else [var]
        for k in keys:
            series.setdefault(k, []).append(daily_index(h["time"], h[k], kind))
    return {k: pd.concat(v, axis=1).mean(axis=1) for k, v in series.items()}


def main():
    os.makedirs(OUT, exist_ok=True)
    today = dt.date.today()
    rows = []
    for region, kind in POINTS:
        a0 = today - dt.timedelta(days=150)
        a1 = today - dt.timedelta(days=6)
        arch = fetch_points("https://archive-api.open-meteo.com/v1/archive", f"start_date={a0}&end_date={a1}", region, kind)
        fc = fetch_points("https://api.open-meteo.com/v1/forecast", "past_days=10&forecast_days=16&models=ecmwf_ifs025", region, kind)
        ens = fetch_points("https://ensemble-api.open-meteo.com/v1/ensemble", "forecast_days=15&models=ecmwf_ifs025", region, kind, members=True)
        for src, d in (("archive", arch), ("forecast", fc)):
            if d:
                for day, v in list(d.values())[0].dropna().items():
                    rows.append({"date": day.date().isoformat(), "region": region, "kind": kind, "source": src, "value": round(float(v), 4)})
        if ens:
            df = pd.concat(ens.values(), axis=1)
            for q, name in ((0.1, "ens_p10"), (0.5, "ens_p50"), (0.9, "ens_p90")):
                for day, v in df.quantile(q, axis=1).dropna().items():
                    rows.append({"date": day.date().isoformat(), "region": region, "kind": kind, "source": name, "value": round(float(v), 4)})
        print(f"- {region} {kind}: archive {len(list(arch.values())[0]) if arch else 0} d, forecast {'ok' if fc else 'failed'}, "
              f"ensemble {len(ens) if ens else 0} members")
    with open(os.path.join(OUT, "res_weather_daily.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "region", "kind", "source", "value"])
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["region"], r["kind"], r["source"], r["date"])))

    # ENTSO-E: Italy actual solar/wind (150 days) and day-ahead forecasts (today, tomorrow) for Italy North and Italy
    res = []
    try:
        from entsoe import EntsoePandasClient
        c = EntsoePandasClient(api_key=os.environ["ENTSOE_API_KEY"], timeout=120, retry_count=3, retry_delay=10)
        start = pd.Timestamp(str(today - dt.timedelta(days=150)), tz="Europe/Brussels")
        end = pd.Timestamp(str(today + dt.timedelta(days=2)), tz="Europe/Brussels")
        frames = {}
        for psr, name in (("B16", "it_solar_act"), ("B19", "it_wind_act")):
            try:
                g = c.query_generation("IT", start=start, end=end, psr_type=psr)
                s = g.iloc[:, 0] if isinstance(g, pd.DataFrame) else g
                frames[name] = s.tz_convert("Europe/Brussels").resample("D").mean()
            except Exception as e:   # noqa: BLE001
                print(f"- {name}: {type(e).__name__} {str(e)[:100]}")
        f0 = pd.Timestamp(str(today - dt.timedelta(days=20)), tz="Europe/Brussels")
        for area, pre in (("IT_NORD", "nord"), ("IT", "it")):
            try:
                fc = c.query_wind_and_solar_forecast(area, start=f0, end=end)
                fc = fc.tz_convert("Europe/Brussels").resample("D").mean()
                for col in fc.columns:
                    key = "solar" if "Solar" in col else "wind" if "Wind" in col else None
                    if key:
                        frames[f"{pre}_{key}_da"] = frames.get(f"{pre}_{key}_da", 0) + fc[col].fillna(0)
            except Exception as e:   # noqa: BLE001
                print(f"- {area} day-ahead: {type(e).__name__} {str(e)[:100]}")
        if frames:
            df = pd.concat(frames, axis=1)
            df.index = df.index.date
            path = os.path.join(OUT, "res_daily.csv")
            old = pd.read_csv(path, index_col=0) if os.path.exists(path) else pd.DataFrame()
            old.index = old.index.astype(str)
            df.index = df.index.astype(str)
            merged = df.combine_first(old) if len(old) else df
            merged.sort_index().round(1).to_csv(path, index_label="date")
            print(f"- ENTSO-E renewables: {len(merged)} days, columns {list(merged.columns)}")
    except Exception as e:   # noqa: BLE001
        print(f"- ENTSO-E renewables failed: {e}")


if __name__ == "__main__":
    main()
