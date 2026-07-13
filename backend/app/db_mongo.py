"""
MongoDB Atlas Vector Search is the ONLY vector store in this project.
Documents are chunked, embedded with Cohere, and stored here. Queries use
Mongo's $vectorSearch aggregation stage. Requires either a real Atlas cluster
or the `mongodb/mongodb-atlas-local` Docker image locally (plain community
MongoDB does not support $vectorSearch).
"""
from pymongo import MongoClient
from .config import MONGODB_URI, MONGODB_DB, MONGODB_COLLECTION, MONGODB_VECTOR_INDEX, MONGODB_ORDERS_COLLECTION

_client = None


def get_client():
    global _client
    if _client is None:
        _client = MongoClient(MONGODB_URI)
    return _client


def get_collection():
    """The vector store collection (embedded document chunks)."""
    return get_client()[MONGODB_DB][MONGODB_COLLECTION]


def get_orders_collection():
    """Plain (non-vector) collection holding the structured orders data."""
    return get_client()[MONGODB_DB][MONGODB_ORDERS_COLLECTION]


def ensure_vector_index(dimensions: int):
    """Create the Atlas Vector Search index if it doesn't already exist.
    No-op (with a warning) on non-Atlas Mongo deployments that don't support it.
    """
    coll = get_collection()
    try:
        existing = list(coll.list_search_indexes())
        if any(ix.get("name") == MONGODB_VECTOR_INDEX for ix in existing):
            return
        coll.create_search_index(
            {
                "name": MONGODB_VECTOR_INDEX,
                "type": "vectorSearch",
                "definition": {
                    "fields": [
                        {
                            "type": "vector",
                            "path": "embedding",
                            "numDimensions": dimensions,
                            "similarity": "cosine",
                        },
                        {"type": "filter", "path": "source"},
                    ]
                },
            }
        )
        print(f"[db_mongo] created vector search index '{MONGODB_VECTOR_INDEX}'")
    except Exception as e:
        print(f"[db_mongo] WARNING: could not create vector index automatically ({e}). "
              f"If using Atlas, create it manually in the UI/CLI once.")
