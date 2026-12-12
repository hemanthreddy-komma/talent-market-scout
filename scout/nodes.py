import json
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.store.base import BaseStore
from langgraph.types import interrupt, Send
from . import analysis
from .llm import get_llm, structured
from .schemas import (Intake, SearchPlan, BatchExtraction, MarketBriefDraft, MarketBrief, RunNotes)
from .tools import search_jobs

MAX_CLARIFY_ROUNDS = 2
MAX_RETRIES = 2
BATCH_SIZE = 50


# ---------- Step 1-2: intake + clarify (pause) ----------
def _uid(config):
    return config.get("configurable", {}).get("user_id", "default")


def check_clarity(state, config: RunnableConfig, *, store: BaseStore):
    # Long-term memory: preferences remembered from earlier runs by this user
    item = store.get(("prefs", _uid(config)), "last")
    prefs = item.value if item else {}
    rounds = state.get("clarify_rounds", 0)
    req = state["raw_request"]
    history = "\n".join(f"Q: {q['questions']}\nA: {q['answer']}" for q in state.get("qa", [])) or "(none)"
    sys = ("You prepare a hiring-market search. Decide if the request is specific enough: role must name a "
           "discipline (e.g. 'Engineer' is ambiguous: software/civil/mechanical) and location must be searchable "
           "(a whole state vs a city is only ambiguous if it changes the answer materially). "
           "If unclear ask 1-3 short, targeted questions. Use any prior answers to fill role/location. "
           "Always fill role, location, country_code with your best reading. List assumptions you make.")
    forced = rounds >= MAX_CLARIFY_ROUNDS
    out: Intake = structured(Intake).invoke([SystemMessage(sys), HumanMessage(
        f"Request: {json.dumps(req)}\nPrior Q&A:\n{history}\nRemembered user preferences (use only as defaults if the request is silent): {json.dumps(prefs)}")])
    needs = (not out.is_clear) and not forced and bool(out.questions)
    update = {"intake": out.model_dump(), "needs_clarification": needs, "questions": out.questions[:3]}
    if forced and not out.is_clear:
        update["notes"] = ["Request still vague after clarification; proceeded with assumptions: "
                           + "; ".join(out.assumptions or ["best-guess reading of role/location"])]
    elif out.assumptions:
        update["notes"] = out.assumptions
    return update


def route_after_clarity(state):          # conditional edge 1
    return "ask_user" if state["needs_clarification"] else "plan_search"


def ask_user(state):
    # NOTE: on resume this node re-runs from the top, so nothing expensive/side-effecting before interrupt().
    answer = interrupt({"type": "clarify", "questions": state["questions"]})
    return {"qa": [{"questions": state["questions"], "answer": answer}],
            "clarify_rounds": state.get("clarify_rounds", 0) + 1}


# ---------- Step 3: plan, (optional approve), fetch ----------
def plan_search(state):
    it = state["intake"]
    plan: SearchPlan = structured(SearchPlan).invoke([
        SystemMessage("Draft a job-search plan: 2-4 realistic title variants, API location string, country code, "
                      "recency window (default 30 days), target ~150 postings, min_relevant ~30 "
                      "(lower to ~10 for niche roles or small towns)."),
        HumanMessage(json.dumps(it))])
    return {"plan": plan.model_dump(), "retry_count": 0, "postings": []}


def route_after_plan(state):
    return "approve_plan" if state.get("require_plan_approval") else "fetch_postings"


def approve_plan(state):
    ans = interrupt({"type": "approve_plan", "plan": state["plan"]})
    plan = dict(state["plan"])
    if isinstance(ans, dict):
        plan.update(ans)
        note = f"User edited search plan: {ans}"
    elif isinstance(ans, str) and ans.strip().lower() not in ("", "ok", "yes", "approve", "approved"):
        plan["title_variants"] = [t.strip() for t in ans.split(",") if t.strip()]
        note = f"User replaced title variants with {plan['title_variants']}"
    else:
        note = "User approved the search plan."
    return {"plan": plan, "notes": [note]}


def fetch_postings(state):
    """The model decides which tool calls to make; we execute them and keep the raw
    postings in state (only a short summary goes back to the model, to save context)."""
    plan = state["plan"]
    llm = get_llm().bind_tools([search_jobs])
    msgs = [SystemMessage("You fetch job postings using the search_jobs tool. Call it for each title variant "
                          "in the plan (and extra pages if the plan's target is not met). Stop when done."),
            HumanMessage(json.dumps(plan))]
    collected, errors = [], []
    for _ in range(4):
        ai = llm.invoke(msgs)
        msgs.append(ai)
        if not ai.tool_calls:
            break
        for tc in ai.tool_calls:
            res = search_jobs.invoke(tc["args"])
            collected += res["postings"]
            if res.get("error"):
                errors.append(f"{tc['args'].get('what')}: {res['error']}")
            msgs.append(ToolMessage(content=f"{len(res['postings'])} postings, error={res.get('error')}",
                                    tool_call_id=tc["id"]))
    if not collected:   # fallback if the model made no (or only failed) calls
        for t in plan["title_variants"]:
            res = search_jobs.invoke({"what": t, "where": plan["where"], "country": plan["country_code"],
                                      "max_days_old": plan["max_days_old"]})
            collected += res["postings"]
            if res.get("error"):
                errors.append(f"{t}: {res['error']}")
    merged = analysis.dedupe(state.get("postings", []), collected)
    upd = {"postings": merged}
    if errors:
        upd["notes"] = [f"Jobs API issues (continued with partial data): {'; '.join(errors[:3])}"]
    return upd


