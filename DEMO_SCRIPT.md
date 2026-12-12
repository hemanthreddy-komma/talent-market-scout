# 2-3 minute demo script
1. (20s) Open scout/state.py: explain each field and why `qa`, `notes`, `batch_results` have reducers.
2. (40s) Open scout/graph.py: walk the nodes and the 3 conditional edges (clarify, retry/broaden, Send fan-out).
3. (30s) nodes.py: show `ask_user` with interrupt(); explain resume re-runs the node from the top, same thread_id, MemorySaver.
4. (20s) analysis.py: numbers computed in code; confidence thresholds set in code.
5. (60s) Live: run `python main.py "Engineer" "Texas"`, answer the questions, show the brief and run notes.
6. (10s) Limitations: title-overlap relevance, salary heuristics, truncated descriptions.
