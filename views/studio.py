"""Studio, the front page: the interactive bottle (web/studio.html).

The page sends two kinds of message: "send" puts the bottle's formula into formula A or B on the Formulation page,
and "ask" is a question for Claude about the formula in the bottle.
"""

import streamlit as st

from formulator.claude import answer, claude_ready
from formulator.formulas import SLOTS, set_formula
from formulator.interactive import inbox, outbox, show_page

message = inbox("studio-inbox") or {}
if message.get("type") == "send" and message.get("slot") in SLOTS:
    slot, formula = message["slot"], message.get("formula") or {}
    set_formula(slot, formula.get("amounts"), name="Studio formula", ptype=formula.get("ptype"))
    st.session_state["studio_ack"] = {
        "id": message.get("id"),
        "msg": f"Sent to Formula {slot}. Open the Formulation page to see it.",
    }
elif message.get("type") == "ask":
    answer(message.get("question", ""), message.get("context", ""), q=message.get("q"))

outbox(
    "studio-outbox",
    {
        "chat": st.session_state.setdefault("fx_chat", []),
        "ack": st.session_state.get("studio_ack"),
        "claude": claude_ready(),
    },
)
show_page("studio.html", full_screen=True)
