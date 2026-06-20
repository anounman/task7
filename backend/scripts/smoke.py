"""Local smoke test: boots DB, seeds, runs the agent workflow, prints events."""
import asyncio

from app.db.base import init_db
from app.services.seeding import seed_if_empty
from app.services.streaming import run_workflow_stream


async def main():
    init_db()
    seed_if_empty()
    print("=== seeded ===")
    counts = {}
    artifacts = []
    async for line in run_workflow_stream(
        "Analyze our customers and recommend the best skincare campaign and measure recent uplift",
        "marketing_intelligence",
        [],
    ):
        import json
        evt = json.loads(line)
        t = evt.get("type")
        counts[t] = counts.get(t, 0) + 1
        if t == "artifact":
            artifacts.append(evt.get("artifact_type"))
        if t == "trace":
            print(f"  trace[{evt.get('status')}] {evt.get('step')}: {evt.get('message','')}")
        if t == "error":
            print("  ERROR:", evt.get("message"))
    print("=== event counts ===", counts)
    print("=== artifacts ===", artifacts)


if __name__ == "__main__":
    asyncio.run(main())
