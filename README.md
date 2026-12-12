# Talent Market Scout Agent

A human-in-the-loop LangGraph agent that turns a hiring request ("Data Analyst, Bangalore") into an
evidence-backed market brief (demand, pay, skills, hiring outlook) using real Adzuna postings.

## Graph
```
START -> check_clarity -(unclear)-> ask_user [interrupt] -> check_clarity (max 2 rounds)
              |(clear)
         plan_search -> [approve_plan interrupt, optional] -> fetch_postings (LLM tool calling)
              fetch_postings -(too few & retries<2)-> broaden_search -> fetch_postings
                     |(enough / retries used)
              prepare_analysis -> Send x N -> analyse_batch -> merge (pure code stats) -> write_brief -> END
```
- **State:** `scout/state.py` (reducers on `qa`, `notes`, `batch_results` for parallel writes).
- **Numbers are computed in code** (`scout/analysis.py`); the LLM only tags relevance/skills per posting and writes prose.
- **Confidence tags are set in code** from posting counts: High >= 50, Medium 15-49, Low < 15.
- **Outputs:** Pydantic `MarketBrief` -> JSON + Markdown.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add ANTHROPIC_API_KEY and free Adzuna ADZUNA_APP_ID / ADZUNA_APP_KEY
python main.py "Data Analyst" "Bangalore" --save samples/data_analyst_bangalore
python main.py "Engineer" "Texas" --approve-plan --save samples/engineer_texas   # triggers the pause(s)
streamlit run app.py
```

## Known limitations
- Retry routing uses a token-overlap title check, not semantic relevance.
- Adzuna salary is often missing or predicted; predicted values are excluded and the disclosure rate is reported.
- Hourly/monthly detection is a magnitude heuristic.
- Skill alias map is small; unknown variants are counted separately.
- Adzuna descriptions are truncated snippets, so skills are under-counted.
- Long-term memory is an in-process InMemoryStore (lost on restart); swap for a persistent store.
