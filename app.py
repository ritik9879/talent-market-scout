"""Minimal Streamlit UI that handles both pauses. Run: streamlit run app.py"""
import json

import streamlit as st

from talent_scout import runner
from talent_scout.graph import default_graph

st.set_page_config(page_title="Talent Market Scout", layout="centered")
st.title("Talent Market Scout")


@st.cache_resource
def get_graph():  # one graph + one MemorySaver for the whole server process
    return default_graph()


graph, ss = get_graph(), st.session_state

if "cfg" not in ss:
    with st.form("request"):
        role = st.text_input("Role", placeholder="Data Analyst")
        location = st.text_input("Location", placeholder="Bangalore")
        c1, c2 = st.columns(2)
        seniority = c1.text_input("Seniority (optional)")
        currency = c2.text_input("Currency (optional)")
        approve = st.checkbox("Let me review the search plan before fetching")
        go = st.form_submit_button("Generate brief")
    if go and role and location:
        ss.cfg = runner.new_config()
        details = {k: v for k, v in {"seniority": seniority, "currency": currency}.items() if v}
        with st.spinner("Thinking..."):
            ss.result = runner.start(graph, ss.cfg, role, location, details, approve)
        st.rerun()
else:
    pending = runner.pending_interrupt(graph, ss.cfg)
    if pending and pending["type"] == "clarify":
        st.info("I need a bit more detail before searching.")
        with st.form("clarify"):
            answers = [st.text_input(q, key=f"q{i}") for i, q in enumerate(pending["questions"])]
            if st.form_submit_button("Continue"):
                with st.spinner("Resuming..."):
                    ss.result = runner.resume(graph, ss.cfg, answers)
                st.rerun()
    elif pending and pending["type"] == "approve_plan":
        st.info("Review the search plan. Edit the JSON or approve as-is.")
        with st.form("plan"):
            text = st.text_area("Search plan", json.dumps(pending["plan"], indent=2), height=260)
            if st.form_submit_button("Approve and fetch"):
                try:
                    edited = json.loads(text)
                except json.JSONDecodeError:
                    st.error("Invalid JSON")
                    st.stop()
                changes = {k: v for k, v in edited.items() if v != pending["plan"].get(k)}
                with st.spinner("Fetching and analysing..."):
                    ss.result = runner.resume(graph, ss.cfg, changes or True)
                st.rerun()
    else:
        st.markdown(ss.result["brief_markdown"])
        st.download_button("Download JSON", json.dumps(ss.result["brief"], indent=2), "brief.json")
        if st.button("New request"):
            ss.clear()
            st.rerun()
