import json
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .schemas import ChatRequest
from .load_orders import load_orders
from .db_mongo import get_collection
from .ingest import ingest_seed_docs, ingest_pdf_bytes
from .router_agent import run_agent_stream

app = FastAPI(title="Northwind Gadgets Support Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    try:
        load_orders()
    except Exception as e:
        print(f"[startup] WARNING: could not load orders into MongoDB ({e}). Check MONGODB_URI.")
    try:
        if get_collection().count_documents({}) == 0:
            print("[startup] vector store empty, ingesting seed PDFs...")
            ingest_seed_docs()
    except Exception as e:
        print(f"[startup] WARNING: could not check/seed vector store ({e}). "
              f"Check MONGODB_URI. You can seed manually via POST /ingest/seed.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ingest/seed")
def ingest_seed():
    ingest_seed_docs()
    return {"status": "seeded"}


@app.post("/ingest/upload")
async def upload_doc(file: UploadFile = File(...)):
    data = await file.read()
    n_chunks = ingest_pdf_bytes(file.filename, data)
    return {"filename": file.filename, "chunks_indexed": n_chunks}


def _sse_format(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


@app.post("/chat")
def chat(req: ChatRequest):
    def event_stream():
        for event in run_agent_stream(req.message, req.history):
            yield _sse_format(event)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
