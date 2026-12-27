"""Suggest: searches for formulas that meet the feel you want and the rules of your countries."""

import streamlit as st

from formulator.data import COUNTRIES, ING, ROLE_GROUPS, roles_of
from formulator.feel import SENSES, product_form
from formulator.formulas import SLOTS, ph_text, set_formula
from formulator.optimiser import GOALS, eligible, has_core, optimise
from formulator.ui import footer, html, note, page_header, recipe_table, section, table

MAX_OPTIONS = 3

page_header(
    "A starting point.",
    "Found from the ingredients you allow.",
    "The search tries thousands of combinations, scores each one with the stability, compliance and feel theory of "
    "this app, and shows the best. It runs inside the app, so it needs no account and costs nothing.",
)

# ---------------------------------------------------------------- what to look for
c1, c2, c3 = st.columns([1.1, 1.3, 1.8], gap="large")
ptype = c1.radio("Product type", ["Leave-on", "Rinse-off"], horizontal=True, key="sg_ptype")
ph = c2.slider(
    "Target pH range",
    3.0,
    9.0,
    step=0.1,
    key="sg_ph",
    help="The finished product may land anywhere in this range, so every ingredient should work across it.",
)
countries = c3.multiselect(
    "Selling in", COUNTRIES, key="countries", help="Suggestions must pass the rules of these countries."
)
g1, g2 = st.columns([2.4, 1.8], gap="large")
goal = g1.selectbox("Feel you want", [*GOALS, "Custom"], key="sg_goal")
count = g2.radio(
    "Options to compare",
    range(1, MAX_OPTIONS + 1),
    horizontal=True,
    key="sg_count",
    format_func=lambda n: "Best only" if n == 1 else f"Best {n}",
)
target = GOALS.get(goal)
if target is None:
    target = {
        key: column.slider(label.split(",")[0], 0, 10, key=f"sg_t_{key}")
        for (key, (label, _, _)), column in zip(SENSES.items(), st.columns(len(SENSES)))
    }


# ---------------------------------------------------------------- the ingredients it may use
def label(ing_id):
    also = roles_of(ING[ing_id])[1:]
    return ING[ing_id]["short"] + (f" (+ {', '.join(also).lower()})" if also else "")


section(
    "Ingredients it may use",
    "Grouped by main job, with a second job after the name. Press one to allow it or leave it out.",
)
pool = []
columns = st.columns(2, gap="large")
for n, (role, ids) in enumerate(ROLE_GROUPS.items()):
    pool += columns[n % 2].pills(role, ids, selection_mode="multi", key=f"sg_pool_{role}", format_func=label) or []
usable = eligible(pool, ptype)
left_out = [ING[i]["short"] for i in pool if i not in usable]
if left_out:
    st.caption(
        f"Left out: {', '.join(left_out)}. The search skips ingredients without feel scores, pH adjusters, a duplicate "
        "fatty alcohol, and MIT in a leave-on product."
    )


def search(seed):
    with st.spinner("Searching…"):
        # always keep the best few, so choosing "Best 2" or "Best 3" afterwards needs no new search
        st.session_state["sg_results"] = optimise(pool, ptype, ph, countries, target, seed=seed, count=MAX_OPTIONS)
    st.session_state["sg_seed"] = seed
    st.session_state["sg_used"] = f"{goal}, {ptype.lower()}, pH {ph_text(ph)}, " + (
        ", ".join(countries) or "no country rules applied"
    )
    st.session_state.pop("sg_loaded", None)


ready = has_core(usable)
if not ready:
    st.warning(
        "Allow at least one oil (emollient or butter), one fatty alcohol and one emulsifier, or no emulsion can be built."
    )
b1, b2, _ = st.columns([1, 1.2, 2.6])
if b1.button("Find formulas", type="primary", disabled=not ready, key="btn_find", width="stretch"):
    search(0)
if b2.button(
    "Show different ones", disabled=not ready or "sg_results" not in st.session_state, key="btn_more", width="stretch"
):
    search(st.session_state["sg_seed"] + 1)

# ---------------------------------------------------------------- results
results = st.session_state.get("sg_results")
if results is None:
    footer()
    st.stop()
if not results:
    st.error(
        "No formula passed the rules for the countries you chose with these ingredients. Allow more ingredients or remove a country."
    )
    st.stop()


def load(result, slot, name):
    set_formula(slot, result["amounts"], name, result["ptype"], result["ph"])
    st.session_state["sg_loaded"] = slot


results = results[:count]
section(
    "The best option" if len(results) == 1 else f"The best {len(results)} options", f"{st.session_state['sg_used']}."
)
if "sg_loaded" in st.session_state:
    st.success(f"Loaded into formula {st.session_state['sg_loaded']}.")
    st.page_link("views/formulation.py", label="Open the Formulation page to see it")
for n, (result, column) in enumerate(zip(results, st.columns(max(len(results), 2), gap="large")), start=1):
    with column:
        match = max(0, 100 - 10 * result["dist"])
        html(
            f'<h3 class="fx-h3">Option {n}</h3>'
            + note(product_form(result["feel"]), f"Stability score {result['stability']}, goal match {match:.0f}%")
        )
        recipe_table(result["items"])
        for slot, button in zip(SLOTS, st.columns(2)):
            button.button(
                f"Load into {slot}",
                key=f"btn_load_{n}_{slot}",
                on_click=load,
                args=(result, slot, f"Suggested option {n}"),
                width="stretch",
            )

section(
    "How they feel against your goal",
    "Theory-based starting points, not tested formulas. The machine-learning model cannot read most of "
    "them, because the creams it learned from had other emulsifiers. Load one to see its checks, then make a real batch and test it.",
)
table(
    ["", "Goal", *[f"Option {n}" for n in range(1, len(results) + 1)]],
    [
        [name, f"{target[key]:g}", *["–" if r["feel"][key] is None else f"{r['feel'][key]:.1f}" for r in results]]
        for key, (name, _, _) in SENSES.items()
    ],
)
footer()
