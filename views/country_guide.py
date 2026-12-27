"""Country guide: what the rules on file say about the ingredients here, and which materials need care."""

from html import escape

import streamlit as st

from formulator.data import COUNTRIES, INGREDIENTS, OBLIGATIONS, PHASES, WATCHLIST, phase_of
from formulator.formulas import SLOTS, build_formulas
from formulator.rules import rule_text
from formulator.ui import entries, footer, html, page_header, section, source_note, table, tag

page_header(
    "The rules.",
    "Country by country.",
    "Pick a country to see how its rules treat the ingredients in this app, and which materials need care there. "
    "It is a first screen from the rules on file, not legal advice.",
)

if st.session_state.get("guide_country") not in COUNTRIES:  # the list may have changed since this was saved
    st.session_state.pop("guide_country", None)
country = st.selectbox("Country or region", COUNTRIES, key="guide_country")
in_formula = {slot: {i["id"] for i in f["items"] if i["pct"] > 0} for slot, f in build_formulas().items()}


def tags(ing_id):
    """Which of your formulas contain an ingredient, as A and B tags."""
    return " ".join(tag(s) for s in SLOTS if ing_id in in_formula[s])


# ---------------------------------------------------------------- materials that need care
section("Materials that need care")
groups = {
    "Prohibited": "Cannot be used in a cosmetic here.",
    "Restricted": "Allowed only within a limit or under a condition.",
    "Handle with care": "Allowed, but needs attention when you formulate.",
}
for group, meaning in groups.items():
    members = [w for w in WATCHLIST if w["country"] == country and w["group"] == group]
    if members:
        html(f'<h3 class="fx-h3">{group} <span class="fx-more">{meaning}</span></h3>')
        entries(
            [
                (
                    f"{escape(w['material'])} {tags(w['ingredient'])}",
                    escape(f"{w['rule']} {w['why'] or ''}"),
                    source_note(w["source"], w["confidence"]),
                )
                for w in members
            ]
        )

# ---------------------------------------------------------------- the ingredients in this app
section(
    "The ingredients in this app",
    "“No rule on file” is not the same as allowed: check the country's own lists, and add "
    "anything you find to regulations.csv.",
)
rows = [
    [
        escape(i["short"]),
        PHASES[phase_of(i)][0],
        escape(rule_text(country, i["id"]) or "No rule on file"),
        tags(i["id"]) or "–",
    ]
    for i in INGREDIENTS
    if i["id"] != "aqua"
]
table(
    ["Ingredient", "Phase", "Rule on file", "In your formulas"],
    sorted(rows, key=lambda r: r[2] == "No rule on file"),
    words=True,
)

# ---------------------------------------------------------------- before selling
section("Before you sell here")
entries(
    [
        (escape(r["item"]), escape(r["detail"]), source_note(r["source"], r["confidence"]))
        for r in OBLIGATIONS
        if r["country"] == country
    ]
)
footer()
