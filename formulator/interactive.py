"""Shows the interactive pages (web/studio.html, bench.html and model.html) and passes messages between them and Python.

Each page is plain HTML, CSS and JavaScript. Python writes the shared style, the shared script and the data into it,
so it arrives as one piece. Messages from the page come through a hidden text box, and Python's replies go into a hidden
element that the page re-reads. web/shared.js holds the other half of this link.
"""

import base64
import json
from functools import lru_cache

import streamlit as st

from .data import INGREDIENTS, REGULATIONS, ROOT, read_rows
from .texture_model import web_data

WEB = ROOT / "web"


@lru_cache
def _data():
    data = {
        "ingredients": INGREDIENTS,
        "products": read_rows("products.csv"),
        "regulations": REGULATIONS,
        "references": read_rows("references.csv"),
        "model": web_data(),
    }
    return json.dumps(data, default=float).replace("</", "<\\/")


@lru_cache(maxsize=8)
def _page(name, _stamp):  # the stamp changes when a file changes, which builds the page again
    html = (WEB / name).read_text(encoding="utf-8")
    for mark, file in (("/*THEME*/", "theme.css"), ("/*SHARED_CSS*/", "shared.css"), ("/*SHARED_JS*/", "shared.js")):
        html = html.replace(mark, (WEB / file).read_text(encoding="utf-8"))
    return html.replace("/*DATA*/ null", _data())


def show_page(name, height=800, full_screen=False):
    """Put an interactive page on screen. full_screen fills everything under the menu and scrolls on its own."""
    if full_screen:
        st.html("<style>" + (WEB / "fullscreen.css").read_text(encoding="utf-8") + "</style>")
    html = _page(name, max(f.stat().st_mtime for f in WEB.iterdir()))
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:  # Streamlit before st.iframe
        import streamlit.components.v1 as components

        components.html(html, height=height, scrolling=full_screen)


def inbox(name):
    """Draws the hidden text box that a page types into, and returns its newest message once (then None)."""
    st.text_input(name, key=name, label_visibility="collapsed")
    try:
        message = json.loads(st.session_state.get(name) or "null")
    except ValueError:
        return None
    if not isinstance(message, dict) or message.get("id") == st.session_state.get(name + "_done"):
        return None
    st.session_state[name + "_done"] = message.get("id")
    return message


def outbox(name, reply):
    """Writes Python's reply where the page can read it."""
    text = base64.b64encode(json.dumps(reply).encode()).decode()
    st.markdown(f'<div id="{name}" hidden>{text}</div>', unsafe_allow_html=True)
