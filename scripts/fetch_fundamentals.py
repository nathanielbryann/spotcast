"""Daily fundamentals for Italy North from ENTSO-E, plus weather from Open-Meteo.

ENTSO-E (Transparency Platform, via entsoe-py): actual load, generation by type, and physical cross-border flows between
IT-NORD and Switzerland, France, Austria, Slovenia and the Centre-North zone. Daily averages in MW (CET day).
Open-Meteo: daily mean temperature, solar radiation and wind speed averaged over Milan, Turin, Padua and Bologna:
ERA5-based archive for the past, ECMWF-based forecast for the next 16 days.

Writes data/fundamentals/itnord_daily.csv and data/fundamentals/weather_daily.csv. First run backfills from 2023-01-01;
later runs refresh the last 21 days.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

OUT = "data/fundamentals"
TZ = "Europe/Brussels"
START = "2023-01-01"
BORDERS = ["CH", "FR", "AT", "SI", "IT_CNOR"]
POINTS = [(45.46, 9.19), (45.07, 7.69), (45.41, 11.88), (44.49, 11.34)]   # Milan, Turin, Padua, Bologna
GEN_MAP = {"Hydro Run-of-river and pondage": "hydro_ror", "Hydro Water Reservoir": "hydro_res", "Hydro Pumped Storage": "hydro_pump",
           "Fossil Gas": "gas", "Solar": "solar", "Wind Onshore": "wind", "Wind Offshore": "wind"}
log = []


def say(s):
    print(s, flush=True)
    log.append(s)


def client():
    from entsoe import EntsoePandasClient
    return EntsoePandasClient(api_key=os.environ["ENTSOE_API_KEY"], timeout=120, retry_count=3, retry_delay=10)


def daily(series):
    s = series.copy()
    s.index = s.index.tz_convert(TZ)
    return s.resample("D").mean()


def chunks(start, end):
    a = start
    while a < end:
        b = min(a + pd.DateOffset(months=6), end)
        yield a, b
        a = b


def fetch_chunk(name, fn, a, b):
    for i in range(3):
        try:
            return fn(client(), a, b)
        except Exception as e:   # noqa: BLE001
            if type(e).__name__ == "NoMatchingDataError":
                return None
            if i == 2:
                say(f"- {name} {a.date()}–{b.date()}: failed {type(e).__name__}: {str(e)[:120]}")
            time.sleep(5 * (i + 1))
    return None


def fetch(job):
    name, fn, start, end = job
    with ThreadPoolExecutor(max_workers=4) as pool:   # half-year chunks in parallel
        parts = list(pool.map(lambda ab: fetch_chunk(name, fn, *ab), list(chunks(start, end))))
    return name, [p for p in parts if p is not None]


def gen_fn(c, a, b):
    df = c.query_generation("IT_NORD", start=a, end=b)
    out = {}
    for col in df.columns:
        typ, kind = (col if isinstance(col, tuple) else (col, "Actual Aggregated"))
        if kind != "Actual Aggregated" or typ not in GEN_MAP:
            if typ == "Hydro Pumped Storage" and kind == "Actual Consumption":
                out.setdefault("pump_cons", 0)
                out["pump_cons"] = out["pump_cons"] + df[col].fillna(0)
            continue
        key = GEN_MAP[typ]
        out[key] = out.get(key, 0) + df[col].fillna(0)
    return pd.DataFrame(out)


def load_fn(c, a, b):
    df = c.query_load("IT_NORD", start=a, end=b)
    return df.iloc[:, 0].rename("load")


def flow_fn(frm, to):
    def f(c, a, b):
        return c.query_crossborder_flows(frm, to, start=a, end=b).rename(f"{frm}>{to}")
    return f


def fetch_weather(start, end):
    def get(url):
        for _ in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "spotcast"}), timeout=60) as r:
                    return json.loads(r.read())
            except Exception:   # noqa: BLE001
                time.sleep(5)
        return None
    var = "temperature_2m_mean,shortwave_radiation_sum,wind_speed_10m_mean"
    by_src = {"archive": {}, "forecast": {}}   # source -> day -> list of (t, rad, wind)
    arch_end = min(end, dt.date.today() - dt.timedelta(days=6))
    for lat, lon in POINTS:
        urls = [("forecast", f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily={var}&past_days=14&forecast_days=16&timezone=Europe%2FRome")]
        if start <= arch_end:
            urls.append(("archive", f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={start}&end_date={arch_end}&daily={var}&timezone=Europe%2FRome"))
        for src, u in urls:
            j = get(u)
            if not j:
                say(f"- weather {src} {lat},{lon}: failed")
                continue
            dd = j["daily"]
            for i, day in enumerate(dd["time"]):
                vals = (dd["temperature_2m_mean"][i], dd["shortwave_radiation_sum"][i], dd["wind_speed_10m_mean"][i])
                if None not in vals:
                    by_src[src].setdefault(day, []).append(vals)
    out = []
    today = dt.date.today().isoformat()
    for day in sorted(set(by_src["archive"]) | set(by_src["forecast"])):
        a = by_src["archive"].get(day, [])
        src, v = ("archive", a) if len(a) == len(POINTS) else ("forecast" if day > today else "forecast_past", by_src["forecast"].get(day, []))
        if not v:
            continue
        out.append({"date": day, "t_mean": round(sum(x[0] for x in v) / len(v), 2), "radiation_mj": round(sum(x[1] for x in v) / len(v), 2),
                    "wind_kmh": round(sum(x[2] for x in v) / len(v), 2), "source": src, "points": len(v)})
    return out


def merge_csv(path, new_rows, key="date"):
    old = {}
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            old = {r[key]: r for r in csv.DictReader(f)}
    for r in new_rows:
        old[str(r[key])] = {k: ("" if v is None or (isinstance(v, float) and v != v) else v) for k, v in r.items()}
    cols = []
    for r in old.values():
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for k in sorted(old):
            w.writerow({c: old[k].get(c, "") for c in cols})
    return len(old)


RAW = os.path.join(OUT, "raw")


def jobs_for(start, end):
    jobs = [("generation", gen_fn, start, end), ("load", load_fn, start, end)]
    for b in BORDERS:
        jobs.append((f"{b}>IT_NORD", flow_fn(b, "IT_NORD"), start, end))
        jobs.append((f"IT_NORD>{b}", flow_fn("IT_NORD", b), start, end))
    return jobs


def save_raw(name, parts):
    df = pd.concat(parts)
    df = df[~df.index.duplicated()]
    d = daily(df) if isinstance(df, pd.Series) else df.apply(daily)
    d = d.to_frame() if isinstance(d, pd.Series) else d
    rows = []
    for idx, r in d.iterrows():
        rec = {"date": str(idx.date())}
        for c, v in r.items():
            rec[c] = round(float(v), 1) if pd.notna(v) else None
        rows.append(rec)
    os.makedirs(RAW, exist_ok=True)
    n = merge_csv(os.path.join(RAW, name.replace(">", "_to_") + ".csv"), rows)
    say(f"- {name}: {len(rows)} days fetched, {n} stored")


def combine():
    """Join the raw series into data/fundamentals/itnord_daily.csv with derived columns."""
    frames = []
    for fn in sorted(os.listdir(RAW)) if os.path.isdir(RAW) else []:
        df = pd.read_csv(os.path.join(RAW, fn)).set_index("date")
        frames.append(df)
    if not frames:
        return 0
    df = pd.concat(frames, axis=1).sort_index()
    df.columns = [c.replace("_to_", ">") for c in df.columns]
    fin = [b for b in BORDERS if b != "IT_CNOR"]
    cols_in = [f"{b}>IT_NORD" for b in fin]
    cols_out = [f"IT_NORD>{b}" for b in fin]
    if all(c in df for c in cols_in + cols_out):
        df["net_import_foreign"] = df[cols_in].sum(axis=1, min_count=len(fin)) - df[cols_out].sum(axis=1, min_count=len(fin))
    if "IT_CNOR>IT_NORD" in df and "IT_NORD>IT_CNOR" in df:
        df["net_import_cnor"] = df["IT_CNOR>IT_NORD"] - df["IT_NORD>IT_CNOR"]
    hyd = [c for c in ("hydro_ror", "hydro_res", "hydro_pump") if c in df]
    if hyd:
        df["hydro"] = df[hyd].sum(axis=1, min_count=1)
    df.round(1).to_csv(os.path.join(OUT, "itnord_daily.csv"), index_label="date")
    return len(df)


def main():
    os.makedirs(OUT, exist_ok=True)
    today = dt.date.today()
    args = sys.argv[1:]
    only = args[args.index("--series") + 1] if "--series" in args else None
    full = "--backfill" in args
    start = pd.Timestamp(START if full else str(today - dt.timedelta(days=21)), tz=TZ)
    end = pd.Timestamp(str(today + dt.timedelta(days=1)), tz=TZ)
    say(f"# Fundamentals fetch · {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC · from {start.date()} · {only or 'all'}")
    if only != "weather":
        jobs = [j for j in jobs_for(start, end) if only in (None, j[0])]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for name, parts in pool.map(fetch, jobs):
                if parts:
                    save_raw(name, parts)
                else:
                    say(f"- {name}: no data")
    if only in (None, "weather"):
        w_path = os.path.join(OUT, "weather_daily.csv")
        wstart = dt.date.fromisoformat(START) if full or not os.path.exists(w_path) else today - dt.timedelta(days=30)
        say(f"- weather rows: {merge_csv(w_path, fetch_weather(wstart, today))}")
    say(f"- combined days: {combine()}")
    with open(os.path.join(OUT, f"fetch_log_{(only or 'all').replace('>', '_to_')}.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")


if __name__ == "__main__":
    main()
