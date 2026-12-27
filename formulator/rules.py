"""Compliance: what each country's rules on file say about a formula.

regulations.csv holds one rule per row:
  prohibited  the ingredient may not be used (in the products named in applies_to)
  max_pct     the ingredient may not exceed "limit" % in the formula
  max_ph      the finished product's pH must stay below "limit"
  condition   allowed under a condition that this app cannot check, explained in the note
An ingredient with no row for a country is "no rule on file", which is not the same as allowed.
"""

from .data import REGULATIONS, fmt
from .formulas import ph_text

STATUS_WORDS = {"fail": "Not compliant", "ok": "No conflicts found", None: "Nothing to check"}


def compliance(items, ptype, ph, country):
    """Returns (overall, rows). overall is "fail", "ok" or None. Rows are (level, title, detail, source, confidence)."""
    present = {i["id"]: i for i in items[1:] if i["pct"] > 0}
    if not present:
        return None, []
    rows, on_file, applied = [], set(), set()
    for r in REGULATIONS:
        if r["country"] != country or r["ingredient"] not in present:
            continue
        on_file.add(r["ingredient"])
        if r["applies_to"] not in ("Both", ptype):
            continue
        applied.add(r["ingredient"])
        i, limit, note = present[r["ingredient"]], r["limit"], r["note"]
        name = i["short"]
        if r["rule"] == "prohibited":
            level, title, detail = "high", f"{name} is not allowed in {ptype.lower()} products", note
        elif r["rule"] == "max_pct":
            over = i["pct"] > limit
            level = "high" if over else "ok"
            title = f"{name} is {'above' if over else 'within'} the legal limit"
            detail = f"{fmt(i['pct'])}% against a limit of {fmt(limit)}%. {note}"
        elif r["rule"] == "max_ph":
            level = "high" if ph[0] >= limit else "info" if ph[1] >= limit else "ok"
            title = {
                "high": f"Target pH is too high for {name}",
                "info": f"Keep the pH below {fmt(limit)} for {name}",
                "ok": f"Target pH is within the {name} limit",
            }[level]
            detail = f"Your target is pH {ph_text(ph)} and the limit is {fmt(limit)}. {note}"
        else:
            level, title, detail = "info", f"{name} has a condition to confirm", note
        rows.append((level, title, detail, r["source"], r["confidence"]))
    for ing_id in on_file - applied:
        rows.append(
            (
                "ok",
                f"{present[ing_id]['short']}: no limit for {ptype.lower()} products",
                "The rule on file applies only to the other product type.",
                None,
                "sourced",
            )
        )
    unchecked = [i["short"] for ing_id, i in present.items() if ing_id not in on_file]
    if unchecked:
        rows.append(
            (
                "info",
                "No rule on file",
                f"{', '.join(unchecked)}. This is not a clearance: check the country's lists of "
                "prohibited, restricted and permitted ingredients.",
                None,
                "sourced",
            )
        )
    return ("fail" if any(r[0] == "high" for r in rows) else "ok"), rows


def rule_text(country, ing_id):
    """What the rules on file say about one ingredient in one country, in a few words, or None."""
    parts = []
    for r in REGULATIONS:
        if r["country"] == country and r["ingredient"] == ing_id:
            where = "All products" if r["applies_to"] == "Both" else r["applies_to"]
            what = {
                "prohibited": "not allowed",
                "max_pct": f"up to {fmt(r['limit'])}%",
                "max_ph": f"product pH below {fmt(r['limit'])}",
            }.get(r["rule"], "allowed under a condition (see the list above)")
            parts.append(f"{where}: {what}")
    return "; ".join(parts) or None
