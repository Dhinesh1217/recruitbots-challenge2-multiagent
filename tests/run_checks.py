"""Run: python tests/run_checks.py  (from project root)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
passed = failed = 0


def check(name, cond):
    global passed, failed
    print(("PASS" if cond else "FAIL"), "-", name)
    passed, failed = passed + bool(cond), failed + (not cond)


check("health", client.get("/health").json()["status"] == "ok")

r = client.post("/research", json={"topic": "RAG for AI applications",
                "question": "Should we use RAG to reduce unsupported claims in LLM answers?"}).json()
check("research completed", r["status"] == "completed")
check("citations present", len(r["citations"]) > 0 and "[1]" in r["report_markdown"])
check("4 agent steps logged", [s["agent"] for s in r["steps"]] ==
      ["researcher", "analyst", "critic", "report_generator"])
check("under 30 seconds", r["latency_ms"] < 30000)
check("tool retry + fallback recorded", r["fallback_used"] and len(r["tool_attempts"]) == 2)
check("evaluation scores present", "factuality" in r["evaluation"])

r2 = client.post("/research", json={"topic": "Underwater basket weaving on Mars",
                 "question": "What is the best technique for Martian underwater basket weaving?"}).json()
check("unsupported topic -> insufficient evidence",
      r2["sufficient_evidence"] is False and "Insufficient evidence" in r2["report_markdown"])

r3 = client.post("/research", json={"topic": "Remote work decision",
                 "question": "Should our team move to remote work for productivity?",
                 "high_impact": True}).json()
check("high impact -> pending_approval", r3["status"] == "pending_approval")
check("approve flow", client.post(f"/runs/{r3['run_id']}/approve").json()["status"] == "approved")
check("get run", client.get(f"/runs/{r3['run_id']}").json()["status"] == "approved")

d = client.post("/documents", json={"title": "Team Notes", "topic": "remote work",
                "text": "Remote work needs clear written communication. " * 30}).json()
check("document chunking", d["chunks_added"] >= 2)

m = client.get("/metrics").json()
check("metrics counting", m["research_requests"] >= 3 and m["approvals"] >= 1)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
