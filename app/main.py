import logging, os, time, uuid
from fastapi import FastAPI, HTTPException
from .agents import run_pipeline
from .models import DocumentIn, ResearchRequest
from .store import add_source, load_runs, save_run

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
logging.basicConfig(filename=os.path.join(BASE, "logs", "app.log"),
                    level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("multiagent")

app = FastAPI(title="Autonomous Multi-Agent Research & Decision System", version="0.1.0")
METRICS = {"research_requests": 0, "documents_added": 0, "approvals": 0,
           "insufficient_evidence": 0, "total_latency_ms": 0.0}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/research")
async def research(req: ResearchRequest):
    start = time.perf_counter()
    memory = {"run_id": uuid.uuid4().hex[:12], "topic": req.topic,
              "question": req.question, "high_impact": req.high_impact}
    memory = run_pipeline(memory)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    status = "pending_approval" if req.high_impact else "completed"
    run = {
        "run_id": memory["run_id"], "topic": req.topic, "question": req.question,
        "status": status, "high_impact": req.high_impact,
        "sufficient_evidence": memory.get("sufficient_evidence", False),
        "confidence": memory.get("confidence", 0.0),
        "recommendation": memory.get("recommendation", ""),
        "report_markdown": memory.get("report_markdown", ""),
        "citations": [{"n": c["citation"], "source_id": c["source_id"],
                       "title": c["source_title"]}
                      for c in memory.get("checked_claims", []) if c["supported"]],
        "evaluation": memory.get("evaluation", {}),
        "steps": memory.get("steps", []),
        "tool_attempts": memory.get("tool_attempts", []),
        "fallback_used": memory.get("fallback_used", False),
        "latency_ms": latency_ms,
    }
    save_run(run)
    METRICS["research_requests"] += 1
    METRICS["total_latency_ms"] += latency_ms
    if not run["sufficient_evidence"]:
        METRICS["insufficient_evidence"] += 1
    log.info("research run=%s status=%s latency_ms=%s", run["run_id"], status, latency_ms)
    return run


@app.get("/runs/{run_id}")
async def get_run(run_id: str):
    runs = load_runs()
    if run_id not in runs:
        raise HTTPException(404, "run not found")
    return runs[run_id]


@app.post("/runs/{run_id}/approve")
async def approve(run_id: str):
    runs = load_runs()
    if run_id not in runs:
        raise HTTPException(404, "run not found")
    run = runs[run_id]
    run["status"] = "approved"
    save_run(run)
    METRICS["approvals"] += 1
    return {"run_id": run_id, "status": "approved"}


@app.post("/documents")
async def add_document(doc: DocumentIn):
    # Long documents are chunked into ~500-character pieces for retrieval
    chunks = [doc.text[i:i+500] for i in range(0, len(doc.text), 500)]
    added = []
    for i, chunk in enumerate(chunks):
        added.append(add_source({"title": f"{doc.title} (part {i+1})", "text": chunk,
                                 "source_type": doc.source_type,
                                 "reliability": doc.reliability, "topic": doc.topic}))
    METRICS["documents_added"] += len(added)
    return {"chunks_added": len(added), "ids": [a["id"] for a in added]}


@app.get("/metrics")
async def metrics():
    avg = (METRICS["total_latency_ms"] / METRICS["research_requests"]
           if METRICS["research_requests"] else 0.0)
    return {**METRICS, "avg_latency_ms": round(avg, 2)}
