from datetime import datetime, timedelta, timezone
from getpass import getpass

import psycopg

RETURN_DAYS = 14


def check_return(conn, email, order_id):
    row = conn.execute("""
        SELECT o.status, o.delivered_at, p.name, p.is_returnable
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        JOIN order_items oi ON oi.order_id = o.id
        JOIN products p ON p.id = oi.product_id
        WHERE o.id = %s AND c.email = %s
    """, (order_id, email)).fetchone()

    if row is None:
        return False, "Order not found for this customer."
    status, delivered_at, product, returnable = row
    if status != "delivered":
        return False, f"{product}: the order is {status}, not delivered."
    if not returnable:
        return False, f"{product}: this item is non-returnable."
    if datetime.now(timezone.utc) - delivered_at > timedelta(days=RETURN_DAYS):
        return False, f"{product}: the {RETURN_DAYS}-day return window has passed."
    return True, f"{product}: eligible, pending owner approval."


if __name__ == "__main__":
    with psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                         user="postgres", password=getpass("Database password: ")) as conn:
        examples = conn.execute("""
            SELECT DISTINCT ON (o.status, p.is_returnable,
                                o.delivered_at > now() - interval '14 days')
                   c.email, o.id
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN order_items oi ON oi.order_id = o.id
            JOIN products p ON p.id = oi.product_id
            ORDER BY o.status, p.is_returnable,
                     o.delivered_at > now() - interval '14 days', o.id
        """).fetchall()
        for email, order_id in examples:
            print(order_id, check_return(conn, email, order_id))
        print(check_return(conn, "someone@else.com", examples[0][1]))