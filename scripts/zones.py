"""Zone settings for the generic fundamental model (scripts/model_zone.py).

Italy North keeps its own model (scripts/model_v2.py, with ENTSO-E flows and the Italian gas cap). The zones here are built
from Spotrank's published ENTSO-E data (prices, day-ahead load / wind / solar forecasts, actual generation by type) plus
Open-Meteo weather, so they need no extra ENTSO-E calls.

Residual load (RL) is computed over a price *region*: the zone itself plus the neighbour it is most tightly coupled to,
because in a coupled market the price is set by the region's supply and demand, not by one country's imports:
    RL = Σ over parts (load − solar − wind − hydro − nuclear − biomass), GW
Czechia trades at or near the German price most hours, so its region is CZ + DE-LU. Greece's is GR + BG (tested against
GR alone and GR + BG + RO + HU; GR + BG had the smallest monthly error in and out of sample, see method page).
Germany and Finland are priced on their own: for Germany, adding neighbours did not improve the fit; for Finland, adding SE1 or
Estonia made it worse.
"""
import datetime as dt

ZONES = {
    "CZ": {
        "label": "Czechia (CZ)", "short": "Czechia", "price": "CZ", "forward": "CZ",
        "parts": ["CZ", "DE-LU"],              # first part = the zone itself
        "holidays": ["CZ", "DE"],
        "region_label": "Czechia + Germany",
        "res_labels": {"zone": "Czechia", "ctx": "Germany (coupled)"},
        "weather": {
            "CZ": [(50.08, 14.44, "Prague"), (49.20, 16.61, "Brno"), (49.82, 18.26, "Ostrava"), (49.74, 13.38, "Plzeň")],
            "DE-LU": [(52.52, 13.40, "Berlin"), (53.55, 9.99, "Hamburg"), (48.14, 11.58, "Munich"), (50.11, 8.68, "Frankfurt"),
                      (51.46, 7.01, "Essen"), (48.78, 9.18, "Stuttgart")],
        },
        "res_points": {
            ("zone", "solar"): [(50.08, 14.44), (49.20, 16.61), (49.82, 18.26), (48.97, 14.47), (50.66, 14.03), (49.74, 13.38)],
            ("zone", "wind"): [(50.55, 13.20), (49.40, 15.60), (50.10, 17.30)],
            ("ctx", "solar"): [(48.14, 11.58), (48.78, 9.18), (49.45, 11.08), (50.11, 8.68), (51.34, 12.37), (52.52, 13.40),
                               (52.37, 9.73), (50.94, 6.96)],
            ("ctx", "wind"): [(54.30, 9.50), (53.00, 8.00), (52.50, 13.90), (52.00, 11.60), (53.80, 12.40), (51.80, 7.00),
                              (54.40, 6.50), (54.60, 13.90)],
        },
        "agent_desc": {
            "hydro": "Czech and German hydro and pumped storage; Vltava cascade",
            "weather": "Temperature, wind and solar in Czechia and Germany vs normal",
            "supply": "Czech nuclear (Dukovany, Temelín) and lignite; German plant availability",
            "flows": "Coupling with Germany, Austria, Slovakia and Poland; flow-based capacity",
            "demand": "Czech and German demand, industry, policy",
        },
        "tz": "Europe/Prague",
    },
    "GR": {
        "label": "Greece (GR)", "short": "Greece", "price": "GR", "forward": "GR",
        "parts": ["GR", "BG"],
        "holidays": ["GR"],
        "region_label": "Greece + Bulgaria",
        "res_labels": {"zone": "Greece", "ctx": "Bulgaria (coupled)"},
        "weather": {
            "GR": [(37.98, 23.73, "Athens"), (40.64, 22.94, "Thessaloniki"), (38.25, 21.73, "Patras"), (39.64, 22.42, "Larissa"),
                   (35.34, 25.13, "Heraklion")],
            "BG": [(42.70, 23.32, "Sofia"), (42.14, 24.75, "Plovdiv"), (43.21, 27.91, "Varna")],
        },
        "res_points": {
            ("zone", "solar"): [(40.64, 22.94), (39.64, 22.42), (40.30, 21.79), (37.98, 23.73), (38.25, 21.73), (37.51, 22.37)],
            ("zone", "wind"): [(38.60, 24.10), (37.40, 22.50), (41.10, 25.60), (38.40, 23.10), (35.20, 26.00)],
            ("ctx", "solar"): [(42.70, 23.32), (42.14, 24.75), (42.43, 25.63), (43.42, 24.61)],
            ("ctx", "wind"): [(43.43, 28.34), (42.50, 27.47)],
        },
        "agent_desc": {
            "hydro": "Greek and Bulgarian reservoirs (PPC, NEK) and rainfall",
            "weather": "Temperature, wind and solar in Greece and Bulgaria vs normal; solar curtailment",
            "supply": "Greek gas and lignite fleet, Kozloduy nuclear in Bulgaria, new CCGTs",
            "flows": "Interconnectors with Bulgaria, Italy, North Macedonia, Albania and Türkiye",
            "demand": "Greek and Bulgarian demand, data centres, policy and market rules",
        },
        "tz": "Europe/Athens",
    },
}

