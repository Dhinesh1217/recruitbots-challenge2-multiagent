"""Hybrid search: keyword score + TF-IDF cosine, reranked by reliability."""
import math, re
from collections import Counter

STOP = set("the a an and or of to in for is are with on by as at from that this it be can should we".split())


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 2]


def hybrid_search(query, sources, top_k=4):
    q = tokens(query)
    if not q:
        return []
    docs = [tokens(s["topic"] + " " + s["title"] + " " + s["text"]) for s in sources]
    n = len(docs)
    df = Counter()
    for d in docs:
        for t in set(d):
            df[t] += 1

    def vec(words):
        c = Counter(words)
        return {t: (1 + math.log(c[t])) * math.log(1 + n / (1 + df.get(t, 0))) for t in c}

    qv = vec(q)
    qnorm = math.sqrt(sum(v * v for v in qv.values())) or 1.0
    results = []
    for src, words in zip(sources, docs):
        dv = vec(words)
        dnorm = math.sqrt(sum(v * v for v in dv.values())) or 1.0
        cosine = sum(qv[t] * dv.get(t, 0) for t in qv) / (qnorm * dnorm)
        keyword = sum(1 for t in set(q) if t in set(words)) / len(set(q))
        relevance = 0.6 * cosine + 0.4 * keyword
        rerank = relevance * (0.7 + 0.3 * src.get("reliability", 0.7))
        if relevance > 0.03:
            results.append({**src, "relevance": round(relevance, 4), "rerank_score": round(rerank, 4)})
    results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return results[:top_k]
