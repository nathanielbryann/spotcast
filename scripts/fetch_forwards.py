"""Daily forward-curve collector: EEX settlement prices for the markets the forecast needs.

Source: EEX's public market-data API (the one behind eex.com's Market Data Hub), same as Spotrank's TTF fetcher.
For each market it lists the live contracts (filter-data-with-scope), then reads each contract's daily settlements
(table-data). EEX shows roughly the last 45 days, so the first run backfills that window and later runs keep the
archive growing.

Markets: German, Italian (settles on PUN Index GME), Finnish (Helsinki), Czech and Greek power base futures, the Nordic system
price, TTF and PSV gas futures, EUA futures.

Writes:
  data/forwards/settlements_<year>.csv  one row per (trade date, contract), upserted
  data/forwards/latest.json             the newest curve per market
  data/forwards/fetch_log.md            what this run did

Personal use: EEX data is shown on this private-purpose site the same way as in Spotrank.
"""
import base64
import csv
import datetime as dt
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api.eex-group.com/pub"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Origin": "https://www.eex.com",
    "Referer": "https://www.eex.com/",
}
OUT_DIR = "data/forwards"
FIELDS = ["trade_date", "market", "type", "delivery", "short_code", "maturity", "settle", "volume", "open_interest", "fetched_at"]

