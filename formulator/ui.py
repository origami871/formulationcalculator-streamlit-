"""The pieces that the Streamlit pages are drawn with: headlines, tables, tags, lists and the feel chart.

Colours and type are in web/theme.css, and the style of Streamlit's own widgets is in web/streamlit.css.
"""

from html import escape

import streamlit as st

from .data import PHASES, ROOT, fmt, phase_of
from .feel import SENSES
from .rules import STATUS_WORDS


def load_style():
    for name in ("theme.css", "streamlit.css"):
        st.html(f"<style>{(ROOT / 'web' / name).read_text(encoding='utf-8')}</style>")


def html(text):
    st.markdown(text, unsafe_allow_html=True)


# ---------------------------------------------------------------- headlines
def page_header(title, rest, lead):
    """The top of a page: a short statement in black that continues in grey, then one paragraph."""
    html(
        f'<h1 class="fx-h1">{escape(title)} <span class="fx-more">{escape(rest)}</span></h1><p class="fx-lead">{escape(lead)}</p>'
    )


def section(title, lead=""):
    html(
        f'<h2 class="fx-h2">{escape(title)}</h2>'
        + (f'<p class="fx-lead fx-small">{escape(lead)}</p>' if lead else "")
    )


def footer():
    html(
        '<footer class="fx-foot"><p>A Temasek Polytechnic student project. Use levels, HLB, pH and feel scores are estimates '
        "for learning: check them against supplier technical data sheets. A good score means lower predicted risk, not "
        "guaranteed stability. Compliance rules are a first screen and not legal advice. Always make a batch and test it.</p></footer>"
    )


# ---------------------------------------------------------------- small pieces
def tag(slot):
    return f'<span class="fx-tag fx-{slot}">{slot}</span>'


def formula_name(f):
    return f'<p class="fx-name">{tag(f["slot"])} {escape(f["name"])}</p>'


def pill(overall):
    kind = {"fail": "high", "ok": "ok", None: "soft"}[overall]
    return f'<span class="fx-pill fx-{kind}">{STATUS_WORDS[overall]}</span>'


def note(title, detail):
    return f'<p class="fx-note"><b>{escape(title)}</b><small>{escape(detail)}</small></p>'


def source_note(source, confidence):
    """The link to a rule's source, and a warning when it still has to be checked against the official text."""
    link = f'<a href="{escape(source)}" target="_blank" rel="noopener">Source</a>' if source else ""
    return link + (" <i>Confirm against the current official text.</i>" if confidence == "confirm" else "")


def table(head, rows, words=False):
    """A plain table. The first column is text; the others are numbers, unless words is True."""
    top = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    html(
        f'<div class="fx-scroll"><table class="fx-table{" fx-words" if words else ""}"><thead><tr>{top}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
    )


def entries(rows):
    """A ruled list. Each row is (name, text, small print), and the small print may hold HTML."""
    html(
        '<div class="fx-entries">'
        + "".join(
            f'<div class="fx-entry"><b>{name}</b><p>{text}</p><small>{small}</small></div>'
            for name, text, small in rows
        )
        + "</div>"
    )


# ---------------------------------------------------------------- the feel chart
def feel_chart(a, b):
    """One row per attribute, with formula A (circle) and formula B (diamond) on the same 0-10 scale."""
    rows = f'<div></div><div class="fx-ends"><span>0</span><span>5</span><span>10</span></div><b>{tag("A")}</b><b>{tag("B")}</b>'
    for key, (label, stage, _) in SENSES.items():
        values = {slot: f["feel"][key] for slot, f in (("A", a), ("B", b))}
        known = sorted(v * 10 for v in values.values() if v is not None)
        width = known[-1] - known[0] if known else 0
        gap = f'<i class="fx-gap" style="left:{known[0]:.1f}%;width:{width:.1f}%"></i>' if known else ""
        # when A and B agree, one sits a little above the other, so both stay in sight
        shift = {"A": -5, "B": 5} if len(known) == 2 and width < 2 else {"A": 0, "B": 0}
        marks = "".join(
            f'<i class="fx-mark fx-{slot}" style="left:{v * 10:.1f}%;margin-top:{shift[slot]}px"></i>'
            for slot, v in values.items()
            if v is not None
        )
        rows += f'<div>{label}<small>{stage}</small></div><div class="fx-line">{gap}{marks}</div>'
        rows += "".join("<b>–</b>" if v is None else f"<b>{v:.1f}</b>" for v in values.values())
    html(f'<div class="fx-feel">{rows}</div>')


# ---------------------------------------------------------------- a formula as a list
def recipe_table(items):
    """The ingredients by phase, largest amount first."""
    rows = []
    for phase, (label, _) in PHASES.items():
        members = sorted((i for i in items if i["pct"] > 0 and phase_of(i) == phase), key=lambda i: -i["pct"])
        if members:
            rows.append([f"<b>{label}</b>", ""])
            rows += [[escape(i["short"]), f"{fmt(i['pct'])}%"] for i in members]
    table(["Ingredient", "Amount"], rows)
