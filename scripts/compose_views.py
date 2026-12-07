"""Composer step: check the agent views, apply the composer's edits, and write the views file the model reads.

Italy North (default): drivers/agents/*.json -> drivers/views.json.
Other zones (--zone CZ): gas and carbon are shared (drivers/agents/gas.json, carbon.json); the other seven agents are per zone
(drivers/zones/<Z>/agents/*.json) -> drivers/zones/<Z>/views.json, with history in drivers/zones/<Z>/history.

Inputs:  drivers/agents/<name>.json (one per agent), drivers/composer.json (optional: note, correlations, edits with reasons),
         drivers/context/IT-NORD.json (forwards per period, for the checks).
Outputs: drivers/views.json and drivers/composer_check.md (what was checked and flagged).
"""
import copy
import datetime as dt
import json
import os

AGENT_DIR = "drivers/agents"
ORDER = ["gas", "carbon", "hydro", "weather", "supply", "flows", "demand", "stats", "market"]
KIND = {"gas": "ttf", "carbon": "eua", "hydro": "physical", "weather": "physical", "supply": "physical", "flows": "physical",
        "demand": "physical", "stats": "physical", "market": "context"}


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


HIST_DIR = "drivers/history"
SHARED = ("gas", "carbon")


def archive(name, a):
    """Keep each agent's view by its as_of date, so the next run can say what changed."""
    d = os.path.join(HIST_DIR, str(a.get("as_of") or dt.date.today()))
    os.makedirs(d, exist_ok=True)
    keep = {k: v for k, v in a.items() if k != "previous"}
    with open(os.path.join(d, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(keep, f, indent=1, ensure_ascii=False)


def previous_view(name, as_of):
    if not os.path.isdir(HIST_DIR):
        return None
    dates = sorted(x for x in os.listdir(HIST_DIR) if x < str(as_of) and os.path.exists(os.path.join(HIST_DIR, x, f"{name}.json")))
    return load(os.path.join(HIST_DIR, dates[-1], f"{name}.json")) if dates else None


def base_12m(a, periods, key="base"):
    """Simple average of the first five periods (current month + four quarters) for quick comparisons."""
    vals = [a["periods"][p][key] for p in periods[:5] if p in a.get("periods", {})]
    return round(sum(vals) / len(vals), 2) if vals else None


def main(zone=None):
    global HIST_DIR
    if zone:
        zdir = os.path.join("drivers", "zones", zone)
        ctx = load(os.path.join(zdir, "context.json"))
        comp = load(os.path.join(zdir, "composer.json"), {}) or {}
        HIST_DIR = os.path.join(zdir, "history")
        if not ctx:
            print(f"{zone}: no context pack yet, skipping")
            return
    else:
        ctx = load("drivers/context/IT-NORD.json")
        comp = load("drivers/composer.json", {}) or {}
    periods = [p["period"] for p in ctx["periods"]]
    fwd = {p["period"]: p for p in ctx["periods"]}
    agents, lines = {}, [f"# Composer check · {dt.date.today()}", ""]
    for name in ORDER:
        src_dir = AGENT_DIR if not zone or name in SHARED else os.path.join("drivers", "zones", zone, "agents")
        a = load(os.path.join(src_dir, f"{name}.json"))
        if not a:
            lines.append(f"- **{name}**: no view file, model uses its default for this driver")
            continue
        a = copy.deepcopy(a)
        flags = []
        if a.get("kind") != KIND[name]:
            flags.append(f"kind is {a.get('kind')!r}, expected {KIND[name]!r}")
        missing = [] if KIND[name] == "context" else [p for p in periods if p not in (a.get("periods") or {})]
        if missing:
            flags.append(f"missing periods {missing}")
        for p, v in (a.get("periods") or {}).items():
            for pre in ("", "rl_", "adder_"):
                if f"{pre}base" in v and not (v.get(f"{pre}low", v[f"{pre}base"]) <= v[f"{pre}base"] <= v.get(f"{pre}high", v[f"{pre}base"])):
                    flags.append(f"{p}: {pre}low/base/high out of order")
            if KIND[name] == "physical":
                epg = (fwd.get(p) or {}).get("eur_per_gw")
                if (abs(v.get("rl_base", 0) * epg) > 10) if epg else abs(v.get("rl_base", 0)) > 1.5:
                    flags.append(f"{p}: residual-load shift {v['rl_base']:+} GW" + (f" (≈{v['rl_base'] * epg:+.0f} €/MWh)" if epg else ""))
                if abs(v.get("adder_base", 0)) > 5:
                    flags.append(f"{p}: adder {v['adder_base']:+} €/MWh")
                continue
            if KIND[name] == "ttf" and p in fwd:
                dev = v["base"] / fwd[p].get("ttf_fwd", fwd[p].get("ttf_used")) - 1
                if abs(dev) > 0.15:
                    flags.append(f"{p}: base {v['base']} is {dev:+.0%} vs TTF reference {fwd[p].get('ttf_fwd', fwd[p].get('ttf_used'))}")
            if KIND[name] == "eua" and p in fwd:
                dev = v["base"] / fwd[p].get("eua_fwd", fwd[p].get("eua_used")) - 1
                if abs(dev) > 0.10:
                    flags.append(f"{p}: base {v['base']} is {dev:+.0%} vs EUA reference {fwd[p].get('eua_fwd', fwd[p].get('eua_used'))}")
        srcs = a.get("sources") or []
        if len([s for s in srcs if str(s.get("url", "")).startswith("http")]) < 3:
            flags.append(f"only {len(srcs)} sources with links")
        edit = (comp.get("edits") or {}).get(name)
        if edit:
            for p, v in (edit.get("periods") or {}).items():
                a["periods"][p] = v
            for k in ("direction", "skew", "confidence"):
                if k in edit:
                    a[k] = edit[k]
            a["composer_edit"] = edit.get("reason")
        a["sources"] = [x for x in a.get("sources") or [] if str(x.get("url", "")).startswith("http")]   # drop local file references
        if zone and name in SHARED:
            a["shared"] = True
            hd, HIST_DIR = HIST_DIR, "drivers/history"   # shared agents keep their history with Italy North's panel
            prev = previous_view(name, a.get("as_of"))
            HIST_DIR = hd
        else:
            prev = previous_view(name, a.get("as_of"))
        if prev:
            a["previous"] = {"as_of": prev.get("as_of"), "rating": prev.get("rating"),
                             "base_12m": base_12m(prev, periods), "low_12m": base_12m(prev, periods, "low"),
                             "high_12m": base_12m(prev, periods, "high")}
        if not isinstance(a.get("rating"), (int, float)) or not 1 <= a["rating"] <= 5:
            flags.append(f"rating {a.get('rating')!r} is not a number 1.0-5.0")
        else:
            a["rating"] = round(float(a["rating"]), 1)
        if not (zone and name in SHARED):
            archive(name, a)
        agents[name] = a
        lines.append(f"- **{name}** ({a.get('confidence')} confidence, direction {a.get('direction')}, skew {a.get('skew')}): "
                     + ("no flags" if not flags else "; ".join(flags))
                     + (f" · composer edit: {edit.get('reason')}" if edit else ""))
    views = {"as_of": comp.get("as_of") or dt.date.today().isoformat(), "zone": zone or "IT-NORD",
             "composer_note": comp.get("note"), "correlations": comp.get("correlations") or {},
             "gas_cap": None if zone else comp.get("gas_cap"), "agents": agents}
    out_dir = os.path.join("drivers", "zones", zone) if zone else "drivers"
    with open(os.path.join(out_dir, "views.json"), "w", encoding="utf-8") as f:
        json.dump(views, f, indent=1, ensure_ascii=False)
    with open(os.path.join(out_dir, "composer_check.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    import sys
    main(sys.argv[sys.argv.index("--zone") + 1] if "--zone" in sys.argv else None)