def route_after_fetch(state):            # conditional edge 2
    variants = state["plan"]["title_variants"]
    n_rel = sum(analysis.is_relevant_by_title(p["title"], variants) for p in state["postings"])
    if n_rel >= state["plan"]["min_relevant"] or state["retry_count"] >= MAX_RETRIES:
        return "prepare_analysis"
    return "broaden_search"


def broaden_search(state):
    n = state["retry_count"] + 1
    plan = dict(state["plan"])
    extra = structured(SearchPlan).invoke([
        SystemMessage("Too few postings were found. Return the same plan but with 2-3 BROADER or adjacent title "
                      "variants (keep the original discipline)."),
        HumanMessage(json.dumps(plan))])
    plan["title_variants"] = list(dict.fromkeys(plan["title_variants"] + extra.title_variants))
    plan["max_days_old"] = max(plan["max_days_old"], 60 if n == 1 else 90)
    if n == 2:
        plan["where"] = ""    # last resort: country-wide
    return {"plan": plan, "retry_count": n,
            "notes": [f"Broadened search (retry {n}/{MAX_RETRIES}): variants={plan['title_variants']}, "
                      f"days={plan['max_days_old']}, where='{plan['where'] or 'country-wide'}'"]}


# ---------- Step 4: analyse in parallel batches (Send) ----------
def prepare_analysis(state):
    return {}


def fan_out(state):
    posts = state["postings"]
    if not posts:
        return "merge"
    return [Send("analyse_batch", {"batch": posts[i:i + BATCH_SIZE]}) for i in range(0, len(posts), BATCH_SIZE)]


def analyse_batch(payload):
    role = "see plan"  # relevance judged against titles below
    batch = payload["batch"]
    compact = [{"id": p["id"], "title": p["title"], "text": p["description"][:600]} for p in batch]
    try:
        out: BatchExtraction = structured(BatchExtraction).invoke([
            SystemMessage("For EACH posting return: id (unchanged), is_relevant (is it genuinely for the requested "
                          "role, not an unrelated job), and skills (concrete tools/skills named in the text; do "
                          "not invent any)."),
            HumanMessage(json.dumps(compact))])
        return {"batch_results": [i.model_dump() for i in out.items]}
    except Exception as e:  # a failed batch must not crash the run
        return {"batch_results": [], "notes": [f"A batch of {len(batch)} postings failed analysis ({type(e).__name__}); excluded."]}


def merge(state):
    it, plan = state["intake"], state["plan"]
    stats = analysis.compute_stats(state.get("postings", []), state.get("batch_results", []),
                                   plan["country_code"], plan)
    return {"stats": stats}


# ---------- Step 5: brief ----------
def write_brief(state, config: RunnableConfig, *, store: BaseStore):
    stats, it = state["stats"], state["intake"]
    notes = list(state.get("notes", []))
    if stats["n_relevant"] < 15:
        notes.append(f"Thin evidence: only {stats['n_relevant']} relevant postings; treat as directional.")
    sys = ("You write a talent market brief for a customer success manager. Use ONLY numbers in STATS; never "
           "invent figures. Each insight must set n_postings to the count from STATS that supports it "
           "(n_relevant for demand, salary.n_disclosed for pay, a skill's count for that skill). Salary figures are "
           f"{stats['currency']} per year. Mention the pay-disclosure rate. If evidence is thin say so. "
           "Outlook: Favourable/Competitive/Hard to fill with a one-line reason grounded in STATS.")
    draft: MarketBriefDraft = structured(MarketBriefDraft).invoke([
        SystemMessage(sys),
        HumanMessage(f"REQUEST: {json.dumps(it)}\nSTATS: {json.dumps(stats)}\nNOTES: {json.dumps(notes)}")])
    d = draft.model_dump()
    for ins in d["insights"]:           # code, not the LLM, owns the confidence tag
        ins["n_postings"] = max(0, min(ins["n_postings"], stats["n_fetched"]))
        ins["confidence"] = analysis.confidence_for(ins["n_postings"])
    qa = [{"questions": q["questions"], "answer": q["answer"]} for q in state.get("qa", [])]
    brief = MarketBrief(**d, run_notes=RunNotes(
        questions_and_answers=qa, postings_fetched=stats["n_fetched"],
        postings_analysed=stats["n_relevant"], assumptions=notes)).model_dump()
    store.put(("prefs", _uid(config)), "last", {"country_code": it["country_code"], "currency": stats["currency"],
                                                  "remote": it.get("remote"), "seniority": it.get("seniority")})
    req = {"role": it["role"], "location": it["location"]}
    return {"brief": brief, "brief_markdown": analysis.render_markdown(brief, stats, req)}
