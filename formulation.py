"""Formulation: build formulas A and B side by side and watch their predicted texture change.

The top of the page is web/bench.html: the ingredient library, the two formulas, their texture predictions and stability
checks. It sends the formulas here a moment after every change, and the sections below are worked out from them.
"""

from html import escape

import streamlit as st

from formulator.data import COUNTRIES, OBLIGATIONS, fmt
from formulator.feel import feel_changes, feel_differences, feel_flags, has_scores, product_form
from formulator.formulas import SLOTS, amount_changes, batch_cost, build_formulas, formula_state, money, set_formula
from formulator.interactive import inbox, outbox, show_page
from formulator.rules import compliance
from formulator.texture_model import OUTPUTS
from formulator.ui import (
    entries,
    feel_chart,
    footer,
    formula_name,
    note,
    page_header,
    pill,
    section,
    source_note,
    table,
    tag,
)

page_header(
    "Two formulas.",
    "Change one and watch its texture move.",
    "Pick ingredients and set their amounts. Machine learning, trained on published lab data, predicts the sensory "
    "texture of each cream as you work, and the stability checks keep up.",
)

# ---------------------------------------------------------------- the workbench
message = inbox("bench-inbox") or {}
if message.get("type") == "formulas":
    for slot in SLOTS:
        f = (message.get("formulas") or {}).get(slot)
        if isinstance(f, dict):
            set_formula(slot, f.get("amounts"), f.get("name"), f.get("ptype"), f.get("ph"))
outbox("bench-outbox", {"formulas": {slot: formula_state(slot) for slot in SLOTS}})
show_page("bench.html", height=1700)

F = build_formulas()
A, B = F["A"], F["B"]


def side_by_side():
    """One column for each formula, headed by its name. Use it as: for f, column in side_by_side()"""
    for slot, column in zip(SLOTS, st.columns(2, gap="large")):
        with column:
            st.markdown(formula_name(F[slot]), unsafe_allow_html=True)
        yield F[slot], column


# ---------------------------------------------------------------- what changed since the page was opened
now = {
    s: {
        "amounts": {i["id"]: i["pct"] for i in F[s]["items"][1:] if i["pct"] > 0},
        "feel": F[s]["feel"],
        "texture": F[s]["texture"]["values"],
    }
    for s in SLOTS
}
if st.session_state.pop("fresh_visit", False) or "before" not in st.session_state:
    st.session_state["before"] = now
before = st.session_state["before"]


def texture_changes(old, new):
    """Readings that moved by at least 1 %, in words."""
    if not old or not new:
        return []
    return [
        f"{name}: {old[key]:,.0f} → {new[key]:,.0f} {unit}"
        if unit == "g"
        else f"{name}: {old[key]:.1f} → {new[key]:.1f} {unit}"
        for key, (name, unit) in OUTPUTS.items()
        if abs(new[key] - old[key]) > 0.01 * abs(old[key])
    ]


with st.expander("What your changes did since you opened this page"):
    for f, column in side_by_side():
        old, new = before[f["slot"]], now[f["slot"]]
        lists = {
            "Recipe": amount_changes(old["amounts"], new["amounts"]),
            "Predicted texture": texture_changes(old["texture"], new["texture"]),
            "Estimated feel": feel_changes(old["feel"], new["feel"]),
        }
        for title, lines in lists.items():
            if lines:
                column.markdown(f"**{title}**\n" + "\n".join(f"- {line}" for line in lines))
        if not any(lists.values()):
            column.caption("No changes yet.")
    if st.button("Start again from here", key="btn_reset_changes"):
        st.session_state["before"] = now
        st.rerun()

# ---------------------------------------------------------------- what the model cannot read
section(
    "What the model cannot read",
    "The published data has no usable numbers for greasiness, spread or absorption. These are rule-of-thumb estimates "
    "from formulation theory on a 0–10 scale, not machine learning, so only trust a gap of a point or more.",
)
if A["feel"] is None or B["feel"] is None:
    st.info("Add ingredients with feel scores to both formulas to compare them.")
else:
    feel_chart(A, B)
    differences = feel_differences(A, B)
    with st.expander("Why they differ"):
        for f, column in side_by_side():
            with column:
                notes = [note(title, detail) for slot, title, detail in differences if slot == f["slot"]]
                st.markdown(
                    note(product_form(f["feel"]), "Likely product form") + "".join(notes), unsafe_allow_html=True
                )
                for flag in feel_flags(f):
                    st.warning(flag)
                no_scores = [i["short"] for i in f["items"][1:] if not has_scores(i) and i["pct"] > 0]
                if no_scores:
                    st.caption(
                        f"Left out, because ingredients.csv has no feel scores for them: {', '.join(no_scores)}."
                    )

# ---------------------------------------------------------------- cost
section(
    "What a batch costs",
    "Ingredients for 100 g of each formula, in US dollars. Packaging, labour and wastage are not included.",
)
for f, column in side_by_side():
    rows, total, unpriced = batch_cost(f["items"])
    with column:
        st.metric("Ingredients for 100 g", money(total), label_visibility="collapsed")
        if unpriced:
            st.caption(f"The real cost is higher: there is no price on file for {', '.join(unpriced)}.")
        if f["stats"]["water"] < 0:
            st.warning("The ingredients add up to more than 100%, so this batch would weigh more than 100 g.")
        with st.expander("Cost of each ingredient"):
            table(
                ["Ingredient", "Grams", "USD/kg", "Cost"],
                [
                    [
                        escape(name),
                        fmt(weight),
                        "–" if price is None else f"{price:.2f}",
                        "–" if cost is None else money(cost),
                    ]
                    for name, weight, price, cost in rows
                ],
            )

# ---------------------------------------------------------------- compliance
section(
    "Where you can sell it",
    "Checks each formula against the ingredient rules on file for the countries you choose. "
    "It is a first screen, not legal advice.",
)
countries = st.multiselect("Selling in", COUNTRIES, key="countries")
if not countries:
    st.info("Choose at least one country to check.")
else:
    results = {c: {s: compliance(F[s]["items"], F[s]["ptype"], F[s]["ph"], c) for s in SLOTS} for c in countries}
    table(
        ["Country", *[f"{tag(s)} {escape(F[s]['name'])}" for s in SLOTS]],
        [[c, *[pill(results[c][s][0]) for s in SLOTS]] for c in countries],
        words=True,
    )
    for country in countries:
        failing = any(results[country][s][0] == "fail" for s in SLOTS)
        with st.expander(f"{country}: the details, and what to do before selling", expanded=failing):
            for f, column in side_by_side():
                order = {"high": 0, "warn": 1, "info": 2, "ok": 3}
                show = {"high": column.error, "warn": column.warning, "info": column.info, "ok": column.success}
                for level, title, detail, source, confidence in sorted(
                    results[country][f["slot"]][1], key=lambda r: order[r[0]]
                ):
                    link = f" [Source]({source})" if source else ""
                    confirm = " *Confirm against the current official text.*" if confidence == "confirm" else ""
                    show[level](f"**{title}.** {detail}{link}{confirm}")
            st.markdown("**Before you sell in this country**")
            entries(
                [
                    (escape(r["item"]), escape(r["detail"]), source_note(r["source"], r["confidence"]))
                    for r in OBLIGATIONS
                    if r["country"] == country
                ]
            )
footer()
