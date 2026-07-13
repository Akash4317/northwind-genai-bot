import cohere
from .config import COHERE_API_KEY, COHERE_EMBED_MODEL

_co = None


def _client():
    global _co
    if _co is None:
        _co = cohere.Client(COHERE_API_KEY)
    return _co


def embed_documents(texts: list[str]) -> list[list[float]]:
    resp = _client().embed(texts=texts, model=COHERE_EMBED_MODEL, input_type="search_document")
    return resp.embeddings


def embed_query(text: str) -> list[float]:
    resp = _client().embed(texts=[text], model=COHERE_EMBED_MODEL, input_type="search_query")
    return resp.embeddings[0]
