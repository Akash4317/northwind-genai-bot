import json
from openai import OpenAI

from .config import OPENAI_API_KEY, OPENAI_MODEL, ASSUMED_TODAY
from .rag_tool import rag_search, format_citations
from .query_tool import structured_query

client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = f"""You are the support assistant for Northwind Gadgets.
Today's date is {ASSUMED_TODAY}.

You have two tools:
- rag_search: searches company policy/FAQ documents (leave policy, product FAQ,
  returns policy, warranty policy, pricing policy). Use for questions about
  policies, rules, definitions, how things work.
- structured_query: runs a query against the `orders` collection
  (order_id, customer, product, amount, status, order_date). Use for
  questions about specific orders, counts, totals, revenue, or order status.

Rules:
- Decide per question which tool(s) to call. Call BOTH if the question spans
  a policy and specific order data (e.g. "did order X qualify for a return
  under policy").
- If the question is unrelated to Northwind Gadgets policies or orders (out
  of scope), do not call any tool and answer exactly: "I don't have that
  information."
- Never invent policy text. Only state policy facts that came from
  rag_search results. Never invent query results. Only state numbers/rows
  that came from structured_query results.
- When you used rag_search, mention which policy document the answer came
  from.
- When you used structured_query, briefly state the result in plain language
  (the generated query and raw rows will be shown separately by the UI, no
  need to repeat them yourself).
- Be concise.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "rag_search",
            "description": "Semantic search over Northwind Gadgets policy/FAQ documents. Returns relevant passages with their source document.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "search query"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "structured_query",
            "description": "Answers a question about the `orders` collection by generating and executing a MongoDB aggregation query against it.",
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string", "description": "natural language question about orders"}},
                "required": ["question"],
            },
        },
    },
]


def _run_tool(name: str, args: dict) -> tuple[dict, dict]:
    """Executes a tool call. Returns (result_for_model, trace_for_ui)."""
    if name == "rag_search":
        results = rag_search(args["query"])
        citations = format_citations(results)
        result_for_model = {
            "passages": [{"source": r["source"], "text": r["text"]} for r in results]
        }
        trace = {"tool": "rag_search", "input": args["query"], "citations": citations}
        return result_for_model, trace

    if name == "structured_query":
        out = structured_query(args["question"])
        trace = {
            "tool": "structured_query",
            "input": args["question"],
            "pipeline": json.dumps(out["pipeline"]) if out["pipeline"] is not None else None,
            "row_count": len(out["rows"]),
        }
        return out, trace

    return {"error": f"unknown tool {name}"}, {"tool": name, "input": json.dumps(args)}


def run_agent_stream(user_message: str, history: list[dict] | None = None):
    """Generator yielding SSE-ready dicts: {'type': 'tool'|'token'|'done'|'error', ...}."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in (history or [])[-8:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user_message})

    try:
        # Round 1: let the model decide which tool(s) to call (non-streaming, need full tool_calls)
        first = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.2,
        )
        choice = first.choices[0]
        tool_calls = choice.message.tool_calls

        if tool_calls:
            messages.append(choice.message.model_dump(exclude_none=True))
            for tc in tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                result_for_model, trace = _run_tool(tc.function.name, args)
                yield {"type": "tool", **trace}
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result_for_model)[:6000],
                    }
                )

        # Final round: stream the answer
        stream = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=0.2,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield {"type": "token", "content": delta}

        yield {"type": "done"}

    except Exception as e:
        yield {"type": "error", "message": str(e)}
