# Northwind Gadgets — Support Agent (Agentic RAG + Text-to-SQL)

A single chatbot that routes each question to one or both of:

- **RAG** — vector search over policy PDFs (MongoDB Atlas Vector Search + Cohere embeddings), with citations.
- **Text-to-query** — an LLM writes and executes a real MongoDB aggregation pipeline against a plain `orders` collection. The orders data is never embedded or put through vector search; it's a normal collection, queried directly — the Mongo equivalent of text-to-SQL, using one database for the whole app instead of adding a second engine.

Routing is done by giving OpenAI both tools (function calling) and letting it decide per question — including calling both for mixed questions like *"our policy allows 30-day returns; did order ORD-1013 qualify?"*

## Architecture

```
                        ┌─────────────────────┐
  user question ───────▶│   FastAPI /chat      │──SSE──▶ Next.js chat UI
                        │  (router_agent.py)   │         (streams tokens,
                        └──────────┬───────────┘          shows tool badge +
                                   │ OpenAI tool-calling    citations/SQL)
                     ┌─────────────┴─────────────┐
                     ▼                            ▼
             rag_search(query)         structured_query(question)
                     │                            │
          Cohere embed → MongoDB           OpenAI writes a Mongo
          Atlas $vectorSearch              aggregation pipeline →
          (doc_chunks collection,          validated (read-only
           has a vector index)             stages only, known
                     │                      fields only) → executed
                     ▼                      on `orders` collection
             matched passages                       │
             + source citations                     ▼
                     │                      rows from `orders`
                     │                      (plain collection,
                     │                       no vector index)
                     └─────────────┬──────────────┘
                                   ▼
                     final streamed answer, grounded
                     only in what the tools returned
```

**One database, two collections.** Everything lives in MongoDB: `doc_chunks` is the vector store (embedded PDF passages, has a `$vectorSearch` index), and `orders` is a plain collection with no vector index — the structured-data equivalent of a SQL table. The text-to-query tool (`query_tool.py`) never touches the vector index; it has the LLM generate a real, executable MongoDB aggregation pipeline against `orders`, validated to be read-only and schema-locked before it runs. Structured data is deliberately never embedded, per the assignment brief.

## Repo layout

```
backend/
  app/
    main.py           FastAPI app: /chat (SSE stream), /ingest/upload, /ingest/seed
    router_agent.py    Tool-calling router + streaming
    rag_tool.py         Mongo $vectorSearch + citation formatting
    query_tool.py         Mongo aggregation generation + safety validation + execution
    ingest.py             PDF → chunks → Cohere embeddings → Mongo (doc_chunks)
    load_orders.py         orders.csv → plain Mongo collection (orders)
    db_mongo.py, embeddings.py, config.py, schemas.py
  data/
    docs/               the 5 seed policy PDFs
    orders.csv          seed structured data, loaded into MongoDB on startup
frontend/
  app/                 Next.js app router (chat page)
  components/          Chat.js (SSE consumer + tool trace UI), UploadButton.js
docker-compose.yml     local dev: mongo (atlas-local) + backend + frontend
```

## Guardrails against hallucination

- **Structured queries**: system prompt gives the LLM the exact `orders` field list; the generated MongoDB aggregation pipeline is validated so every stage comes from a read-only allowlist (`$match`, `$group`, `$project`, `$sort`, `$limit`, `$count`, `$addFields`, `$unwind`, `$skip`), and destructive/unsafe operators (`$out`, `$merge`, `$lookup`, `$where`, `$function`, etc.) are rejected before execution. If the question doesn't fit the collection, the tool returns "no query" rather than guessing.
- **RAG**: the agent is instructed to only state policy facts that came back from `rag_search` results, and to name the source document.
- **Out of scope**: if neither tool is relevant, the agent is instructed to answer exactly *"I don't have that information."* instead of guessing.
- **Relative dates**: "today" is pinned to `2026-06-15` (matches the assignment brief) via `ASSUMED_TODAY`, injected into the query-generation prompt so "last month" resolves correctly. `order_date` is stored as an ISO `"YYYY-MM-DD"` string, which compares correctly with `$gte`/`$lte` without needing date-type conversion.
