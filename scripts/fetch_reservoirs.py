"""Nordic hydro reservoirs (ENTSO-E 16.1.D, aggregated filling rate of water reservoirs, weekly, MWh) for Norway, Sweden and
Finland. Writes data/fundamentals/reservoirs.csv (week_start, country, stored_mwh). The first run backfills from 2015 so a
normal for each week of the year exists; later runs refresh the last 8 weeks.
"""
import os

import pandas as pd

PATH = "data/fundamentals/reservoirs.csv"
COUNTRIES = ["NO", "SE", "FI"]


def main():
    from entsoe import EntsoePandasClient
    c = EntsoePandasClient(api_key=os.environ["ENTSOE_API_KEY"], timeout=120, retry_count=3, retry_delay=10)
    old = pd.read_csv(PATH) if os.path.exists(PATH) else pd.DataFrame(columns=["week_start", "country", "stored_mwh"])
    end = pd.Timestamp.now(tz="Europe/Brussels").normalize() + pd.Timedelta(days=1)
    rows = []
    for cc in COUNTRIES:
        have = old[old.country == cc]
        start = pd.Timestamp("2015-01-01", tz="Europe/Brussels") if have.empty else end - pd.Timedelta(weeks=8)
        chunks = pd.date_range(start, end, freq="365D").append(pd.DatetimeIndex([end]))
        for a, b in zip(chunks[:-1], chunks[1:]):
            try:
                s = c.query_aggregate_water_reservoirs_and_hydro_storage(cc, start=a, end=b)
            except Exception as e:   # noqa: BLE001
                print(f"- {cc} {a.date()}: {type(e).__name__} {str(e)[:100]}")
                continue
            s = s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s
            for t, v in s.dropna().items():
                rows.append({"week_start": t.tz_convert("Europe/Brussels").date().isoformat(), "country": cc, "stored_mwh": float(v)})
        print(f"- {cc}: {sum(1 for r in rows if r['country'] == cc)} weeks", flush=True)
    new = pd.DataFrame(rows)
    if new.empty:
        return
    allr = pd.concat([old, new]).drop_duplicates(["week_start", "country"], keep="last").sort_values(["country", "week_start"])
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    allr.to_csv(PATH, index=False)


if __name__ == "__main__":
    main()
