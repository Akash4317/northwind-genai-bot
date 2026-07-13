"""
Loads the structured orders data into a plain (non-vector) MongoDB collection.

Important: this data is NEVER embedded and never goes through vector search.
It's stored as ordinary documents so the structured-query tool can run a
real, executable query against it (see query_tool.py) — the Mongo
equivalent of a SQL table, just without an actual SQL engine involved.
"""
import csv
from .config import ORDERS_CSV_PATH
from .db_mongo import get_orders_collection


ORDERS_SCHEMA_DESCRIPTION = """
Collection: orders (each document has these fields, nothing else)
  - order_id    string   e.g. "ORD-1001"
  - customer    string   customer full name
  - product     string   product name
  - amount      number   order amount in INR
  - status      string   one of: pending, processing, shipped, delivered, returned, cancelled
  - order_date  string   ISO date "YYYY-MM-DD" (safe to compare lexicographically, e.g. $gte/$lte)
"""


def load_orders(force_reload: bool = False):
    coll = get_orders_collection()
    if not force_reload and coll.count_documents({}) > 0:
        return
    with open(ORDERS_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = [
            {
                "order_id": r["order_id"],
                "customer": r["customer"],
                "product": r["product"],
                "amount": float(r["amount"]),
                "status": r["status"],
                "order_date": r["order_date"],
            }
            for r in reader
        ]
    coll.delete_many({})
    coll.insert_many(rows)
    coll.create_index("order_id", unique=True)
    coll.create_index("status")
    coll.create_index("order_date")
    print(f"[load_orders] loaded {len(rows)} orders into MongoDB collection 'orders'")


if __name__ == "__main__":
    load_orders(force_reload=True)
