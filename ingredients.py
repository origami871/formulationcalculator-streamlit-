"""Ingredients: a table of the whole library, and a detail panel for the ingredient you pick."""

from html import escape

import streamlit as st

from formulator.data import ING, INGREDIENTS, PHASES, PRODUCTS, fmt, phase_of, roles_of
from formulator.formulas import SLOTS, build_formulas
from formulator.ui import entries, footer, html, page_header, section, table, tag

page_header(
    "The library.",
    "Every ingredient this app knows.",
    "See what each one does, how much of it your formulas use, and which products on the market contain it.",
)

amount = {slot: {i["id"]: i["pct"] for i in f["items"]} for slot, f in build_formulas().items()}


def usual(i):
    return "q.s." if i["min"] is None else f"{fmt(i['min'])}–{fmt(i['max'])}%"


find, only = st.columns([3, 2], gap="large", vertical_alignment="center")
search = (
    find.text_input("Search", placeholder="Search by name or what it does", label_visibility="collapsed")
    .strip()
    .lower()
)
only_used = only.toggle("Only ingredients in formula A or B", key="only_used")
shown = [
    i
    for i in INGREDIENTS
    if (not only_used or any(i["id"] in amount[s] for s in SLOTS))
    and search in " ".join([i["inci"], i["short"], i["func"] or "", *roles_of(i)]).lower()
]
if not shown:
    st.info("No ingredient matches. Clear the search, or switch the filter off.")
    st.stop()

table(
    ["Ingredient", "What it does", "Phase", tag("A"), tag("B"), "Usual level"],
    [
        [
            escape(i["short"]),
            escape(", ".join(roles_of(i))),
            PHASES[phase_of(i)][0],
            *[f"{fmt(amount[s][i['id']])}%" if i["id"] in amount[s] else "–" for s in SLOTS],
            usual(i),
        ]
        for i in shown
    ],
    words=True,
)

# ---------------------------------------------------------------- one ingredient
section("A closer look")
names = {i["short"]: i["id"] for i in shown}
if st.session_state.get("pick_ing") not in names:
    st.session_state.pop("pick_ing", None)
i = ING[names[st.selectbox("Ingredient", list(names), key="pick_ing", label_visibility="collapsed")]]
left, right = st.columns(2, gap="large")
with left:
    facts = [
        ("Does", i["func"]),
        ("Phase", PHASES[phase_of(i)][0]),
        ("Usual level", usual(i)),
        ("Required HLB", i["rhlb"] and fmt(i["rhlb"])),
        ("HLB", i["hlb"] and fmt(i["hlb"])),
        ("Charge", i["charge"] if i["charge"] != "none" else None),
        ("Works at pH", f"{fmt(i['ph_min'])}–{fmt(i['ph_max'])}" if i["ph_min"] is not None else None),
    ]
    html(f'<h3 class="fx-h3">{escape(i["inci"])}</h3>')
    table(["", ""], [[name, escape(str(value))] for name, value in facts if value], words=True)
    st.write(i["notes"] or "")
    st.caption("Values are estimates: check them against the supplier's technical data sheet.")
with right:
    html('<h3 class="fx-h3">Found in</h3>')
    products = [PRODUCTS[code] for code in (i["products"] or "").split(";") if code in PRODUCTS]
    if products:
        entries(
            [
                (
                    escape(p["name"]),
                    escape(p["type"]),
                    f'<a href="{escape(p["url"])}" target="_blank" rel="noopener">Ingredient list</a>',
                )
                for p in products
            ]
        )
    else:
        st.write("No product on file yet. Add its code to the “products” column of ingredients.csv.")
footer()