DE_WEATHER = [(52.52, 13.40, "Berlin"), (53.55, 9.99, "Hamburg"), (48.14, 11.58, "Munich"), (50.11, 8.68, "Frankfurt"),
              (51.46, 7.01, "Essen"), (48.78, 9.18, "Stuttgart")]
DE_SOLAR = [(48.14, 11.58), (48.78, 9.18), (49.45, 11.08), (50.11, 8.68), (51.34, 12.37), (52.52, 13.40), (52.37, 9.73), (50.94, 6.96)]
DE_WIND = [(54.30, 9.50), (53.00, 8.00), (52.50, 13.90), (52.00, 11.60), (53.80, 12.40), (51.80, 7.00), (54.40, 6.50), (54.60, 13.90)]

ZONES["DE"] = {
    "label": "Germany (DE-LU)", "short": "Germany", "price": "DE-LU", "forward": "DE",
    "parts": ["DE-LU"], "holidays": ["DE"], "region_label": "Germany",
    "res_labels": {"zone": "Germany"},
    "weather": {"DE-LU": DE_WEATHER},
    "res_points": {("zone", "solar"): DE_SOLAR, ("zone", "wind"): DE_WIND},
    "agent_desc": {
        "hydro": "Alpine and Rhine run-of-river, pumped storage, river levels for coal barges",
        "weather": "Temperature, wind and solar vs normal; Dunkelflaute risk; build-out vs the model",
        "supply": "Coal and lignite closures and reserves, gas plant availability, new gas plants",
        "flows": "Imports from France, the Nordics, the Alps and Poland; flow-based capacity",
        "demand": "Industrial demand, heat pumps, EVs, grid fees and policy",
    },
    "tz": "Europe/Berlin",
}
ZONES["FI"] = {
    "label": "Finland (FI)", "short": "Finland", "price": "FI", "forward": "FI",
    "parts": ["FI"], "holidays": ["FI"], "region_label": "Finland",
    "res_labels": {"zone": "Finland"},
    # Finland's price is set by wind, nuclear and Nordic hydro more than by gas: two extra terms (see model_zone.design)
    "terms": ("scarcity", "surplus", "no_gas_rl"),
    "weather": {"FI": [(60.17, 24.94, "Helsinki"), (61.50, 23.79, "Tampere"), (60.45, 22.27, "Turku"), (62.24, 25.75, "Jyväskylä"),
                       (65.01, 25.47, "Oulu")]},
    "res_points": {
        ("zone", "solar"): [(60.17, 24.94), (60.45, 22.27), (61.50, 23.79), (60.98, 25.66), (63.10, 21.62)],
        ("zone", "wind"): [(63.00, 21.80), (63.84, 23.13), (64.68, 24.48), (62.27, 21.38), (65.85, 24.15), (61.48, 21.80)],
    },
    "agent_desc": {
        "hydro": "Nordic hydro balance: Finnish, Swedish and Norwegian reservoirs, snow and inflow",
        "weather": "Temperature (heating demand), wind and solar vs normal; wind build-out",
        "supply": "Olkiluoto 3 and other nuclear availability, CHP, peak reserve",
        "flows": "Links with Sweden (SE1, SE3) and Estonia (Estlink); Aurora line",
        "demand": "Electric boilers, data centres, hydrogen, industry and policy",
    },
    "tz": "Europe/Helsinki",
}

ANALOG_YEARS = (2024, 2025, 2026)


# ---------- public holidays ----------
def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def orthodox_easter(y):
    a, b, c = y % 4, y % 7, y % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = (d + e + 114) % 31 + 1
    return dt.date(y, month, day) + dt.timedelta(days=13)


FIXED = {
    "CZ": {(1, 1), (5, 1), (5, 8), (7, 5), (7, 6), (9, 28), (10, 28), (11, 17), (12, 24), (12, 25), (12, 26)},
    "DE": {(1, 1), (5, 1), (10, 3), (12, 25), (12, 26)},
    "GR": {(1, 1), (1, 6), (3, 25), (5, 1), (8, 15), (10, 28), (12, 25), (12, 26)},
    "BG": {(1, 1), (3, 3), (5, 1), (5, 6), (5, 24), (9, 6), (9, 22), (12, 24), (12, 25), (12, 26)},
    "FI": {(1, 1), (1, 6), (5, 1), (12, 6), (12, 24), (12, 25), (12, 26)},
}
MOVING = {   # days relative to (Western or Orthodox) Easter Sunday
    "CZ": ("w", (-2, 1)), "DE": ("w", (-2, 1, 39, 50)), "GR": ("o", (-48, -2, 1, 50)), "BG": ("o", (-2, 1)), "FI": ("w", (-2, 1, 39)),
}


def is_holiday(d, countries):
    for c in countries:
        if (d.month, d.day) in FIXED[c]:
            return True
        if c == "FI" and d.month == 6 and 19 <= d.day <= 25 and d.weekday() == 4:   # Midsummer Eve
            return True
        kind, offs = MOVING[c]
        e = easter(d.year) if kind == "w" else orthodox_easter(d.year)
        if any(d == e + dt.timedelta(days=o) for o in offs):
            return True
    return False
