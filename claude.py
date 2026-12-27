"""Ask Claude: the button in the bottom right corner of every page.

It needs an Anthropic API key. Never put the key in a file you upload to GitHub. Instead:
  on Streamlit Community Cloud   app menu > Settings > Secrets, and add the line  ANTHROPIC_API_KEY = "sk-ant-..."
  on your own computer           put the same line in .streamlit/secrets.toml (.gitignore keeps that file off GitHub)
A visitor can also type their own key into the panel. It is kept in memory for that visit only.
Without a key everything else still works, and the panel says that Claude is not connected.
"""

import os
from html import escape

import streamlit as st

from .data import INGREDIENTS, PHASES, fmt, phase_of, roles_of
from .feel import SENSES, product_form
from .formulas import SLOTS, build_formulas, ph_text
from .rules import STATUS_WORDS, compliance
from .texture_model import OUTPUTS, trained

MODEL = "claude-opus-5-5"
MAX_QUESTIONS = 40  # per visit on the site's own key, so one visitor cannot run up the bill
STARTERS = ["What should I change first?", "How can I make it softer?", "Explain my stability score"]


# ---------------------------------------------------------------- what Claude is told
def system_prompt():
    library = "\n".join(
        f"- {i['inci']} ({i['short']}): {', '.join(roles_of(i))}, {i['phase']} phase, "
        f"usual {fmt(i['min'])}-{fmt(i['max'])}%. {i['notes']}"
        for i in INGREDIENTS
    )
    return (
        "You are the formulation assistant inside Formulator, a tool for building oil-in-water cosmetic emulsions such as "
        "body lotions and creams. The person asking is working on the formulation, or the two formulations A and B, shown "
        "in the <current_formula> block of their latest message. It lists the ingredients by phase with % w/w and the "
        "tool's stability checks, and may include predicted texture, estimated feel and a compliance summary.\n\n"
        "Answer the question about that formulation directly and practically: say what to change, by how much, and why. "
        "Prefer ingredients from the library below, because those are the ones the person can add in the tool; if something "
        "outside the library would clearly work better, say so and name it. The stability score and the feel numbers come "
        "from formulation theory. The texture numbers come from a linear regression trained on 19 published creams: they "
        "are instrument readings, not panel scores, and they only hold inside the range that was tested. Legal limits vary "
        "by country and change over time; when one matters, give what you know and tell the person to confirm it against "
        "the current official text. A formula is only proven by making a batch and running stability and preservative "
        "challenge tests; mention this when it bears on the question, without repeating it in every answer.\n\n"
        "The answer is shown in a small chat panel that displays plain text only. Write short paragraphs in plain sentences, "
        "with no Markdown symbols such as asterisks, pound signs or tables. Keep most answers under 150 words unless the "
        f"question needs more.\n\nIngredient library:\n{library}"
    )


def texture_text(texture):
    """The machine-learning prediction in one line of plain words."""
    if texture["state"] == "outside":
        return (
            "Predicted texture: none, because the recipe is outside the range the model was trained on. "
            + "; ".join(texture["problems"])
        )
    readings = ", ".join(
        f"{name.lower()} {fmt(texture['values'][key])} {unit} (average miss {fmt(trained()[key]['miss'])})"
        for key, (name, unit) in OUTPUTS.items()
    )
    note = (
        f" Rough guide only: {', '.join(texture['new_to_model'])} was not in the training creams."
        if texture["new_to_model"]
        else ""
    )
    return f"Predicted texture (machine learning, instrument readings): {readings}.{note}"


