"""Formulas A and B: where they are kept, their stability checks, a first draft, and their cost."""

import streamlit as st

from .data import ING, INGREDIENTS, fmt
from .feel import feel_of
from .texture_model import read_formula

SLOTS = ("A", "B")
PH_DEFAULT = (5.0, 6.0)  # the target pH is a range, because the right pH depends on the ingredients and the product

# The first visit starts with two creams that the texture model can read, so its predictions show straight away.
EXAMPLES = {
    "A": (
        "Light cream (example)",
        {
            "glycerin": 4,
            "coco": 8,
            "cct": 6,
            "almond": 3,
            "cetearyl": 3,
            "sucro": 3,
            "sepigel": 0.3,
            "pheno": 0.9,
            "toco": 0.2,
        },
    ),
    "B": (
        "Rich cream (example)",
        {
            "glycerin": 4,
            "coco": 6,
            "cct": 11,
            "almond": 6,
            "cetearyl": 5,
            "sucro": 3.5,
            "glucoside": 1,
            "sepigel": 0.4,
            "pheno": 0.9,
            "toco": 0.2,
        },
    ),
}


# ---------------------------------------------------------------- where the formulas are kept
def _key(slot, what):
    """The name of one saved value, for example A_amounts."""
    return f"{slot}_{what}"


def keep_choices():
    """Streamlit forgets what you chose in a widget when its page is not on screen. Saving the choice again on every
    run keeps the countries, the picked ingredient and the settings of the Suggest page while you move around."""
    for key in list(st.session_state):
        if key.startswith("sg_") or key in ("countries", "pick_ing", "guide_country"):
            st.session_state[key] = st.session_state[key]


def set_formula(slot, amounts, name=None, ptype=None, ph=None):
    """Replace formula A or B. amounts is {ingredient id: %}. Name, product type and pH stay as they are unless given.
    Everything is checked first, because the interactive pages send it from the browser."""
    amounts = {i: max(0.0, min(100.0, float(p))) for i, p in (amounts or {}).items() if i in ING and i != "aqua"}
    st.session_state[_key(slot, "amounts")] = amounts
    if name is not None:
        st.session_state[_key(slot, "name")] = str(name).strip()[:60] or f"Formula {slot}"
    if ptype in ("Leave-on", "Rinse-off"):
        st.session_state[_key(slot, "ptype")] = ptype
    if ph is not None:
        try:
            low, high = sorted(max(3.0, min(9.0, float(n))) for n in ph)
            st.session_state[_key(slot, "ph")] = (low, high)
        except (TypeError, ValueError):
            pass


def load_examples():
    for slot, (name, amounts) in EXAMPLES.items():
        set_formula(slot, amounts, name, "Leave-on", PH_DEFAULT)


def formula_state(slot):
    """Formula A or B in the shape the interactive pages use."""
    return {
        "name": st.session_state.get(_key(slot, "name"), f"Formula {slot}"),
        "ptype": st.session_state.get(_key(slot, "ptype"), "Leave-on"),
        "ph": list(st.session_state.get(_key(slot, "ph"), PH_DEFAULT)),
        "amounts": st.session_state.get(_key(slot, "amounts"), {}),
    }


def with_water(amounts):
    """{ingredient id: %} as a list of ingredients: water first (whatever is left to 100%), then file order."""
    water = {**ING["aqua"], "pct": 100 - sum(amounts.values())}
    return [water] + [{**i, "pct": float(amounts[i["id"]])} for i in INGREDIENTS if i["id"] in amounts]


def build_formulas():
    """Everything the pages need to know about formulas A and B."""
    out = {}
    for slot in SLOTS:
        f = formula_state(slot)
        items = with_water(f["amounts"])
        checks, score = analyse(items, f["ptype"], f["ph"])
        out[slot] = {
            "slot": slot,
            "name": f["name"],
            "ptype": f["ptype"],
            "ph": tuple(f["ph"]),
            "items": items,
            "checks": checks,
            "score": score,
            "stats": stats(items),
            "feel": feel_of(items),
            "texture": read_formula(items),
        }
    return out


def ph_text(ph):
    low, high = ph
    return fmt(low) if low == high else f"{fmt(low)}–{fmt(high)}"


def amount_changes(old, new):
    """What changed between two {ingredient id: %} dicts, in words."""
    out = [
        f"Added {ING[i]['short']} ({fmt(p)}%)" if i not in old else f"{ING[i]['short']}: {fmt(old[i])}% → {fmt(p)}%"
        for i, p in new.items()
        if i not in old or abs(p - old[i]) >= 0.05
    ]
    return out + [f"Removed {ING[i]['short']}" for i in old if i not in new]


