"""Your own adjustment on top of the model and the driver panel (drivers/adjustments.csv), saved from the site's sliders.

    zone, period,  level_pct, level_eur, range_scale, note,              saved_at
    FI,   2026-12, 0,         -5,        1.0,         mild week ahead,   2026-12-08T12:20Z
    FI,   2027,    5,         0,         1.2,         tighter winter,    2026-12-08T12:20Z

period is a single month (the current month's own sliders) or a calendar year. A month entry wins over its year entry.
Every save is also appended to drivers/adjustments_log.csv with its time, so earlier adjustments can be seen later.

adjusted base         = base × (1 + level_pct/100) + level_eur
adjusted optimistic   = adjusted base − (base − optimistic) × range_scale
adjusted conservative = adjusted base + (conservative − base) × range_scale

In the current month only the days not yet published are adjusted; actual days stay as they are. Every row keeps the
unadjusted values in row["model"], so the site can show both and its sliders can recompute from them.
"""
import calendar
import csv
import os

PATH = "drivers/adjustments.csv"
LOG = "drivers/adjustments_log.csv"
FIELDS = ["zone", "period", "level_pct", "level_eur", "range_scale", "note", "saved_at"]
NONE = {"level_pct": 0.0, "level_eur": 0.0, "range_scale": 1.0, "note": "", "saved_at": None}


def load(zone):
    """{period: {level_pct, level_eur, range_scale, note, saved_at}} for one zone."""
    out = {}
    if not os.path.exists(PATH):
        return out
    with open(PATH, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r.get("zone") or "").strip() != zone or not (r.get("period") or "").strip():
                continue
            num = lambda k, d: float(r[k]) if (r.get(k) or "").strip() else d
            out[r["period"].strip()] = {"level_pct": num("level_pct", 0.0), "level_eur": num("level_eur", 0.0),
                                        "range_scale": max(num("range_scale", 1.0), 0.0), "note": (r.get("note") or "").strip(),
                                        "saved_at": (r.get("saved_at") or "").strip() or None}
    return out


def groups(cur, months):
    """Slider groups: the current month, then each calendar year of the horizon."""
    mon = lambda m: calendar.month_abbr[int(m[5:7])]
    out = [{"key": cur, "label": f"Rest of {mon(cur)}-{cur[2:4]}", "months": [cur]}]
    for y in sorted({m[:4] for m in months if m != cur}):
        ms = [m for m in months if m[:4] == y and m != cur]
        label = y
        if ms[0][5:7] != "01":
            label += f" (from {mon(ms[0])})"
        if ms[-1][5:7] != "12":
            label += f" (to {mon(ms[-1])})"
        out.append({"key": y, "label": label, "months": ms})
    return out


def lookup(entries, month):
    return entries.get(month) or entries.get(month[:4]) or NONE


def apply(rows, entries, cur, left, actual_mean):
    """Adjust rows in place; returns the adjustment block for the output JSON."""
    used = False
    for r in rows:
        a = lookup(entries, r["month"])
        pct, eur, s = a["level_pct"] / 100, a["level_eur"], a["range_scale"]
        b, o, c = r["base"], r["optimistic"], r["conservative"]
        r["model"] = {"base": b, "optimistic": o, "conservative": c}
        if r["month"] == cur and left < 1 and actual_mean is not None:
            fc = (b - actual_mean * (1 - left)) / left if left > 0 else b   # average of the days not yet published
            nb = b + left * (fc * pct + eur)
        else:
            nb = b * (1 + pct) + eur
        r["base"] = round(nb, 2)
        r["optimistic"] = round(max(nb - (b - o) * s, 0.0), 2)
        r["conservative"] = round(nb + (c - b) * s, 2)
        used = used or abs(pct) > 1e-9 or abs(eur) > 1e-9 or abs(s - 1) > 1e-9
    saved = [e["saved_at"] for e in entries.values() if e.get("saved_at")]
    return {"entries": entries, "groups": groups(cur, [r["month"] for r in rows]), "active": used,
            "last_saved": max(saved) if saved else None, "current_month": cur, "current_left": round(left, 4),
            "current_actual_mean": round(actual_mean, 2) if actual_mean is not None else None}
