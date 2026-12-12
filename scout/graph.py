from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.store.memory import InMemoryStore
from .state import ScoutState
from . import nodes as n


def build_graph(checkpointer=None, store=None):
    g = StateGraph(ScoutState)
    for name in ["check_clarity", "ask_user", "plan_search", "approve_plan", "fetch_postings", "broaden_search",
                 "prepare_analysis", "analyse_batch", "merge", "write_brief"]:
        g.add_node(name, getattr(n, name))
    g.add_edge(START, "check_clarity")
    g.add_conditional_edges("check_clarity", n.route_after_clarity, ["ask_user", "plan_search"])
    g.add_edge("ask_user", "check_clarity")                 # re-check with the answers (max 2 rounds)
    g.add_conditional_edges("plan_search", n.route_after_plan, ["approve_plan", "fetch_postings"])
    g.add_edge("approve_plan", "fetch_postings")
    g.add_conditional_edges("fetch_postings", n.route_after_fetch, ["broaden_search", "prepare_analysis"])
    g.add_edge("broaden_search", "fetch_postings")
    g.add_conditional_edges("prepare_analysis", n.fan_out, ["analyse_batch", "merge"])
    g.add_edge("analyse_batch", "merge")
    g.add_edge("merge", "write_brief")
    g.add_edge("write_brief", END)
    return g.compile(checkpointer=checkpointer or MemorySaver(), store=store or InMemoryStore())