# ---------------------------------------------------------------- stability theory
def stats(items):
    """The structural numbers of a formula."""

    def total(test):
        return sum(i["pct"] for i in items if test(i))

    oil = total(lambda i: i["phase"] == "Oil" and i["cat"] != "Emulsifier")
    emulsifier = total(lambda i: i["cat"] == "Emulsifier")
    return {
        "water": items[0]["pct"],
        "oil": oil,
        "em": emulsifier,
        "fatty": total(lambda i: i["cat"] == "Fatty alcohol"),
        "ratio": emulsifier / oil * 100 if oil > 0 else None,
    }


def analyse(items, ptype, ph):
    """Returns (checks, score). Each check is (level, title, detail). A "high" costs 20 points and a "warn" costs 7.
    web/shared.js holds the same rules for the interactive pages: change a rule in both places."""
    checks = []

    def add(level, title, detail):
        checks.append((level, title, detail))

    if len(items) == 1:
        return [("info", "Only water so far", "Add ingredients to see the stability checks.")], None

    water = items[0]["pct"]
    oils = [i for i in items if i["phase"] == "Oil" and i["cat"] != "Emulsifier"]
    emulsifiers = [i for i in items if i["cat"] == "Emulsifier"]
    preservatives = [i for i in items if i["cat"] == "Preservative"]
    oil_total = sum(i["pct"] for i in oils)
    em_total = sum(i["pct"] for i in emulsifiers)
    fatty_total = sum(i["pct"] for i in items if i["cat"] == "Fatty alcohol")
    ids = [i["id"] for i in items]

    # 1. Total and water
    if water < 0:
        add("high", "Over 100%", f"Non-water ingredients add up to {fmt(100 - water)}%. Reduce some amounts.")
    elif water < 50:
        add(
            "warn",
            "Low water content",
            f"Water is only {fmt(water)}%. Very low water can make an O/W emulsion too thick or flip it to W/O.",
        )
    else:
        add("ok", "Total = 100%", f"Water q.s. to {fmt(water)}%.")

    # 2. Use levels
    for i in items[1:]:
        if i["qs"] or i["min"] is None:
            continue
        if i["pct"] > i["max"]:
            add("high", f"{i['short']} above usual maximum", f"{fmt(i['pct'])}% is above the usual {fmt(i['max'])}%.")
        elif i["pct"] < i["min"]:
            add(
                "warn",
                f"{i['short']} below usual level",
                f"{fmt(i['pct'])}% may be too little to work (usual {fmt(i['min'])}–{fmt(i['max'])}%).",
            )

    # 3. Emulsifier present, and enough of it
    if oil_total > 0 and not emulsifiers:
        add("high", "No emulsifier", "Oil and water will separate. Add an emulsifier.")
    elif oil_total > 0:
        ratio = em_total / oil_total
        text = f"Emulsifier is {ratio * 100:.0f}% of the oil phase (rule of thumb: about 15–30%)."
        if ratio < 0.10:
            add("high", "Too little emulsifier for the oil load", text)
        elif ratio < 0.15:
            add("warn", "Emulsifier on the low side", text)
        elif ratio > 0.40:
            add("warn", "Excess emulsifier", text + " Too much can feel soapy or tacky.")
        else:
            add("ok", "Emulsifier amount OK", text)

    # 4. HLB match (averages weighted by amount). Ingredients without an HLB on file are left out and named.
    oils_known = [i for i in oils if i["rhlb"] is not None and i["pct"] > 0]
    ems_known = [i for i in emulsifiers if i["hlb"] is not None and i["pct"] > 0]
    unknown = [i["short"] for i in oils if i["rhlb"] is None and i["pct"] > 0]
    unknown += [i["short"] for i in emulsifiers if i["hlb"] is None and i["pct"] > 0]
    if oils_known and ems_known:
        needed = sum(i["rhlb"] * i["pct"] for i in oils_known) / sum(i["pct"] for i in oils_known)
        given = sum(i["hlb"] * i["pct"] for i in ems_known) / sum(i["pct"] for i in ems_known)
        gap = abs(needed - given)
        add(
            "ok" if gap <= 1.5 else "warn" if gap <= 3 else "high",
            "HLB matched" if gap <= 1.5 else "HLB slightly off" if gap <= 3 else "HLB mismatch",
            f"Oil phase needs HLB ≈ {needed:.1f}; the emulsifier blend gives ≈ {given:.1f}. Indicative only.",
        )
    if unknown:
        add(
            "info",
            "Missing HLB data",
            f"{', '.join(unknown)} left out of the HLB calculation. Add the value from the supplier TDS.",
        )

    # 5. Oil phase size
    if oil_total > 0:
        size = f"Oil phase {fmt(oil_total)}%"
        if oil_total < 5:
            add("warn", "Very light oil phase", f"{size}: likely a thin, watery lotion.")
        elif oil_total > 40:
            add("high", "Oil phase very high", f"{size} is hard to keep stable as O/W.")
        elif oil_total > 30:
            add("warn", "Rich oil phase", f"{size}: needs a strong emulsifier system.")
        else:
            add("ok", "Oil phase in lotion range", f"{size} (typical 10–30%).")

    # 6. Fatty alcohol (structure)
    if oil_total > 0 and fatty_total == 0:
        add(
            "warn",
            "No fatty alcohol",
            "Without a thickener such as cetearyl alcohol the lotion stays thin and droplets can cream over time.",
        )
    elif fatty_total > 7:
        add("warn", "High fatty alcohol", f"{fmt(fatty_total)}% may feel waxy and keep thickening during storage.")

    # 7. Duplicates, shea graininess and rancidity
    if "cetstear" in ids and "cetearyl" in ids:
        add(
            "warn",
            "Duplicate ingredient",
            "Cetyl/Stearyl Alcohol and Cetearyl Alcohol are the same material. Keep only one.",
        )
    for i in items:
        if i["id"] == "shea" and i["pct"] > 5:
            add(
                "warn",
                "Graininess risk",
                f"Shea butter at {fmt(i['pct'])}% can form crystals. Cool the batch quickly while stirring.",
            )
    unsaturated = [i["short"] for i in items if i["unsaturated"] and i["pct"] > 0]
    if unsaturated and not any(i["cat"] == "Antioxidant" for i in items):
        add(
            "warn",
            "Rancidity risk",
            f"{' and '.join(unsaturated)} can oxidise. Add an antioxidant such as tocopherol (0.1–0.5%).",
        )
    elif unsaturated:
        add("ok", "Oils protected from rancidity", "An antioxidant is present alongside the unsaturated oils.")

    # 8. Preservation (legal limits are checked in rules.py)
    if not preservatives:
        add("high", "No preservative", "Any water-based product will grow microbes. Add a preservative system.")
    if "mit" in ids and len(preservatives) == 1:
        add(
            "warn",
            "Weak against yeast and mould",
            "MIT alone has poor antifungal activity. A second preservative is usually needed.",
        )
    if "tapioca" in ids and preservatives:
        add("info", "Starch raises microbial load", "Check preservative efficacy with a challenge test.")

    # 9. pH: every ingredient with a working range should cover the target range
    low, high = ph
    for i in items:
        if i["ph_min"] is None:
            continue
        works = f"{i['short']} works best at pH {fmt(i['ph_min'])}–{fmt(i['ph_max'])}"
        if high < i["ph_min"] or low > i["ph_max"]:
            add("warn", f"pH outside {i['short']} range", f"Target pH {ph_text(ph)}; {works}.")
        elif low < i["ph_min"] or high > i["ph_max"]:
            add(
                "info",
                f"Keep the pH inside the {i['short']} range",
                f"{works}, which covers only part of your target pH {ph_text(ph)}.",
            )
    if "naoh" in ids and not any(i["cat"] == "Acid / polymer" for i in items):
        add(
            "info",
            "NaOH may not be needed",
            "Nothing acidic is in the formula yet. Add NaOH only if the measured pH is below target.",
        )

    # 10. Charge clash
    charges = {i["charge"] for i in items}
    if "anionic" in charges and "cationic" in charges:
        add(
            "high",
            "Charge incompatibility",
            "Anionic and cationic ingredients can react and destabilise the emulsion.",
        )

    levels = [level for level, _, _ in checks]
    return checks, 0 if water < 0 else max(0, 100 - 20 * levels.count("high") - 7 * levels.count("warn"))


# ---------------------------------------------------------------- cost
def batch_cost(items, grams=100):
    """Ingredient cost of one batch, from the price_usd_kg column of ingredients.csv.
    Returns (rows, total, unpriced). Rows are (name, grams, price per kg, cost), largest cost first."""
    rows = []
    for i in items:
        if i["pct"] > 0:
            weight, price = i["pct"] / 100 * grams, i["price_usd_kg"]
            rows.append((i["short"], weight, price, None if price is None else weight / 1000 * price))
    rows.sort(key=lambda r: (r[3] is None, -(r[3] or 0)))
    return rows, sum(r[3] or 0 for r in rows), [r[0] for r in rows if r[2] is None]


def money(n):
    """US dollars for one small batch: three decimals, because most ingredients cost cents."""
    return "<$0.001" if 0 < n < 0.001 else f"${n:,.3f}"
