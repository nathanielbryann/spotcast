"""Your own adjustment on top of the model and the driver panel, per country (drivers/adjustments.csv).

    zone, level_pct, level_eur, range_scale, note
    FI,   5,         0,         1.2,         market prices a tighter winter

adjusted base         = base × (1 + level_pct/100) + level_eur
adjusted optimistic   = adjusted base − (base − optimistic) × range_scale
adjusted conservative = adjusted base + (conservative − base) × range_scale

In the current month only the days not yet published are adjusted; actual days stay as they are. Every row keeps the
unadjusted values in row["model"], so the site can show both and its sliders can recompute from them.
"""
import csv
import os

PATH = "drivers/adjustments.csv"
NONE = {"level_pct": 0.0, "level_eur": 0.0, "range_scale": 1.0, "note": ""}


def load(zone):
    if not os.path.exists(PATH):
        return dict(NONE)
    with open(PATH, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r.get("zone") or "").strip() == zone:
                num = lambda k, d: float(r[k]) if (r.get(k) or "").strip() not in ("", None) else d
                return {"level_pct": num("level_pct", 0.0), "level_eur": num("level_eur", 0.0),
                        "range_scale": max(num("range_scale", 1.0), 0.0), "note": (r.get("note") or "").strip()}
    return dict(NONE)


def apply(rows, adj, cur, left, actual_mean):
    """Adjust rows in place; returns the adjustment block for the output JSON."""
    pct, eur, s = adj["level_pct"] / 100, adj["level_eur"], adj["range_scale"]
    for r in rows:
        b, o, c = r["base"], r["optimistic"], r["conservative"]
        r["model"] = {"base": b, "optimistic": o, "conservative": c}
        if r["month"] == cur and left < 1:
            fc = (b - actual_mean * (1 - left)) / left if left > 0 else b   # average of the days not yet published
            nb = b + left * (fc * pct + eur)
        else:
            nb = b * (1 + pct) + eur
        r["base"] = round(nb, 2)
        r["optimistic"] = round(max(nb - (b - o) * s, 0.0), 2)
        r["conservative"] = round(nb + (c - b) * s, 2)
    active = abs(pct) > 1e-9 or abs(eur) > 1e-9 or abs(s - 1) > 1e-9
    return {**adj, "active": active, "current_month": cur, "current_left": round(left, 4),
            "current_actual_mean": round(actual_mean, 2) if actual_mean is not None else None}
