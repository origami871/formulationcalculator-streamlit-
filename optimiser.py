"""The Suggest page's search: it tries thousands of combinations of the ingredients you allow and keeps the best.

Each combination is scored with the same stability, compliance and feel theory as the rest of the app:
    fitness = stability score - 5 x (average distance from the feel you want)
A formula that breaks a chosen country's rule is thrown away, not just marked down.
"""

import random

from .data import ING
from .feel import feel_of
from .formulas import analyse, with_water
from .rules import compliance

GOALS = {  # the feel you want, on the 0-10 scale of feel.py
    "Light, fast-absorbing lotion": {
        "body": 4,
        "spread": 8,
        "absorb": 8,
        "grease": 1,
        "tack": 2,
        "dry": 5,
        "film": 3,
    },
    "Silky, non-greasy lotion": {"body": 5, "spread": 7, "absorb": 7, "grease": 1, "tack": 1, "dry": 4, "film": 3},
    "Rich, nourishing cream": {"body": 7, "spread": 4, "absorb": 4, "grease": 5, "tack": 3, "dry": 1, "film": 6},
}


def eligible(pool, ptype):
    """The ingredients the search can use. It needs feel scores, cannot measure pH for NaOH, drops the duplicate
    fatty alcohol, and never puts MIT in a leave-on product."""
    pool = [
        i
        for i in pool
        if ING[i]["body"] is not None and ING[i]["cat"] != "pH adjuster" and not (ptype == "Leave-on" and i == "mit")
    ]
    return [i for i in pool if not (i == "cetstear" and "cetearyl" in pool)]


def has_core(pool):
    """An emulsion needs an oil, a fatty alcohol and an emulsifier."""
    cats = {ING[i]["cat"] for i in pool}
    return bool(cats & {"Emollient", "Butter"}) and {"Fatty alcohol", "Emulsifier"} <= cats


def clamp(n, low, high):
    return max(low, min(high, n))


def add_emulsifiers(base, emulsifiers, ratio):
    """The base recipe plus its emulsifiers: ratio x oil phase in total, split to match the oils' HLB when there are two."""
    oils = {i: p for i, p in base.items() if ING[i]["phase"] == "Oil"}
    known = {i: p for i, p in oils.items() if ING[i]["rhlb"] is not None}
    shares = {i: 1 / len(emulsifiers) for i in emulsifiers}
    if len(emulsifiers) == 2 and known:
        first, second = (ING[i] for i in emulsifiers)
        if None not in (first["hlb"], second["hlb"]) and first["hlb"] != second["hlb"]:
            needed = sum(ING[i]["rhlb"] * p for i, p in known.items()) / sum(known.values())
            share = clamp((needed - second["hlb"]) / (first["hlb"] - second["hlb"]), 0.3, 0.7)
            shares = {first["id"]: share, second["id"]: 1 - share}
    amounts = dict(base)
    for i, share in shares.items():
        amounts[i] = round(clamp(share * ratio * sum(oils.values()), ING[i]["min"], ING[i]["max"]), 1)
    return amounts


def optimise(pool, ptype, ph, countries, target, seed=0, tries=6000, count=3):
    """Up to "count" different formulas, best first. Each is a dict with amounts, items, stability, feel and dist."""
    rng = random.Random(seed)
    pool = eligible(pool, ptype)

    def pick(*cats):
        return [i for i in pool if ING[i]["cat"] in cats]

    oils, fatty, emulsifiers = pick("Emollient", "Butter"), pick("Fatty alcohol"), pick("Emulsifier")
    humectants, extras, preservatives = pick("Humectant"), pick("Thickener / sensory"), pick("Preservative")
    if not (oils and fatty and emulsifiers):
        return []

    def amount(i, factor):
        e = ING[i]
        return e["typ"] if e["max"] < 0.01 else round(clamp(e["typ"] * factor, e["min"], e["max"]), 1)

    seen = {}

    def evaluate(state):
        """Score one recipe, or None when it is too rich or breaks a rule. Repeats are looked up, not worked out again."""
        amounts = add_emulsifiers(*state)
        key = tuple(sorted(amounts.items()))
        if key not in seen:
            seen[key] = None
            items = with_water(amounts)
            if items[0]["pct"] >= 40 and all(compliance(items, ptype, ph, c)[0] != "fail" for c in countries):
                _, stability = analyse(items, ptype, ph)
                feel = feel_of(items)
                gaps = [abs(feel[k] - v) for k, v in target.items() if feel[k] is not None]
                dist = sum(gaps) / len(gaps)
                seen[key] = {
                    "state": state,
                    "amounts": amounts,
                    "items": items,
                    "feel": feel,
                    "stability": stability,
                    "dist": dist,
                    "fit": stability - 5 * dist,
                    "ptype": ptype,
                    "ph": ph,
                }
        return seen[key]

    for _ in range(tries):
        chosen = rng.sample(oils, rng.randint(1, min(3, len(oils)))) + [rng.choice(fatty)]
        for group, chance in ((humectants, 0.85), (extras, 0.4), (preservatives, 0.5)):
            if group and rng.random() < chance:
                chosen.append(rng.choice(group))
        evaluate(
            (
                {i: amount(i, rng.uniform(0.6, 1.6)) for i in chosen},
                rng.sample(emulsifiers, rng.randint(1, min(2, len(emulsifiers)))),
                rng.uniform(0.17, 0.30),
            )
        )

    def best_first():
        return sorted((r for r in seen.values() if r), key=lambda r: -r["fit"])

    # polish the best draws: nudge one amount (or the emulsifier ratio) at a time and keep what helps
    for best in best_first()[:12]:
        for _ in range(40):
            base, ems, ratio = best["state"]
            base = dict(base)
            if rng.random() < 0.15:
                ratio = clamp(ratio + rng.choice([-0.02, 0.02]), 0.15, 0.35)
            else:
                i = rng.choice(list(base))
                if ING[i]["max"] < 0.01:
                    continue
                step = rng.choice([-1, 1]) * max(0.5, base[i] * 0.2)
                base[i] = round(clamp(base[i] + step, ING[i]["min"], ING[i]["max"]), 1)
            new = evaluate((base, ems, ratio))
            if new and new["fit"] > best["fit"]:
                best = new

    ranked, chosen, used = best_first(), [], set()
    for result in ranked:  # prefer different ingredient sets over tweaks of one
        ids = frozenset(result["amounts"])
        if ids not in used:
            used.add(ids)
            chosen.append(result)
    rest = [r for r in ranked if all(r is not c for c in chosen)]
    return (chosen + rest)[:count]
