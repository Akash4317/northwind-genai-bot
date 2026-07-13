from .config import TOP_K, MONGODB_VECTOR_INDEX
from .embeddings import embed_query
from .db_mongo import get_collection


def rag_search(query: str, top_k: int = TOP_K) -> list[dict]:
    """Vector search over document chunks. Returns [{source, text, score}]."""
    vector = embed_query(query)
    coll = get_collection()
    try:
        pipeline = [
            {
                "$vectorSearch": {
                    "index": MONGODB_VECTOR_INDEX,
                    "path": "embedding",
                    "queryVector": vector,
                    "numCandidates": max(50, top_k * 10),
                    "limit": top_k,
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "source": 1,
                    "text": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        results = list(coll.aggregate(pipeline))
        if results:
            return results
    except Exception as e:
        print(f"[rag_tool] $vectorSearch failed ({e}); falling back to naive cosine scan")

    
    import math

    def cosine(a, b):
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb + 1e-9)

    scored = []
    for doc in coll.find({}, {"_id": 0, "source": 1, "text": 1, "embedding": 1}):
        scored.append({"source": doc["source"], "text": doc["text"], "score": cosine(vector, doc["embedding"])})
    scored.sort(key=lambda d: d["score"], reverse=True)
    return scored[:top_k]


def format_citations(results: list[dict]) -> list[dict]:
    return [{"source": r["source"], "snippet": r["text"][:220].rsplit(" ", 1)[0] + "…"} for r in results]
