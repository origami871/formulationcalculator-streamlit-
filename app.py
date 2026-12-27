"""Formulator: a tool for building oil-in-water creams and lotions.

Run it on your own computer:   python -m streamlit run app.py

This file is the front door. It sets the theme, starts formulas A and B, and shows the menu.
Each page is a file in the views folder. README.md says what every other file does.
"""

from pathlib import Path

import streamlit as st
from streamlit import config

HERE = Path(__file__).parent

# If a file did not get uploaded, say which one instead of crashing.
NEEDED = {
    "data": [
        "ingredients.csv",
        "products.csv",
        "regulations.csv",
        "watchlist.csv",
        "obligations.csv",
        "references.csv",
        "published-cream-texture-19-recipes.csv",
        "results-model-comparison.csv",
        "results-measured-vs-predicted.csv",
    ],
    "formulator": [
        "__init__.py",
        "data.py",
        "formulas.py",
        "feel.py",
        "texture_model.py",
        "rules.py",
        "optimiser.py",
        "interactive.py",
        "claude.py",
        "ui.py",
    ],
    "views": [
        "studio.py",
        "formulation.py",
        "machine_learning.py",
        "suggest.py",
        "ingredients.py",
        "country_guide.py",
    ],
    "web": [
        "theme.css",
        "shared.css",
        "streamlit.css",
        "fullscreen.css",
        "shared.js",
        "studio.html",
        "bench.html",
        "model.html",
    ],
}

# The .streamlit folder is hidden on many computers, so it is easy to miss when uploading to GitHub. Without it, set the
# colours of Streamlit's own widgets here and start again, so that the browser gets them.
if config.get_option("theme.base") != "light":
    for name, value in {
        "theme.base": "light",
        "theme.primaryColor": "#0071E3",
        "theme.backgroundColor": "#F5F5F7",
        "theme.secondaryBackgroundColor": "#FFFFFF",
        "theme.textColor": "#1D1D1F",
        "theme.linkColor": "#0066CC",
        "theme.borderColor": "#D2D2D7",
        "client.toolbarMode": "minimal",
    }.items():
        config.set_option(name, value)
    st.rerun()

st.set_page_config(page_title="Formulator", page_icon="🧴", layout="wide")

missing = [
    f"{folder}/{name}" for folder, names in NEEDED.items() for name in names if not (HERE / folder / name).is_file()
]
if missing:
    st.error("These files are missing. Upload them next to app.py, in the folders shown, and reload.")
    st.code("\n".join(missing))
    st.stop()

from formulator.claude import claude_corner  # noqa: E402  (after the check above, so a missing file gives a clear message)
from formulator.data import COUNTRIES, ROLE_GROUPS  # noqa: E402
from formulator.feel import SENSES  # noqa: E402
from formulator.formulas import PH_DEFAULT, keep_choices, load_examples  # noqa: E402
from formulator.optimiser import GOALS  # noqa: E402
from formulator.ui import load_style  # noqa: E402

if "countries" not in st.session_state:  # the first run of a visit
    load_examples()
    st.session_state.update(
        {
            "countries": [COUNTRIES[0]],
            "sg_ptype": "Leave-on",
            "sg_ph": PH_DEFAULT,
            "sg_goal": next(iter(GOALS)),
            "sg_count": 1,
            **{f"sg_t_{key}": 5 for key in SENSES},
            **{f"sg_pool_{role}": [i for i in ids if i != "cetstear"] for role, ids in ROLE_GROUPS.items()},
        }
    )
keep_choices()
load_style()

page = st.navigation(
    [
        st.Page(HERE / "views/studio.py", title="Studio", default=True),
        st.Page(HERE / "views/formulation.py", title="Formulation", url_path="formulation"),
        st.Page(HERE / "views/machine_learning.py", title="Machine learning", url_path="machine-learning"),
        st.Page(HERE / "views/suggest.py", title="Suggest", url_path="suggest"),
        st.Page(HERE / "views/ingredients.py", title="Ingredients", url_path="ingredients"),
        st.Page(HERE / "views/country_guide.py", title="Country guide", url_path="guide"),
    ],
    position="top",
)
if page.title != "Formulation":
    st.session_state["fresh_visit"] = True  # the next visit to the Formulation page lists changes from that moment on
if page.title != "Studio":  # the Studio has its own Ask Claude button, which sees the bottle
    claude_corner()
page.run()
