import json
from bson import ObjectId
from openai import OpenAI

from .config import OPENAI_API_KEY, OPENAI_MODEL, ASSUMED_TODAY
from .load_orders import ORDERS_SCHEMA_DESCRIPTION
from .db_mongo import get_orders_collection

client = OpenAI(api_key=OPENAI_API_KEY)


ALLOWED_STAGES = {"$match", "$group", "$project", "$sort", "$limit", "$count", "$addFields", "$unwind", "$skip"}


FORBIDDEN_OPERATORS = {
    "$where", "$function", "$accumulator", "$out", "$merge", "$lookup",
    "$graphLookup", "$unionWith", "$facet", "$currentOp", "$listSessions",
    "$indexStats", "$collStats", "$planCacheStats", "$redact",
}

QUERY_SYSTEM_PROMPT = f"""You translate a natural-language question into a MongoDB
aggregation pipeline (a JSON array of stage objects) to run against the `orders` collection.

{ORDERS_SCHEMA_DESCRIPTION}

Rules:
- Treat today's date as '{ASSUMED_TODAY}' for any relative time question (e.g. "last month", "this year").
- Only use fields listed above. Never invent fields.
- Only use these pipeline stages: {', '.join(sorted(ALLOWED_STAGES))}.
- Never use $lookup, $out, $merge, $where, $function, or any stage/operator not needed for a simple read query.
- Respond with ONLY a raw JSON object of the form {{"pipeline": [...]}}, no markdown fences, no explanation.
- If the question cannot be answered from this collection, respond with exactly: {{"pipeline": null}}
"""


class UnsafePipelineError(Exception):
    pass


def _scan_for_forbidden(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_OPERATORS:
                raise UnsafePipelineError(f"Forbidden operator: {k}")
            _scan_for_forbidden(v)
    elif isinstance(node, list):
        for item in node:
            _scan_for_forbidden(item)


def _validate_pipeline(pipeline) -> list:
    if not isinstance(pipeline, list):
        raise UnsafePipelineError("Pipeline must be a JSON array of stages.")
    for stage in pipeline:
        if not isinstance(stage, dict) or len(stage) != 1:
            raise UnsafePipelineError("Each pipeline stage must be a single-key object.")
        stage_name = next(iter(stage))
        if stage_name not in ALLOWED_STAGES:
            raise UnsafePipelineError(f"Stage not allowed: {stage_name}")
    _scan_for_forbidden(pipeline)
    return pipeline


def generate_pipeline(question: str):
    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": QUERY_SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
    )
    raw = resp.choices[0].message.content.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed.get("pipeline")


def _serialize(doc):
    doc = dict(doc)
    if "_id" in doc and isinstance(doc["_id"], ObjectId):
        doc["_id"] = str(doc["_id"])
    return doc


def structured_query(question: str) -> dict:
    """Generates a Mongo aggregation pipeline, validates it, executes it.
    Returns {pipeline, rows, error}.
    """
    pipeline = generate_pipeline(question)
    if pipeline is None:
        return {"pipeline": None, "rows": [], "error": "No answerable query for this question."}
    try:
        safe_pipeline = _validate_pipeline(pipeline)
    except UnsafePipelineError as e:
        return {"pipeline": pipeline, "rows": [], "error": str(e)}

    try:
        coll = get_orders_collection()
        rows = [_serialize(d) for d in coll.aggregate(safe_pipeline)]
    except Exception as e:
        return {"pipeline": safe_pipeline, "rows": [], "error": f"Query execution error: {e}"}

    return {"pipeline": safe_pipeline, "rows": rows, "error": None}