# market key -> (commodity, area, preferred products in order, maturity types, unit)
MARKETS = {
    "DE": ("POWER", "DE", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "IT": ("POWER", "IT", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "FI": ("POWER", "FI", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "NORDIC": ("POWER", "Nordic", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "CZ": ("POWER", "CZ", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "GR": ("POWER", "GR", ["Base"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "TTF": ("NATGAS", "TTF", ["Physical"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "PSV": ("NATGAS", "PSV", ["Physical", "Financial"], ["Month", "Quarter", "Year"], "EUR/MWh"),
    "EUA": ("ENVIRONMENTALS", "EU", ["EUA"], ["Month"], "EUR/t"),
}
HORIZON_MONTHS = 38   # months ahead to keep (covers 24-month forecast plus quarter/year shaping)
TYPE = {"Month": "M", "Quarter": "Q", "Year": "Y"}

log_lines = []


def log(s=""):
    print(s, flush=True)
    log_lines.append(s)


def get(url, data=None, extra=None, tries=4):
    for i in range(tries):
        time.sleep(0.35)
        req = urllib.request.Request(url, data=data, headers={**HEADERS, **(extra or {})}, method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read())
        except Exception as e:   # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep((15 if getattr(e, "code", None) == 429 else 2) * (i + 1))   # back off harder when EEX rate-limits
    return None


def contracts(commodity, area):
    q = base64.b64encode(json.dumps([{"commodity": commodity, "pricing": "F", "area": area, "product": "All",
                                      "productSpecific": "All", "maturityType": "All"}]).encode()).decode()
    j = get(f"{API}/customise-widget/filter-data-with-scope?data={urllib.parse.quote(q)}",
            data=urllib.parse.urlencode({"data": q}).encode(), extra={"Content-Type": "application/x-www-form-urlencoded"})
    return [dict(zip(j["header"], d)) for d in j.get("data") or []]


def delivery_label(mtype, maturity):
    y, m = int(maturity[:4]), int(maturity[4:6])
    if mtype == "Month":
        return f"{y}-{m:02d}"
    if mtype == "Quarter":
        return f"{y}-Q{(m - 1) // 3 + 1}"
    return f"{y}"


def pick(rows, products, mtypes, today):
    first = dt.date(today.year, today.month, 1)
    last = (first.replace(day=1) + dt.timedelta(days=31 * HORIZON_MONTHS)).replace(day=1)
    available = {r.get("product") for r in rows}
    product = next((p for p in products if p in available), None)
    out = []
    for r in rows:
        if r.get("product") != product or r.get("maturityType") not in mtypes or not r.get("maturity"):
            continue
        mat = str(r["maturity"])
        start = dt.date(int(mat[:4]), int(mat[4:6]), 1)
        if r["maturityType"] == "Year" and start.year < today.year:
            continue
        if r["maturityType"] != "Year" and start < first:
            continue
        if start > last:
            continue
        out.append(r)
    return product, sorted(out, key=lambda r: (r["maturityType"], str(r["maturity"])))


def settlements(r, start, end):
    params = {"shortCode": r["shortCode"], "commodity": r["commodity"], "pricing": "F", "area": r["area"],
              "product": r["product"], "maturity": r["maturity"], "maturityType": r["maturityType"],
              "startDate": start.isoformat(), "endDate": end.isoformat(), "isRolling": "true"}
    j = get(f"{API}/market-data/table-data?" + urllib.parse.urlencode(params))
    return [dict(zip(j["header"], d)) for d in j.get("data") or []]


def _safe_settlements(r, start, end):
    try:
        return settlements(r, start, end), None
    except Exception as e:   # noqa: BLE001
        return None, e


def read_archive():
    rows = {}
    for path in sorted(glob.glob(os.path.join(OUT_DIR, "settlements_*.csv"))):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rows[(r["trade_date"], r["short_code"], r["maturity"])] = r
    return rows


def write_archive(rows):
    by_year = {}
    for r in rows.values():
        by_year.setdefault(r["trade_date"][:4], []).append(r)
    for y, rs in by_year.items():
        rs.sort(key=lambda r: (r["trade_date"], r["market"], r["type"], r["delivery"]))
        with open(os.path.join(OUT_DIR, f"settlements_{y}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rs)


def latest_curves(rows):
    out = {}
    for m in MARKETS:
        rs = [r for r in rows.values() if r["market"] == m and r["settle"] not in ("", None)]
        if not rs:
            continue
        td = max(r["trade_date"] for r in rs)
        curve = sorted((r for r in rs if r["trade_date"] == td), key=lambda r: (r["type"], r["delivery"]))
        out[m] = {"trade_date": td, "unit": MARKETS[m][4],
                  "contracts": [{"type": r["type"], "delivery": r["delivery"], "settle": float(r["settle"]),
                                 "short_code": r["short_code"]} for r in curve]}
    return out


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    today = dt.date.today()
    backfill = "--backfill" in sys.argv
    lookback = 60 if backfill else 12
    start, end = today - dt.timedelta(days=lookback), today + dt.timedelta(days=1)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    archive = read_archive()
    n_before = len(archive)
    log(f"# Forwards fetch · {now} · window {start} to {end}")
    problems = 0
    for key, (commodity, area, products, mtypes, unit) in MARKETS.items():
        rows = None
        for attempt in range(3):   # EEX answers 429 when called too fast; wait and retry
            try:
                rows = contracts(commodity, area)
                break
            except Exception as e:   # noqa: BLE001
                err = e
                time.sleep(20 * (attempt + 1))
        if rows is None:
            log(f"- {key}: contract list failed: {err}")
            problems += 1
            continue
        product, picked = pick(rows, products, mtypes, today)
        if key == "EUA":   # keep the December contracts: the liquid annual benchmarks
            picked = [r for r in picked if str(r["maturity"]).endswith("12")]
        log(f"- {key}: product {product!r}, {len(picked)} contracts "
            f"({', '.join(sorted({r['shortCode'] for r in picked}))})")
        got = 0
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda r: _safe_settlements(r, start, end), picked))
        for r, (data, err) in zip(picked, results):
            if err:
                log(f"  - {r['shortCode']} {r['maturity']}: failed {err}")
                problems += 1
                continue
            mtype = "Y" if key == "EUA" else TYPE[r["maturityType"]]
            label = str(r["maturity"])[:4] if key == "EUA" else delivery_label(r["maturityType"], str(r["maturity"]))
            for d in data:
                if d.get("settlPx") is None:
                    continue
                k = (d["tradeDate"], r["shortCode"], str(r["maturity"]))
                archive[k] = {"trade_date": d["tradeDate"], "market": key, "type": mtype, "delivery": label,
                              "short_code": r["shortCode"], "maturity": str(r["maturity"]), "settle": d["settlPx"],
                              "volume": d.get("totVolTrdd") if d.get("totVolTrdd") is not None else "",
                              "open_interest": d.get("grossOpenInt") if d.get("grossOpenInt") is not None else "",
                              "fetched_at": now}
                got += 1
        log(f"  - {got} settlement rows in {time.time() - t0:.0f}s")
        write_archive(archive)   # save after each market, so a timeout keeps what was fetched
    write_archive(archive)
    curves = latest_curves(archive)
    with open(os.path.join(OUT_DIR, "latest.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": now, "source": "EEX public market data (settlement prices)", "markets": curves}, f, indent=1)
    log(f"- archive rows: {n_before} -> {len(archive)}")
    for m, c in curves.items():
        log(f"- {m}: latest trade date {c['trade_date']}, {len(c['contracts'])} contracts")
    with open(os.path.join(OUT_DIR, "fetch_log.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    if problems and not curves:
        sys.exit(1)


if __name__ == "__main__":
    main()
