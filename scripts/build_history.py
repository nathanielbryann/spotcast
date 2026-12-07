"""Monthly history for the forecast, built from Spotrank's published data (no extra ENTSO-E calls).

Reads Spotrank's site data (daily baseload averages from ENTSO-E day-ahead prices, day-ahead load / wind / solar
forecasts, and daily TTF / EUA / coal) and writes data/history_monthly.csv.

PUN proxy: the daily load-weighted average of the seven Italian bidding-zone prices, using ENTSO-E's day-ahead load
forecast per zone as weights. GME's PUN Index weights hourly by purchases, so this is an approximation; it is checked
against published monthly PUN values in diagnostics/pun_proxy_check.md.

Local run: SPOTRANK_DATA_DIR=/path/to/spotrank/site/data python scripts/build_history.py
"""
import csv
import json
import os
import urllib.request
from collections import defaultdict

RAW = "https://raw.githubusercontent.com/nathanielbryann/spotrank/main/site/data/"
OUT = "data/history_monthly.csv"
IT_ZONES = ["IT-NORD", "IT-CNOR", "IT-CSUD", "IT-SUD", "IT-CALA", "IT-SICI", "IT-SARD"]
PRICE_ZONES = ["IT-NORD", "IT-CNOR", "IT-CSUD", "IT-SUD", "IT-CALA", "IT-SICI", "IT-SARD",
               "DE-LU", "FI", "SE1", "SE3", "EE", "FR", "CH", "AT", "SI", "CZ", "GR", "BG", "SK", "HU", "RO"]
DRIVER_ZONES = ["IT-NORD", "DE-LU", "FI", "IT-ALL"]


def load(name):
    local = os.environ.get("SPOTRANK_DATA_DIR")
    if local:
        with open(os.path.join(local, name), encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(RAW + name, headers={"User-Agent": "spotcast"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def daily_prices():
    out = defaultdict(dict)   # date -> zone -> price
    for name in ("spotrank_data.json", "spotrank_data_extra.json"):
        d = load(name)
        zones = ["IT-NORD" if z == "IT" else z for z in d["zones"]]   # Spotrank's "IT" is the North zone
        for date, vals in d["days"]:
            for z, v in zip(zones, vals):
                if v is not None:
                    out[date][z] = v
    return out


def daily_drivers():
    out = defaultdict(dict)   # date -> (zone, metric) -> MW
    for name in ("spotrank_drivers.json", "spotrank_drivers_extra.json"):
        d = load(name)
        for z, series in d["series"].items():
            zz = "IT-NORD" if z == "IT" else z
            for metric, vals in series.items():
                for date, v in zip(d["dates"], vals):
                    if v is not None:
                        out[date][(zz, metric)] = v
    return out


def daily_fuels():
    f = load("fuel_prices.json")
    import datetime as dt
    start = dt.date.fromisoformat(f["start"])
    out = defaultdict(dict)
    for key in ("ttf", "eua", "coal"):
        for i, v in enumerate(f[key]):
            if v is not None:
                out[(start + dt.timedelta(days=i)).isoformat()][key] = v
    return out


def main():
    prices, drivers, fuels = daily_prices(), daily_drivers(), daily_fuels()
    months = defaultdict(lambda: defaultdict(list))
    for date in sorted(prices):
        m = date[:7]
        p, dr = prices[date], drivers.get(date, {})
        for z in PRICE_ZONES:
            if z in p:
                months[m][z].append(p[z])
        w = [(dr.get((z, "load")), p.get(z)) for z in IT_ZONES]
        if all(l is not None and v is not None for l, v in w):
            months[m]["PUN-proxy"].append(sum(l * v for l, v in w) / sum(l for l, _ in w))
        for z in DRIVER_ZONES:
            for metric in ("load", "wind", "solar"):
                if (z, metric) in dr:
                    months[m][f"{z}:{metric}"].append(dr[(z, metric)])
        months[m]["days"].append(1)
    for date, vals in fuels.items():
        for k, v in vals.items():
            months[date[:7]][k].append(v)

    cols = (["month", "days"] + [z for z in PRICE_ZONES] + ["PUN-proxy", "ttf", "eua", "coal"]
            + [f"{z}:{m}" for z in DRIVER_ZONES for m in ("load", "wind", "solar")])
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in sorted(months):
            row = [m, len(months[m]["days"])]
            for c in cols[2:]:
                v = months[m].get(c)
                row.append(round(sum(v) / len(v), 3) if v else "")
            w.writerow(row)
    print(f"wrote {OUT}: {len(months)} months, {sorted(months)[0]} to {sorted(months)[-1]}")


if __name__ == "__main__":
    main()
