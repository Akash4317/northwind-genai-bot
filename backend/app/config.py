import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")
COHERE_EMBED_MODEL = os.getenv("COHERE_EMBED_MODEL", "embed-english-v3.0")

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "northwind_genai")
MONGODB_COLLECTION = os.getenv("MONGODB_COLLECTION", "doc_chunks")
MONGODB_VECTOR_INDEX = os.getenv("MONGODB_VECTOR_INDEX", "vector_index")
MONGODB_ORDERS_COLLECTION = os.getenv("MONGODB_ORDERS_COLLECTION", "orders")

ORDERS_CSV_PATH = os.getenv("ORDERS_CSV_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "orders.csv"))
DOCS_DIR = os.getenv("DOCS_DIR", os.path.join(os.path.dirname(__file__), "..", "data", "docs"))


ASSUMED_TODAY = os.getenv("ASSUMED_TODAY", "2026-06-15")

CHUNK_SIZE_CHARS = 900
CHUNK_OVERLAP_CHARS = 150
TOP_K = 4
