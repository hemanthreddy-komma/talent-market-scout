# Write-up (DRAFT - rewrite in your own words before submitting)
## Architecture
State is a TypedDict; routing decisions are conditional edges (clarify/skip, enough/broaden). Stats are code, prose is LLM.
## Human-in-the-loop
`interrupt()` in `ask_user` (and `approve_plan`); resumed with `Command(resume=...)` on the same `thread_id` via MemorySaver.
The node re-runs from its top on resume, so no side effects precede the interrupt.
## Confidence thresholds
High >= 50 postings (a median/skill share is stable at that size), Medium 15-49, Low < 15 (a few postings can swing a quartile).
## Failure modes (fill in honestly after your runs)
- Title-overlap relevance can mis-trigger or skip broadening.
- LLM relevance tagging can be wrong on short snippets.
- Adzuna coverage and salary data vary by country.
## What's next
Semantic relevance, Store-based preferences (currency), evals against hand-labelled postings, deployment.
