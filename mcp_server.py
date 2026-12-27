import json
import os

import psycopg
from mcp.server.fastmcp import FastMCP

from tools import check_return

mcp = FastMCP("shop-orders")


def connect():
    return psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                           user="postgres", password=os.environ["DB_PASSWORD"],
                           autocommit=True)


def lookup(conn, email, order_id):
    eligible, message = check_return(conn, email, order_id)
    info = {"eligible": eligible, "message": message}
    if eligible:
        info["item_id"], info["quantity"] = conn.execute(
            "SELECT id, quantity FROM order_items WHERE order_id = %s",
            (order_id,)).fetchone()
        row = conn.execute(
            "SELECT status FROM return_requests WHERE order_item_id = %s "
            "AND status <> 'rejected'", (info["item_id"],)).fetchone()
        if row:
            info["eligible"] = False
            info["message"] = f"A return for this order already exists. Status: {row[0]}."
    return info


@mcp.tool()
def check_return_eligibility(email: str, order_id: int) -> str:
    """Check whether a customer's order can be returned."""
    with connect() as conn:
        return json.dumps(lookup(conn, email, order_id))


@mcp.tool()
def record_return(email: str, order_id: int, reason: str, approved: bool) -> str:
    """Save the owner's decision. Eligibility is checked again before saving."""
    with connect() as conn:
        info = lookup(conn, email, order_id)
        if not info["eligible"]:
            return info["message"]
        status = "approved" if approved else "rejected"
        conn.execute(
            "INSERT INTO return_requests (order_item_id, quantity, reason, status, "
            "decided_at, decided_by) VALUES (%s, %s, %s, %s, now(), 'owner')",
            (info["item_id"], info["quantity"], reason, status))
        return f"The owner {status} the return."


if __name__ == "__main__":
    mcp.run()