# Autonomous Multi-Agent Research & Decision System

A simple FastAPI multi-agent system. Give it a topic and a question. Four
specialized agents work one after another and produce a structured decision
report with citations.

Built for RecruitBots Challenge 2. Kept intentionally simple and honest: it
runs fully offline with no API key. An open-source LLaMA model can be plugged
in through Ollama later; the default analysis is extractive (it picks the
best sentences from retrieved sources instead of generating new text).

## How to run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs and try the endpoints.

## Example request

```bash
curl -X POST http://127.0.0.1:8000/research \
  -H "Content-Type: application/json" \
  -d '{"topic": "RAG for AI applications",
       "question": "Should we use RAG to reduce unsupported claims?",
       "high_impact": false}'
```

Response includes: `report_markdown` (with citations like [1], [2]),
`citations`, `evaluation` scores, `steps` (each agent + latency),
`confidence`, `recommendation`, and `status`.

Other endpoints:
- `GET /health` - server check
- `GET /runs/{run_id}` - get a saved run (agent memory / history)
- `POST /runs/{run_id}/approve` - human approval for high-impact reports
- `POST /documents` - add a document (long text is chunked automatically)
- `GET /metrics` - request counts, approvals, average latency

## Architecture

```
POST /research
  -> Researcher Agent   tool call (web search) with retry -> fallback to
                        local document store; hybrid search retrieval
  -> Analyst Agent      extracts key claims, attaches citations
  -> Critic Agent       checks every claim has evidence, removes
                        unsupported claims, scores factuality/relevance
  -> Report Generator   structured markdown report + recommendation
  -> if high_impact: status = pending_approval (human-in-the-loop)
```

- **Hybrid search + reranking** (`app/search.py`): keyword score + TF-IDF
  cosine similarity, reranked by relevance x source reliability.
- **Agent memory**: one shared state dict passes context between agents;
  every run is saved to `data/runs.json`.
- **Tool/function calling**: `web_search_tool()` in `app/agents.py` is the
  tool interface. Offline it fails on purpose, the Researcher retries once,
  then falls back to local sources. Attempts are recorded in the response.
- **No unsupported claims**: if retrieved evidence is too weak, the report
  says "Insufficient evidence" instead of inventing an answer.
- **Observability**: each step logs agent name, status, latency ms, and a
  token estimate; failures are recorded; `/metrics` shows counters.
- **Concurrency**: async FastAPI endpoints handle concurrent requests;
  a standard request finishes in milliseconds (limit is 30 seconds).

## Files

- `app/main.py` - FastAPI endpoints
- `app/agents.py` - the 4 agents + pipeline + tool interface
- `app/search.py` - hybrid search and reranking
- `app/store.py` - sources and run history (JSON files)
- `app/models.py` - request validation (Pydantic)
- `data/sources.json` - sample source documents with reliability scores
- `tests/run_checks.py` - 13 automated checks

## Honest limitations

- Default analysis is extractive, not a real LLM. LLaMA via Ollama is the
  planned plug-in point (same pattern as Challenge 1).
- Web search tool is an offline stub with retry/fallback; production would
  call a real search API.
- RAG uses TF-IDF, not embeddings/vector database.
- Token usage is an estimate, not exact model tokens.

---

## Tanglish explanation (puriyum padi)

Indha project-la **4 agents** irukanga, ovvorutharukum ovvoru velai:

1. **Researcher** - Topic pathi documents-la search panni relevant sources
   edupparu. Web search tool try pannuvaru, fail aana retry panni, apram
   local documents use pannuvaru (idhu dhaan fallback).
2. **Analyst** - Sources-la irundhu mukkiyamana points eduthu, ovvoru
   point-kum citation [1], [2] attach pannuvaru.
3. **Critic** - Ovvoru claim-kum evidence iruka-nu check pannuvaru.
   Evidence illadha claim-a remove panniduvaru. Factuality score kudupparu.
4. **Report Generator** - Ellaathayum serthu structured report + recommendation
   + confidence score create pannuvaru.

**Mukkiyamana vishayangal:**
- Evidence illana report "Insufficient evidence" nu sollum, poi solladhu.
- `high_impact: true` kudutha report **pending_approval** aagum. Human
  approve panna dhaan final. Idhu dhaan human-in-the-loop.
- Ovvoru agent-um evlo time eduthanga-nu steps-la theriyum (observability).
- Sample documents `data/sources.json`-la iruku. Pudhu document
  `POST /documents` vazhiya add pannalam.

## 1-minute interview script (English)

"I built a multi-agent research system with FastAPI. It has four agents:
a Researcher that retrieves sources using hybrid search, an Analyst that
extracts claims with citations, a Critic that removes unsupported claims
and scores factuality, and a Report Generator that produces a structured
decision report. The agents share memory through a state object, every
step is logged with latency, and high-impact decisions wait for human
approval. If evidence is insufficient, the system says so instead of
inventing an answer. It runs offline; a LLaMA model can be plugged in
through Ollama."

## 1-minute interview script (Tanglish)

"Naan FastAPI-la oru multi-agent research system build pannen. Adhula
4 agents: Researcher sources search pannuvaru, Analyst points eduthu
citation attach pannuvaru, Critic evidence check panni poi claims remove
pannuvaru, Report Generator final report create pannuvaru. Ella agents-um
shared memory use pannuvanga, ovvoru step-um log aagum. Periya decision-na
human approval varum varai report pending-la irukum. Evidence illana
system unmaiya sollidum, poi answer create pannaadhu."
