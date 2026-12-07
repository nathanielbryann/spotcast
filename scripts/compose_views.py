"""Composer step: check the six agent views, apply the composer's edits, and write drivers/views.json for the model.

Inputs:  drivers/agents/<name>.json (one per agent), drivers/composer.json (optional: note, correlations, edits with reasons),
         drivers/context/IT-NORD.json (forwards per period, for the checks).
Outputs: drivers/views.json and drivers/composer_check.md (what was checked and flagged).
"""
import copy
import datetime as dt
import json
import os

AGENT_DIR = "drivers/agents"
ORDER = ["gas", "carbon", "hydro", "weather", "supply", "demand"]
KIND = {"gas": "ttf", "carbon": "eua", "hydro": "adder", "weather": "adder", "supply": "adder", "demand": "adder"}


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ctx = load("drivers/context/IT-NORD.json")
    comp = load("drivers/composer.json", {}) or {}
    periods = [p["period"] for p in ctx["periods"]]
    fwd = {p["period"]: p for p in ctx["periods"]}
    agents, lines = {}, [f"# Composer check · {dt.date.today()}", ""]
    for name in ORDER:
        a = load(os.path.join(AGENT_DIR, f"{name}.json"))
        if not a:
            lines.append(f"- **{name}**: no view file, model uses its default for this driver")
            continue
        a = copy.deepcopy(a)
        flags = []
        if a.get("kind") != KIND[name]:
            flags.append(f"kind is {a.get('kind')!r}, expected {KIND[name]!r}")
        missing = [p for p in periods if p not in a.get("periods", {})]
        if missing:
            flags.append(f"missing periods {missing}")
        for p, v in a.get("periods", {}).items():
            if not (v["low"] <= v["base"] <= v["high"]):
                flags.append(f"{p}: low/base/high out of order")
            if KIND[name] == "ttf" and p in fwd:
                dev = v["base"] / fwd[p]["ttf_fwd"] - 1
                if abs(dev) > 0.15:
                    flags.append(f"{p}: base {v['base']} is {dev:+.0%} vs TTF forward {fwd[p]['ttf_fwd']}")
            if KIND[name] == "eua" and p in fwd:
                dev = v["base"] / fwd[p]["eua_fwd"] - 1
                if abs(dev) > 0.10:
                    flags.append(f"{p}: base {v['base']} is {dev:+.0%} vs EUA forward {fwd[p]['eua_fwd']}")
            if KIND[name] == "adder":
                if abs(v["base"]) > 5:
                    flags.append(f"{p}: base adder {v['base']:+} €/MWh")
                if v["high"] - v["low"] > 30:
                    flags.append(f"{p}: range {v['high'] - v['low']:.0f} €/MWh wide")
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
        agents[name] = a
        lines.append(f"- **{name}** ({a.get('confidence')} confidence, direction {a.get('direction')}, skew {a.get('skew')}): "
                     + ("no flags" if not flags else "; ".join(flags))
                     + (f" · composer edit: {edit.get('reason')}" if edit else ""))
    views = {"as_of": comp.get("as_of") or dt.date.today().isoformat(), "zone": "IT-NORD",
             "composer_note": comp.get("note"), "correlations": comp.get("correlations") or {},
             "gas_cap": comp.get("gas_cap"), "agents": agents}
    with open("drivers/views.json", "w", encoding="utf-8") as f:
        json.dump(views, f, indent=1, ensure_ascii=False)
    with open("drivers/composer_check.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