def formula_text(f, countries=()):
    """One formula in plain words, for Claude."""
    lines = [f"Formula {f['slot']}: {f['name']} ({f['ptype']}, target pH {ph_text(f['ph'])})"]
    for phase, (label, _) in PHASES.items():
        members = [f"{i['inci']} {fmt(i['pct'])}%" for i in f["items"] if i["pct"] > 0 and phase_of(i) == phase]
        if members:
            lines.append(f"{label}: " + ", ".join(members))
    lines.append(f"Stability score (theory): {'n/a' if f['score'] is None else f['score']}/100")
    lines += [f"[{level}] {title}: {detail}" for level, title, detail in f["checks"] if level != "ok"]
    lines.append(texture_text(f["texture"]))
    if f["feel"]:
        feel = ", ".join(
            f"{label} {f['feel'][k]:.1f}" for k, (label, _, _) in SENSES.items() if f["feel"][k] is not None
        )
        lines.append(f"Feel estimated from theory, 0-10 (reads as {product_form(f['feel']).lower()}): {feel}")
    for country in countries:
        overall, rows = compliance(f["items"], f["ptype"], f["ph"], country)
        problems = "; ".join(title for level, title, *_ in rows if level == "high")
        lines.append(f"Compliance in {country}: {STATUS_WORDS[overall]}" + (f" ({problems})" if problems else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------- asking
def _secret(name):
    try:
        value = st.secrets.get(name)
    except Exception:  # there is no secrets file at all
        value = None
    return value or os.environ.get(name)


def api_key():
    return st.session_state.get("fx_user_key") or _secret("ANTHROPIC_API_KEY")


def claude_ready():
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return bool(api_key())


def _ask(history, question, context):
    """Returns (role, text): role is "assistant" for an answer or "error" for a message to show instead."""
    try:
        import anthropic
    except ImportError:
        return (
            "error",
            "Claude is not installed on the server. Add the line anthropic to requirements.txt and redeploy.",
        )
    if not api_key():
        return (
            "error",
            "Claude is not connected yet. Add ANTHROPIC_API_KEY to the app's secrets, or enter your own key.",
        )
    messages = [{"role": m["role"], "content": m["text"]} for m in history if m["role"] in ("user", "assistant")]
    messages.append({"role": "user", "content": f"<current_formula>\n{context}\n</current_formula>\n\n{question}"})
    request = dict(
        model=MODEL, max_tokens=16000, system=system_prompt(), messages=messages, output_config={"effort": "medium"}
    )
    client = anthropic.Anthropic(api_key=api_key())
    try:
        try:
            # if the safety system declines a question, let the API hand it to a fallback model
            reply = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request
            )
        except TypeError:  # an older anthropic package without the fallbacks option
            reply = client.messages.create(**request)
    except anthropic.AuthenticationError:
        return "error", "The Claude API key was rejected. Check the key and try again."
    except anthropic.RateLimitError:
        return "error", "Claude is busy right now. Wait a moment and ask again."
    except anthropic.APIStatusError as e:
        return "error", f"Claude returned an error ({e.status_code}). Try again in a moment."
    except anthropic.APIConnectionError:
        return "error", "Could not reach Claude. Check the internet connection and try again."
    if reply.stop_reason == "refusal":
        return "error", "Claude declined to answer that question. Try asking it differently."
    text = "".join(b.text for b in reply.content if b.type == "text").strip()
    return ("assistant", text) if text else ("error", "Claude sent back an empty answer. Try again.")


def answer(question, context, q=None):
    """Ask Claude and add the question and the reply to this visit's conversation, which every page shares."""
    chat = st.session_state.setdefault("fx_chat", [])
    question = str(question)[:2000]
    asked = sum(m["role"] == "user" for m in chat)
    if asked >= MAX_QUESTIONS and not st.session_state.get("fx_user_key"):
        role, text = "error", "You have reached the question limit for this visit. Reload the page to start again."
    else:
        role, text = _ask(chat, question, str(context)[:20000])
    chat += [{"role": "user", "text": question, "q": q}, {"role": role, "text": text}]


# ---------------------------------------------------------------- the button and its panel
def _bubble(role, text):
    return f'<div class="fx-msg fx-{role}">{escape(text)}</div>'


def claude_corner():
    """The Ask Claude button. It opens a small chat about formulas A and B."""
    chat = st.session_state.setdefault("fx_chat", [])
    with st.container(key="fx_claude"), st.popover("Ask Claude"):
        st.markdown("#### Ask Claude")
        st.caption(
            "Claude sees formulas A and B: their ingredients, stability checks, predicted texture and compliance."
        )
        box = st.container(height=320, border=False) if chat else st.container()
        for m in chat:
            box.markdown(_bubble(m["role"], m["text"]), unsafe_allow_html=True)
        picked = next(
            (text for n, text in enumerate(STARTERS) if not chat and st.button(text, key=f"fx_starter_{n}")), None
        )
        with st.form("fx_claude_form", clear_on_submit=True, border=False):
            typed = st.text_area(
                "Your question",
                max_chars=2000,
                height=80,
                placeholder="Ask about formula A or B",
                label_visibility="collapsed",
            )
            sent = st.form_submit_button("Ask", type="primary")
        question = picked or (typed.strip() if sent else None)
        if question:
            box.markdown(_bubble("user", question), unsafe_allow_html=True)
            with box, st.spinner("Claude is thinking…"):
                formulas, countries = build_formulas(), st.session_state.get("countries", [])
                answer(question, "\n\n".join(formula_text(formulas[s], countries) for s in SLOTS))
            st.rerun()
        if claude_ready():
            st.caption("Claude's answers are guidance, not a substitute for stability, safety and challenge testing.")
        else:
            st.caption(
                "Claude is not connected yet. The site owner adds ANTHROPIC_API_KEY to the app's secrets, or you can "
                "use your own key below."
            )
        with st.expander("Use your own Claude API key"):
            st.caption(
                "Optional. Create a key at platform.claude.com. It is kept in memory for this visit only and is never "
                "saved or shown."
            )
            typed_key = st.text_input(
                "Anthropic API key",
                type="password",
                key="fx_user_key_in",
                placeholder="sk-ant-…",
                label_visibility="collapsed",
            )
            if typed_key:
                st.session_state["fx_user_key"] = typed_key.strip()
            if st.session_state.get("fx_user_key"):
                st.caption("Your own key is in use for this visit.")
                if st.button("Stop using my key", key="fx_user_key_clear"):
                    st.session_state.pop("fx_user_key", None)
                    st.session_state.pop("fx_user_key_in", None)
                    st.rerun()
