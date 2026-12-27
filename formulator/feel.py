"""Theory estimates of feel, for what the machine-learning model cannot read (greasiness, spread, absorption and so on).

Each ingredient has a 0-5 score per attribute in ingredients.csv (negative = reduces it, as starch does for greasiness).
Score x % adds up to a "load". The level is 10 x load / (load + mid), so a load equal to "mid" gives 5 out of 10 and
the feel levels off at high use. The scores are starting estimates from formulation theory, not measurements.
"""

from .data import fmt

SENSES = {  # key: (label, when you notice it, load that gives 5/10)
    "body": ("Body", "pick-up", 20),
    "spread": ("Spreadability", "rub-out", None),
    "absorb": ("Absorption speed", "rub-out", None),
    "grease": ("Greasiness", "after-feel", 30),
    "tack": ("Tackiness", "after-feel", 24),
    "dry": ("Dry, powdery finish", "after-feel", 40),
    "film": ("Skin film", "after-feel", 35),
}
FEEL = {  # key: (what the higher formula will likely do, the theory behind it)
    "body": (
        "feels thicker on pick-up",
        "Fatty alcohols and emulsifiers build a gel network in the water phase, and butters add solid fat.",
    ),
    "spread": (
        "spreads more easily",
        "Low-viscosity esters spread faster than triglycerides, plant oils and butters.",
    ),
    "absorb": (
        "sinks in faster",
        "Light esters leave the surface quickly, while heavy oils and butters stay on top.",
    ),
    "grease": (
        "feels greasier after rub-in",
        "Plant oils and butters leave more residue. Starch absorbs some of it.",
    ),
    "tack": ("feels tackier as it dries", "Glycerin holds water at the skin surface as the product dries down."),
    "dry": ("has a drier, more powdery finish", "Light esters and starch leave little residue behind."),
    "film": (
        "leaves a heavier skin film",
        "Butters, oils and fatty alcohols form an occlusive layer that slows water loss.",
    ),
}


def has_scores(i):
    return i["body"] is not None


def feel_of(items):
    """Estimated feel on a 0-10 scale, or None when no ingredient has scores yet."""
    known = [i for i in items[1:] if has_scores(i) and i["pct"] > 0]
    if not known:
        return None

    def clamp(n):
        return max(0, min(10, n))

    out = {}
    for key, (_, _, mid) in SENSES.items():
        if mid:
            load = max(0, sum(i[key] * i["pct"] for i in known))
            out[key] = 10 * load / (load + mid)
    spreaders = [i for i in known if i["spread"] is not None]
    out["spread"] = None
    if spreaders:
        average = sum(i["spread"] * i["pct"] for i in spreaders) / sum(i["pct"] for i in spreaders)
        out["spread"] = clamp(2 * average - 0.3 * max(0, out["body"] - 5))  # thick products drag
    out["absorb"] = clamp(10 - 0.6 * out["grease"] - 0.4 * out["film"])
    return out


def product_form(feel):
    body = feel["body"]
    return "Milk or serum" if body < 3 else "Lotion" if body < 6 else "Cream" if body < 8 else "Rich cream or butter"


def drivers(high, low, key):
    """The two ingredients that explain most of the gap between two formulas on one attribute."""
    columns = ("grease", "film") if key == "absorb" else (key,)
    gap = {}
    for sign, items in ((1, high), (-1, low)):
        for i in items[1:]:
            gap[i["short"]] = gap.get(i["short"], 0) + sign * sum((i[c] or 0) * i["pct"] for c in columns)
    return [name for name, size in sorted(gap.items(), key=lambda p: -p[1])[:2] if size > 0]


def feel_differences(a, b):
    """Attributes that differ by at least 1 point, largest first, as (formula letter, title, detail)."""
    out = []
    for key, (label, _, _) in SENSES.items():
        x, y = a["feel"][key], b["feel"][key]
        if x is None or y is None or abs(x - y) < 1:
            continue
        high, low = (a, b) if x > y else (b, a)
        # absorption falls as grease and film rise, so its gap comes from the slower formula
        names = (
            drivers(low["items"], high["items"], key)
            if key == "absorb"
            else drivers(high["items"], low["items"], key)
        )
        cause = f" Gap comes mostly from {' and '.join(names)}." if names else ""
        out.append(
            (
                abs(x - y),
                high["slot"],
                FEEL[key][0],
                f"{label} {max(x, y):.1f} against {min(x, y):.1f}.{cause} {FEEL[key][1]}",
            )
        )
    return [row[1:] for row in sorted(out, key=lambda r: -r[0])]


def feel_flags(f):
    """Feel problems that come from one ingredient being pushed too far."""
    level = {i["id"]: i["pct"] for i in f["items"]}
    ratio, fatty = f["stats"]["ratio"], f["stats"]["fatty"]
    flags = [
        (level.get("glycerin", 0) > 8, f"Glycerin at {fmt(level.get('glycerin'))}% can feel sticky."),
        (
            level.get("tapioca", 0) > 5,
            f"Tapioca starch at {fmt(level.get('tapioca'))}% can leave white marks or drag.",
        ),
        (
            level.get("shea", 0) > 5,
            f"Shea butter at {fmt(level.get('shea'))}% can feel grainy if the batch cools slowly.",
        ),
        (
            ratio is not None and ratio > 40,
            f"Emulsifier at {ratio or 0:.0f}% of the oil phase can feel soapy or tacky.",
        ),
        (fatty > 7, f"Fatty alcohol at {fmt(fatty)}% can feel waxy."),
    ]
    return [text for wrong, text in flags if wrong]


def feel_changes(old, new):
    """Attributes that moved by at least 0.3 points between two estimates, largest move first."""
    rows = []
    for key, (label, _, _) in SENSES.items():
        a, b = (old or {}).get(key), (new or {}).get(key)
        if a is not None and b is not None and abs(b - a) >= 0.3:
            rows.append((abs(b - a), f"{label}: {a:.1f} → {b:.1f}"))
    return [text for _, text in sorted(rows, reverse=True)]
