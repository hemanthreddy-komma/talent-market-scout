"""Graph state. Fields with a reducer (Annotated[..., add]) are appended to,
which is what lets parallel Send branches write to the same key safely."""
from operator import add
from typing import Annotated, TypedDict


class ScoutState(TypedDict, total=False):
    # --- input / intake ---
    raw_request: dict            # {"role", "location", "details"} as the user typed it
    intake: dict                 # normalised Intake (role, location, country_code, ...)
    needs_clarification: bool    # routing flag for edge 1
    questions: list[str]         # current clarifying questions
    qa: Annotated[list, add]     # history of {questions, answer}
    clarify_rounds: int          # cap at 2 so a vague answer cannot loop forever
    # --- planning / fetching ---
    require_plan_approval: bool  # enables the optional 2nd pause
    plan: dict                   # SearchPlan
    postings: list[dict]         # deduplicated, normalised postings
    retry_count: int             # broaden attempts used (max 2) - routing flag for edge 2
    # --- analysis ---
    batch_results: Annotated[list, add]   # PostingTag dicts from parallel batches
    stats: dict                  # numbers computed in code (never by the LLM)
    # --- output ---
    brief: dict
    brief_markdown: str
    notes: Annotated[list, add]  # assumptions / degradations, surfaced in run notes
