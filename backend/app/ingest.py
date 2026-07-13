"""
Ingests PDFs into the MongoDB vector store.
Run standalone to seed the 5 policy PDFs: `python -m app.ingest`
Also used by the /upload endpoint for ad-hoc additions.
"""
import os
import uuid
from pypdf import PdfReader

from .config import DOCS_DIR, CHUNK_SIZE_CHARS, CHUNK_OVERLAP_CHARS
from .embeddings import embed_documents
from .db_mongo import get_collection, ensure_vector_index


def extract_text(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def chunk_text(text: str, size: int = CHUNK_SIZE_CHARS, overlap: int = CHUNK_OVERLAP_CHARS) -> list[str]:
    text = " ".join(text.split())  # normalize whitespace
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap
    return chunks


def ingest_pdf_bytes(filename: str, data: bytes) -> int:
    tmp_path = f"/tmp/{uuid.uuid4()}_{filename}"
    with open(tmp_path, "wb") as f:
        f.write(data)
    try:
        return ingest_pdf_file(filename, tmp_path)
    finally:
        os.remove(tmp_path)


def ingest_pdf_file(source_name: str, pdf_path: str) -> int:
    text = extract_text(pdf_path)
    chunks = chunk_text(text)
    if not chunks:
        return 0
    vectors = embed_documents(chunks)
    coll = get_collection()
    coll.delete_many({"source": source_name})  # re-ingest = replace
    docs = [
        {"source": source_name, "chunk_index": i, "text": c, "embedding": v}
        for i, (c, v) in enumerate(zip(chunks, vectors))
    ]
    coll.insert_many(docs)
    ensure_vector_index(dimensions=len(vectors[0]))
    return len(docs)


def ingest_seed_docs():
    total = 0
    for fname in sorted(os.listdir(DOCS_DIR)):
        if fname.lower().endswith(".pdf"):
            path = os.path.join(DOCS_DIR, fname)
            n = ingest_pdf_file(fname, path)
            print(f"[ingest] {fname}: {n} chunks")
            total += n
    print(f"[ingest] done, {total} chunks total")


if __name__ == "__main__":
    ingest_seed_docs()
