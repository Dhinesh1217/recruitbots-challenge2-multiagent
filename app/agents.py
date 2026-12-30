"""Four specialized agents. Each is a simple class with one job.

Researcher -> Analyst -> Critic -> Report Generator.
Shared 'memory' dict passes context between steps.
"""
import os, re, time
from .search import hybrid_search, tokens
from .store import load_sources

EVIDENCE_THRESHOLD = 0.08


class ToolError(Exception):
    pass


def web_search_tool(query):
    """Function-calling style tool interface.

    Offline by default: raises ToolError so the Researcher retries,
    then falls back to local document retrieval. In production this
    would call a real search API.
    """
    if os.getenv("WEB_SEARCH_ENABLED") != "1":
        raise ToolError("web search tool disabled (offline mode)")
    return []


class ResearcherAgent:
    name = "researcher"

    def run(self, memory):
        query = memory["topic"] + " " + memory["question"]
        attempts = []
        # Tool call with retry, then fallback to local sources
        for attempt in range(2):
            try:
                web_search_tool(query)
                attempts.append(f"web_search attempt {attempt+1}: ok")
                break
            except ToolError as e:
                attempts.append(f"web_search attempt {attempt+1}: failed ({e})")
        memory["tool_attempts"] = attempts
        memory["fallback_used"] = True
        sources = load_sources()
        memory["retrieved"] = hybrid_search(query, sources, top_k=4)
        return memory


class AnalystAgent:
    name = "analyst"

    def run(self, memory):
        claims = []
        for i, src in enumerate(memory["retrieved"], start=1):
            sentences = re.split(r"(?<=[.!?])\s+", src["text"])
            q = set(tokens(memory["question"] + " " + memory["topic"]))
            best = max(sentences, key=lambda s: len(q & set(tokens(s))), default="")
            if best:
                claims.append({
                    "claim": best.strip(),
                    "citation": i,
                    "source_id": src["id"],
                    "source_title": src["title"],
                    "reliability": src["reliability"],
                    "relevance": src["relevance"],
                })
        memory["claims"] = claims
        return memory


class CriticAgent:
    name = "critic"

    def run(self, memory):
        checked = []
        for c in memory["claims"]:
            supported = c["relevance"] >= EVIDENCE_THRESHOLD and bool(c["citation"])
            checked.append({**c, "supported": supported})
        memory["checked_claims"] = checked
        supported = [c for c in checked if c["supported"]]
        memory["sufficient_evidence"] = len(supported) > 0
        memory["evaluation"] = {
            "factuality": round(len(supported) / len(checked), 3) if checked else 0.0,
            "relevance": round(sum(c["relevance"] for c in checked) / len(checked), 3) if checked else 0.0,
            "avg_source_reliability": round(sum(c["reliability"] for c in checked) / len(checked), 3) if checked else 0.0,
            "unsupported_claims_removed": len(checked) - len(supported),
        }
        return memory


class ReportGeneratorAgent:
    name = "report_generator"

    def run(self, memory):
        supported = [c for c in memory["checked_claims"] if c["supported"]]
        lines = [f"# Decision Report: {memory['topic']}", "",
                 f"**Question:** {memory['question']}", ""]
        if not memory["sufficient_evidence"]:
            lines += ["## Finding", "",
                      "Insufficient evidence in the available sources to answer this "
                      "question safely. No unsupported claims are made. Please add "
                      "more documents (POST /documents) or enable web search.", ""]
            confidence = 0.0
            recommendation = "Do not decide yet - collect more evidence."
        else:
            lines += ["## Key findings (with citations)", ""]
            for c in supported:
                lines.append(f"- {c['claim']} [{c['citation']}]")
            lines += ["", "## Sources", ""]
            seen = {}
            for c in supported:
                seen[c["citation"]] = c
            for num in sorted(seen):
                c = seen[num]
                lines.append(f"[{num}] {c['source_title']} ({c['source_id']}, reliability {c['reliability']})")
            confidence = round(memory["evaluation"]["factuality"] *
                               memory["evaluation"]["avg_source_reliability"], 3)
            recommendation = ("Evidence supports proceeding, with normal review."
                              if confidence >= 0.6 else
                              "Evidence is weak; proceed carefully and verify sources.")
            lines += ["", "## Recommendation", "", recommendation, "",
                      f"**Confidence:** {confidence}"]
        if memory.get("high_impact"):
            lines += ["", "> Human-in-the-loop: this is a high-impact decision. "
                      "Report status is pending_approval until a human approves it."]
        memory["report_markdown"] = "\n".join(lines)
        memory["confidence"] = confidence
        memory["recommendation"] = recommendation
        return memory


AGENTS = [ResearcherAgent(), AnalystAgent(), CriticAgent(), ReportGeneratorAgent()]


def run_pipeline(memory):
    """Run agents in order, recording observability for each step."""
    memory["steps"] = []
    for agent in AGENTS:
        start = time.perf_counter()
        status, error = "ok", None
        try:
            memory = agent.run(memory)
        except Exception as e:  # failure is logged, pipeline stops safely
            status, error = "failed", str(e)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        text_size = len(str(memory.get("claims", ""))) + len(memory.get("report_markdown", ""))
        memory["steps"].append({
            "agent": agent.name, "status": status, "error": error,
            "latency_ms": latency_ms,
            "token_estimate": max(1, text_size // 4),
        })
        if status == "failed":
            break
    return memory
