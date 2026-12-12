"""Minimal UI that handles the pause:  streamlit run app.py"""
import uuid, streamlit as st
from langgraph.types import Command
from scout.graph import build_graph

@st.cache_resource
def get_graph():
    return build_graph()          # one MemorySaver for the process lifetime

graph = get_graph()
st.title("Talent Market Scout")
if "cfg" not in st.session_state:
    st.session_state.cfg = {"configurable": {"thread_id": str(uuid.uuid4()), "user_id": "demo-user"}}
    st.session_state.pending, st.session_state.result = None, None
cfg = st.session_state.cfg

def run(inp):
    res = graph.invoke(inp, cfg)
    st.session_state.pending = res["__interrupt__"][0].value if "__interrupt__" in res else None
    st.session_state.result = None if st.session_state.pending else res

if st.session_state.pending is None and st.session_state.result is None:
    role = st.text_input("Role", "Engineer"); loc = st.text_input("Location", "Texas")
    plan_ok = st.checkbox("Let me approve the search plan")
    if st.button("Scout"):
        with st.spinner("Working..."):
            run({"raw_request": {"role": role, "location": loc, "details": ""}, "require_plan_approval": plan_ok})
        st.rerun()
elif st.session_state.pending:
    p = st.session_state.pending
    if p["type"] == "clarify":
        st.info("A few questions first:")
        for q in p["questions"]: st.write("- " + q)
        ans = st.text_area("Your answer")
    else:
        st.json(p["plan"]); ans = st.text_input("Blank = approve, or comma-separated replacement titles")
    if st.button("Continue"):
        with st.spinner("Resuming..."):
            run(Command(resume=ans))
        st.rerun()
else:
    st.markdown(st.session_state.result["brief_markdown"])
    st.download_button("Download JSON", str(st.session_state.result["brief"]), "brief.json")
    if st.button("New run"):
        del st.session_state["cfg"]; st.rerun()
