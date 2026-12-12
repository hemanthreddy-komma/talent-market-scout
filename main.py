"""CLI: python main.py "Engineer" "Texas" [--approve-plan] [--save samples/engineer_texas]"""
import argparse, json, os, uuid
from langgraph.types import Command
from scout.graph import build_graph

ap = argparse.ArgumentParser()
ap.add_argument("role"); ap.add_argument("location")
ap.add_argument("--details", default="")
ap.add_argument("--approve-plan", action="store_true")
ap.add_argument("--save")
a = ap.parse_args()

graph = build_graph()
cfg = {"configurable": {"thread_id": str(uuid.uuid4()), "user_id": "demo-user"}}   # same thread_id => resume
inp = {"raw_request": {"role": a.role, "location": a.location, "details": a.details},
       "require_plan_approval": a.approve_plan}
asked = []
res = graph.invoke(inp, cfg)
while "__interrupt__" in res:                               # the pause
    payload = res["__interrupt__"][0].value
    if payload["type"] == "clarify":
        print("\nI need a bit more detail:")
        for i, q in enumerate(payload["questions"], 1):
            print(f"  {i}. {q}")
        ans = input("Your answer: ")
        asked.append({"questions": payload["questions"], "answer": ans})
    else:
        print("\nProposed search plan:\n", json.dumps(payload["plan"], indent=2))
        ans = input("Press Enter to approve, or type comma-separated replacement titles: ")
    res = graph.invoke(Command(resume=ans), cfg)

print("\n" + res["brief_markdown"])
if a.save:
    os.makedirs(a.save, exist_ok=True)
    json.dump(res["brief"], open(f"{a.save}/brief.json", "w"), indent=2)
    open(f"{a.save}/brief.md", "w").write(res["brief_markdown"])
    json.dump(asked, open(f"{a.save}/questions.json", "w"), indent=2)
    print(f"\nSaved to {a.save}/")
