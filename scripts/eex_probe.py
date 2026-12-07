"""One-off diagnostic: which futures does EEX's public market-data API serve for the forecast?

Targets: power futures for Germany, Italy and Finland, TTF gas futures, EUA futures.
Also checks whether a GitHub runner can reach GME (PUN) and Euronext (Nordic EPAD).
Writes diagnostics/eex_probe.md and diagnostics/eex_probe.json. Changes nothing else.
"""
import base64
import datetime as dt
import json
import os
import re
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.eex-group.com/pub"
TEMPLATE = "https://eds.eex-group.com/widgets/pub/lib/v1/templates/customized-solution/marketDataHubTemplate.html"
HEADERS = {   # the API answers the requests eex.com's own pages make
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Origin": "https://www.eex.com",
    "Referer": "https://www.eex.com/",
}
OUT_MD = "diagnostics/eex_probe.md"
OUT_JSON = "diagnostics/eex_probe.json"
AREA_HINTS = ("DE", "GER", "IT", "FI", "FIN", "HEL", "TTF", "EUA", "EU ", "EUR", "ENV", "EMIS", "CO2")

lines, raw = [], {}
calls = 0


def log(s=""):
    print(s, flush=True)
    lines.append(s)


def get(url, data=None, extra=None):
    global calls
    calls += 1
    time.sleep(0.4)
    req = urllib.request.Request(url, data=data, headers={**HEADERS, **(extra or {})}, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:   # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}".encode()


def scope(filters):
    q = base64.b64encode(json.dumps([filters]).encode()).decode()
    st, body = get(f"{API}/customise-widget/filter-data-with-scope?data={urllib.parse.quote(q)}",
                   data=urllib.parse.urlencode({"data": q}).encode(),
                   extra={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        j = json.loads(body)
        return st, [dict(zip(j["header"], d)) for d in j.get("data") or []]
    except Exception:   # noqa: BLE001
        return st, body.decode("utf-8", "replace")[:300]


def part_a_template():
    log("## A. Market Data Hub code")
    st, body = get(TEMPLATE)
    src = body.decode("utf-8", "replace")
    log(f"- template: HTTP {st}, {len(src)} chars")
    raw["template_len"] = len(src)
    found = {}
    for key in ("supportedCommodities", "supportedPricings", "supportedAreas", "supportedProducts", "supportedMaturities",
                "supportedMaturityTypes", "supportedIndices"):
        m = re.search(re.escape(key) + r"\s*:\s*\{(.{0,4000}?)\}", src, re.S)
        if m:
            found[key] = re.sub(r"\s+", " ", m.group(1))[:3000]
            log(f"- `{key}`: `{found[key]}`")
    raw["supported"] = found
    log()
    log("### Endpoints the page builds")
    seen = set()
    for m in re.finditer(r"baseUrl \+ '(/[A-Za-z0-9\-/]+)'", src):
        ep = m.group(1)
        snippet = re.sub(r"\s+", " ", src[m.start():m.start() + 900]).replace("`", "'")
        key = (ep, snippet[:160])
        if key in seen:
            continue
        seen.add(key)
        log(f"- `{ep}`: `{snippet}`")
    log()
    log("### How maturity values are formatted")
    for kw in ("maturity", "displayMonth", "displayQuarter", "displayYear", "maturityDate", "contract-view", "forwardCurve", "curve"):
        for m in list(re.finditer(re.escape(kw), src))[:3]:
            log(f"- `{kw}`: `" + re.sub(r"\s+", " ", src[max(0, m.start() - 200):m.start() + 400]).replace("`", "'") + "`")
    return found


def values_of(block):
    return sorted(set(re.findall(r"['\"]([A-Za-z0-9_\-\. ]{1,40})['\"]", block or "")))


def part_b_products(found):
    log()
    log("## B. Futures products by commodity (pricing F)")
    commodities = [v for v in values_of(found.get("supportedCommodities")) if v.isupper()] or []
    for c in ("POWER", "NATGAS", "ENV", "EMISSIONS", "ENVIRONMENTALS", "ENVIRONMENTAL", "EUA"):
        if c not in commodities:
            commodities.append(c)
    raw["products"] = {}
    for c in commodities:
        st, rows = scope({"commodity": c, "pricing": "F", "area": "All", "product": "All", "productSpecific": "All",
                          "maturityType": "All"})
        if not isinstance(rows, list):
            log(f"- {c}: HTTP {st} · `{rows}`")
            continue
        areas = {}
        for r in rows:
            areas[r.get("area")] = areas.get(r.get("area"), 0) + 1
        log(f"- {c}: HTTP {st}, {len(rows)} rows, {len(areas)} areas: " + ", ".join(f"{a} ({n})" for a, n in sorted(areas.items(), key=lambda x: str(x[0]))))
        keep = [r for r in rows if any(h in (str(r.get("area")) + " " + str(r.get("shortCode"))).upper() for h in AREA_HINTS)]
        raw["products"][c] = {"n": len(rows), "areas": areas, "rows": keep[:1500]}
        combos = {}
        for r in keep:
            k = (r.get("area"), r.get("product"), r.get("productSpecific"), r.get("maturityType"))
            combos.setdefault(k, []).append(r)
        for k, rs in sorted(combos.items(), key=lambda x: str(x[0]))[:80]:
            log(f"  - area={k[0]} product={k[1]} productSpecific={k[2]} maturityType={k[3]}: {len(rs)} rows · e.g. {json.dumps(rs[0])[:400]}")
    return raw["products"]


def interesting(r):
    s = (str(r.get("area")) + " " + str(r.get("shortCode")) + " " + str(r.get("product"))).upper()
    return any(h in s for h in ("DE", "IT", "FI", "TTF", "EUA"))


def part_c_series(products):
    log()
    log("## C. Settlement series for candidate contracts (last 12 days)")
    end = dt.date.today() + dt.timedelta(days=1)
    start = end - dt.timedelta(days=12)
    raw["series"] = []
    picked = []
    for c, p in products.items():
        by_combo = {}
        for r in p["rows"]:
            if not interesting(r):
                continue
            k = (r.get("area"), r.get("product"), r.get("productSpecific"), r.get("maturityType"))
            by_combo.setdefault(k, []).append(r)
        for k, rs in by_combo.items():
            picked += rs[:2]
    for r in picked[:70]:
        for rolling in ("true", "false"):
            params = {k: v for k, v in {"shortCode": r.get("shortCode"), "commodity": r.get("commodity"), "pricing": r.get("pricing"),
                                        "area": r.get("area"), "product": r.get("product"), "productSpecific": r.get("productSpecific"),
                                        "maturity": r.get("maturity"), "maturityType": r.get("maturityType"),
                                        "startDate": start.isoformat(), "endDate": end.isoformat(), "isRolling": rolling}.items()
                      if v not in (None, "")}
            u = f"{API}/market-data/table-data?" + urllib.parse.urlencode(params)
            st, body = get(u)
            txt = body.decode("utf-8", "replace")
            n = txt.count("],[") + 1 if '"data":[[' in txt else 0
            raw["series"].append({"row": r, "rolling": rolling, "url": u, "status": st, "body": txt[:20000]})
            log(f"- {st} rolling={rolling} {r.get('shortCode')} | {r.get('area')} | {r.get('product')} | {r.get('productSpecific')} | "
                f"{r.get('maturityType')} | maturity={r.get('maturity')} → {n} rows · `{txt[:300]}`")


def part_d_contract_view(products):
    log()
    log("## D. Contract view (all maturities on one trade date)")
    end = dt.date.today() + dt.timedelta(days=1)
    start = end - dt.timedelta(days=6)
    tried = set()
    raw["contract_view"] = []
    for c, p in products.items():
        for r in p["rows"]:
            if not interesting(r):
                continue
            for mt in (r.get("maturityType"), "Month", "Quarter", "Year"):
                key = (r.get("commodity"), r.get("area"), r.get("product"), r.get("productSpecific"), mt)
                if key in tried or len(tried) >= 30:
                    continue
                tried.add(key)
                params = {k: v for k, v in {"commodity": r.get("commodity"), "pricing": r.get("pricing"), "area": r.get("area"),
                                            "product": r.get("product"), "productSpecific": r.get("productSpecific"),
                                            "maturityType": mt, "startDate": start.isoformat(), "endDate": end.isoformat()}.items()
                          if v not in (None, "")}
                u = f"{API}/market-data/table-data-contract-view?" + urllib.parse.urlencode(params)
                st, body = get(u)
                txt = body.decode("utf-8", "replace")
                raw["contract_view"].append({"params": params, "status": st, "body": txt[:20000]})
                log(f"- {st} {params} → `{txt[:400]}`")


def part_e_reach():
    log()
    log("## E. Other sources reachable from a GitHub runner?")
    for u in ("https://www.mercatoelettrico.org/en-us/", "https://gme.mercatoelettrico.org/en-us/Home/Results/Electricity/MGP/Results/PUN",
              "https://live.euronext.com/en/product/commodities-futures/HLBM-DPXE",
              "https://live.euronext.com/en/products/commodities/power-derivatives"):
        st, body = get(u, extra={"Accept": "text/html,*/*"})
        log(f"- {st} {u} · {len(body)} bytes")


def main():
    os.makedirs("diagnostics", exist_ok=True)
    log(f"# EEX futures probe · {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    log()
    try:
        found = part_a_template()
    except Exception:   # noqa: BLE001
        found = {}
        log("- part A failed:\n```\n" + traceback.format_exc()[-1500:] + "\n```")
    products = {}
    try:
        products = part_b_products(found)
    except Exception:   # noqa: BLE001
        log("- part B failed:\n```\n" + traceback.format_exc()[-1500:] + "\n```")
    for fn in (part_c_series, part_d_contract_view):
        try:
            fn(products)
        except Exception:   # noqa: BLE001
            log(f"- {fn.__name__} failed:\n```\n" + traceback.format_exc()[-1500:] + "\n```")
    try:
        part_e_reach()
    except Exception:   # noqa: BLE001
        log("- part E failed")
    log()
    log(f"_{calls} requests_")
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
